"""Reads the grader reporter output and turns it into stable test ids (same rule as grade.mjs)."""

from __future__ import annotations

import json
from pathlib import Path


def test_ids(records: list[dict]) -> dict[str, str]:
    seen: dict[str, int] = {}
    states: dict[str, str] = {}
    for r in records:
        base = f"{r['project']}|{r['kind']}|{r['file']}::{r['name']}"
        n = seen.get(base, 0) + 1
        seen[base] = n
        states[base if n == 1 else f"{base}#{n}"] = r["state"]
    return states


def load_states(path: Path) -> dict[str, str]:
    data = json.loads(Path(path).read_text())
    return test_ids(data["records"])


def file_of(test_id: str) -> str:
    return test_id.split("|", 2)[2].split("::", 1)[0]


def load_unhandled(path: Path) -> list[str]:
    return list(json.loads(Path(path).read_text()).get("unhandled", []))


def grade(states: dict[str, str], fail_to_pass: list[str], pass_to_pass: list[str],
          unhandled: list[str] | None = None) -> float:
    if unhandled or any(states.get(t) != "passed" for t in pass_to_pass):
        return 0.0
    if not fail_to_pass:
        return 0.0
    return sum(states.get(t) == "passed" for t in fail_to_pass) / len(fail_to_pass)
