from collections.abc import Awaitable, Callable

from iqana.shared.events import ReportRequested
from iqana.shared.domain.contracts import EventBus

from ..domain.text import Text


class LocalReportLauncher:
    """Hand the accepted text to the report workflow in this process, without waiting for it."""

    def __init__(self, event_bus: EventBus, ensure_workflow: Callable[[], Awaitable[None]]):
        self.event_bus = event_bus
        self.ensure_workflow = ensure_workflow

    async def launch(self, text: Text) -> dict:
        await self.ensure_workflow()
        await self.event_bus.publish(ReportRequested(report_id=text.report_id, prompt=text.content))
        return {"id": str(text.report_id), "status": "running"}
