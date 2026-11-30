"""Builds a small, serializable monitoring report from critic events."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Iterable


@dataclass(frozen=True)
class CriticReviewEntry:
    stage: str
    attempt: int
    accepted: bool
    duration_seconds: float | None
    objections: tuple[str, ...]
    required_changes: tuple[str, ...]


@dataclass(frozen=True)
class CriticReport:
    run_id: str
    total_reviews: int
    rejected_reviews: int
    retry_count: int
    entries: tuple[CriticReviewEntry, ...]

    def to_dict(self) -> dict[str, object]:
        return {
            "run_id": self.run_id,
            "total_reviews": self.total_reviews,
            "rejected_reviews": self.rejected_reviews,
            "retry_count": self.retry_count,
            "entries": [asdict(entry) for entry in self.entries],
        }


class CriticReportBuilder:
    """Turns the event stream into a report suitable for API/UI monitoring."""

    def build(self, run_id: str, events: Iterable[dict[str, object]]) -> CriticReport:
        event_list = list(events)
        entries = tuple(
            CriticReviewEntry(
                stage=str(event.get("stage", "unknown")),
                attempt=int(event.get("attempt", 1)),
                accepted=bool(event.get("accepted", False)),
                duration_seconds=(
                    float(event["duration_seconds"])
                    if event.get("duration_seconds") is not None
                    else None
                ),
                objections=tuple(str(item) for item in event.get("objections", [])),
                required_changes=tuple(str(item) for item in event.get("required_changes", [])),
            )
            for event in event_list
            if event.get("event") == "critic_review"
        )
        return CriticReport(
            run_id=run_id,
            total_reviews=len(entries),
            rejected_reviews=sum(not entry.accepted for entry in entries),
            retry_count=sum(event.get("event") == "critic_retry" for event in event_list),
            entries=entries,
        )
