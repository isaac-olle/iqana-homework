# 0029 — Write every finished run to outputs/ with a static viewer

Status: Accepted

## Context

The brief asks for the final report to be generated automatically in `/outputs`, together with a minimal run
viewer, static HTML being enough, to inspect what happened in each run. V1 did this. Once V2 stored reports,
steps and monitoring in MongoDB ([ADR-019](0019-report-persistence.md)), nothing was written to `outputs/`
any more. A run could only be inspected with the service and MongoDB running.

`RecordStep` also had a known deviation from the rules: it read `report.status` before and after
`report.record(step)` to decide whether the run had ended.

## Decision

1. **The report module archives a run when it ends.** `RecordStep` calls a new port, `RunArchive.store(report)`,
   after saving and logging `run_completed` or `run_failed`. Both completed and failed runs are archived.
   Why: the report module is the one that knows a run has ended, and a failed run is the one that most needs
   inspecting.
2. **`Report.record` returns whether the step ended the run.** Why: the aggregate decides, and the service no
   longer reads its state to find out (tell, don't ask). This removes the known deviation.
3. **`FileRunArchive` writes three files to `outputs/<run_id>/`**: `report.md` (the report, or why the run
   failed), `run.json` (the report document and every monitoring event) and `viewer.html` (a static page with
   `run.json` embedded). Why: the Markdown is what a reader wants; the JSON is the full trace; the viewer opens
   from disk with no server, no network and no CDN.
4. **MongoDB stays the source of truth; the archive is a copy.** Why: the API, the history page and the
   monitoring queries keep working as before, and the archive can be regenerated from MongoDB.
5. **Each file is written to a `.partial` file and renamed.** Why: a reader never sees half a file.

## Alternatives considered

- **Write the files from the API on request.** Rejected: the brief asks for files generated automatically,
  and they should exist without the service.
- **A separate subscriber to `ReporterCompleted` and `StepFailed`.** Rejected: it would have to decide again
  whether the run ended (a later step after a failure must not archive twice), which the aggregate already
  decides.
- **Store the run only as files, dropping MongoDB.** Rejected: the history page, the usage summaries and the
  per-report lock rely on the stores.

## Consequences

- Every finished run leaves `report.md`, `run.json` and `viewer.html`. The viewer shows the report, the
  pipeline with each step's input, output and Critic reviews, every deterministic measurement, the
  data-quality checks, the gaps and every model call.
- If writing the files fails, the report is already saved: the error is logged by the event bus and the run
  is not archived. There is no retry.
- `outputs/` is not committed (`.gitignore`); runs accumulate there until deleted.

## Verification

- Unit tests: a finished run is archived once, a failed one too, and a running one is not.
- Integration tests: `FileRunArchive` against a temporary folder, including report text that contains
  `</script>`. The end-to-end choreography test checks the three files for a completed run and the failure
  text for a failed one.
- The viewer was generated from a real run stored in MongoDB ("report on ETH, price only") and checked in a
  browser: all sections render, with no console errors.

## Still open

- No retention policy for `outputs/`.
- On AWS the archive becomes an S3 adapter of the same port.
