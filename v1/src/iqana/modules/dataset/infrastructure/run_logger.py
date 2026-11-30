"""JSONL run logger for the local workflow viewer and debugging."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

from iqana.shared.application.ports import WorkflowEvent


class JsonlRunLogger:
    def __init__(self, output_root: Path = Path("outputs")) -> None:
        self._output_root = output_root

    def log(self, run_id: str, event: str, **data: object) -> None:
        run_dir = self._output_root / run_id
        run_dir.mkdir(parents=True, exist_ok=True)
        record = {
            "ts": datetime.now(timezone.utc).isoformat(),
            "run_id": run_id,
            "event": event,
            **data,
        }
        with (run_dir / "run.jsonl").open("a", encoding="utf-8") as stream:
            stream.write(json.dumps(record, ensure_ascii=False, default=str) + "\n")

    def handle(self, event: WorkflowEvent) -> None:
        """EventBus subscriber adapter."""
        self.log(event.run_id, event.name, **event.data)
