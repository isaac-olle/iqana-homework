import asyncio
import unittest
from typing import Literal

from iqana.shared.events import Event
from iqana.shared.infrastructure.in_memory_event_bus import InMemoryEventBus


class Pinged(Event):
    event_type: Literal["test_pinged"] = "test_pinged"
    value: int


class Ponged(Event):
    event_type: Literal["test_ponged"] = "test_ponged"
    value: int


class InMemoryEventBusTest(unittest.IsolatedAsyncioTestCase):
    async def test_delivers_only_to_subscribers_of_that_event(self):
        bus, received = InMemoryEventBus(), []

        async def on_ping(event):
            received.append(("ping", event.value))

        async def on_pong(event):
            received.append(("pong", event.value))

        bus.subscribe(Pinged, on_ping)
        bus.subscribe(Ponged, on_pong)
        await bus.publish(Pinged(value=1))
        await bus.wait_idle()
        self.assertEqual(received, [("ping", 1)])

    async def test_publish_without_subscribers_is_a_noop(self):
        bus = InMemoryEventBus()
        await bus.publish(Pinged(value=1))
        await bus.wait_idle()

    async def test_publish_does_not_wait_for_handlers(self):
        bus, gate, done = InMemoryEventBus(), asyncio.Event(), []

        async def slow(event):
            await gate.wait()
            done.append(event.value)

        bus.subscribe(Pinged, slow)
        await bus.publish(Pinged(value=1))
        self.assertEqual(done, [])
        gate.set()
        await bus.wait_idle()
        self.assertEqual(done, [1])

    async def test_failing_handler_is_logged_and_does_not_stop_others(self):
        bus, received = InMemoryEventBus(), []

        async def broken(event):
            raise RuntimeError("boom")

        async def healthy(event):
            received.append(event.value)

        bus.subscribe(Pinged, broken)
        bus.subscribe(Pinged, healthy)
        with self.assertLogs("iqana.shared.infrastructure.in_memory_event_bus", level="ERROR"):
            await bus.publish(Pinged(value=7))
            await bus.wait_idle()
        self.assertEqual(received, [7])

    async def test_wait_idle_follows_events_published_by_handlers(self):
        bus, received = InMemoryEventBus(), []

        async def on_ping(event):
            await bus.publish(Ponged(value=event.value + 1))

        async def on_pong(event):
            received.append(event.value)

        bus.subscribe(Pinged, on_ping)
        bus.subscribe(Ponged, on_pong)
        await bus.publish(Pinged(value=1))
        await bus.wait_idle()
        self.assertEqual(received, [2])

    async def test_wait_idle_returns_when_handlers_already_finished(self):
        bus = InMemoryEventBus()

        async def quick(event):
            return None

        bus.subscribe(Pinged, quick)
        await bus.publish(Pinged(value=1))
        await asyncio.sleep(0)
        await asyncio.wait_for(bus.wait_idle(), timeout=1)
