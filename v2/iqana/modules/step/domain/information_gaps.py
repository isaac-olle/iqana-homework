"""Deterministic consolidation of repeated report limitations."""
import re

from iqana.shared.ports.sources import Context, Selection, Source


_DATE = re.compile(r"\b\d{4}-\d{2}-\d{2}\b")


def _gap_key(message: str) -> str:
    text = " ".join(message.casefold().split())
    text = re.sub(r"on\s+chain", "on-chain", text)
    dates = ",".join(_DATE.findall(text))
    if "glassnode" in text and any(word in text for word in ("coverage", "end on", "ends on", "stop on")):
        return f"glassnode-coverage:{dates.split(',', 1)[0]}"
    if "on-chain" in text and "total" in text and any(word in text for word in ("transfer", "volume")):
        return "missing-total-onchain-transfer-volume"
    if "otc" in text and any(word in text for word in ("subset", "subconjunt", "subconjunto", "not a substitute", "no substitueix")):
        return "missing-total-onchain-transfer-volume"
    if "spot" in text and "volume" in text:
        return "missing-spot-volume"
    normalized = re.sub(r"[^\w:/.-]+", " ", text)
    return " ".join(normalized.split())


def consolidate_information_gaps(messages: list[str]) -> list[str]:
    """Deduplicate repeated limitations, retaining the most informative wording."""
    ordered: list[str] = []
    index_by_key: dict[str, int] = {}
    for raw in messages:
        message = raw.strip()
        if not message:
            continue
        key = _gap_key(message)
        existing_index = index_by_key.get(key)
        if existing_index is None:
            index_by_key[key] = len(ordered)
            ordered.append(message)
        elif len(message) > len(ordered[existing_index]):
            ordered[existing_index] = message
    return ordered


def coverage_gaps(selection: Selection, source: Source, context: Context) -> list[str]:
    """Describe selected columns whose data does not cover the requested period."""
    gaps = []
    for column in selection.columns:
        start, end = source.column_coverage.get(column, (source.first, source.last))
        if start is None or end is None:
            gaps.append(f"{selection.file} / {column}: no numeric observations are available.")
        elif start > context.start or end < context.end:
            gaps.append(f"{selection.file} / {column}: available coverage is "
                        f"{start}–{end}; requested period is {context.start}–{context.end}.")
    return gaps
