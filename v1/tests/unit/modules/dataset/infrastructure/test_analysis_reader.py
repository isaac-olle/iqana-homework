from iqana.modules.dataset.infrastructure.analysis_reader import FileAnalysisReader


def test_history_events_shows_single_analysis_boundaries_and_orders_critic_before_set():
    raw = [
        {"event": "run_started", "file": "prices.csv"},
        {"event": "step_started", "stage": "contexter"},
        {"event": "critic_started", "stage": "contexter", "attempt": 1},
        {"event": "critic_review", "stage": "contexter", "attempt": 1, "accepted": True},
        {"event": "step_finished", "stage": "contexter", "status": "completed"},
        {"event": "context_created", "regime": "sideways"},
        {"event": "step_started", "stage": "planner"},
        {"event": "step_finished", "stage": "planner", "status": "completed"},
        {"event": "planner_output", "metrics": ["return_7d"]},
        {"event": "analysis_finished", "duration_seconds": 12.3},
        {"event": "run_finished", "duration_seconds": 12.3},
    ]

    visible = FileAnalysisReader._history_events(raw)
    names = [event["event"] for event in visible]

    assert names == [
        "analysis started",
        "context started",
        "critic started",
        "critic set",
        "context set",
        "plan started",
        "plan set",
        "analysis finished",
    ]
    assert sum(name == "analysis started" for name in names) == 1
    assert sum(name == "analysis finished" for name in names) == 1
    assert not {"step_started", "step_finished", "run_started", "run_finished"}.intersection(names)


def test_history_events_marks_a_failed_analysis_once():
    visible = FileAnalysisReader._history_events(
        [
            {"event": "analysis_started"},
            {"event": "analysis_failed", "error": "critic rejected planner"},
        ]
    )

    assert [event["event"] for event in visible] == ["analysis started", "analysis failed"]
