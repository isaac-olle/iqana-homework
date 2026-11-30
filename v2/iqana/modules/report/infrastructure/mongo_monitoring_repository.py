"""Mongo event store and monitoring queries for report runs."""
from datetime import datetime, timezone
from typing import Any

from bson import ObjectId
from pymongo import ASCENDING, MongoClient

from iqana.modules.report.domain.agent_call import (
    AgentCallCompleted, AgentCallEvent, AgentCallFailed, AgentCallStarted,
)
from iqana.shared.infrastructure.model_cost import estimate_cost_usd


class MongoMonitoringRepository:
    def __init__(self, uri: str, database: str = "iqana",
                 pricing: dict[str, dict[str, float]] | None = None):
        self.pricing = pricing or {}
        self.client = MongoClient(uri, serverSelectionTimeoutMS=3000)
        self.client.admin.command("ping")
        self.monitoring = self.client[database]["monitoring"]
        self.monitoring.create_index([("run_id", ASCENDING), ("timestamp", ASCENDING)])

    def log(self, run_id: str, event: str, **data: object) -> None:
        event_data = dict(data)
        time_ms = event_data.pop("duration_ms", None)
        if time_ms is None:
            time_ms = event_data.pop("time_ms", None)
        money_usd = event_data.pop("cost_usd", None)
        if money_usd is None:
            money_usd = event_data.pop("money_usd", None)
        token_usage = {
            "requests": event_data.pop("requests", None),
            "input": event_data.pop("input_tokens", None),
            "cached_input": event_data.pop("cached_input_tokens", None),
            "output": event_data.pop("output_tokens", None),
            "reasoning": event_data.pop("reasoning_tokens", None),
            "total": event_data.pop("total_tokens", None),
        }
        token_usage = {key: value for key, value in token_usage.items() if value is not None}
        document = {
            "run_id": run_id,
            "timestamp": datetime.now(timezone.utc),
            "event": event,
            "time_ms": float(time_ms) if time_ms is not None else None,
            "money_usd": float(money_usd) if money_usd is not None else None,
            **event_data,
        }
        if token_usage:
            document["tokens"] = token_usage
        if event in {"run_completed", "run_failed"}:
            document.update(self._run_totals(run_id))
        document["_id"] = ObjectId()
        self.monitoring.insert_one(document)

    def publish(self, events: list[AgentCallEvent]) -> None:
        documents = []
        for event in events:
            document: dict[str, Any] = {
                "run_id": event.run_id,
                "timestamp": event.occurred_at,
                "event": event.event_type,
                "call_id": event.call_id,
                "stage": event.stage,
                "attempt": event.attempt,
                "call_kind": event.call_kind,
                "agent": event.agent,
                "reviewed_step": event.reviewed_step,
                "time_ms": None,
                "money_usd": None,
            }
            if isinstance(event, AgentCallCompleted):
                document.update(
                    model=event.model,
                    time_ms=event.duration_ms,
                    money_usd=event.money_usd,
                    tokens={
                        "requests": event.usage.requests,
                        "input": event.usage.input,
                        "cached_input": event.usage.cached_input,
                        "output": event.usage.output,
                        "reasoning": event.usage.reasoning,
                        "total": event.usage.total,
                    })
            elif isinstance(event, AgentCallFailed):
                document.update(time_ms=event.duration_ms, error_type=event.error_type,
                                error_message=event.message)
            elif not isinstance(event, AgentCallStarted):
                raise TypeError(f"Unsupported AgentCall event: {type(event).__name__}")
            documents.append(document)
        if documents:
            self.monitoring.insert_many(documents, ordered=True)

    def _run_totals(self, run_id: str) -> dict[str, Any]:
        calls = list(self.monitoring.find(
            {"run_id": run_id, "event": {"$in": ["agent_call_completed", "model_call_completed"]}},
            {"money_usd": 1, "tokens": 1, "_id": 0}))
        totals = {key: 0 for key in ("requests", "input", "cached_input", "output", "reasoning", "total")}
        money_complete = True
        money = 0.0
        failed_calls = self.monitoring.count_documents(
            {"run_id": run_id, "event": {"$in": ["agent_call_failed", "model_call_failed"]}})
        if failed_calls:
            money_complete = False
        for call in calls:
            for key, value in call.get("tokens", {}).items():
                if key in totals:
                    totals[key] += int(value or 0)
            if call.get("money_usd") is None:
                money_complete = False
            else:
                money += float(call["money_usd"])
        return {
            "token_totals": totals,
            "money_usd": round(money, 10) if money_complete else None,
            "money_complete": money_complete,
            "model_calls": len(calls),
        }

    def get_events(self, run_id: str) -> list[dict]:
        events = self.monitoring.find({"run_id": run_id}).sort(
            [("timestamp", ASCENDING), ("_id", ASCENDING)])
        result = []
        for event in events:
            event["event_id"] = str(event.pop("_id"))
            timestamp = event.get("timestamp")
            if isinstance(timestamp, datetime):
                if timestamp.tzinfo is None:
                    timestamp = timestamp.replace(tzinfo=timezone.utc)
                event["timestamp"] = timestamp.isoformat()
            result.append(event)
        return result

    def get_agent_errors(self, run_id: str) -> list[dict]:
        errors = []
        for event in self.get_events(run_id):
            name = event.get("event")
            if name == "agent_call_failed":
                errors.append({
                    "event": "agent_call_failed",
                    "stage": event.get("stage", "unknown"),
                    "agent": event.get("agent"),
                    "call_kind": event.get("call_kind"),
                    "attempt": event.get("attempt"),
                    "error_type": event.get("error_type"),
                    "message": event.get("error_message") or event.get("error_type") or "Agent call failed.",
                    "timestamp": event.get("timestamp"),
                })
            elif name == "step_reviewed" and not event.get("approved", False):
                rejected_by = "critic_rejected" if event.get("rating") else "validation_rejected"
                errors.append({
                    "event": rejected_by,
                    "stage": event.get("stage", "unknown"),
                    "agent": event.get("stage"),
                    "call_kind": "critic" if event.get("rating") else "agent",
                    "attempt": event.get("attempt"),
                    "error_type": event.get("rating") or "ValidationFailed",
                    "message": event.get("feedback") or "The candidate did not pass review.",
                    "timestamp": event.get("timestamp"),
                })
        return errors

    def usage_summary(self, run_id: str) -> dict | None:
        events = self.get_events(run_id)
        if not events:
            return None
        return self._summarize_events(run_id, events)

    def usage_summaries(self, run_ids: list[str]) -> dict[str, dict]:
        if not run_ids:
            return {}
        grouped: dict[str, list[dict]] = {run_id: [] for run_id in run_ids}
        cursor = self.monitoring.find(
            {"run_id": {"$in": run_ids}},
            {"run_id": 1, "event": 1, "timestamp": 1, "time_ms": 1,
             "money_usd": 1, "money_complete": 1, "token_totals": 1,
             "model_calls": 1, "stage": 1, "call_kind": 1, "tokens": 1,
             "model": 1},
        ).sort([("timestamp", ASCENDING), ("_id", ASCENDING)])
        for event in cursor:
            run_id = event["run_id"]
            event["event_id"] = str(event.pop("_id"))
            timestamp = event.get("timestamp")
            if isinstance(timestamp, datetime):
                if timestamp.tzinfo is None:
                    timestamp = timestamp.replace(tzinfo=timezone.utc)
                event["timestamp"] = timestamp.isoformat()
            grouped.setdefault(run_id, []).append(event)
        return {run_id: self._summarize_events(run_id, events)
                for run_id, events in grouped.items() if events}

    def _summarize_events(self, run_id: str, events: list[dict]) -> dict:
        terminal = next((event for event in reversed(events)
                         if event["event"] in {"run_completed", "run_failed"}), None)
        calls = [event for event in events if event["event"] in {
            "agent_call_completed", "model_call_completed"}]
        total_tokens = {key: 0 for key in ("requests", "input", "cached_input", "output", "reasoning", "total")}
        total_money = 0.0
        total_money_complete = True
        estimated_calls = 0
        by_stage: dict[str, dict[str, Any]] = {}
        for call in calls:
            stage = str(call.get("stage", "unknown"))
            entry = by_stage.setdefault(stage, {"calls": 0, "model_time_ms": 0.0,
                                                 "elapsed_time_ms": 0.0, "money_usd": 0.0,
                                                 "money_complete": True, "tokens": {},
                                                 "calls_by_kind": {}})
            entry["calls"] += 1
            entry["model_time_ms"] += float(call.get("time_ms", 0))
            call_kind = str(call.get("call_kind", "unknown"))
            entry["calls_by_kind"][call_kind] = entry["calls_by_kind"].get(call_kind, 0) + 1
            tokens = call.get("tokens", {})
            for key, value in tokens.items():
                if key in total_tokens:
                    total_tokens[key] += int(value or 0)
            cost = call.get("money_usd")
            if cost is None:
                cost = estimate_cost_usd(
                    str(call.get("model", "")),
                    input_tokens=int(tokens.get("input", 0) or 0),
                    cached_input_tokens=int(tokens.get("cached_input", 0) or 0),
                    output_tokens=int(tokens.get("output", 0) or 0),
                    pricing=self.pricing)
                if cost is not None:
                    estimated_calls += 1
            else:
                # The gateway derives this value from published per-token rates;
                # it is an estimate, never a provider invoice amount.
                estimated_calls += 1
            if cost is None:
                entry["money_complete"] = False
                total_money_complete = False
            else:
                entry["money_usd"] += float(cost)
                total_money += float(cost)
        for event in events:
            if event.get("event") in {"step_completed", "swapper_completed", "asker_completed",
                                       "catalog_completed"}:
                stage = str(event.get("stage", event["event"].removesuffix("_completed")))
                entry = by_stage.setdefault(stage, {"calls": 0, "model_time_ms": 0.0,
                                                     "elapsed_time_ms": 0.0, "money_usd": 0.0,
                                                     "money_complete": True, "tokens": {},
                                                     "calls_by_kind": {}})
                entry["elapsed_time_ms"] += float(event.get("time_ms", 0))
        for entry in by_stage.values():
            if not entry["money_complete"]:
                entry["money_usd"] = None
            else:
                entry["money_usd"] = round(entry["money_usd"], 10)
        return {
            "run_id": run_id,
            "status": terminal["event"] if terminal else "running",
            "total_time_ms": terminal.get("time_ms") if terminal else None,
            "money_usd": round(total_money, 10) if total_money_complete else None,
            "money_complete": total_money_complete,
            "cost_estimated": estimated_calls > 0,
            "estimated_calls": estimated_calls,
            "token_totals": total_tokens,
            "model_calls": len(calls),
            "stages": by_stage,
        }
