"""Writes one Harbor 0.25 task package from a blueprint and the measured test lists."""

from __future__ import annotations

import hashlib
import json
import shutil
from pathlib import Path
from string import Template

from . import __version__
from .blueprint import Blueprint
from .config import FactoryConfig
from .profiles import RepoProfile

TEMPLATES = Path(__file__).parent / "templates"


def _render(name: str, **values: str) -> str:
    return Template((TEMPLATES / name).read_text()).substitute(**values)


def _toml_str(value: str) -> str:
    return json.dumps(value, ensure_ascii=False)


def _toml_list(values: list[str]) -> str:
    return "[" + ", ".join(_toml_str(v) for v in values) + "]"


def instruction(bp: Blueprint, cfg: FactoryConfig, prof: RepoProfile) -> str:
    header = (
        f"# {bp.title}\n\n"
        f"You are working in a checkout of `{cfg.repo_name}` ({prof.language}) at commit "
        f"`{cfg.base_commit}` (release `{cfg.base_ref}`), located at `/app`. Dependencies are installed. "
        f"Build with `{prof.build_command}` and run the tests with `{prof.test_command}`.\n\n"
    )
    footer = (
        "\n## Ground rules\n\n"
        "- Change library source only. Existing tests and test configuration are restored before grading, so edits to them have no effect.\n"
        "- Every existing test must keep passing, including the type checks and the compiled-parser run.\n"
        "- Do not add dependencies and do not rely on network access.\n"
    )
    return header + bp.spec.strip() + "\n" + footer


def task_toml(bp: Blueprint, cfg: FactoryConfig, prof: RepoProfile, stats: dict) -> str:
    lines = [
        'schema_version = "1.4"',
        "artifacts = []",
        "",
        "[metadata]",
        f"task_id = {_toml_str(bp.id)}",
        f"title = {_toml_str(bp.title)}",
        f"category = {_toml_str(bp.category)}",
        f"subsystem = {_toml_str(bp.subsystem)}",
        f"difficulty = {_toml_str(bp.difficulty)}",
        f"task_type = {_toml_str('feature')}",
        f"repository = {_toml_str(cfg.repo_name)}",
        f"repository_url = {_toml_str(cfg.repo_url)}",
        f"base_ref = {_toml_str(cfg.base_ref)}",
        f"base_commit = {_toml_str(cfg.base_commit)}",
        f"license = {_toml_str(cfg.license)}",
        f"language = {_toml_str(prof.language)}",
        f"test_runner = {_toml_str(prof.test_runner)}",
        f"public_api = {_toml_list(bp.public_api)}",
        f"tags = {_toml_list(bp.tags)}",
        f"fail_to_pass_count = {stats['fail_to_pass']}",
        f"pass_to_pass_count = {stats['pass_to_pass']}",
        f"generated_by = {_toml_str('taskfactory ' + __version__)}",
        f"blueprint_source = {_toml_str(bp.source)}",
        f"blueprint_sha256 = {_toml_str(bp.digest())}",
        "",
        "[verifier]",
        "timeout_sec = 1800.0",
        'environment_mode = "shared"',
        'network_mode = "no-network"',
        "collect = []",
        "",
        "[verifier.env]",
        "",
        "[agent]",
        "timeout_sec = 3600.0",
        'user = "node"',
        "",
        "[environment]",
        'network_mode = "public"',
        "build_timeout_sec = 1800.0",
        'os = "linux"',
        "mcp_servers = []",
        "",
        "[environment.env]",
        "",
        "[solution.env]",
        "",
    ]
    return "\n".join(lines)


def write_task(bp: Blueprint, cfg: FactoryConfig, prof: RepoProfile, fail_to_pass: list[str],
               pass_to_pass: list[str]) -> Path:
    out = cfg.tasks / bp.id
    if out.exists():
        shutil.rmtree(out)
    (out / "environment").mkdir(parents=True)
    (out / "solution").mkdir()
    (out / "tests" / "feature").mkdir(parents=True)

    (out / "instruction.md").write_text(instruction(bp, cfg, prof))
    values = dict(
        repo_name=cfg.repo_name, repo_url=cfg.repo_url, base_commit=cfg.base_commit, base_ref=cfg.base_ref,
        base_image=cfg.base_image, pnpm_version=prof.pnpm_version, install_command=prof.install_command,
        build_command=prof.build_command, test_command=prof.test_command,
        protected_pathspecs=" ".join(prof.protected_pathspecs),
    )
    (out / "environment" / "Dockerfile").write_text(_render("Dockerfile", **values))
    shutil.copyfile(bp.solution_patch, out / "solution" / "solution.patch")
    (out / "solution" / "solve.sh").write_text(_render("solve.sh"))
    (out / "tests" / "test.sh").write_text(_render("test.sh", **values))
    shutil.copyfile(TEMPLATES / "grade.mjs", out / "tests" / "grade.mjs")
    shutil.copyfile(TEMPLATES / "reporter.mjs", out / "tests" / "reporter.mjs")
    for src, dest in bp.tests:
        target = out / "tests" / "feature" / dest
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(src, target)
    (out / "tests" / "fail_to_pass.json").write_text(json.dumps(sorted(fail_to_pass), indent=1) + "\n")
    (out / "tests" / "pass_to_pass.json").write_text(json.dumps(sorted(pass_to_pass), indent=1) + "\n")
    for script in (out / "solution" / "solve.sh", out / "tests" / "test.sh"):
        script.chmod(0o755)
    (out / "task.toml").write_text(task_toml(bp, cfg, prof, {"fail_to_pass": len(fail_to_pass),
                                                              "pass_to_pass": len(pass_to_pass)}))
    return out


def tree_digest(path: Path) -> str:
    h = hashlib.sha256()
    for p in sorted(path.rglob("*")):
        if p.is_file():
            h.update(p.relative_to(path).as_posix().encode() + b"\0")
            h.update(p.read_bytes())
    return h.hexdigest()
