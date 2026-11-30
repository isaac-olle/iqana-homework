"""OpenAI Agents SDK adapter.

The application keeps its own orchestration and domain validation. This
adapter only turns one AgentRequest into one SDK agent run.
"""

from __future__ import annotations

import os
import asyncio
import threading
from concurrent.futures import Future
from typing import Coroutine, Any

from iqana.modules.dataset.domain.errors import LLMError
from iqana.shared.application.ports import AgentRequest


class AgentsSDKGateway:
    def __init__(self, api_key: str, model: str) -> None:
        self._model = model
        # The SDK reads the standard key from the environment. The CLI already
        # validates it; setting it here also makes direct construction work.
        os.environ.setdefault("OPENAI_API_KEY", api_key)
        self._loop = asyncio.new_event_loop()
        self._loop_thread = threading.Thread(
            target=self._run_loop,
            name="iqana-agents-loop",
            daemon=True,
        )
        self._loop_thread.start()

    def run(self, request: AgentRequest) -> str:
        try:
            # ``Contexter`` calls agents from worker threads. All async SDK
            # work, including Agent construction, is therefore submitted to
            # one long-lived loop. Constructing the Agent on the caller thread
            # can initialize an AsyncOpenAI client (or an asyncio.Event) on
            # that thread's loop and later fail with "bound to a different
            # event loop" when Runner uses it here.
            result = self._submit(self._run_request(request))
            return result.final_output
        except Exception as exc:  # SDK errors vary by provider and version.
            raise LLMError(f"LLM provider error (OpenAI Agents SDK): {exc}") from exc

    def complete(self, system: str, prompt: str) -> str:
        """Compatibility facade for older callers."""
        return self.run(AgentRequest("Iqana agent", system.split("\n", 1)[0], system, prompt))

    def _run_loop(self) -> None:
        asyncio.set_event_loop(self._loop)
        self._loop.run_forever()

    async def _run_request(self, request: AgentRequest) -> Any:
        """Create and execute one SDK agent entirely on the gateway loop."""
        from agents import Agent, Runner

        agent = Agent(
            name=request.name,
            instructions=request.instructions,
            model=request.model or self._model,
        )
        return await Runner.run(agent, request.prompt)

    def _submit(self, coroutine: Coroutine[Any, Any, Any]) -> Any:
        future: Future[Any] = asyncio.run_coroutine_threadsafe(coroutine, self._loop)
        return future.result()

    @staticmethod
    def _agent_name(system: str) -> str:
        lowered = system.lower()
        if "planner" in lowered:
            return "Iqana planner"
        if "senior analyst" in lowered:
            return "Iqana master analyst"
        return "Iqana pattern analyst"
