"""Mongo persistence of the report aggregate, in the collection the API reads."""
from datetime import datetime, timezone
from uuid import UUID

from pymongo import ASCENDING, MongoClient

from ..domain.report import Report


class MongoReportRepository:
    def __init__(self, uri: str, database: str = "iqana"):
        self.client = MongoClient(uri, serverSelectionTimeoutMS=3000)
        self.client.admin.command("ping")
        self.reports = self.client[database]["reports"]
        self.reports.create_index([("created_at", ASCENDING)])

    def save(self, report: Report) -> None:
        self.reports.update_one(
            {"_id": str(report.id)},
            {"$set": report.to_document(), "$setOnInsert": {"created_at": datetime.now(timezone.utc)}},
            upsert=True)

    def get(self, report_id: UUID) -> Report | None:
        document = self.reports.find_one({"_id": str(report_id)})
        if document is None or "requested_at" not in document:
            return None
        return Report.restore(document)
