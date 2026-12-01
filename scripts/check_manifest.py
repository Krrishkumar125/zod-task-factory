"""Fails when a shipped task package differs from tasks/MANIFEST.json (someone edited output by hand)."""

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from taskfactory.assemble import tree_digest  # noqa: E402

manifest = json.loads((ROOT / "tasks" / "MANIFEST.json").read_text())
tasks = sorted(p.name for p in (ROOT / "tasks").iterdir() if p.is_dir())
problems = []
if sorted(manifest) != tasks:
    problems.append(f"manifest lists {sorted(manifest)}, folder has {tasks}")
for name in tasks:
    digest = tree_digest(ROOT / "tasks" / name)
    if manifest.get(name) != digest:
        problems.append(f"{name}: digest {digest[:12]} does not match the manifest")
print("\n".join(problems) or f"{len(tasks)} packages match the manifest")
sys.exit(1 if problems else 0)
