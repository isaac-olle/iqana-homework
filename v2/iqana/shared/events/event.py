"""Base class for every event exchanged through the event bus."""
from datetime import datetime, timezone
from uuid import UUID, uuid4

from pydantic import BaseModel, ConfigDict, Field
from pydantic_core import PydanticUndefined


class Event(BaseModel):
    """Immutable fact that already happened.

    Every concrete event declares its own `event_type` literal, for example
    `event_type: Literal["report_requested"] = "report_requested"`. The bus routes
    by that value, so a subclass without one cannot be defined.
    """

    model_config = ConfigDict(frozen=True)

    event_type: str
    event_id: UUID = Field(default_factory=uuid4)
    occurred_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

    @classmethod
    def __pydantic_init_subclass__(cls, **kwargs) -> None:
        super().__pydantic_init_subclass__(**kwargs)
        default = cls.model_fields["event_type"].default
        if default is PydanticUndefined or not isinstance(default, str) or not default:
            raise TypeError(f"{cls.__name__} must define a non-empty default event_type.")

    @classmethod
    def type_name(cls) -> str:
        """The routing key shared by every instance of this event class."""
        return cls.model_fields["event_type"].default
