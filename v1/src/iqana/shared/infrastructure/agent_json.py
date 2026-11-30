"""Ask an agent for JSON: extract it, validate it and retry if needed."""

from __future__ import annotations

import json
import re
from typing import Callable, TypeVar

from iqana.shared.application.ports import AgentRequest, AgentGateway
from iqana.modules.dataset.domain.errors import AgentOutputError

T = TypeVar("T")
_FENCE = re.compile(r"^```(?:json)?\s*(.*?)\s*```$", re.DOTALL)


def load_json_object(text: str) -> dict:
    cleaned = text.strip()
    fenced = _FENCE.match(cleaned)
    if fenced:
        cleaned = fenced.group(1)
    try:
        data = json.loads(cleaned)
    except json.JSONDecodeError as exc:
        raise AgentOutputError(f"the response is not JSON: {exc}") from exc
    if not isinstance(data, dict):
        raise AgentOutputError("the response must be a JSON object")
    return data


def ask_json(
    llm: AgentGateway,
    system: str,
    prompt: str,
    parse: Callable[[dict], T],
    attempts: int = 2,
) -> T:
    """Call the LLM and validate the response with `parse`. If it is invalid, retry;
    once the attempts run out, raise the last `AgentOutputError`."""
    last: AgentOutputError | None = None
    for _ in range(attempts):
        if hasattr(llm, "run"):
            text = llm.run(AgentRequest(
                name=_agent_name(system),
                role=_agent_role(system),
                instructions=system,
                prompt=prompt,
            ))
        else:  # Compatibility for existing deterministic test doubles.
            text = llm.complete(system=system, prompt=prompt)
        try:
            return parse(load_json_object(text))
        except AgentOutputError as exc:
            last = exc
    assert last is not None
    raise last


def _agent_name(instructions: str) -> str:
    lowered = instructions.lower()
    for keyword, name in (
        ("critic", "Iqana critic"),
        ("planner", "Iqana planner"),
        ("reporter", "Iqana reporter"),
        ("insight generator", "Iqana insight generator"),
        ("data analyst", "Iqana data analyst"),
        ("dataset contexter", "Iqana master analyst"),
        ("master analyst", "Iqana master analyst"),
        ("technical analyst", "Iqana pattern analyst"),
        ("pattern analyst", "Iqana pattern analyst"),
    ):
        if keyword in lowered:
            return name
    return "Iqana agent"


def _agent_role(instructions: str) -> str:
    return instructions.split("\n", 1)[0].strip() or "workflow agent"
