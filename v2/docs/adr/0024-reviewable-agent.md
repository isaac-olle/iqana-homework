# 0024 — Adapter-owned calls and callback-based Critic retries

Status: Accepted

## Decision

Each reviewable adapter receives a ModelCallRunner and a CriticManagerPort through
constructor injection. It prepares its input, executes the initial model call via
the call runner, and passes the result to CriticManager with an adapter-owned
callback. The callback receives CriticStepResult, rebuilds input using the previous
candidate and feedback, executes the model through the same call runner, and
returns the new candidate. The manager reviews that candidate again.

CriticManager receives one reviewer and the same call runner. It owns the review
loop, review history and retry limit. It does not construct agent inputs or invoke
an agent directly. agent_name, flavour and acceptance_threshold are explicit
parameters. Four retries preserve the existing five-call maximum.

A shared manager instance serves all adapters constructed by the composition root.
Its counter map uses auxiliar_step_id, a fresh UUID per adapter execution, rather
than report run_id. This prevents concurrent files and repeated analysis rounds
from sharing counters. TODO(refactor): replace the auxiliary identifier with the
future step execution identity. Both the identifier creation and counter map carry
this TODO. Success, exhaustion, exceptions and cancellation remove the map entry.

ReviewedStepRunner and AgentCallExecutor are replaced by this flow. Workflow
services call module agent adapters; they no longer orchestrate shared execution.
MarkdownAdapter handles Markdown model calls. agent adapter base implements the
shared callback behavior. ContexterAdapter remains one object, with contextualize
as its workflow entry point and execute for reviewed model execution.

## Critic result

CriticStepResult stays in shared and extends report.domain.step_result.StepResult.
This cross-folder dependency is explicitly authorized by the user. CriticAdapter
returns it as the output of AgentExecution, preserving monitoring metadata; the
manager appends it unchanged. Review remains only the model transport schema so
the model does not invent timestamps, attempts or costs. ReportReviewer serializes
the original request independently of agent prompt construction.

## Consequences

Adapters own input rebuilding; CriticManager owns retries; ModelCallRunner owns
monitoring. A technical call failure propagates rather than becoming a rejected
review. The auxiliary identity is internal and does not change report API fields.
