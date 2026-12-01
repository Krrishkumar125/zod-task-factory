"""Loads factory.toml and resolves paths relative to the project root."""

from __future__ import annotations

import tomllib
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Gates:
    min_mutation_score: float
    max_pair_similarity: float
    max_mutants_per_task: int


@dataclass(frozen=True)
class FactoryConfig:
    root: Path
    repo_name: str
    repo_url: str
    base_ref: str
    base_commit: str
    upstream_ref: str
    license: str
    profile: str
    base_image: str
    work: Path
    blueprints: Path
    tasks: Path
    validation: Path
    gates: Gates

    @property
    def clone(self) -> Path:
        return self.work / "repo"


def load_config(path: str | Path = "factory.toml") -> FactoryConfig:
    path = Path(path).resolve()
    data = tomllib.loads(path.read_text())
    root = path.parent
    repo = data["repo"]
    paths = data.get("paths", {})
    gates = data.get("gates", {})
    commit = repo["base_commit"]
    if len(commit) != 40 or any(c not in "0123456789abcdef" for c in commit):
        raise ValueError(f"base_commit must be a full 40 character hash, got {commit!r}")
    return FactoryConfig(
        root=root,
        repo_name=repo["name"],
        repo_url=repo["url"],
        base_ref=repo["base_ref"],
        base_commit=commit,
        upstream_ref=repo.get("upstream_ref", "main"),
        license=repo.get("license", "MIT"),
        profile=repo.get("profile", "zod"),
        base_image=data["docker"]["base_image"],
        work=root / paths.get("work", ".work"),
        blueprints=root / paths.get("blueprints", "blueprints"),
        tasks=root / paths.get("tasks", "tasks"),
        validation=root / paths.get("validation", "validation"),
        gates=Gates(
            min_mutation_score=float(gates.get("min_mutation_score", 0.85)),
            max_pair_similarity=float(gates.get("max_pair_similarity", 0.4)),
            max_mutants_per_task=int(gates.get("max_mutants_per_task", 12)),
        ),
    )
