# From V1 to V2

## V1 started with one file and a trading question

We took the agent names from the challenge and assigned each a role. Asking what Bitcoin might do next worked while the asset and futures file were implicit. Changing either exposed how little context a CSV gave us for choosing a market action. The Insighter and Data Analyzer also tended to describe the same movement.

## V2 starts with the user's question

The user specifies the asset, dates and interests. The Contexter selects files and columns using the data dictionary. Each file’s Insighter scans overlapping windows for movements worth investigating, giving recent windows more weight. [Chunk discovery](adr/0008-chunk-discovery.md)

We removed the Planner because each result could change which measurement the Analyzer needed next. Now each file’s Analyzer follows its leads and asks the Asker for deterministic Python calculations across the full catalog. The Mixer compares findings over compatible periods, and the Reporter explains what they suggest. [Analyzer and Asker](adr/0009-analyzer-asker.md)

## Monitoring grew out of retries and parallel work

For speed, we let each command start the next and kept each use case focused on one job. This left much of the run’s progress implicit in the call chain, including which measurements an Analyzer had already requested. [Nested commands and hidden state](adr/0023-nested-commands.md)

One report can trigger several file analyses, Critic reviews and retries. We wanted to see which stage took time and what each attempt cost. Each model invocation became an `AgentCall` that records lifecycle events under the report’s `run_id`. MongoDB stores these in `monitoring` and keeps the report outcome and errors in `reports`.

Report history shows token usage, estimated cost and time by stage. It also shows total elapsed time, measured separately because file analyses run in parallel. [AgentCall events](adr/0018-agent-call-events.md) · [Report persistence](adr/0019-report-persistence.md)

## Reports became a chain of events

Calling each stage from one service kept the request open until the report was ready and tied every stage to its caller. Now a request publishes `ReportRequested` and returns its id. Contexter, FileAnalyzer, Mixer and Reporter each react to the previous step's event and store a step; the report module only projects those events into the document the UI reads. [Event-driven reports](adr/0025-event-driven-report-generation.md)

## Types moved to where their owner is

Once the chain worked, the code still sat where it had been written: the domain imported from the application layer, a grab-bag file mixed unrelated types, and the domain knew the exact JSON of two agents. Each type now lives with its owner, shared contracts are together, and the report keeps a small state with the rest derived from its steps. [Where each type lives](adr/0028-where-each-type-lives.md)

## Runs went back to outputs/

V1 wrote each run to `outputs/`; storing everything in MongoDB had stopped that, so a run could only be inspected with the service running. When a run ends, the report module now writes its report, its full trace and a static viewer to `outputs/<run_id>/`. MongoDB stays the source of truth. [Run archive](adr/0029-run-archive.md)
