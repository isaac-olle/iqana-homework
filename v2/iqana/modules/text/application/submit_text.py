from typing import Protocol

from ..domain.text import Text


class ReportLauncher(Protocol):
    async def launch(self, text: Text) -> dict: ...


class SubmitText:
    def __init__(self, reports: ReportLauncher):
        self.reports = reports

    async def execute(self, content: str) -> dict:
        text = Text(content)
        return await self.reports.launch(text)
