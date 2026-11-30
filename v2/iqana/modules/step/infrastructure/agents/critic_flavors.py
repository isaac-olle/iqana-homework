from pathlib import Path


def critic_flavors() -> dict[str, str]:
    folder = Path(__file__).with_name("prompts") / "critic"
    return {stage: (folder / f"{stage}.md").read_text(encoding="utf-8")
            for stage in ("contexter", "mixer", "reporter")}
