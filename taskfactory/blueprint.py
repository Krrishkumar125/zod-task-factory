"""Blueprints: the creative input for one task (requirement, reference change, feature tests)."""

from __future__ import annotations

import hashlib
import re
import tomllib
from dataclasses import dataclass, field
from pathlib import Path

REQUIRED = ("id", "title", "category", "subsystem", "difficulty", "opportunity", "public_api", "novelty_probes")
ID_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")


@dataclass
class Blueprint:
    root: Path
    id: str
    title: str
    category: str
    subsystem: str
    difficulty: str
    opportunity: str
    public_api: list[str]
    novelty_probes: list[str]
    spec: str
    solution_patch: Path
    tests: list[tuple[Path, str]]
    supersedes: list[str] = field(default_factory=list)
    gap_markers: list[str] = field(default_factory=list)
    tags: list[str] = field(default_factory=list)
    source: str = "catalog"

    def digest(self) -> str:
        h = hashlib.sha256()
        for p in sorted(self.root.rglob("*")):
            if p.is_file():
                h.update(p.relative_to(self.root).as_posix().encode())
                h.update(p.read_bytes())
        return h.hexdigest()

    def touched_files(self) -> list[str]:
        files = []
        for line in self.solution_patch.read_text().splitlines():
            if line.startswith("+++ b/"):
                files.append(line[6:])
        return sorted(set(files))


class BlueprintError(ValueError):
    pass


def load_blueprint(root: Path) -> Blueprint:
    meta_path = root / "blueprint.toml"
    if not meta_path.exists():
        raise BlueprintError(f"{root}: missing blueprint.toml")
    meta = tomllib.loads(meta_path.read_text())
    missing = [k for k in REQUIRED if k not in meta]
    if missing:
        raise BlueprintError(f"{root}: missing keys {missing}")
    if not ID_RE.match(meta["id"]):
        raise BlueprintError(f"{root}: id {meta['id']!r} must be lower-case words joined by dashes")
    if meta["id"] != root.name:
        raise BlueprintError(f"{root}: folder name must equal id {meta['id']!r}")
    files = meta.get("files", {})
    spec = root / files.get("spec", "spec.md")
    patch = root / files.get("solution", "solution.patch")
    for p in (spec, patch):
        if not p.exists():
            raise BlueprintError(f"{root}: missing {p.name}")
    tests = []
    for entry in files.get("tests", []):
        src = root / entry["src"]
        if not src.exists():
            raise BlueprintError(f"{root}: missing test file {entry['src']}")
        dest = entry["dest"]
        if dest.startswith("/") or ".." in Path(dest).parts:
            raise BlueprintError(f"{root}: test destination {dest!r} must be a relative repository path")
        tests.append((src, dest))
    if not tests:
        raise BlueprintError(f"{root}: at least one feature test file is required")
    patch_text = patch.read_text()
    if "+++ b/" not in patch_text:
        raise BlueprintError(f"{root}: solution.patch is not a unified diff")
    for _, dest in tests:
        if f"+++ b/{dest}" in patch_text:
            raise BlueprintError(f"{root}: the solution must not contain the hidden test file {dest}")
    for probe in meta["novelty_probes"]:
        re.compile(probe)
    return Blueprint(
        root=root,
        id=meta["id"],
        title=meta["title"],
        category=meta["category"],
        subsystem=meta["subsystem"],
        difficulty=meta["difficulty"],
        opportunity=meta["opportunity"],
        public_api=list(meta["public_api"]),
        novelty_probes=list(meta["novelty_probes"]),
        spec=spec.read_text(),
        solution_patch=patch,
        tests=tests,
        supersedes=list(meta.get("supersedes", [])),
        gap_markers=list(meta.get("gap_markers", [])),
        tags=list(meta.get("tags", [])),
        source=meta.get("source", "catalog"),
    )


def load_all(blueprints_dir: Path) -> list[Blueprint]:
    return [load_blueprint(p) for p in sorted(blueprints_dir.iterdir()) if p.is_dir() and not p.name.startswith(".")]
