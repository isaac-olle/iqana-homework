from types import SimpleNamespace

import openai
import pytest

from iqana.modules.dataset.domain.errors import LLMError
from iqana.modules.dataset.infrastructure.openai_llm_client import OpenAILLMClient


class FakeSDK:
    """Replaces the OpenAI SDK client: no network and no key."""

    def __init__(self, text: str = "response", error: Exception | None = None) -> None:
        self.calls: list[dict] = []
        self.responses = SimpleNamespace(create=self._create)
        self._text = text
        self._error = error

    def _create(self, **kwargs):
        self.calls.append(kwargs)
        if self._error:
            raise self._error
        return SimpleNamespace(output_text=self._text)


def test_sends_the_role_as_instructions_and_the_task_as_input():
    sdk = FakeSDK(text="hello")

    result = OpenAILLMClient(api_key="k", model="m", client=sdk).complete("role", "task")

    assert result == "hello"
    assert sdk.calls == [{"model": "m", "instructions": "role", "input": "task"}]


def test_sdk_errors_become_llm_errors():
    sdk = FakeSDK(error=openai.OpenAIError("down"))

    with pytest.raises(LLMError) as info:
        OpenAILLMClient(api_key="k", model="m", client=sdk).complete("role", "task")

    assert "down" in str(info.value)
