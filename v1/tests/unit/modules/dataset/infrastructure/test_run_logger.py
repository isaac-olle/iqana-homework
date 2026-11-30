import json

from iqana.modules.dataset.infrastructure.run_logger import JsonlRunLogger


def test_jsonl_logger_writes_structured_run_events(tmp_path):
    logger = JsonlRunLogger(tmp_path / "outputs")

    logger.log("run-1", "planner_output", metrics=["return_7d"], windows=["7d"])
    logger.log("run-1", "metrics_calculated", values=[{"value": 0.1}])

    lines = (tmp_path / "outputs" / "run-1" / "run.jsonl").read_text().splitlines()
    assert len(lines) == 2
    assert json.loads(lines[0])["event"] == "planner_output"
    assert json.loads(lines[1])["values"][0]["value"] == 0.1
