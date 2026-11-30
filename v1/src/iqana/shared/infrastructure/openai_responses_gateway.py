"""Legacy Responses API adapter kept for compatibility with existing callers.

The CLI now uses :mod:`agents_sdk_llm_client`. This adapter remains available
for old integrations and its injected-client tests; new application wiring
should use the Agents SDK adapter.

SDK errors are translated to `LLMError`, so neither the use case
nor the cli know anything about OpenAI. The SDK already retries with backoff; here
only the timeout and the number of retries are set.
"""

from __future__ import annotations

from typing import Any

from openai import OpenAI, OpenAIError

from iqana.modules.dataset.domain.errors import LLMError
from iqana.shared.application.ports import AgentRequest


class OpenAILLMClient:
    def __init__(
        self,
        api_key: str,
        model: str,
        *,
        timeout: float = 30.0,
        max_retries: int = 2,
        client: Any | None = None,
    ) -> None:
        self._model = model
        self._client = client or OpenAI(api_key=api_key, timeout=timeout, max_retries=max_retries)

    def complete(self, system: str, prompt: str) -> str:
        return self.run(AgentRequest("Iqana agent", system.split("\n", 1)[0], system, prompt))

    def run(self, request: AgentRequest) -> str:
        try:
            response = self._client.responses.create(
                model=request.model or self._model,
                instructions=request.instructions,
                input=request.prompt,
            )
        except OpenAIError as exc:
            raise LLMError(f"LLM provider error (OpenAI): {exc}") from exc
        return response.output_text
