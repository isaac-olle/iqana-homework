import asyncio
import logging

from iqana.shared.events import Event
from iqana.shared.domain.contracts import E, EventBus, EventHandler

logger = logging.getLogger(__name__)


class InMemoryEventBus(EventBus):
    """Process-local bus: each handler runs in its own task, so a slow or failing
    handler never blocks the publisher or the other subscribers.

    Events are not persisted: pending work is lost if the process stops.
    """

    def __init__(self) -> None:
        self._handlers: dict[str, list[EventHandler]] = {}
        self._tasks: set[asyncio.Task] = set()

    def subscribe(self, event_class: type[E], handler: EventHandler[E]) -> None:
        self._handlers.setdefault(event_class.type_name(), []).append(handler)

    async def publish(self, event: Event) -> None:
        for handler in self._handlers.get(event.event_type, []):
            task = asyncio.create_task(self._run(handler, event))
            self._tasks.add(task)
            task.add_done_callback(self._tasks.discard)

    async def wait_idle(self) -> None:
        """Wait until every handler, including those started by other handlers, has finished."""
        while True:
            pending = {task for task in self._tasks if not task.done()}
            if not pending:
                return
            await asyncio.wait(pending)

    @staticmethod
    async def _run(handler: EventHandler, event: Event) -> None:
        try:
            await handler(event)
        except Exception:
            logger.exception("Handler %r failed on %s %s", handler, event.event_type, event.event_id)
