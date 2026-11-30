import pytest

from fakes import FakeLLM
from iqana.shared.infrastructure.agent_json import ask_json, load_json_object
from iqana.modules.dataset.domain.errors import AgentOutputError


def test_loads_plain_and_fenced_json():
    assert load_json_object('{"a": 1}') == {"a": 1}
    assert load_json_object('```json\n{"a": 1}\n```') == {"a": 1}


@pytest.mark.parametrize("text", ["not json", "[1, 2]", ""])
def test_rejects_non_object_json(text):
    with pytest.raises(AgentOutputError):
        load_json_object(text)


def test_retries_when_the_answer_is_invalid_then_succeeds():
    answers = iter(["trencat", '{"ok": true}'])
    llm = FakeLLM(lambda s, p: next(answers))

    assert ask_json(llm, "s", "p", lambda d: d["ok"]) is True
    assert len(llm.calls) == 2


def test_gives_up_after_the_attempts_and_raises():
    llm = FakeLLM("trencat")

    with pytest.raises(AgentOutputError):
        ask_json(llm, "s", "p", lambda d: d, attempts=3)

    assert len(llm.calls) == 3
