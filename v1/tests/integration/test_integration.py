"""Pipeline complet: CSV real en disc → loader → chunker → agents → CLI."""

import json
from datetime import date, timedelta

from fakes import FakeFileChecker, FakeLLM, make_contexter
from iqana.cli import EXIT_OK, main
from iqana.modules.dataset.application.analyze import Analyze
from iqana.modules.dataset.infrastructure.agents.master_agent_adapter import MASTER_SYSTEM


def test_the_whole_pipeline_runs_on_a_csv_file_with_the_mock_llm(tmp_path, monkeypatch, capsys):
    monkeypatch.delenv("IQANA_LLM", raising=False)  # per defecte: mock
    path = tmp_path / "prices.csv"
    start = date(2020, 1, 1)
    rows = [f"{start + timedelta(days=i)} 00:00:00,{100 + i}" for i in range(700)]
    path.write_text("Timestamp,BTCUSDT\n" + "\n".join(rows) + "\n")

    code = main(["analyze", str(path)])

    out = capsys.readouterr().out
    assert code == EXIT_OK
    assert "regime : sideways" in out and "gaps" not in out


def test_cli_shows_key_levels_and_the_chunks_that_were_rejected(capsys):
    # El nivell 150 només és creïble al primer fragment (preus 100-399): els altres
    # dos el rebutgen perquè cau fora del seu rang i queden com a forats.
    pattern = json.dumps(
        {
            "trend": "up",
            "levels": [{"type": "support", "price": 150, "evidence_dates": [], "confidence": "high"}],
            "events": [],
            "notes": "",
        }
    )
    master = json.dumps(
        {
            "dataset_understanding": "A daily BTC price series.",
            "analysis_goal": "Describe the price regime and support a cautious directional research stance.",
            "research_questions": ["Has the trend persisted?", "How does recent volatility compare with the broader period?"],
            "market_risk": {"scope": "price", "level": "moderate", "rationale": "limited price evidence", "confidence": "low"},
            "current_regime": "up",
            "key_levels": [{"type": "support", "price": 150, "seen_in_chunks": 1, "confidence": "high"}],
            "summary": "s",
            "caveats": "c",
        }
    )
    llm = FakeLLM(lambda system, prompt: master if system == MASTER_SYSTEM else pattern)
    analyze = Analyze(FakeFileChecker(exists=True), make_contexter(llm, days=600))

    code = main(["analyze", "x.csv"], analyze=analyze)

    out = capsys.readouterr().out
    assert code == EXIT_OK
    assert "level  : support 150 (in 1 chunks, high)" in out
    assert "caveats: c" in out
    assert out.count("to") >= 2 and "gaps   :" in out
    master_prompt = next(p for s, p in llm.calls if s == MASTER_SYSTEM)
    assert json.loads(master_prompt)["unavailable_chunks"]
