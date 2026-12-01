"""Repository profiles: how to install, build and test one of the allowed starter repositories.

Only zod is implemented. A profile for click or jsoncpp would supply the same fields
(image, install, build, test command, report reader and the paths that hold existing tests).
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class RepoProfile:
    name: str
    language: str
    test_runner: str
    pnpm_version: str
    install_command: str
    build_command: str
    test_command: str
    # Git pathspecs restored from the base commit before grading.
    protected_pathspecs: tuple[str, ...]
    # Same commands for running on the host, outside Docker.
    host_install: str
    host_build: str
    host_test: str


def zod_profile(clone: Path) -> RepoProfile:
    pkg = json.loads((clone / "package.json").read_text())
    manager = pkg.get("packageManager", "")
    if not manager.startswith("pnpm@"):
        raise ValueError(f"zod profile expects a pnpm packageManager field, found {manager!r}")
    pnpm = manager.split("@", 1)[1].split("+", 1)[0]
    host_pnpm = f"npx -y pnpm@{pnpm}"
    # The build tool leaves an output file untouched when its content did not change, while the
    # upstream treeshake test rejects any build output older than the newest file under src.
    # Adding a hidden test file under src would then look like a stale build. After a build that
    # succeeded, the outputs are current by definition, so their timestamps are refreshed.
    stamp = (
        "find packages/zod -path packages/zod/src -prune -o -path packages/zod/node_modules -prune"
        " -o -type f -name '*.js' -exec touch {} +"
    )
    return RepoProfile(
        name="zod",
        language="TypeScript",
        test_runner="vitest",
        pnpm_version=pnpm,
        install_command="pnpm install --frozen-lockfile",
        build_command=f"pnpm build && {stamp}",
        test_command="pnpm exec vitest run",
        protected_pathspecs=(
            "'*.test.ts'",
            "'*.test.tsx'",
            "vitest.config.ts",
            "vitest.compile.config.ts",
            "vitest.root.mjs",
            "'packages/*/vitest.config.ts'",
            "scripts/fail-on-console.ts",
            "scripts/enable-compile.ts",
        ),
        host_install=f"{host_pnpm} install --frozen-lockfile",
        host_build=f"{host_pnpm} build && {stamp}",
        host_test="npx vitest run",
    )


PROFILES = {"zod": zod_profile}


def load_profile(name: str, clone: Path) -> RepoProfile:
    try:
        return PROFILES[name](clone)
    except KeyError:
        raise ValueError(f"no repository profile named {name!r}; known: {sorted(PROFILES)}") from None
