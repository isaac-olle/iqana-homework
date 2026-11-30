"""Split a series into overlapping chunks (pure function)."""

from __future__ import annotations

from typing import Sequence, TypeVar

T = TypeVar("T")


def chunk(items: Sequence[T], size: int, overlap: int) -> list[Sequence[T]]:
    """Cut `items` into chunks of `size` elements; each chunk shares
    `overlap` elements with the previous one. The last one may be shorter."""
    if size <= 0:
        raise ValueError("size must be positive")
    if not 0 <= overlap < size:
        raise ValueError("overlap must be >= 0 and less than size")
    if not items:
        return []

    step = size - overlap
    chunks: list[Sequence[T]] = []
    start = 0
    while True:
        end = start + size
        chunks.append(items[start:end])
        if end >= len(items):
            return chunks
        start += step
