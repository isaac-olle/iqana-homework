"""Synchronous in-process event bus for one analysis run/process."""

from __future__ import annotations

from iqana.shared.application.ports import EventHandler, WorkflowEvent


class InMemoryEventBus:
    def __init__(self) -> None:
        self._handlers: list[EventHandler] = []

    def subscribe(self, handler: EventHandler) -> None:
        self._handlers.append(handler)

    def publish(self, event: WorkflowEvent) -> None:
        for handler in tuple(self._handlers):
            handler(event)
