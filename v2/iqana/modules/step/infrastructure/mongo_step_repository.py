"""Mongo persistence for workflow steps."""
from uuid import UUID

from pymongo import ASCENDING, MongoClient

from ..domain.step import Step, StepKind


class MongoStepRepository:
    def __init__(self, uri: str, database: str = "iqana"):
        self.client = MongoClient(uri, serverSelectionTimeoutMS=3000)
        self.client.admin.command("ping")
        self.steps = self.client[database]["steps"]
        self.steps.create_index([("report_id", ASCENDING), ("kind", ASCENDING)])

    def save(self, step: Step) -> None:
        document = step.to_primitives()
        self.steps.update_one({"_id": document["step_id"]}, {"$set": document}, upsert=True)

    def get(self, report_id: UUID, kind: StepKind) -> Step | None:
        """Read back a step. The Contexter step cannot be restored: its catalog is not stored."""
        document = self.steps.find_one({"report_id": str(report_id), "kind": kind})
        if document is None:
            return None
        ids = ("_id", "step_id", "report_id")
        return Step.model_validate({
            "step_id": document["step_id"], "report_id": document["report_id"],
            "result": {key: value for key, value in document.items() if key not in ids}})
