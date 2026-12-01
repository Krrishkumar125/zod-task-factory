"""Checks that a task's feature does not already exist, at the base commit or on the upstream branch."""

from __future__ import annotations

from .blueprint import Blueprint
from .config import FactoryConfig
from .workspace import Workspace


def probe(ws: Workspace, cfg: FactoryConfig, bp: Blueprint) -> dict:
    refs = {"base": cfg.base_commit, "upstream": f"origin/{cfg.upstream_ref}"}
    hits: dict[str, list[str]] = {}
    for label, ref in refs.items():
        for pattern in bp.novelty_probes:
            for line in ws.upstream_grep(pattern, ref, "packages/zod/src"):
                if "/tests/" in line:
                    continue
                hits.setdefault(label, []).append(f"{pattern} -> {line[:200]}")
    # Gap markers are the opposite check: text that proves the gap is still open (for example the
    # importer's "not supported" error). They must still be found on both refs.
    closed: dict[str, list[str]] = {}
    for label, ref in refs.items():
        for marker in bp.gap_markers:
            if not ws.upstream_grep(marker, ref, "packages/zod/src"):
                closed.setdefault(label, []).append(marker)
    upstream_head = ws_head(ws, refs["upstream"])
    return {"novel": not hits and not closed, "hits": hits, "gap_markers_missing": closed,
            "upstream_head": upstream_head, "probes": bp.novelty_probes, "gap_markers": bp.gap_markers}


def ws_head(ws: Workspace, ref: str) -> str:
    from .shell import run
    return run(f"git rev-parse {ref}", cwd=ws.clone).out.strip()
