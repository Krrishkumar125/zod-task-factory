# zod task factory

A pipeline that reads a pinned checkout of [colinhacks/zod](https://github.com/colinhacks/zod) and turns it into realistic feature development tasks in the [Harbor](https://pypi.org/project/harbor/) 0.25 format. Every task it ships has been proven three ways: the reference solution passes, the untouched repository fails, and deliberately broken versions of the solution are caught.

Built for Track 1 (Coding Task Factory) of the Innodata Hackathon 2026.

<!-- LIVE_DEMO_VIDEO: add the walkthrough link here once it is uploaded -->

## What you get

| Task | What the solver has to build | Area of zod |
|---|---|---|
| `semver-string-format` | `z.semver()` and `z.string().semver()` for SemVer 2.0.0, in Classic and Mini, with JSON Schema output and import | string formats |
| `array-unique-check` | `z.array(x).unique({ by })` with deep equality and one issue per repeated item | array checks, issue paths |
| `enum-case-insensitive` | `z.enum([...]).caseInsensitive()` that outputs the declared member, also in compiled parsers and JSON Schema input mode | parsing, compiler |
| `string-collapse-whitespace` | `z.string().collapseWhitespace({ preserveNewlines })` | transforms |
| `from-json-schema-dependent-required` | `dependentRequired` support in `z.fromJSONSchema`, which throws today | JSON Schema import |

All five start from zod `v4.5.4` (`e8e206fa33ac5fe7ce20a2beb12d57b1cb3df653`), where all 7847 existing tests pass. None of the features exists in that release or on zod's `main` branch as of 1 Dec 2026, and the pipeline checks that again on every run.

Current results (details in [docs/VALIDATION.md](docs/VALIDATION.md)):

| Task | Fail to pass | Pass to pass | nop | oracle | Mutants killed |
|---|---|---|---|---|---|
| `semver-string-format` | 106 | 7847 | 0.0 | 1.0 | 12 of 12 |
| `array-unique-check` | 63 | 7847 | 0.0 | 1.0 | 11 of 12 (the survivor is equivalent) |
| `enum-case-insensitive` | 48 | 7847 | 0.0 | 1.0 | 12 of 12 |
| `string-collapse-whitespace` | 51 | 7847 | 0.0 | 1.0 | 12 of 12 |
| `from-json-schema-dependent-required` | 36 | 7847 | 0.0 | 1.0 | 12 of 12 |

Largest pairwise similarity between tasks: 0.24 (gate 0.40), five categories, five subsystems. The design is explained in [docs/TECHNICAL.md](docs/TECHNICAL.md).

## Quick start for judges

You need Docker, Python 3.12 or newer (Harbor 0.25 requires it), Node 24 and git. The pipeline itself runs on Python 3.11; only the Harbor stage needs 3.12.

```bash
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev,harbor]"

# Validation matrix from the participant guide, on the shipped packages
make judge
```

`make judge` runs, for every folder in `tasks/`:

```bash
harbor run -p tasks/<task> -a nop    -k 1 -o jobs/<task>/nop    --no-delete -y   # expected reward 0.0
harbor run -p tasks/<task> -a oracle -k 1 -o jobs/<task>/oracle --no-delete -y   # expected reward 1.0
```

and then prints a table of rewards. The first build of the task image takes a few minutes; the five tasks share the same image layers after that.

## Running the whole factory

```bash
make test       # unit tests for the pipeline
make manifest   # shipped packages match tasks/MANIFEST.json
make all        # prepare, mine, build, harbor, mutate, vary, report
```

or one stage at a time:

| Command | What it does | Evidence it writes |
|---|---|---|
| `python -m taskfactory prepare` | Clones zod, checks out the base commit, verifies the hash, installs with the pinned pnpm, builds, runs the full suite | `validation/baseline/` |
| `python -m taskfactory mine` | Scans the source for gaps (missing string formats, JSON Schema keywords the importer rejects, methods arrays, enums and strings lack) | `validation/opportunities.json` |
| `python -m taskfactory build` | For each blueprint: novelty probe against the base and upstream `main`, then runs the feature tests before and after the reference patch and the whole suite after it, and writes the Harbor package | `tasks/<id>/`, `validation/tasks/<id>/native*` |
| `python -m taskfactory harbor` | The official nop and oracle runs in Docker | `validation/tasks/<id>/harbor*` |
| `python -m taskfactory mutate` | Mutation testing of every reference solution | `validation/tasks/<id>/mutation/` |
| `python -m taskfactory vary` | Pairwise similarity between tasks | `validation/variation.json` |
| `python -m taskfactory report` | One summary of every gate | `validation/summary.json` |

Every stage can be limited with `--only <task-id>`.

## How a task is put together

```
tasks/<id>/
  instruction.md            the requirement, the only file the solver sees
  task.toml                 repository, 40 character base_commit, licence, category, counts
  environment/Dockerfile    zod at the base commit, pinned image digest, dependencies installed and built
  solution/solve.sh         applies solution.patch
  solution/solution.patch   reference implementation
  tests/test.sh             restores existing tests, adds feature tests, builds, runs vitest, grades
  tests/feature/...         hidden feature tests at their repository paths
  tests/fail_to_pass.json   feature tests, measured to fail before and pass after
  tests/pass_to_pass.json   every existing test that passes before and after (about 7800)
  tests/grade.mjs           the reward rule from the guide
  tests/reporter.mjs        vitest reporter that records each test case
```

The grader follows the rule in the participant guide: any failing regression test gives 0.0, otherwise the reward is the share of feature tests that pass. A run that produces no report writes no reward, which Harbor records as null. Before grading, every existing test file and test config is restored from the base commit, so a solution cannot pass by editing tests.

## Adding a task

Create `blueprints/<id>/` with `blueprint.toml`, `spec.md`, `solution.patch` and one or more feature test files, then run `python -m taskfactory build --only <id>`. The pipeline decides whether it ships: it rejects blueprints whose feature already exists, whose tests do not fail on the base commit, whose solution breaks any existing test, or that are too close to another task. Every rejection is logged in `validation/failures.jsonl`.

## Layout

```
taskfactory/   the pipeline (Python, standard library only)
blueprints/    inputs for the five tasks
tasks/         generated Harbor packages and MANIFEST.json with their hashes
validation/    logs, rewards, mutation results, variation matrix, summary
docs/          technical explanation and validation report
tests/         unit tests for the pipeline
```

## Licence

MIT. The generated tasks run against zod, which is also MIT licensed.
