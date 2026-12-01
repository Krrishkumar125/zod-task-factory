import json
import tomllib
from pathlib import Path

from taskfactory import assemble
from taskfactory.blueprint import load_blueprint
from taskfactory.config import load_config
from taskfactory.profiles import RepoProfile

ROOT = Path(__file__).resolve().parents[1]

PROFILE = RepoProfile(
    name="zod", language="TypeScript", test_runner="vitest", pnpm_version="10.12.1",
    install_command="pnpm install --frozen-lockfile", build_command="pnpm build",
    test_command="pnpm exec vitest run", protected_pathspecs=("'*.test.ts'",),
    host_install="", host_build="", host_test="",
)


def build(tmp_path):
    cfg = load_config(ROOT / "factory.toml")
    cfg = cfg.__class__(**{**cfg.__dict__, "tasks": tmp_path / "tasks"})
    bp = load_blueprint(ROOT / "blueprints" / "semver-string-format")
    return cfg, bp, assemble.write_task(bp, cfg, PROFILE, ["b", "a"], ["r"])


def test_package_has_the_harbor_layout(tmp_path):
    _, _, out = build(tmp_path)
    for rel in ["instruction.md", "task.toml", "environment/Dockerfile", "solution/solve.sh",
                "solution/solution.patch", "tests/test.sh", "tests/grade.mjs", "tests/reporter.mjs",
                "tests/fail_to_pass.json", "tests/pass_to_pass.json"]:
        assert (out / rel).exists(), rel
    assert json.loads((out / "tests/fail_to_pass.json").read_text()) == ["a", "b"]


def test_task_toml_records_the_full_base_commit(tmp_path):
    cfg, _, out = build(tmp_path)
    meta = tomllib.loads((out / "task.toml").read_text())["metadata"]
    assert meta["base_commit"] == cfg.base_commit and len(meta["base_commit"]) == 40
    assert meta["license"] == "MIT"
    assert meta["repository"] == "colinhacks/zod"


def test_dockerfile_pins_image_and_commit(tmp_path):
    cfg, _, out = build(tmp_path)
    docker = (out / "environment/Dockerfile").read_text()
    assert cfg.base_image in docker and "@sha256:" in docker
    assert docker.count(cfg.base_commit) >= 2


def test_instruction_does_not_leak_tests_or_solution(tmp_path):
    _, bp, out = build(tmp_path)
    text = (out / "instruction.md").read_text()
    for _, dest in bp.tests:
        assert Path(dest).name not in text
    assert "solution.patch" not in text


def test_assembly_is_deterministic(tmp_path):
    _, _, out = build(tmp_path)
    first = assemble.tree_digest(out)
    _, _, out2 = build(tmp_path)
    assert assemble.tree_digest(out2) == first


def test_agent_is_unprivileged_and_the_verifier_is_offline(tmp_path):
    _, _, out = build(tmp_path)
    conf = tomllib.loads((out / "task.toml").read_text())
    assert conf["agent"]["user"] == "node"
    assert conf["verifier"]["network_mode"] == "no-network"
    dockerfile = (out / "environment/Dockerfile").read_text()
    assert "USER node" in dockerfile and dockerfile.rstrip().splitlines()[-2] == "USER root"



def test_restore_step_reverts_edited_tests_even_when_a_pathspec_matches_nothing(tmp_path):
    import subprocess

    cfg = load_config(ROOT / "factory.toml")
    cfg = cfg.__class__(**{**cfg.__dict__, "tasks": tmp_path / "tasks"})
    bp = load_blueprint(ROOT / "blueprints" / "semver-string-format")
    prof = RepoProfile(**{**PROFILE.__dict__,
                          "protected_pathspecs": ("'*.test.ts'", "'*.test.tsx'", "vitest.config.ts")})
    out = assemble.write_task(bp, cfg, prof, ["a"], ["r"])
    script = (out / "tests/test.sh").read_text()
    restore = script[script.index("# 1. Put every"):script.index("# 2. Add the hidden")]

    repo = tmp_path / "repo"
    (repo / "pkg").mkdir(parents=True)
    (repo / "pkg" / "a.test.ts").write_text("original\n")
    (repo / "pkg" / "c.test.ts").write_text("original\n")

    def git(*args):
        return subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@localhost", *args], cwd=repo,
                              check=True, capture_output=True, text=True).stdout.strip()

    git("init", "-q")
    git("add", ".")
    git("commit", "-qm", "base")
    base = git("rev-parse", "HEAD")
    (repo / "pkg" / "a.test.ts").write_text("edited by the solver\n")
    (repo / "pkg" / "c.test.ts").unlink()
    logs = tmp_path / "logs"
    logs.mkdir()
    subprocess.run(["bash", "-c", f"BASE_COMMIT={base}; LOGS={logs}; cd {repo}\n{restore}"], check=True)
    assert (repo / "pkg" / "a.test.ts").read_text() == "original\n"
    assert (repo / "pkg" / "c.test.ts").read_text() == "original\n"
    assert "still differ" not in (logs / "restore.log").read_text()
