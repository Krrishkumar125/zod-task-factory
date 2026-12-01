"""Owns the local clone: creates it, pins it to the base commit and resets it between runs."""

from __future__ import annotations

import shutil
from pathlib import Path

from .config import FactoryConfig
from .profiles import RepoProfile, load_profile
from .shell import run


class Workspace:
    def __init__(self, cfg: FactoryConfig):
        self.cfg = cfg
        self.clone = cfg.clone
        self.log = cfg.validation / "logs" / "workspace.log"

    def ensure_clone(self) -> None:
        if not (self.clone / ".git").exists():
            self.clone.parent.mkdir(parents=True, exist_ok=True)
            run(f"git clone -q {self.cfg.repo_url} {self.clone}", check=True, log=self.log)
        run(f"git fetch -q origin {self.cfg.upstream_ref} --tags", cwd=self.clone, log=self.log)
        self.reset()
        head = run("git rev-parse HEAD", cwd=self.clone, check=True).out.strip()
        if head != self.cfg.base_commit:
            raise RuntimeError(f"clone is at {head}, expected {self.cfg.base_commit}")
        tag = run(f"git rev-parse {self.cfg.base_ref}^{{commit}}", cwd=self.clone).out.strip()
        if tag and tag != self.cfg.base_commit:
            raise RuntimeError(f"{self.cfg.base_ref} points at {tag}, not the configured base_commit")

    def profile(self) -> RepoProfile:
        return load_profile(self.cfg.profile, self.clone)

    def reset(self) -> None:
        """Back to the pristine base commit; ignored files such as node_modules and build output stay."""
        run(f"git checkout -q -f {self.cfg.base_commit}", cwd=self.clone, check=True, log=self.log)
        run("git clean -fdq", cwd=self.clone, check=True, log=self.log)

    def install(self) -> None:
        prof = self.profile()
        run(prof.host_install, cwd=self.clone, check=True, log=self.log, timeout=1800)

    def build(self, log: Path | None = None) -> bool:
        return run(self.profile().host_build, cwd=self.clone, log=log or self.log, timeout=1800).ok

    def apply_patch(self, patch: Path) -> None:
        run(f"git apply --whitespace=nowarn {patch}", cwd=self.clone, check=True, log=self.log)

    def add_tests(self, tests: list[tuple[Path, str]]) -> None:
        for src, dest in tests:
            target = self.clone / dest
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(src, target)

    def run_tests(self, report: Path, files: list[str] | None = None, log: Path | None = None) -> None:
        prof = self.profile()
        reporter = self.cfg.root / "taskfactory" / "templates" / "reporter.mjs"
        report.parent.mkdir(parents=True, exist_ok=True)
        if report.exists():
            report.unlink()
        targets = " ".join(files or [])
        run(f"{prof.host_test} {targets} --reporter={reporter}", cwd=self.clone,
            env={"TF_REPORT": str(report), "CI": "true"}, log=log or self.log, timeout=3600)
        if not report.exists():
            raise RuntimeError(f"test run wrote no report ({report}); see {log or self.log}")

    def upstream_grep(self, pattern: str, ref: str, paths: str = "packages") -> list[str]:
        res = run(f"git grep -n -P {_quote(pattern)} {ref} -- {paths}", cwd=self.clone)
        return [line for line in res.out.splitlines() if line.strip()]


def _quote(s: str) -> str:
    return "'" + s.replace("'", "'\"'\"'") + "'"
