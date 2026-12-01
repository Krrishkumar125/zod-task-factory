"""Runs a blueprint on the host clone and derives the fail_to_pass and pass_to_pass lists from real runs."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path

from .blueprint import Blueprint
from .testreport import file_of, load_states, load_unhandled
from .workspace import Workspace


# Messages vitest prints when its worker pool fails to start or stop a worker in time. They come from host
# load, not from the code under test, so the run is repeated once before any verdict is drawn from it.
POOL_FAILURE_MARKERS = ("[vitest-pool]", "Timeout starting forks runner", "Timeout waiting for worker")


def pool_failure(unhandled: list[str]) -> bool:
    return any(marker in message for message in unhandled for marker in POOL_FAILURE_MARKERS)


@dataclass
class NativeResult:
    fail_to_pass: list[str]
    pass_to_pass: list[str]
    non_discriminating: list[str] = field(default_factory=list)
    feature_failing_after: list[str] = field(default_factory=list)
    broken_regressions: list[str] = field(default_factory=list)
    superseded: list[str] = field(default_factory=list)
    unhandled: list[str] = field(default_factory=list)
    patch_applies: bool = True
    retried_after_pool_failure: bool = False

    @property
    def ok(self) -> bool:
        return (self.patch_applies and bool(self.fail_to_pass) and not self.feature_failing_after
                and not self.broken_regressions and not self.unhandled)

    def to_dict(self) -> dict:
        return {
            "ok": self.ok,
            "fail_to_pass": len(self.fail_to_pass),
            "pass_to_pass": len(self.pass_to_pass),
            "non_discriminating": self.non_discriminating,
            "feature_failing_after": self.feature_failing_after,
            "broken_regressions": self.broken_regressions,
            "superseded": self.superseded,
            "unhandled": self.unhandled,
            "retried_after_pool_failure": self.retried_after_pool_failure,
        }


def baseline(ws: Workspace, out_dir: Path) -> dict[str, str]:
    """Full suite at the untouched base commit. Every test must pass, otherwise the commit is not usable."""
    report = out_dir / "baseline-report.json"
    if not report.exists():
        ws.reset()
        ws.build(log=out_dir / "baseline.log")
        ws.run_tests(report, log=out_dir / "baseline.log")
    states = load_states(report)
    failing = [t for t, s in states.items() if s != "passed"]
    failing += [f"unhandled: {e}" for e in load_unhandled(report)]
    summary = {"total": len(states), "passed": len(states) - len(failing), "failing": failing}
    (out_dir / "baseline-summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    if failing:
        raise RuntimeError(f"{len(failing)} tests fail at the base commit; pick another commit")
    return states


def evaluate(ws: Workspace, bp: Blueprint, base_states: dict[str, str], out_dir: Path) -> NativeResult:
    out_dir.mkdir(parents=True, exist_ok=True)
    log = out_dir / "native.log"
    if log.exists():
        log.unlink()
    feature_files = {dest for _, dest in bp.tests}

    # Feature tests against the untouched base: they must fail.
    ws.reset()
    ws.add_tests(bp.tests)
    before_report = out_dir / "feature-before.json"
    ws.run_tests(before_report, files=sorted(feature_files), log=log)
    before = load_states(before_report)

    # Reference solution applied, project built, whole suite run.
    ws.reset()
    try:
        ws.apply_patch(bp.solution_patch)
    except RuntimeError:
        return NativeResult([], [], patch_applies=False)
    ws.add_tests(bp.tests)
    ws.build(log=log)
    after_report = out_dir / "full-after.json"
    ws.run_tests(after_report, log=log)
    unhandled = load_unhandled(after_report)
    retried = pool_failure(unhandled)
    if retried:
        ws.run_tests(after_report, log=log)
        unhandled = load_unhandled(after_report)
    after = load_states(after_report)
    ws.reset()

    feature_ids = sorted(t for t in after if file_of(t) in feature_files)
    f2p = [t for t in feature_ids if after[t] == "passed" and before.get(t) != "passed"]
    non_disc = [t for t in feature_ids if before.get(t) == "passed"]
    failing_after = [t for t in feature_ids if after[t] != "passed"]

    allowed = set(bp.supersedes)
    p2p, broken, superseded = [], [], []
    for t, state in base_states.items():
        if state != "passed" or file_of(t) in feature_files:
            continue
        if after.get(t) == "passed":
            p2p.append(t)
        elif t in allowed:
            superseded.append(t)
        else:
            broken.append(t)
    return NativeResult(f2p, sorted(p2p), non_disc, failing_after, sorted(broken), sorted(superseded),
                        unhandled, retried_after_pool_failure=retried)
