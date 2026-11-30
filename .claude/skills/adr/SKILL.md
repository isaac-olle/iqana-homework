---
name: adr
description: Write or update an Architecture Decision Record for the Iqana v2 project in v2/docs/adr/. Use when the user asks to document a decision, "make an ADR", says it was decided or changed, or after an architectural change (module layout, contracts, agent prompts or behavior, cost or latency trade-offs) that is not yet recorded.
---

# Writing an ADR for Iqana v2

ADRs live in `v2/docs/adr/`. Write them in English, even when the user speaks Catalan, and explain what you wrote to the user in their language. An ADR explains **why**; the code and `JSON_CONTRACTS.md` say what.

## Decide first: new ADR or follow-up

- A **new decision** gets a new number: the next one after the highest file in `v2/docs/adr/` (list the folder; do not guess).
- A **small consequence of a decision already recorded** is appended to that ADR as a section such as `## Follow-up: ...` (ADR-0027 does this). Do not edit what an accepted ADR originally decided; if the decision is reversed, write a new ADR and mark the old one `Superseded by ADR-NNN`.
- Before writing, read the ADRs on the same topic and `v2/docs/adr/README.md`, so you do not repeat or contradict one.

## Status

- `Proposed`: pending work, not yet implemented and not a rule (`AGENTS.md` says so). Use it when the user wants the plan recorded first, and include a `## Plan`.
- `Accepted`: implemented. Only write `Accepted` when the change exists in the code and the tests pass.
- `Accepted for the prototype`, `Superseded by ADR-NNN`: as already used in the index.

## File and template

File name: `NNNN-short-kebab-title.md` (four digits). Title line: `# NNNN — Title` (the title is a sentence that states the decision, for example "Write critical reports, not data recitals").

```markdown
# NNNN — Title

Status: Proposed | Accepted

## Context
What was wrong or missing, with numbers or a real example. Name the causes you found, not only the symptom.

## Decision
What is decided, numbered, in order of importance. Give the reason for each item ("Why:").

## Alternatives considered
What was rejected and why, including the cheaper options.

## Consequences
What gets better, what gets worse (cost, risk, behavior change), what is not comparable with before.

## Plan            (Proposed only)
## Verification    (Accepted: how it was checked, with the real result)
## Still open      (what is not decided or not done)
```

Keep it concise. Link code with relative paths such as `[reporter.md](../../iqana/...)` only when it helps.

## What makes an ADR here good

- **Evidence over opinion.** Measure before you argue: query the monitoring data in MongoDB, count tokens, time a real run. Say which numbers came from where. A claim you did not check is written as "not verified".
- **Honest about what went wrong.** Record what a real run caught that the tests missed, and any limit you accepted. Do not write that something works if it was only tested with doubles; say which.
- **Say what stays as is.** If you leave something out on purpose (a cost, a smell, a dependency), list it under `Still open` so the next person sees it.
- **Respect the project rules.** Read `AGENTS.md`. If the decision creates a rule, add one line there; if it touches a contract or an agent's Markdown, update `v2/JSON_CONTRACTS.md` too.
- **Do not decide for the user.** If a choice is theirs (a trade-off between safety and expressiveness, say), record both options and ask; do not write one as decided.

## After writing

1. Add a line to `v2/docs/adr/README.md` in the existing format: `- [ADR-NNN — Title](NNNN-title.md) · Status` (three digits in the index).
2. If the decision changes the story of the project, add a short paragraph to `v2/docs/ARCHITECTURE_EVOLUTION.md` with a link to the ADR. Keep that file concise.
3. If it becomes a rule for contributors, add one line to `AGENTS.md`.
4. For backend code changes, run `make test` from `v2/`.
5. Tell the user, in their language, the ADR number and file, its status, what it records and what remains open. Do not commit unless they ask.
