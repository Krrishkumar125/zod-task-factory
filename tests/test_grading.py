import json
import shutil
import subprocess
from pathlib import Path

import pytest

from taskfactory.testreport import grade
from taskfactory.testreport import test_ids as make_ids

ROOT = Path(__file__).resolve().parents[1]
GRADER = ROOT / "taskfactory" / "templates" / "grade.mjs"


def rec(name, state, file="a.test.ts", project="zod", kind="runtime"):
    return {"project": project, "kind": kind, "file": file, "name": name, "state": state}


def test_ids_add_ordinals_for_repeated_names():
    ids = make_ids([rec("same", "passed"), rec("same", "failed"), rec("other", "passed")])
    assert ids == {
        "zod|runtime|a.test.ts::same": "passed",
        "zod|runtime|a.test.ts::same#2": "failed",
        "zod|runtime|a.test.ts::other": "passed",
    }


def test_ids_keep_projects_and_kinds_apart():
    ids = make_ids([rec("t", "passed"), rec("t", "failed", kind="typecheck"), rec("t", "skipped", project="compile-mode")])
    assert len(ids) == 3


@pytest.mark.parametrize(
    "states,f2p,p2p,unhandled,expected",
    [
        ({"f1": "passed", "f2": "passed", "r": "passed"}, ["f1", "f2"], ["r"], [], 1.0),
        ({"f1": "failed", "f2": "failed", "r": "passed"}, ["f1", "f2"], ["r"], [], 0.0),
        ({"f1": "passed", "f2": "failed", "r": "passed"}, ["f1", "f2"], ["r"], [], 0.5),
        ({"f1": "passed", "f2": "passed", "r": "failed"}, ["f1", "f2"], ["r"], [], 0.0),
        ({"f1": "passed"}, ["f1"], ["missing"], [], 0.0),
        ({"f1": "passed", "r": "passed"}, ["f1"], ["r"], ["type error"], 0.0),
        ({"r": "passed"}, [], ["r"], [], 0.0),
    ],
)
def test_python_grade_follows_the_reward_rule(states, f2p, p2p, unhandled, expected):
    assert grade(states, f2p, p2p, unhandled) == expected


def _run_node_grader(tmp_path, records, f2p, p2p, unhandled=()):
    report = tmp_path / "report.json"
    report.write_text(json.dumps({"records": records, "modules": [], "unhandled": list(unhandled)}))
    (tmp_path / "f2p.json").write_text(json.dumps(f2p))
    (tmp_path / "p2p.json").write_text(json.dumps(p2p))
    proc = subprocess.run(
        ["node", str(GRADER), str(report), str(tmp_path / "f2p.json"), str(tmp_path / "p2p.json"),
         str(tmp_path / "reward.txt"), str(tmp_path / "grade.json")],
        capture_output=True, text=True,
    )
    return proc


needs_node = pytest.mark.skipif(shutil.which("node") is None, reason="node is not installed")


@needs_node
@pytest.mark.parametrize(
    "states,expected",
    [((("f1", "passed"), ("f2", "passed"), ("r", "passed")), 1.0),
     ((("f1", "passed"), ("f2", "failed"), ("r", "passed")), 0.5),
     ((("f1", "passed"), ("f2", "passed"), ("r", "failed")), 0.0),
     ((("f1", "failed"), ("f2", "failed"), ("r", "passed")), 0.0)],
)
def test_node_grader_matches_python(tmp_path, states, expected):
    records = [rec(n, s) for n, s in states]
    ids = {n: f"zod|runtime|a.test.ts::{n}" for n, _ in states}
    proc = _run_node_grader(tmp_path, records, [ids["f1"], ids["f2"]], [ids["r"]])
    assert proc.returncode == 0, proc.stderr
    assert float((tmp_path / "reward.txt").read_text()) == expected
    py = grade(make_ids(records), [ids["f1"], ids["f2"]], [ids["r"]])
    assert py == expected


@needs_node
def test_node_grader_counts_unhandled_errors_as_regressions(tmp_path):
    records = [rec("f1", "passed"), rec("r", "passed")]
    proc = _run_node_grader(tmp_path, records, ["zod|runtime|a.test.ts::f1"], ["zod|runtime|a.test.ts::r"], ["boom"])
    assert proc.returncode == 0
    assert float((tmp_path / "reward.txt").read_text()) == 0.0
    details = json.loads((tmp_path / "grade.json").read_text())
    assert details["unhandled_errors"] == ["boom"]


@needs_node
def test_node_grader_writes_no_reward_without_a_report(tmp_path):
    (tmp_path / "f2p.json").write_text("[]")
    (tmp_path / "p2p.json").write_text("[]")
    proc = subprocess.run(
        ["node", str(GRADER), str(tmp_path / "missing.json"), str(tmp_path / "f2p.json"), str(tmp_path / "p2p.json"),
         str(tmp_path / "reward.txt"), str(tmp_path / "grade.json")],
        capture_output=True, text=True,
    )
    assert proc.returncode == 2
    assert not (tmp_path / "reward.txt").exists()


def test_only_worker_pool_failures_trigger_a_rerun():
    from taskfactory.native import pool_failure

    assert pool_failure(["[vitest-pool]: Timeout starting forks runner."])
    assert not pool_failure(["TypeError: Cannot read properties of undefined"])
    assert not pool_failure([])
