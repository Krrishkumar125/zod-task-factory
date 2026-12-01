from pathlib import Path

from taskfactory import mutate, variation
from taskfactory.blueprint import load_all

ROOT = Path(__file__).resolve().parents[1]

PATCH = """--- a/src/x.ts
+++ b/src/x.ts
@@ -1,2 +1,6 @@
 const a = 1;
+// a comment that must not be mutated
+export function f(n: number) {
+  if (!n) return 0;
+  return n === 1 && n < 3 ? 1 : 2;
+}
"""


def test_candidates_skip_comments_and_declarations():
    cands = mutate.candidates(PATCH)
    lines = {c[3] for c in cands}
    assert all("comment" not in line for line in lines)
    ops = {c[2] for c in cands}
    assert {"drop-negation", "flip-equality", "and-to-or", "relax-less"} <= ops


def test_apply_mutation_changes_exactly_one_line():
    cands = mutate.candidates(PATCH)
    no, _, _, original, mutated = cands[0]
    out = mutate.apply_mutation(PATCH, no, mutated)
    diff = [(a, b) for a, b in zip(PATCH.splitlines(), out.splitlines()) if a != b]
    assert len(diff) == 1
    assert diff[0][0][1:] == original


def test_select_is_deterministic_and_spreads_lines():
    cands = mutate.candidates(PATCH)
    a = mutate.select(list(cands), 3)
    b = mutate.select(list(cands), 3)
    assert a == b
    assert len({c[0] for c in a}) == min(3, len({c[0] for c in cands}))


def test_jaccard():
    assert variation.jaccard(set(), set()) == 0.0
    assert variation.jaccard({1, 2}, {2, 3}) == 1 / 3


def test_shipped_tasks_stay_below_the_similarity_gate():
    res = variation.matrix(load_all(ROOT / "blueprints"))
    assert res["distinct_categories"] == 5
    assert res["max_similarity"] <= 0.40
