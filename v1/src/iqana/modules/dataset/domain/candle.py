from dataclasses import dataclass
from datetime import date


@dataclass(frozen=True)
class Candle:
    """Closing price of a day."""

    day: date
    close: float
