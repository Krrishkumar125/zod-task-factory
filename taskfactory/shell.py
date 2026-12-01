"""Small wrapper around subprocess that logs every command it runs."""

from __future__ import annotations

import os
import subprocess
import sys
import time
from dataclasses import dataclass
from pathlib import Path


@dataclass
class Result:
    cmd: str
    code: int
    out: str
    seconds: float

    @property
    def ok(self) -> bool:
        return self.code == 0


VERBOSE = os.environ.get("TF_VERBOSE") == "1"


def run(cmd: str, cwd: Path | str | None = None, env: dict | None = None, check: bool = False,
        log: Path | None = None, timeout: float | None = None) -> Result:
    start = time.monotonic()
    if VERBOSE:
        print(f"$ {cmd}  (in {cwd})", file=sys.stderr)
    merged = {**os.environ, **(env or {})}
    proc = subprocess.run(cmd, shell=True, cwd=cwd, env=merged, text=True,
                          stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=timeout)
    res = Result(cmd, proc.returncode, proc.stdout, time.monotonic() - start)
    if log is not None:
        log.parent.mkdir(parents=True, exist_ok=True)
        with log.open("a") as fh:
            fh.write(f"$ {cmd}\n{proc.stdout}\n[exit {proc.returncode} in {res.seconds:.1f}s]\n")
    if check and not res.ok:
        tail = "\n".join(res.out.splitlines()[-40:])
        raise RuntimeError(f"command failed ({res.code}): {cmd}\n{tail}")
    return res
