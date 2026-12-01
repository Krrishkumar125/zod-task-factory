"""The stages of a factory run, each writing its evidence under validation/."""

from __future__ import annotations

import json
import shutil
import time
from datetime import datetime, timezone
from pathlib import Path

from . import assemble, harbor_runner, mine, mutate, native, novelty, variation
from .authors import catalog
from .blueprint import Blueprint
from .config import FactoryConfig
from .workspace import Workspace


def _write(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2) + "\n")


def _read(path: Path):
    return json.loads(path.read_text()) if path.exists() else None


def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


class Factory:
    def __init__(self, cfg: FactoryConfig):
        self.cfg = cfg
        self.ws = Workspace(cfg)
        self.val = cfg.validation

    def task_dir(self, task_id: str) -> Path:
        return self.val / "tasks" / task_id

    def record_failure(self, task_id: str, gate: str, detail: str) -> None:
        log = self.val / "failures.jsonl"
        log.parent.mkdir(parents=True, exist_ok=True)
        with log.open("a") as fh:
            fh.write(json.dumps({"time": _now(), "task": task_id, "gate": gate, "detail": detail[:2000]}) + "\n")

    # Stage 1
    def prepare(self) -> dict:
        self.ws.ensure_clone()
        self.ws.install()
        states = native.baseline(self.ws, self.val / "baseline")
        prof = self.ws.profile()
        info = {"repository": self.cfg.repo_name, "base_ref": self.cfg.base_ref,
                "base_commit": self.cfg.base_commit, "tests_at_base": len(states),
                "pnpm": prof.pnpm_version, "time": _now()}
        _write(self.val / "baseline" / "snapshot.json", info)
        return info

    # Stage 2
    def mine(self) -> list[dict]:
        opps = mine.scan(self.ws.clone)
        mine.write(opps, self.val / "opportunities.json")
        return [o.__dict__ for o in opps]

    def blueprints(self, only: list[str] | None = None) -> list[Blueprint]:
        return catalog.load(self.cfg.blueprints, only)

    # Stages 3 and 4
    def build(self, only: list[str] | None = None) -> dict:
        base_states = native.baseline(self.ws, self.val / "baseline")
        prof = self.ws.profile()
        opps = {o["id"] for o in (_read(self.val / "opportunities.json") or [])}
        previous = (_read(self.val / "build.json") or {}).get("results", {}) if only else {}
        results = dict(previous)
        for bp in self.blueprints(only):
            start = time.monotonic()
            out = self.task_dir(bp.id)
            nov = novelty.probe(self.ws, self.cfg, bp)
            nov["opportunity_mined"] = bp.opportunity in opps
            _write(out / "novelty.json", nov)
            if not nov["novel"]:
                self.record_failure(bp.id, "novelty", json.dumps(nov["hits"]))
                results[bp.id] = {"status": "rejected", "gate": "novelty"}
                self._drop_package(bp.id)
                continue
            res = native.evaluate(self.ws, bp, base_states, out / "native")
            _write(out / "native.json", res.to_dict())
            if not res.ok:
                self.record_failure(bp.id, "native", json.dumps(res.to_dict()))
                results[bp.id] = {"status": "rejected", "gate": "native", **res.to_dict()}
                self._drop_package(bp.id)
                continue
            task = assemble.write_task(bp, self.cfg, prof, res.fail_to_pass, res.pass_to_pass)
            _write(out / "f2p.json", res.fail_to_pass)
            results[bp.id] = {"status": "built", "task": str(task.relative_to(self.cfg.root)),
                              "fail_to_pass": len(res.fail_to_pass), "pass_to_pass": len(res.pass_to_pass),
                              "non_discriminating": len(res.non_discriminating),
                              "seconds": round(time.monotonic() - start, 1)}
        self.write_manifest()
        _write(self.val / "build.json", {"time": _now(), "results": results})
        return results

    def _drop_package(self, task_id: str) -> None:
        """A rejected task must not leave an older, previously accepted package behind."""
        stale = self.cfg.tasks / task_id
        if stale.is_dir():
            shutil.rmtree(stale)

    def write_manifest(self) -> dict:
        manifest = {}
        if self.cfg.tasks.exists():
            for task in sorted(p for p in self.cfg.tasks.iterdir() if p.is_dir()):
                manifest[task.name] = assemble.tree_digest(task)
        _write(self.cfg.tasks / "MANIFEST.json", manifest)
        return manifest

    # Stage 5
    def harbor(self, only: list[str] | None = None) -> dict:
        results = {}
        for bp in self.blueprints(only):
            task = self.cfg.tasks / bp.id
            if not task.exists():
                results[bp.id] = {"passed": False, "error": "task not built"}
                continue
            jobs = self.cfg.root / "validation" / "harbor-jobs" / bp.id
            res = harbor_runner.validate(task, jobs, self.task_dir(bp.id) / "harbor.log")
            _write(self.task_dir(bp.id) / "harbor.json", res)
            self.collect_harbor_evidence(bp.id, jobs)
            if not res["passed"]:
                self.record_failure(bp.id, "harbor", json.dumps(res))
            results[bp.id] = res
        return results

    def collect_harbor_evidence(self, task_id: str, jobs: Path) -> None:
        """Copies the small verifier outputs (reward, grade, logs tail) next to the other evidence."""
        dest = self.task_dir(task_id) / "harbor-evidence"
        for agent in ("nop", "oracle"):
            for name in ("reward.txt", "grade.json", "test-stdout.txt"):
                for f in (jobs / agent).rglob(f"verifier/{name}"):
                    target = dest / agent / name
                    target.parent.mkdir(parents=True, exist_ok=True)
                    target.write_bytes(f.read_bytes())
            for f in (jobs / agent).rglob("verifier/tests.log"):
                lines = f.read_text(errors="replace").splitlines()
                (dest / agent).mkdir(parents=True, exist_ok=True)
                (dest / agent / "tests-tail.log").write_text("\n".join(lines[-40:]) + "\n")

    # Stage 6
    def mutate(self, only: list[str] | None = None) -> dict:
        results = {}
        for bp in self.blueprints(only):
            f2p = _read(self.task_dir(bp.id) / "f2p.json")
            if not f2p:
                results[bp.id] = {"error": "build the task first"}
                continue
            res = mutate.run_mutation(self.ws, bp, f2p, self.cfg.gates.max_mutants_per_task,
                                      self.task_dir(bp.id) / "mutation")
            if res["score"] < self.cfg.gates.min_mutation_score:
                self.record_failure(bp.id, "mutation", json.dumps({k: res[k] for k in ("score", "survivors")}))
            results[bp.id] = {k: res[k] for k in ("mutants", "killed", "score")}
        return results

    # Stage 7
    def vary(self) -> dict:
        res = variation.matrix(self.blueprints())
        _write(self.val / "variation.json", res)
        if res["max_similarity"] > self.cfg.gates.max_pair_similarity:
            self.record_failure("*", "variation", f"max similarity {res['max_similarity']}")
        return res

    # Stage 8
    def summary(self) -> dict:
        gates = self.cfg.gates
        rows = []
        var = _read(self.val / "variation.json") or {}
        for bp in self.blueprints():
            d = self.task_dir(bp.id)
            nov, nat, har, mut = (_read(d / "novelty.json"), _read(d / "native.json"),
                                  _read(d / "harbor.json"), _read(d / "mutation" / "mutation.json"))
            row = {
                "task": bp.id,
                "category": bp.category,
                "subsystem": bp.subsystem,
                "novel": bool(nov and nov["novel"]),
                "native_ok": bool(nat and nat["ok"]),
                "fail_to_pass": nat["fail_to_pass"] if nat else None,
                "pass_to_pass": nat["pass_to_pass"] if nat else None,
                "nop_reward": har["nop"]["reward"] if har else None,
                "oracle_reward": har["oracle"]["reward"] if har else None,
                "harbor_ok": bool(har and har["passed"]),
                "mutation_score": mut["score"] if mut else None,
                "mutants": f"{mut['killed']}/{mut['mutants']}" if mut else None,
            }
            row["accepted"] = (row["novel"] and row["native_ok"] and row["harbor_ok"]
                               and row["mutation_score"] is not None and row["mutation_score"] >= gates.min_mutation_score)
            rows.append(row)
        summary = {
            "time": _now(),
            "repository": self.cfg.repo_name,
            "base_commit": self.cfg.base_commit,
            "gates": gates.__dict__,
            "tasks": rows,
            "accepted": sum(r["accepted"] for r in rows),
            "variation": {k: var.get(k) for k in ("max_similarity", "distinct_categories", "distinct_subsystems")},
            "manifest": _read(self.cfg.tasks / "MANIFEST.json"),
        }
        _write(self.val / "summary.json", summary)
        return summary
