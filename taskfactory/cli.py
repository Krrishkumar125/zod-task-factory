"""Command line entry point: `python -m taskfactory <stage>`."""

from __future__ import annotations

import argparse
import json
import sys

from .config import load_config
from .pipeline import Factory


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="taskfactory", description=__doc__)
    parser.add_argument("--config", default="factory.toml")
    sub = parser.add_subparsers(dest="stage", required=True)
    for name, help_text in [
        ("prepare", "clone the repository, pin the base commit, install, run the baseline suite"),
        ("mine", "scan the repository and list feature opportunities"),
        ("build", "novelty probe, native validation and package assembly for each blueprint"),
        ("harbor", "run the official nop and oracle validation with Harbor in Docker"),
        ("mutate", "mutation testing of every reference solution"),
        ("vary", "pairwise variation scores between tasks"),
        ("report", "write validation/summary.json"),
        ("all", "every stage in order"),
    ]:
        p = sub.add_parser(name, help=help_text)
        if name in {"build", "harbor", "mutate", "all"}:
            p.add_argument("--only", nargs="*", help="limit to these blueprint ids")
    args = parser.parse_args(argv)

    factory = Factory(load_config(args.config))
    only = getattr(args, "only", None) or None
    stages = {
        "prepare": lambda: factory.prepare(),
        "mine": lambda: factory.mine(),
        "build": lambda: factory.build(only),
        "harbor": lambda: factory.harbor(only),
        "mutate": lambda: factory.mutate(only),
        "vary": lambda: factory.vary(),
        "report": lambda: factory.summary(),
    }
    order = ["prepare", "mine", "build", "harbor", "mutate", "vary", "report"] if args.stage == "all" else [args.stage]
    for stage in order:
        print(f"== {stage}", file=sys.stderr)
        result = stages[stage]()
        print(json.dumps(result, indent=2, default=str)[:4000])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
