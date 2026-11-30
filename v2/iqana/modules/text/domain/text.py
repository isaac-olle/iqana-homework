from dataclasses import dataclass, field
from uuid import UUID, uuid4


class InvalidText(ValueError):
    pass


@dataclass(frozen=True)
class Text:
    content: str
    id: UUID = field(default_factory=uuid4, init=False)
    report_id: UUID = field(default_factory=uuid4)

    def __post_init__(self):
        clean = self.content.strip()
        if not 1 <= len(clean) <= 16_000:
            raise InvalidText("The request must contain between 1 and 16,000 characters.")
        object.__setattr__(self, "content", clean)
