# 0026 — Bound the Data Analyzer's time and cost

Status: Proposed

## Context

A report over several files and years can take longer than ten minutes. A real run
(`a5abe83c`, "BTC from 2020 to 2025, based on volume and onchain") selected three files and seven
columns. After about 11 minutes of wall-clock time it was still running, with the monitoring page
showing 19 min 39 s of model time. That figure is the sum of the calls, which run in parallel (one
file analysis per file), so wall-clock time is roughly half.

Almost all the time and cost sit in the Data Analyzer stage:

| Measure | Value |
|---|---|
| Data Analyzer calls | 24, of which 14 (58 %) are retries after a Critic rejection |
| Analyzer call | 42 s on average, 56,000 input tokens on average, 77,000 at most |
| Critic call | 11 s on average, 62,000 input tokens on average |
| Cost of the stage so far | $0.36 and 2.7 million input tokens |

Four causes add up:

1. **The Critic rejects most attempts.** Some rounds reach attempt 5. Every retry sends the whole
   input to the analyzer again and the whole result to the Critic. The Insighter accepts
   `acceptable`; the Data Analyzer uses the default threshold `good`.
2. **The input grows each round.** The analyzer receives every chunk, the full catalog, all evidence
   gathered so far and the previous findings. One analysis went from 25,000 to 77,000 input tokens.
3. **A file can take up to six rounds.** `MAX_ANALYSIS_ROUNDS` is 5 and a final round follows it. Each
   round is one analyzer call and one Critic call, in sequence.
4. **Nothing shows where the run is.** The page reports only the number of finished steps, so a long
   file analysis looks stuck.

## Decision

Reduce the Data Analyzer's time and cost without changing what it produces. In order of impact, each
with the reason for it:

1. **Lower the Data Analyzer's acceptance threshold to `acceptable`**, as for the Insighter.
   *Why:* it is the largest cost. 58 % of the analyzer calls are retries, and each retry repeats a
   50,000–77,000 token call plus a Critic call of similar size. The Critic's job here is to catch real
   problems; with `good` it also rejects answers that are usable. The numbers that matter for
   correctness do not depend on the Critic: Python computes them and a citation check rejects any
   finding that cites a measurement that was not computed.
2. **Limit retries per agent.** The shared `CriticManager` allows four retries for every agent;
   the limit should come from the agent's flavour.
   *Why:* one limit for every agent is wrong for the expensive one. A retry of the Contexter costs
   13,000 tokens; a retry of the Data Analyzer costs about six times that. The worst case today is
   five attempts for every round of every file.
3. **Lower `MAX_ANALYSIS_ROUNDS`** from 5 to 3.
   *Why:* each round is an analyzer call and a Critic call in sequence, and the input grows with each
   one. Later rounds ask for measurements that add less than the first ones. A question left open is
   reported as missing information, which the report already handles.
4. **Send less input per round**: not repeating the whole scan in every round and summarising the
   evidence collected so far.
   *Why:* input grew from 25,000 to 77,000 tokens in one analysis because everything is sent again
   each round. It is the root cause of the cost, but it changes what the model reads, so it can change
   the findings. It is evaluated separately once the first pass is measured.
5. **Show progress per file** on the page, from the steps already recorded.
   *Why:* the page reports only finished steps, so a report that is working looks identical to one that
   is stuck. This does not make anything faster, but it avoids cancelling a healthy run.

Items 1 to 3 and 5 are the first pass. Item 4 waits until the effect of the first pass is known.

## Alternatives considered

- **Run the rounds of one file in parallel.** Rejected: each round depends on the measurements
  requested in the previous one, so it cannot be split.
- **Skip the Critic for the Data Analyzer.** Rejected for now: the Critic does catch real errors,
  and removing it also removes the only review of the analytical text. Lowering the threshold keeps it.
- **Use a cheaper or faster model for the Data Analyzer.** Not ruled out, but it changes the quality
  of the analysis and needs its own evaluation; it does not remove the retries.
- **Analyze fewer files by default.** Rejected: which files matter is decided by the Contexter from
  the user's request, and restricting it would hide data the user asked for.

## Consequences

- The Critic becomes less strict for the Data Analyzer. More findings reach the Mixer with
  imperfections the Critic would have asked to fix; the Mixer's citation check and the Reporter keep
  the deterministic guarantees (every citation must match a computed measurement).
- A lower round limit may leave questions unanswered; they are reported as missing information,
  as already happens when the limit is reached.
- The result of a report can differ from the one produced before the change, so figures from earlier
  reports are not comparable run by run.
- Success is measured with the data monitoring already records: retries per file, tokens per call
  and wall-clock time of the same request before and after.
