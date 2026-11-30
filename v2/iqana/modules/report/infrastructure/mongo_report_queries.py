"""Mongo reads of the report documents. Writes belong to MongoReportRepository."""
from datetime import datetime, timezone

from pymongo import ASCENDING, MongoClient


class MongoReportQueries:
    def __init__(self, uri: str, database: str = "iqana"):
        self.client = MongoClient(uri, serverSelectionTimeoutMS=3000)
        self.client.admin.command("ping")
        self.reports = self.client[database]["reports"]
        self.reports.create_index([("created_at", ASCENDING)])

    def get(self, run_id: str) -> dict | None:
        document = self.reports.find_one({"_id": run_id})
        if document is None:
            return None
        document.pop("_id", None)
        document.pop("created_at", None)
        document.pop("_projection", None)  # bookkeeping written by earlier versions
        return document

    def list_reports(self, limit: int = 50) -> list[dict]:
        reports = self.reports.find({}, {
            "_id": 1, "created_at": 1, "steps": 1, "prompt": 1, "status": 1,
        }).sort("created_at", -1).limit(max(1, min(limit, 100)))
        result = []
        for report in reports:
            contexter = next((step.get("result") or {} for step in report.get("steps", {}).get("items", [])
                              if step.get("kind") == "contexter"
                              and step.get("status") == "completed"), {})
            created_at = report.get("created_at")
            if isinstance(created_at, datetime):
                if created_at.tzinfo is None:
                    created_at = created_at.replace(tzinfo=timezone.utc)
                created_at = created_at.isoformat()
            result.append({
                "id": report["_id"],
                "created_at": created_at,
                "market_or_asset": contexter.get("market_or_asset") or report.get("prompt") or "Market report",
                "objective": contexter.get("objective", report.get("prompt", "")),
                "start": contexter.get("start"),
                "end": contexter.get("end"),
                "status": report.get("status", "completed"),
                "agent_error_count": sum(len(step.get("agent_errors", []))
                                          for step in (report.get("steps", {}).get("items", []))),
            })
        return result
