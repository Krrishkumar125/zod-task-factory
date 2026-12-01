from pathlib import Path

import pytest

from taskfactory.blueprint import BlueprintError, load_all, load_blueprint

ROOT = Path(__file__).resolve().parents[1]


def make(tmp_path, **overrides):
    root = tmp_path / overrides.pop("folder", "demo-task")
    (root / "tests").mkdir(parents=True)
    (root / "spec.md").write_text("spec")
    (root / "solution.patch").write_text(overrides.pop("patch", "--- a/x.ts\n+++ b/x.ts\n@@ -1 +1 @@\n-a\n+b\n"))
    (root / "tests" / "t.test.ts").write_text("test")
    meta = {
        "id": '"demo-task"', "title": '"Demo"', "category": '"c"', "subsystem": '"s"', "difficulty": '"easy"',
        "opportunity": '"o"', "public_api": '["z.demo"]', "novelty_probes": '["demo"]',
    }
    meta.update(overrides)
    lines = [f"{k} = {v}" for k, v in meta.items() if v is not None]
    lines += ["", "[files]", 'tests = [{ src = "tests/t.test.ts", dest = "pkg/t.test.ts" }]']
    (root / "blueprint.toml").write_text("\n".join(lines))
    return root


def test_valid_blueprint_loads(tmp_path):
    bp = load_blueprint(make(tmp_path))
    assert bp.id == "demo-task"
    assert bp.touched_files() == ["x.ts"]
    assert len(bp.digest()) == 64


def test_missing_key_is_rejected(tmp_path):
    with pytest.raises(BlueprintError, match="missing keys"):
        load_blueprint(make(tmp_path, title=None))


def test_folder_must_match_id(tmp_path):
    with pytest.raises(BlueprintError, match="folder name"):
        load_blueprint(make(tmp_path, folder="other-name"))


def test_solution_may_not_ship_the_hidden_tests(tmp_path):
    patch = "--- a/pkg/t.test.ts\n+++ b/pkg/t.test.ts\n@@ -0,0 +1 @@\n+x\n"
    with pytest.raises(BlueprintError, match="hidden test"):
        load_blueprint(make(tmp_path, patch=patch))


def test_patch_must_be_a_diff(tmp_path):
    with pytest.raises(BlueprintError, match="unified diff"):
        load_blueprint(make(tmp_path, patch="not a diff"))


def test_shipped_blueprints_are_valid_and_distinct():
    bps = load_all(ROOT / "blueprints")
    assert len(bps) == 5
    assert len({bp.category for bp in bps}) == 5
    assert len({bp.subsystem for bp in bps}) == 5
    for bp in bps:
        assert bp.tests
        assert "/tests/" not in " ".join(bp.touched_files())
