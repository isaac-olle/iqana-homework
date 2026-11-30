# 0027 — Write critical reports, not data recitals

Status: Accepted

## Context

The reports were accurate and traceable but hard to use. A real report on "BTC from 2020 to 2025,
based on volume and on-chain metrics" showed five problems:

1. **It recited data.** Five dense paragraphs of figures, with a "Bottom line" that restated what had
   been measured instead of what it means. Only a part of the metrics matched the request.
2. **It did not interpret.** It said what each series did but not what the metric measures, whether
   participants appeared to be entering or leaving, or why the pattern might have happened.
3. **It was defensive.** "Does not establish…" appeared about ten times, in every paragraph.
4. **It leaked the pipeline.** One caveat read "the Glassnode Data Analyzer marked its stage
   incomplete because it initially omitted…", which means nothing to a reader.
5. **It chose its years.** The OTC transfers were given for 2020, 2023, 2024 and 2025, and the text
   said they "declined through 2023" without showing 2021 or 2022. The page also showed the Markdown
   as raw text (`##`, `**`, table pipes).

Three causes in the prompts and the inputs explain this:

- The Mixer's prompt says to explain relationships "using the dictionary definitions", but the Mixer
  and the Reporter never received the dictionary. The Data Analyzer did.
- Their rules ban the moves a critical report needs: "never convert association into causation", "not
  proof of selling or holders leaving", "identify divergences without implying migration".
- The Reporter could add no interpretation absent from the Mixer's synthesis, and its Critic rejected
  anything new, so the report could only be as bold as the Mixer.

## Decision

Make the report interpretive while keeping every number traceable.

1. **Give the Mixer and the Reporter the dictionary.** `ReportEvidence` and the Mixer and Reporter
   inputs carry `dictionary`; the FileAnalyzer step result stores it, so the later steps read it from
   the event.
2. **Interpret the metrics.** The Mixer says what each cited metric measures and how a higher or lower
   value is read, from the dictionary.
3. **Allow hypotheses about participants and causes, under conditions.** A hypothesis names the proxy
   it relies on (ETF net flows for entry through that product; long-term-holder realized profit and
   supply-adjusted CDD for older coins being spent; open interest and funding for leveraged
   positioning; NVT for value relative to on-chain transfers), the supporting measures, the
   contradicting or absent ones, what would confirm or refute it, and a confidence of low or
   moderate. Annual aggregates never justify high confidence. Participant behavior is never stated as
   fact, because identities, exchange balances and intent are not measured.
4. **Allow labelled external context.** At most two well-known dated events, written as
   `External context (not from the supplied data)`, without figures or causal claims, never as a
   citation and never the only support for a hypothesis. The model omits it unless certain.
5. **Fix the report's shape.** `## Bottom line` (three to five bullets), `## Data at a glance` (one
   table by year, values taken from evidence, `n/d` where there is none), `## Reading the data`,
   `## Hypotheses` and `## Limits`. Caveats appear where they change a conclusion and once in
   `## Limits`.
6. **Keep the pipeline out of the text.** Internal stage names are not written in findings or the
   report; a limitation is stated by file, metric and period.
7. **Ask the Data Analyzer for every year.** When the period spans several calendar years it requests
   each material metric for every calendar year in the same round, so the table can be filled.
8. **Align the Critics.** They accept hypotheses that meet the conditions, reject participant
   behavior or causes stated as fact, unlabelled or numeric external context, invented table values,
   hypotheses absent from the synthesis, pipeline vocabulary and repeated caveats.
9. **Render the Markdown on the page.** A small renderer escapes the text first and builds only
   headings, lists, tables, emphasis and code, so model output cannot inject HTML.

## Alternatives considered

- **Only hypotheses derived from the data.** Safer and fully verifiable, but it cannot say why a
  pattern appeared. Labelled external context gives the reader the missing "why" while keeping it
  visibly apart from the evidence.
- **A statistical correlation step.** Would quantify co-movement but adds calculations and a new
  contract; the descriptive rule ("co-movement, not correlation") stays.
- **Let the Reporter interpret on its own.** Rejected: a second analyst after the Mixer would
  introduce claims the citation check never sees. Interpretation stays in the Mixer; the Reporter
  organizes and explains.

## Consequences

- **More risk of over-reading.** Hypotheses are encouraged, so the guardrails matter: the citation check
  on findings is unchanged, hypotheses need contradicting evidence and a confidence, and the Critics
  reject facts stated without measurement.
- **External context can be wrong.** The model may misstate an event or its date. It is labelled,
  limited to two, forbidden from carrying figures and omitted when uncertain, but it is not verified.
- **Costs rise a little.** The dictionary (about 10 KB) travels with the Mixer, the Reporter and
  their Critics, and requesting every year adds evidence requests. This competes with ADR-0026, which
  tries to cut the Data Analyzer's cost.
- **The table is only as full as the evidence.** Where the Asker has no year, the cell is `n/d`.
- **Reports differ from earlier ones**, so they are not comparable run by run.
- The Mixer's and Reporter's Markdown, the Critic flavours, the Data Analyzer's Markdown and
  `JSON_CONTRACTS.md` change; the output types (`Findings`, `ReportDraft`) do not.

## Verification

A real run ("compare BTCUSDT futures price and Binance volume between 2023 and 2024, what do the metrics
mean and what does it suggest about participants") finished in 226 s and produced the five sections, a
four-bullet `## Bottom line`, two tables with no `n/d` cells and no raw long decimals, three numbered
hypotheses with support, contradicting measures, what would confirm them and a low confidence, and no
internal stage names. "Does not establish" appeared twice instead of about ten times.

Two things the first runs showed:

- **Critics and prompts load at different times.** The Reporter's and Mixer's Markdown is read on every
  model call, but the Critic flavours are read once when the server starts. After editing a Critic
  prompt the server must be restarted; otherwise the Reporter follows the new rules and the Critic the
  old ones. In one run this made the Critic reject the Reporter four times (it demanded unrounded table
  values the Reporter had been told to round), and the report failed with a review error.
- **The Mixer and the Reporter send about 120,000 tokens per call**, and so does their Critic. Almost
  all of it is the per-file analyses (`sources`), not the dictionary. Each rejected attempt repeats that,
  so a strict Critic is expensive. Trimming this input belongs to ADR-0026.

The length and the context metrics were handled in a third step (below).

## Follow-up: a compact view for the Mixer, the Reporter and their Critics

The first verification showed that the Mixer and the Reporter each read about 120,000 tokens per call, and
so did their Critic. Measuring the stored analysis of that run: of 191 KB, 157 KB were per-file analyses,
and only about a third of each was content (findings, evidence, leads); the rest was the same data again as
step inputs, scan chunks and computed copies of the same fields.

- `mixer_inputs` now builds a compact view: per file its `findings`, the Insighter's `insights` (leads) and
  its `missing_information`; the verified measurements once, in `evidence`; plus the context, dictionary,
  data quality and gaps as before. The Reporter reads the same view plus the synthesis.
- The Critic of the Mixer and of the Reporter now receives that same JSON (`critic_view`), not a dump of the
  whole `ReportEvidence`. It reviews against exactly what the agent read, so it cannot reject the agent for
  ignoring data it was never given, and a retry costs a fraction of what it did. Other agents keep their
  current Critic input.
- On the stored run, the Mixer payload went from 198 KB to 53 KB (about 85,000 to 23,000 tokens), and every
  measurement cited by a finding is still in `evidence` (checked in a test).
- The scan chunks no longer reach the Mixer. They were already described as leads, not citable evidence.

## Follow-up: length and context metrics

The report was about 1,200 words and spent most of them on context metrics (funding, open interest,
sentiment, ETF flows) that the request did not name. The requested metrics are now defined as the selected
files and columns in `context.files`; every other metric is a context metric.

- The Mixer returns at most five findings, requested metrics first, and at most two about context metrics,
  only when they support or challenge a hypothesis about the requested ones.
- The Reporter keeps to about 600 words of prose outside tables, at most three hypotheses, at most five
  one-line limits, one short paragraph per requested metric, and at most three context metrics, each in one
  sentence, with no table column or subsection of their own.
- The Critics enforce only the clear cases (more than about 800 words, more than three hypotheses, more than
  five findings, a context metric with its own subsection) so that length does not become a reason to retry.

A real run on the same request gave 677 words of prose, three findings, three hypotheses, four limits and
one table, in 280 s and $0.105, with the Mixer and the Reporter approved at the first attempt. One context
metric (funding) still got a table column, and the Critic let it pass. The time is almost all the Data
Analyzer, which this ADR does not change (see ADR-0026).
