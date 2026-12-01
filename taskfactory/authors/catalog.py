"""Catalog backend: blueprints kept as versioned folders in the repository."""

from __future__ import annotations

from pathlib import Path

from ..blueprint import Blueprint, load_all


def load(blueprints_dir: Path, only: list[str] | None = None) -> list[Blueprint]:
    bps = load_all(blueprints_dir)
    if only:
        wanted = set(only)
        bps = [bp for bp in bps if bp.id in wanted]
        missing = wanted - {bp.id for bp in bps}
        if missing:
            raise ValueError(f"unknown blueprint ids: {sorted(missing)}")
    return bps
