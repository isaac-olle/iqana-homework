from datetime import datetime, timezone
from typing import Literal
from pydantic import Field, model_validator

from iqana.shared.ports.sources import Catalog, Context
from iqana.shared.ports.agent_results import ReviewedAgentResult
from ..step_result import StepResult


class ContexterStepResult(StepResult):
    kind: Literal["contexter"] = "contexter"
    result: Context | None = None
    missing_information: list[str] = Field(default_factory=list)
    catalog: Catalog | None = Field(default=None, exclude=True)

    @classmethod
    def new_succeeded(cls, *, context: Context, catalog: Catalog,
                      input: dict, critic_steps: list,
                      execution: ReviewedAgentResult) -> "ContexterStepResult":
        started_at = execution.started_at or datetime.now(timezone.utc)
        return cls(kind="contexter", status="completed", result=context,
                   input=input, started_at=started_at, finished_at=datetime.now(timezone.utc),
                   duration_ms=execution.duration_ms, cost_usd=None,
                   missing_information=context.missing_information,
                   critic_steps=critic_steps, catalog=catalog)

    @classmethod
    def new_failed(cls, *, error: str, catalog: Catalog | None,
                   input: dict, critic_steps: list,
                   execution: ReviewedAgentResult | None) -> "ContexterStepResult":
        started_at = (execution.started_at if execution else None) or datetime.now(timezone.utc)
        return cls(kind="contexter", status="failed", input=input, started_at=started_at,
                   finished_at=datetime.now(timezone.utc),
                   duration_ms=execution.duration_ms if execution else 0,
                   cost_usd=None, error=error, critic_steps=critic_steps,
                   catalog=catalog)

    @model_validator(mode="after")
    def enforce_context_selection(self):
        if self.status == "failed":
            return self
        if self.result is None:
            raise ValueError("A completed Contexter step must contain its Context result.")
        if self.catalog is None:
            raise ValueError("A Contexter result requires the catalog used to select its sources.")
        context = self.result
        if context.start > context.end:
            raise ValueError("The date range is reversed.")
        seen = set()
        for item in context.files:
            if item.file in seen or item.file not in self.catalog.sources:
                raise ValueError("Select available files without duplicates.")
            source = self.catalog.sources[item.file]
            if source.last < context.start or source.first > context.end:
                raise ValueError("Record any source without temporal overlap as unavailable.")
            if (not item.columns or len(item.columns) != len(set(item.columns))
                    or not set(item.columns) <= set(source.columns)):
                raise ValueError("Select only columns present in the file.")
            seen.add(item.file)
        if not seen and not context.missing_information:
            raise ValueError("Explain what information is missing to answer the request.")
        return self
