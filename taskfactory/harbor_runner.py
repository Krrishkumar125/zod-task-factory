"""Runs the official validation matrix with the Harbor CLI and reads back the rewards."""

from __future__ import annotations

import json
import shutil
from dataclasses import dataclass
from pathlib import Path

from .shell import run


@dataclass
class HarborRun:
    agent: str
    reward: float | None
    job_dir: Path
    seconds: float
    exit_code: int

    def to_dict(self) -> dict:
        return {"agent": self.agent, "reward": self.reward, "job_dir": str(self.job_dir),
                "seconds": round(self.seconds, 1), "exit_code": self.exit_code}


def harbor_available() -> bool:
    return shutil.which("harbor") is not None and run("docker info").ok


def find_reward(job_dir: Path) -> float | None:
    """Reads verifier/reward.txt from the single trial in a job folder."""
    rewards = sorted(job_dir.rglob("verifier/reward.txt"))
    if len(rewards) != 1:
        return None
    text = rewards[0].read_text().strip()
    try:
        return float(text)
    except ValueError:
        return None


def run_agent(task_dir: Path, agent: str, jobs_root: Path, log: Path) -> HarborRun:
    out = jobs_root / agent
    if out.exists():
        shutil.rmtree(out)
    out.mkdir(parents=True)
    cmd = f"harbor run -p {task_dir} -a {agent} -k 1 -o {out} --no-delete -y"
    res = run(cmd, log=log, timeout=5400)
    return HarborRun(agent, find_reward(out), out, res.seconds, res.code)


def validate(task_dir: Path, jobs_root: Path, log: Path) -> dict:
    nop = run_agent(task_dir, "nop", jobs_root, log)
    oracle = run_agent(task_dir, "oracle", jobs_root, log)
    passed = nop.reward == 0.0 and oracle.reward == 1.0
    result = {"passed": passed, "nop": nop.to_dict(), "oracle": oracle.to_dict()}
    (jobs_root / "matrix.json").write_text(json.dumps(result, indent=2) + "\n")
    return result
