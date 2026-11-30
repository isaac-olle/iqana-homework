"""Adaptador: comprova fitxers al disc local."""

from __future__ import annotations

from pathlib import Path


class LocalFileChecker:
    def exists(self, path: Path) -> bool:
        return path.is_file()
