# ADR-008: Use overlapping windows for discovery

Status: Accepted

## Context

Whole-period summaries hid short movements. The original Insighter and Analyzer both tried to interpret results, and a separate formal rewriting stage added little.

## Alternatives

- Use only whole-period summaries.
- Scan overlapping windows and investigate selected movements.
- Run separate Insighter calls on groups of chunks and merge their candidates.

## Decision

Use the Swapper to summarize normalized observations. Overlap adjacent windows and scan recent dates in finer detail. Within the requested interval, give the Insighter a higher discovery weight for chunks containing more recent observations. The Insighter uses this weight when choosing movements to investigate and cites the supporting chunks.

Number the standard chunks from oldest (`i = 1`) to newest (`i = N`). Their chronological position is `λ = i / N`. With the default floor of 0.15, the Swapper assigns `recency_weight = 0.15 + 0.85 × λ²`. For example, with ten chunks the first receives 0.1585, the fifth 0.3625 and the last 1.0.

For finer windows over the recent part of the interval, compute λ from the window’s end date as the fraction of the full observed time span elapsed since the first observation. This keeps those weights on the time scale of the whole scan.

## Consequences

- One Insighter call per file per attempt lets it compare candidate movements across the full sequence of chunk summaries. Separate group calls would each see a shorter history and require their own Critic review. Merging their results would add work before the Analyzer could start. The effect on elapsed time depends on concurrency and has not been measured.
- Events spanning a window boundary can remain visible.
- Overlapping windows share observations. Recency guides discovery only. Means, totals and other deterministic measurements retain their original calculation rules.
