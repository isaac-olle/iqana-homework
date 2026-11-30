---
name: tests
description: Write or change tests for the Iqana v2 backend. Use when adding or modifying a use case, an adapter, a repository, a gateway, an event handler or an API route, when the user asks for tests, or when deciding what kind of test a class needs. Infrastructure classes get integration tests against the real library or component, which remove every trace they leave; everything else, domain included, is covered by unit tests of the application use cases.
---

# Writing tests for Iqana v2

Tests live in `v2/tests/` and run with `make test` from `v2/` (`unittest`; `IsolatedAsyncioTestCase` for async code). `make test` starts MongoDB first (`mongo-up`). There are two kinds of test, and the rule is about **what the class is**.

## The rule

| What you are testing | Kind | Folder |
|---|---|---|
| A class in `infrastructure/` (Mongo repository, CSV library, Swapper, metric calculator, model gateway and the agent adapters above it, event bus, API route) | **Integration test** | `tests/integration/` |
| Everything else: the behavior of a module | **Unit test of the application** | `tests/unit/` |

**There are no tests of domain classes.** An aggregate, a value object, a step result or a domain rule is tested together with the use case (the application service) that uses it, by asserting on what the use case saves, publishes, returns or raises. Do not write `test_<domain class>.py`, and do not construct a domain object in a test just to call its methods.

## Unit tests (application)

1. Build the use case, or the event handlers that call it, with its constructor dependencies as **fakes that implement the contracts** in `domain/contracts.py`: an in-memory repository, a recording publisher, a scripted agent. Fakes are small classes in the test file or in `tests/`, not `MagicMock`.
2. Call `execute(command)` or the handler method, then assert on the observable result: the saved object, the published events or steps, the document the repository stored, the error raised. When the fake stores what a real repository would persist (for example `to_document()` and `restore`), every read goes through the stored form.
3. Exercise each domain rule through the use case that triggers it: status changes, idempotency (the same step or event twice), derived values, duplicate removal, the failure paths the use case handles.
4. No network, no MongoDB, no files, no model, no sleeping. A unit test takes milliseconds.
5. Handlers (`application/event_handlers.py`) are tested by calling their methods with the events a bus would deliver, and by checking with a fake bus which events they subscribe to.

## Integration tests (infrastructure)

1. Use the real thing the class wraps. **MongoDB:** the one from `compose.yaml`. **Files:** real CSV files in a `TemporaryDirectory`, the real pandas. **API routes:** the real app through `TestClient`. **Event bus and job runner:** the real asyncio loop.
2. **Every integration test removes every trace it leaves**, including when it fails:
   - Mongo tests inherit `MongoTestCase` (`tests/integration/mongo_support.py`): each test gets its own `iqana_test_<id>` database, dropped by a cleanup registered before anything is created. Never read or write the `iqana` database.
   - Wrap each repository in `self.track(...)` so its `MongoClient` is closed.
   - Use `TemporaryDirectory()` or `addCleanup` for files and folders. Never write inside the repository.
   - After a run, `make test` must leave no `iqana_test_*` database; check it when you add a Mongo test.
3. **The model.** A real call costs money and is not deterministic, so it never runs in `make test`. The agent adapters above the `AgentGateway` contract are tested with a scripted gateway, because the gateway is the boundary to the external service. A test that does call the real model is opt-in (`IQANA_LIVE=1`) and states what it spends.
4. If a service the test needs is missing, fail with a clear message ("start MongoDB with `make mongo-up`"); never skip silently.

## Shared helpers

`tests/support.py` has builders for typed step results and `primitives(result, report_id)` for the events' payloads. Put a builder there when two files need it; do not import one test module from another.

## What not to do

- Do not mock the class under test, any class of the same module, or the library an adapter exists to wrap. Fake only the contracts at the boundary.
- Do not assert private methods, the order of internal calls, or log text.
- Do not write a test that passes whatever the code does (a fake that returns what you then assert).
- Do not assert the wording of a prompt except to guard a rule two prompts must agree on.
- A prompt or the real model is only proven by a real run. Say so when you report; do not claim a unit test proves it.

## Before you finish

1. Run `make test` from `v2/` and read the result. Run each new test module on its own too (`uv run python -m unittest tests.unit.test_x`), because a test that only passes after another module was imported has hidden an import-order bug before.
2. Run `uvx ruff check --select F821,F401 --no-cache iqana tests`.
3. Check that no `iqana_test_*` database is left.
4. Report which tests you added, which kind each is, and what they cannot prove (a prompt's behavior, the real model).
