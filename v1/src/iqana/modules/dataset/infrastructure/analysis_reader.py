"""Filesystem adapter for the GetAnalysis query use case."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

from iqana.modules.dataset.application.analyze.critic_report import CriticReportBuilder


class FileAnalysisReader:
    def __init__(self, output_root: Path, source_root: Path | None = None) -> None:
        self._output_root = output_root
        self._source_root = source_root.resolve() if source_root else None

    def list_runs(self) -> list[dict[str, object]]:
        result: list[dict[str, object]] = []
        for directory in sorted(self._output_root.iterdir(), reverse=True):
            if not directory.is_dir():
                continue
            # Only directories containing a report run log belong in history.
            if not (directory / "run.jsonl").is_file():
                continue
            events = self._events(directory.name)
            visible_events = self._history_events(events)
            started = next((event for event in events if event.get("event") == "run_started"), {})
            source_file = str(started.get("file", ""))
            if self._source_root and source_file:
                try:
                    if not Path(source_file).resolve().is_relative_to(self._source_root):
                        continue
                except OSError:
                    continue
            finished = next((event for event in reversed(events) if event.get("event") == "run_finished"), {})
            step_durations = {
                str(event["stage"]): event.get("duration_seconds")
                for event in events
                if event.get("event") == "step_finished" and event.get("status") == "completed"
            }
            failure = next((event for event in reversed(events) if event.get("event") in ("analysis_failed", "critic_unresolved") or (event.get("event") == "step_finished" and event.get("status") == "failed")), None)
            result.append({
                "run_id": directory.name,
                "dataset_name": Path(source_file).stem if source_file else "Unknown dataset",
                "created_at": datetime.fromtimestamp(directory.stat().st_mtime, timezone.utc).isoformat(),
                "report_url": f"/outputs/{directory.name}/informe.md" if (directory / "informe.md").exists() else None,
                "event_count": len(visible_events),
                "duration_seconds": finished.get("duration_seconds"),
                "step_durations": step_durations,
                "status": "failed" if failure else "completed",
                "error": self._failure_message(failure),
                "headline": next((event.get("headline") for event in reversed(events) if event.get("event") == "insight_generation"), None),
            })
        return result

    @staticmethod
    def _failure_message(event: dict[str, object] | None) -> str | None:
        if not event:
            return None
        if event.get("event") == "critic_unresolved":
            return f"Critic rejected {event.get('stage', 'unknown')} after {event.get('attempts', '?')} attempts."
        return str(event.get("error") or "The workflow failed during this run.")

    def get_report(self, run_id: str) -> str:
        path = self._output_root / run_id / "informe.md"
        if not path.exists():
            raise FileNotFoundError(f"report not found: {run_id}")
        return path.read_text(encoding="utf-8")

    @staticmethod
    def _history_events(events: list[dict[str, object]]) -> list[dict[str, object]]:
        """Reduce raw orchestration logs to meaningful pipeline milestones."""
        stages = (
            ("contexter", {"context_created"}),
            ("planner", {"plan_set", "planner_output"}),
            ("metric_calculator", {"metrics_set", "metrics_calculated"}),
            ("data_analyst", {"data_analysis_set", "data_analysis"}),
            ("insight_generator", {"insights_set", "insight_generation"}),
            ("reporter", {"final_report_set", "report_generated"}),
        )
        labels = {
            "contexter": "context",
            "planner": "plan",
            "metric_calculator": "metrics",
            "data_analyst": "data analysis",
            "insight_generator": "insights",
            "reporter": "report",
        }
        visible: list[dict[str, object]] = []
        start = next((event for event in events if event.get("event") in {"analysis_started", "run_started"}), None)
        if start:
            visible.append({**start, "event": "analysis started", "stage": "analysis"})

        for stage, source_names in stages:
            stage_started = next(
                (
                    event for event in events
                    if event.get("event") == "step_started" and event.get("stage") == stage
                ),
                None,
            )
            source = next((event for event in events if event.get("event") in source_names), None)
            stage_started = stage_started or source
            if stage_started:
                visible.append({
                    **stage_started,
                    "event": f"{labels[stage]} started",
                    "stage": stage,
                })
            critic_events = [
                event for event in events
                if event.get("stage") == stage and event.get("event") in {"critic_started", "critic_review"}
            ]
            for event in critic_events:
                visible.append({
                    **event,
                    "event": "critic started" if event.get("event") == "critic_started" else "critic set",
                    "stage": f"critic/{stage}",
                })
            if source:
                visible.append({**source, "event": f"{labels[stage]} set", "stage": stage})

        finish = next((event for event in reversed(events) if event.get("event") in {"analysis_finished", "run_finished", "analysis_failed"}), None)
        if finish:
            label = "analysis failed" if finish.get("event") == "analysis_failed" else "analysis finished"
            visible.append({**finish, "event": label, "stage": "analysis"})
        return visible

    def get_detail(self, run_id: str) -> dict[str, object]:
        """Return everything needed by the run detail view in one read."""
        raw_events = self._events(run_id)
        events = self._history_events(raw_events)
        report_path = self._output_root / run_id / "informe.md"
        return {
            "report": report_path.read_text(encoding="utf-8") if report_path.exists() else None,
            "critic": CriticReportBuilder().build(run_id, raw_events).to_dict(),
            "events": events,
        }

    def _events(self, run_id: str) -> list[dict[str, object]]:
        log = self._output_root / run_id / "run.jsonl"
        if not log.exists():
            raise FileNotFoundError(f"run not found: {run_id}")
        events: list[dict[str, object]] = []
        for line in log.read_text(encoding="utf-8").splitlines():
            try:
                events.append(json.loads(line))
            except json.JSONDecodeError:
                continue
        return events
