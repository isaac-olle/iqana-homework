# ADR-018: Record model usage through AgentCall events

Status: Accepted

## Context

Agent and Critic calls both consume time and tokens, including retries. The SDK gateway observes usage while the application owns the call lifecycle.

## Alternatives

- Publish domain events from the SDK gateway.
- Have an AgentCall aggregate record lifecycle events.

## Decision

Keep the AgentCall lifecycle helper and SDK adapter in shared. The shared ReviewedStepRunner pulls started, completed or failed events and publishes them through the monitoring port supplied by the report workflow. The Mongo monitoring adapter belongs to report infrastructure. Track run ID, elapsed time, token usage and estimated USD cost from configured rates. Track total run time separately.

## Consequences

- Usage can be queried by stage or run, including reviews.
- Missing rates leave cost unavailable. Parallel stage times can sum to more than total run time.

## Follow-up: the Contexter's own model calls were not recorded

Found while forcing a failure on purpose (a model name that does not exist). The report failed correctly,
but the monitoring showed no model call at all.

**What was wrong.** `ContexterAdapter` called the gateway directly for its first call and for every retry,
while every other agent runs through the `ModelCallRunner`. ADR-0024 expected the Contexter to execute
through the call runner too, and `AGENTS.md` already says model calls go through the shared reviewed-step
port; the code had drifted from both. Measured on the real monitoring data before the change:

- Of the 12 most recent finished runs, 1 had a recorded Contexter call and 11 had a recorded call of its
  Critic. The Contexter's own calls were missing from the others.
- The only run whose Contexter failed had zero recorded model calls, although a call was made.

Consequences: run totals (time, tokens, cost) left the Contexter out, its failed call did not appear among
the monitored errors, and a call in progress was invisible.

**Decision.** `ContexterAdapter` is now a `ReviewableAdapter` like the Mixer, the Reporter and the file
agents, so its first call and its retries go through the `ModelCallRunner`. `ContexterStepResult` takes the
same reviewed result as the other steps. Because of that its step `cost_usd` is `null`, as for every other
step: the cost of a call lives in the monitoring events. *Why:* one path for every model call is the point
of this ADR; an exception for one agent hides exactly the calls that fail first.

**Verification.**

- A forced failure now leaves `agent_call_started` and `agent_call_failed` (`NotFoundError`, attempt 1) for
  the Contexter; before it left none.
- A real short report: the Contexter's call was recorded (12,761 input tokens, 6 s, $0.0015) together with
  its Critic's, `/usage` shows the stage with two calls, and the run totals 12 calls and $0.0163. The
  Contexter is 17 % of that run. My earlier estimate of 2–5 % was for longer runs and was not measured.
- Two integration tests (the call is recorded; a model failure is recorded and fails the step) and one
  assertion in the end-to-end test. The suite passes with 85 tests.

**Consequences.** Usage figures of reports generated before this change understate the Contexter's time,
tokens and cost, so they are not comparable with later ones. They are not corrected retroactively.

**Still open.** A failed Contexter step records `duration_ms = 0`, while the monitoring holds the real duration
of the failed call (2,027 ms in the forced failure). Measured, not fixed: the failed step has no execution to
read the time from, and the monitoring is the source for time and cost.
