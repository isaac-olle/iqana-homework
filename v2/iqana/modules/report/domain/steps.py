from collections.abc import Iterator
from datetime import datetime

from pydantic import BaseModel, ConfigDict

from iqana.modules.step.domain.information_gaps import consolidate_information_gaps
from .step_records import StepError, StepRecord, StepRecordValue


class Steps(BaseModel):
    """Immutable, ordered collection of the steps recorded for one report."""

    model_config = ConfigDict(frozen=True)

    items: tuple[StepRecordValue, ...] = ()

    def add(self, record: StepRecord) -> "Steps":
        """The same step recorded twice changes nothing."""
        if any(item.step_id == record.step_id for item in self.items):
            return self
        return Steps(items=(*self.items, record))

    def of_kind(self, kind: str) -> StepRecordValue | None:
        return next((item for item in self.items if item.kind == kind), None)

    def has_failed(self) -> bool:
        return any(item.status == "failed" for item in self.items)

    def missing_information(self) -> list[str]:
        return consolidate_information_gaps(
            [gap for item in self.items for gap in item.missing_information])

    def errors(self) -> list[StepError]:
        return [error for item in self.items for error in item.agent_errors]

    def last_finished_at(self) -> datetime | None:
        return self.items[-1].finished_at if self.items else None

    def __iter__(self) -> Iterator[StepRecord]:
        return iter(self.items)

    def __len__(self) -> int:
        return len(self.items)
