"""Measures how different the tasks are from each other.

For every pair we compare four things: the source files the reference solution touches, the public
API the task adds, the library calls the feature tests make, and the behaviour category. Similarity is
the average of the three Jaccard scores plus a full point when the category is the same, divided by 4.
"""

from __future__ import annotations

import itertools
import re
from pathlib import Path

from .blueprint import Blueprint

CALL = re.compile(r"\bz\.(\w+)|\.(\w+)\(")


def jaccard(a: set, b: set) -> float:
    if not a and not b:
        return 0.0
    return len(a & b) / len(a | b)


def test_calls(bp: Blueprint) -> set[str]:
    calls: set[str] = set()
    for src, _ in bp.tests:
        for m in CALL.finditer(src.read_text()):
            name = m.group(1) or m.group(2)
            if name not in {"toBe", "toEqual", "toThrow", "toMatchObject", "toStrictEqual", "safeParse", "parse",
                            "expect", "test", "describe", "toHaveLength", "toContain", "map", "filter", "join"}:
                calls.add(name)
    return calls


def profile(bp: Blueprint) -> dict:
    return {
        "files": set(bp.touched_files()),
        "api": set(bp.public_api),
        "calls": test_calls(bp),
        "category": bp.category,
    }


def similarity(a: dict, b: dict) -> float:
    score = jaccard(a["files"], b["files"]) + jaccard(a["api"], b["api"]) + jaccard(a["calls"], b["calls"])
    score += 1.0 if a["category"] == b["category"] else 0.0
    return round(score / 4, 4)


def matrix(bps: list[Blueprint]) -> dict:
    profiles = {bp.id: profile(bp) for bp in bps}
    pairs = []
    for x, y in itertools.combinations(sorted(profiles), 2):
        pa, pb = profiles[x], profiles[y]
        pairs.append({
            "a": x, "b": y, "similarity": similarity(pa, pb),
            "shared_files": sorted(pa["files"] & pb["files"]),
            "same_category": pa["category"] == pb["category"],
        })
    categories = {bp.id: bp.category for bp in bps}
    subsystems = {bp.id: bp.subsystem for bp in bps}
    return {
        "pairs": pairs,
        "max_similarity": max((p["similarity"] for p in pairs), default=0.0),
        "distinct_categories": len(set(categories.values())),
        "distinct_subsystems": len(set(subsystems.values())),
        "categories": categories,
        "subsystems": subsystems,
    }
