"""Local Markdown and static HTML report writer."""

from __future__ import annotations

import html
from pathlib import Path

import json

from iqana.modules.dataset.domain.market import FinalReport, MetricMatrix


class MarkdownReportWriter:
    def __init__(self, output_root: Path = Path("outputs")) -> None:
        self._output_root = output_root

    def write(self, run_id: str, report: FinalReport, metrics: MetricMatrix | None = None) -> None:
        directory = self._output_root / run_id
        directory.mkdir(parents=True, exist_ok=True)
        markdown = self._markdown(report)
        (directory / "informe.md").write_text(markdown, encoding="utf-8")
        if metrics is not None:
            (directory / "matriu.json").write_text(
                json.dumps(
                    {
                        "values": [value.__dict__ for value in metrics.values],
                        "warnings": list(metrics.warnings),
                    },
                    ensure_ascii=False,
                    indent=2,
                )
                + "\n",
                encoding="utf-8",
            )
        (directory / "visor.html").write_text(self._html(run_id, report), encoding="utf-8")

    @staticmethod
    def _html(run_id: str, report: FinalReport) -> str:
        def prose(value: str) -> str:
            return "<p>" + "</p><p>".join(html.escape(part).replace("\n", "<br>") for part in value.split("\n\n") if part) + "</p>"

        def bullets(items: tuple[str, ...]) -> str:
            return "<ul>" + "".join(f"<li>{html.escape(item)}</li>" for item in items) + "</ul>" if items else "<p class=\"muted\">Cap indicat.</p>"

        sections = [
            ("Context", report.context),
            ("Metrics", report.metrics_summary),
        ]
        if report.prediction_and_signal is not None:
            sections.append(("Prediction and signal", report.prediction_and_signal))
        sections.append(("Analysis", report.analysis))
        cards = "".join(f"<section class=\"card\"><h2>{title}</h2>{prose(body)}</section>" for title, body in sections)
        return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="color-scheme" content="light"><title>Iqana research report · {html.escape(run_id)}</title>
<style>
:root{{--paper:#fffdf7;--canvas:#e9e5d9;--ink:#30352a;--olive:#596247;--muted:#777966;--line:#ded9cb;--accent:#d97858;--sage:#e8eadb}}
*{{box-sizing:border-box}}body{{margin:0;background:var(--canvas);color:var(--ink);font:14px/1.65 Inter,ui-sans-serif,system-ui,-apple-system,"Segoe UI",sans-serif}}
.sheet{{width:210mm;min-height:297mm;margin:28px auto;padding:16mm;background:var(--paper);box-shadow:0 12px 40px #30352a20}}
.top{{display:flex;justify-content:space-between;align-items:center;gap:20px;padding:0 0 14px;border-bottom:1px solid var(--line)}}.brand{{display:flex;align-items:center;gap:10px;color:var(--olive);font-weight:800;letter-spacing:.02em;font-size:21px}}.brand-mark{{display:grid;place-items:center;width:36px;height:36px;border-radius:10px;background:var(--accent);color:#fffdf4;font-size:23px;font-weight:800;line-height:1}}.brand-sub{{color:var(--muted);font-size:11px;font-weight:500;letter-spacing:.12em;text-transform:uppercase}}.report-id{{color:var(--muted);font-size:10px;text-align:right}}
main{{padding-top:18px}}.meta{{color:var(--muted);font-size:10px;letter-spacing:.1em;text-transform:uppercase}}h1{{font-size:30px;line-height:1.13;letter-spacing:-.04em;margin:6px 0 18px}}h2{{font-size:15px;margin:0 0 8px;color:var(--olive)}}p{{margin:0 0 10px}}.card{{padding:16px 18px;margin:11px 0;border:1px solid var(--line);border-radius:9px;background:var(--paper)}}.summary{{padding:19px;border-left:4px solid var(--accent);background:linear-gradient(120deg,var(--sage),var(--paper))}}.summary h2{{font-size:10px;letter-spacing:.14em;text-transform:uppercase}}.summary p{{font-size:16px;line-height:1.55;margin:0}}ul{{margin:6px 0 0;padding-left:20px}}li{{margin:4px 0}}.muted,footer{{color:var(--muted)}}footer{{margin-top:16px;padding-top:10px;border-top:1px solid var(--line);font-size:10px}}
@media(max-width:860px){{body{{background:var(--paper)}}.sheet{{width:100%;min-height:100vh;margin:0;padding:22px 18px;box-shadow:none}}.top{{align-items:flex-start}}.report-id{{max-width:45%;overflow-wrap:anywhere}}h1{{font-size:27px}}.card{{padding:15px}}}}
@page{{size:A4;margin:14mm}}@media print{{body{{background:white}}.sheet{{width:auto;min-height:0;margin:0;padding:0;box-shadow:none}}.top{{break-inside:avoid}}.card{{box-shadow:none;break-inside:avoid}}}}
</style></head><body><article class="sheet"><header class="top"><div class="brand"><span class="brand-mark" aria-hidden="true">i</span><span>iqana</span><span class="brand-sub">Research report</span></div><div class="report-id">Report ID<br>{html.escape(run_id)}</div></header>
<main><div class="meta">Market research</div><h1>{html.escape(report.executive_summary.split(".", 1)[0].strip() or "Market overview")}</h1>
<section class="card summary"><h2>Executive summary</h2>{prose(report.executive_summary)}</section>{cards}
<section class="card"><h2>Risks and limitations</h2>{bullets(report.risks_and_limitations)}</section>
<section class="card"><h2>Follow-up</h2>{bullets(report.follow_up)}</section><footer>Generated by Iqana · Research support, not a standalone trading signal.</footer></main></article></body></html>"""

    @staticmethod
    def _markdown(report: FinalReport) -> str:
        risks = "\n".join(f"- {item}" for item in report.risks_and_limitations) or "- Cap declarat"
        follow_up = "\n".join(f"- {item}" for item in report.follow_up) or "- Cap"
        prediction_section = (
            f"## Prediction and signal\n{report.prediction_and_signal}\n\n"
            if report.prediction_and_signal is not None else ""
        )
        return f"""# Iqana research report

## Executive summary
{report.executive_summary}

## Context
{report.context}

## Metrics
{report.metrics_summary}

{prediction_section}

## Analysis
{report.analysis}

## Risks and limitations
{risks}

## Follow-up
{follow_up}
"""
