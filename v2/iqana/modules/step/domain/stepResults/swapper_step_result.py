from typing import Literal

from ..step_result import StepResult


class SwapperStepResult(StepResult):
    """Summary of one file's period, built by the Swapper. The chunks are kept as the
    Swapper produced them; the domain passes them on without interpreting them."""

    kind: Literal["swapper"] = "swapper"
    chunks: list[dict]
