from fakes import FakeFileChecker, FakeLLM, make_contexter
from iqana.cli import EXIT_INVALID_INPUT, EXIT_LLM_ERROR, EXIT_OK, main
from iqana.modules.dataset.application.analyze import Analyze


def make_analyze(files: FakeFileChecker) -> Analyze:
    return Analyze(files, make_contexter())


def test_main_runs_the_injected_use_case(capsys):
    code = main(["analyze", "x.csv"], analyze=make_analyze(FakeFileChecker(exists=True)))

    out = capsys.readouterr().out
    assert code == EXIT_OK
    assert "regime : up" in out and "x" in out


def test_main_returns_invalid_input_when_the_file_is_missing(capsys):
    code = main(["analyze", "nope.csv"], analyze=make_analyze(FakeFileChecker(exists=False)))

    assert code == EXIT_INVALID_INPUT
    assert "nope.csv" in capsys.readouterr().err


def test_main_reports_a_missing_openai_key(monkeypatch, capsys):
    monkeypatch.setenv("IQANA_LLM", "openai")
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)

    code = main(["analyze", "x.csv"])

    assert code == EXIT_LLM_ERROR
    assert "OPENAI_API_KEY" in capsys.readouterr().err


def test_main_reports_a_missing_openai_model(monkeypatch, capsys):
    monkeypatch.setenv("IQANA_LLM", "openai")
    monkeypatch.setenv("OPENAI_API_KEY", "k")
    monkeypatch.delenv("OPENAI_MODEL", raising=False)

    code = main(["analyze", "x.csv"])

    assert code == EXIT_LLM_ERROR
    assert "OPENAI_MODEL" in capsys.readouterr().err


def test_main_rejects_an_unknown_provider(monkeypatch, capsys):
    monkeypatch.setenv("IQANA_LLM", "altre")

    assert main(["analyze", "x.csv"]) == EXIT_LLM_ERROR


def test_main_reports_an_llm_that_never_returns_valid_json(capsys):
    analyze = Analyze(FakeFileChecker(exists=True), make_contexter(FakeLLM("not json")))

    code = main(["analyze", "x.csv"], analyze=analyze)

    assert code == EXIT_LLM_ERROR
    assert "error:" in capsys.readouterr().err
