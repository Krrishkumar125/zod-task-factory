"""Mutation testing of a reference solution.

Each mutant changes one added line of solution.patch with one operator (flip a comparison, swap
&& and ||, drop a negation, change a constant, and so on). The feature tests are run against every
mutant. A mutant is killed when at least one feature test fails. A strong task kills nearly all of them.
"""

from __future__ import annotations

import json
import re
from dataclasses import asdict, dataclass
from pathlib import Path

from .blueprint import Blueprint
from .testreport import load_states
from .workspace import Workspace

OPERATORS: list[tuple[str, str, str]] = [
    ("flip-equality", r" === ", " !== "),
    ("flip-inequality", r" !== ", " === "),
    ("relax-less", r" < ", " <= "),
    ("tighten-less-equal", r" <= ", " < "),
    ("relax-greater", r" > ", " >= "),
    ("tighten-greater-equal", r" >= ", " > "),
    ("and-to-or", r" && ", " || "),
    ("or-to-and", r" \|\| ", " && "),
    ("drop-negation", r"if \(!", "if ("),
    ("true-to-false", r"\btrue\b", "false"),
    ("false-to-true", r"\bfalse\b", "true"),
    ("continue-to-break", r"\bcontinue;", "break;"),
    ("lower-to-upper", r"\.toLowerCase\(\)", ".toUpperCase()"),
    ("drop-trim", r"\.trim\(\)", ""),
    ("drop-sort", r"\.sort\(\)", ""),
    ("one-to-two", r"(?<![\w.])1(?![\w.])", "2"),
    ("zero-to-one", r"(?<![\w.])0(?![\w.])", "1"),
    ("double-newline-to-single", r'"\\n\\n"', '"\\n"'),
    ("space-to-empty", r'"\s"', '""'),
    ("empty-return", r"return [^;]+;", "return undefined as any;"),
]

SKIP = re.compile(r"^\s*(//|/\*|\*|import |export type |export interface |\}|\{|$)")


@dataclass
class Mutant:
    index: int
    operator: str
    file: str
    line: str
    mutated: str
    status: str = "pending"
    failing_tests: int = 0


def candidates(patch_text: str) -> list[tuple[int, str, str, str, str]]:
    """(patch line number, file, operator, original, mutated) for every applicable single change."""
    out = []
    current = ""
    for no, line in enumerate(patch_text.splitlines()):
        if line.startswith("+++ b/"):
            current = line[6:]
            continue
        if not line.startswith("+") or line.startswith("+++"):
            continue
        if not current.endswith((".ts", ".js", ".mjs")) or "/tests/" in current:
            continue
        body = line[1:]
        if SKIP.match(body):
            continue
        for name, pattern, repl in OPERATORS:
            for m in re.finditer(pattern, body):
                mutated = body[: m.start()] + re.sub(pattern, repl, m.group(0)) + body[m.end():]
                if mutated != body:
                    out.append((no, current, name, body, mutated))
    return out


def select(cands: list, limit: int) -> list:
    """Spread the picks over different lines first, then over operators; deterministic."""
    by_line: dict[int, list] = {}
    for c in cands:
        by_line.setdefault(c[0], []).append(c)
    lines = sorted(by_line)
    picked, used_ops = [], set()
    round_ = 0
    while len(picked) < limit and any(by_line.values()):
        for ln in lines:
            if len(picked) >= limit:
                break
            options = by_line[ln]
            if not options:
                continue
            fresh = [c for c in options if c[2] not in used_ops] or options
            choice = fresh[0] if round_ == 0 else options[0]
            options.remove(choice)
            picked.append(choice)
            used_ops.add(choice[2])
        round_ += 1
    return picked


def apply_mutation(patch_text: str, line_no: int, mutated: str) -> str:
    lines = patch_text.splitlines(keepends=True)
    ending = "\n" if lines[line_no].endswith("\n") else ""
    lines[line_no] = "+" + mutated + ending
    return "".join(lines)


def run_mutation(ws: Workspace, bp: Blueprint, fail_to_pass: list[str], limit: int, out_dir: Path) -> dict:
    out_dir.mkdir(parents=True, exist_ok=True)
    log = out_dir / "mutation.log"
    if log.exists():
        log.unlink()
    patch_text = bp.solution_patch.read_text()
    chosen = select(candidates(patch_text), limit)
    feature_files = sorted({dest for _, dest in bp.tests})
    targets = set(fail_to_pass)
    mutants: list[Mutant] = []
    for i, (line_no, file, op, original, mutated) in enumerate(chosen):
        m = Mutant(i, op, file, original.strip(), mutated.strip())
        mpatch = out_dir / f"mutant-{i:02d}.patch"
        mpatch.write_text(apply_mutation(patch_text, line_no, mutated))
        ws.reset()
        try:
            ws.apply_patch(mpatch)
        except RuntimeError:
            m.status = "invalid"
            mutants.append(m)
            continue
        ws.add_tests(bp.tests)
        report = out_dir / f"mutant-{i:02d}-report.json"
        try:
            ws.run_tests(report, files=feature_files, log=log)
            states = load_states(report)
            failing = [t for t in targets if states.get(t) != "passed"]
            m.failing_tests = len(failing)
            m.status = "killed" if failing else "survived"
        except RuntimeError:
            m.status = "killed"
            m.failing_tests = -1
        report.unlink(missing_ok=True)
        mutants.append(m)
    ws.reset()
    valid = [m for m in mutants if m.status != "invalid"]
    killed = sum(m.status == "killed" for m in valid)
    score = killed / len(valid) if valid else 0.0
    result = {"task": bp.id, "mutants": len(valid), "killed": killed, "score": round(score, 4),
              "survivors": [asdict(m) for m in valid if m.status == "survived"],
              "all": [asdict(m) for m in mutants]}
    (out_dir / "mutation.json").write_text(json.dumps(result, indent=2) + "\n")
    return result
