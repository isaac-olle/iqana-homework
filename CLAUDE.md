# Claude Code in this repository

@AGENTS.md

`AGENTS.md` (above) holds the architecture rules and how Iqana applies them; every coding agent reads it.
This file adds how Claude Code works here.

## Before writing code

- For a new aggregate, module, use case, endpoint or a whole new project, read
  `docs/architecture-blueprint.md` first and follow its templates and checklists.
- Talk to the user in Catalan. Write code, comments, docs and ADRs in English.
- Architectural decisions: use the `adr` skill. Tests: use the `tests` skill.

## Verifying a change

- `make test` from `v2/` (it starts MongoDB). Run each new test module on its own as well
  (`uv run python -m unittest tests.unit.test_x`): import-order bugs only show up that way.
- `uvx ruff check --select F821,F401 --no-cache iqana tests` catches undefined names that tests with fakes
  miss.
- After a run with Mongo integration tests, check that no `iqana_test_*` database is left:
  `docker exec v2-mongo-1 mongosh --quiet --eval 'db.adminCommand({listDatabases:1})'`.
- Agent prompts and model behavior are only proven by a real run. Say which claims come from a real run and
  which from tests; never present a test with doubles as proof that a prompt works.

## Real runs

- They cost money: prefer a short request (one file, two weeks) unless the change needs more.
- Use your own server on port 8003 (a temporary entry in `.claude/launch.json`, removed afterwards). The
  user often runs their own server on 8002: never stop or kill it.
- A Critic flavour is loaded when the server starts: restart your server after editing a Critic prompt.
  Agent prompts are read on every call.
- To force a failure for free, start the server with `OPENAI_MODEL` set to a model that does not exist.
- Inspect a run in MongoDB (`reports`, `steps`, `monitoring`) with `docker exec v2-mongo-1 mongosh iqana`.

## Working with the user

- Do not commit or push unless asked.
- When the user corrects a design you changed, revert to what they had and keep only what they approved;
  say plainly that you got it wrong.
- When you find a problem outside the request (a monitoring gap, a stale test), report it with the evidence
  and ask before fixing it.
