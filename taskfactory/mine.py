"""Static scan of the repository that lists feature opportunities with evidence.

The scan reads the real source at the base commit: which string formats exist, which JSON Schema
keywords the importer rejects, which methods arrays, enums and strings already have. An idea bank
(common requests in schema validation libraries) is then filtered against what exists, so only
missing features become opportunities. Each opportunity keeps the file and line that prove the gap.
"""

from __future__ import annotations

import json
import re
from dataclasses import asdict, dataclass
from pathlib import Path

IDEA_BANK = {
    "string-format": ["semver", "slug", "hex_color", "isbn", "port", "cron", "mime_type"],
    "array-check": ["unique", "sorted", "contains"],
    "enum-option": ["caseInsensitive", "aliases"],
    "string-transform": ["collapseWhitespace", "truncate", "stripControlChars"],
}


@dataclass
class Opportunity:
    id: str
    kind: str
    name: str
    evidence: str
    note: str


def _line_of(text: str, needle: str) -> int:
    idx = text.find(needle)
    return text.count("\n", 0, idx) + 1 if idx >= 0 else 0


def scan(clone: Path) -> list[Opportunity]:
    src = clone / "packages" / "zod" / "src" / "v4"
    checks = (src / "core" / "checks.ts").read_text()
    classic = (src / "classic" / "schemas.ts").read_text()
    fromjs = (src / "classic" / "from-json-schema.ts").read_text()
    api = (src / "core" / "api.ts").read_text()
    opps: list[Opportunity] = []

    union = re.search(r"export type \$ZodStringFormats =([^;]+);", checks)
    formats = set(re.findall(r'"([a-z0-9_]+)"', union.group(1))) if union else set()
    line = _line_of(checks, "export type $ZodStringFormats")
    for name in IDEA_BANK["string-format"]:
        if name not in formats and f"_{name}(" not in api:
            opps.append(Opportunity(f"string-format:{name}", "string-format", name,
                                    f"packages/zod/src/v4/core/checks.ts:{line}",
                                    f"{len(formats)} formats exist; {name} is not one of them"))

    for m in re.finditer(r'throw new Error\("([A-Za-z/() ,-]+?) (?:is|are) not supported', fromjs):
        for kw in re.findall(r"[a-zA-Z]+", m.group(1)):
            if kw in {"and", "Conditional", "schemas", "if", "then", "else", "in", "Zod", "not"}:
                continue
            opps.append(Opportunity(f"json-schema-import:{kw}", "json-schema-import", kw,
                                    f"packages/zod/src/v4/classic/from-json-schema.ts:{_line_of(fromjs, m.group(0))}",
                                    f"fromJSONSchema throws for {kw}"))

    array_iface = re.search(r"export interface ZodArray<[\s\S]+?\n}\n", classic)
    array_methods = set(re.findall(r"\n  (\w+)\(", array_iface.group(0))) if array_iface else set()
    for name in IDEA_BANK["array-check"]:
        if name not in array_methods:
            opps.append(Opportunity(f"array-check:{name}", "array-check", name,
                                    f"packages/zod/src/v4/classic/schemas.ts:{_line_of(classic, 'export interface ZodArray<')}",
                                    f"ZodArray has {sorted(array_methods)}"))

    enum_iface = re.search(r"export interface ZodEnum<[\s\S]+?\n}\n", classic)
    enum_methods = set(re.findall(r"\n  (\w+)<?[^\n]*\(", enum_iface.group(0))) if enum_iface else set()
    for name in IDEA_BANK["enum-option"]:
        if name not in enum_methods:
            opps.append(Opportunity(f"enum-option:{name}", "enum-option", name,
                                    f"packages/zod/src/v4/classic/schemas.ts:{_line_of(classic, 'export interface ZodEnum<')}",
                                    f"ZodEnum has {sorted(enum_methods)}"))

    transforms = set(re.findall(r"export function _(\w+)\(\)[^{]*\{\n  return _overwrite", api))
    transforms |= set(re.findall(r"export function _(\w+)\([^)]*\): checks\.\$ZodCheckOverwrite", api))
    for name in IDEA_BANK["string-transform"]:
        if name not in transforms:
            opps.append(Opportunity(f"string-transform:{name}", "string-transform", name,
                                    f"packages/zod/src/v4/core/api.ts:{_line_of(api, 'export function _trim')}",
                                    f"existing overwrite transforms: {sorted(transforms)}"))
    return opps


def write(opps: list[Opportunity], out: Path) -> None:
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps([asdict(o) for o in opps], indent=2) + "\n")
