# Technical explanation

## 1. Goal and reading of the brief

Track 1 asks for a factory, not five hand-made tasks: something that reads one of three allowed repositories at a real commit and keeps producing feature development tasks that a coding system can be graded on. Every task has to prove itself in Harbor: the untouched repository scores 0.0 (`nop`) and the reference solution scores 1.0 (`oracle`), inside Docker, with no network or credentials at test time. The five tasks have to differ in behaviour, not wording.

We chose `colinhacks/zod` because it has a large, strict test suite (7847 tests including type checks and a second pass with compiled parsers), which makes regressions very hard to hide, and because schema validation has many independent feature areas, which makes real variation possible.

## 2. Base commit

`v4.5.4`, `e8e206fa33ac5fe7ce20a2beb12d57b1cb3df653`, released 29 Aug 2026.

- It is the newest release whose `packageManager` field is pnpm (`pnpm@10.12.1`). From `v4.6.0` zod moved to the Nub package manager, which pnpm refuses to run, and the guide's development commands are `pnpm install && pnpm build`.
- At this commit `pnpm install --frozen-lockfile`, `pnpm build` and the full vitest run all succeed: 7847 of 7847 tests pass (`validation/baseline/baseline-summary.json`).

## 3. Pipeline

```
 prepare -> mine -> author -> build (novelty, native, assemble) -> harbor -> mutate -> vary -> report
```

| Stage | Module | What it does | Gate |
|---|---|---|---|
| prepare | `workspace.py`, `native.baseline` | clone, check out and verify the 40 character commit, install with the pinned pnpm, build, full test run | every test passes at base |
| mine | `mine.py` | reads the real source: string format union, the importer's "not supported" errors, method lists of `ZodArray`, `ZodEnum`, the overwrite transforms; keeps file and line as evidence | none (input for authors) |
| author | `authors/catalog.py`, `authors/llm.py` | produces blueprints: requirement, reference patch, feature tests | blueprint schema check |
| novelty | `novelty.py` | regex probes for the new code must find nothing at base or on upstream `main`; gap markers (for example the importer's error text) must still be there | feature is new |
| native | `native.py` | feature tests on the untouched repo, then the patch, a build and the whole suite | feature tests fail before and pass after; no existing test breaks; no errors outside tests |
| assemble | `assemble.py` | writes the Harbor package; lists come from the measured runs, never typed by hand | package hash recorded in `tasks/MANIFEST.json` |
| harbor | `harbor_runner.py` | the two commands from the guide | nop 0.0, oracle 1.0 |
| mutate | `mutate.py` | one-line mutants of the reference patch, feature tests rerun | kill score at least 0.85 |
| vary | `variation.py` | pairwise similarity | at most 0.40, all categories distinct |
| report | `pipeline.summary` | one JSON with every gate | |

Everything is standard library Python; Harbor and Docker are only needed for the harbor stage.

### Test identity

Vitest runs zod's tests three times: runtime, type check, and again with compiled parsers (`compile-mode`). Its JSON reporter does not say which run a result came from, and 2700 test names repeat across runs. `templates/reporter.mjs` records project, run kind, file and full name for each test case, and both graders (`grade.mjs` in the container, `testreport.py` on the host) turn that into the same id, `project|kind|file::name`, with `#n` added for names that repeat inside one file.

### fail_to_pass and pass_to_pass

- `fail_to_pass`: test ids from the feature files that fail on the untouched commit and pass after the reference patch. Feature tests that already pass on the untouched commit are dropped and listed as non-discriminating in `validation/tasks/<id>/native.json`. For example the type check entries of the `dependentRequired` tests pass at base, because that task adds no new types.
- `pass_to_pass`: every existing test id that passes at base and after the patch, about 7800 per task. A test that passes at base but fails after the patch rejects the task, unless the blueprint lists it under `supersedes` with a reason (none of the five needed that).

### Grading inside the container (`tests/test.sh`)

1. `git checkout <base> -- '*.test.ts' <vitest configs> <test setup scripts>` puts every existing test back, so editing tests cannot help.
2. Feature tests are copied to their repository paths.
3. `pnpm build`, then the output timestamps are refreshed, because two existing test files check the built bundles and reject a build older than any file under `src` (the build tool leaves unchanged outputs untouched).
4. `pnpm exec vitest run --reporter=/tests/reporter.mjs`.
5. `grade.mjs`: any failing pass_to_pass test, or any error vitest reports outside a test (such as a type error in library source), gives 0.0; otherwise the share of passing fail_to_pass tests. No report means a crash, and no reward is written (Harbor shows null).

Nothing in steps 1 to 5 uses the network; dependencies are installed when the image is built, and `task.toml` sets the verifier to `no-network` so Harbor enforces it.

### Sandbox settings

- The agent runs as the unprivileged `node` user, who owns `/app`. The verifier runs as root, so it can restore protected files whatever the agent did.
- The verifier shares the agent's container (`environment_mode = "shared"`), because grading needs the agent's working tree and its build. Tampering is handled by step 1 (protected files restored from the base commit) and by the hidden tests, which the agent never sees. `harbor lint` passes every other rule, including `root-agent`; CI runs it with only `shared-verifier` ignored.

## 4. Task variation strategy

Variation is planned at the level of behaviour, then measured.

| Task | Category | What changes in zod | Kind of reasoning the solver needs |
|---|---|---|---|
| semver-string-format | string-format | a new format class in core, Classic and Mini, compiler pattern list, JSON Schema import | follow an existing pattern across eight files; write a correct grammar regex |
| array-unique-check | collection-check | a new check type with its own issue shape and deep equality | design an equality relation with edge cases (NaN, -0, key order, Dates, identity) |
| enum-case-insensitive | parse-semantics | parsing returns a different value than the input, in the runtime and in generated code, plus JSON Schema input mode | keep two execution paths consistent; refuse ambiguous definitions |
| string-collapse-whitespace | output-transform | a new overwrite transform with an option | precise text rules; ordering with other checks |
| from-json-schema-dependent-required | interop-import | an importer that threw now accepts and enforces a keyword, and round trips it | read a spec section; judge presence on input, not on parsed output |

`validation/variation.json` compares every pair on touched files, public API, library calls made by the tests and category. The highest pair similarity is reported in `docs/VALIDATION.md`.

## 5. Mutation testing

For each task the mutator lists every applicable one-line change on the added lines of the reference patch (flip `===`, swap `&&` and `||`, drop a negation, change 0 or 1, `toLowerCase` to `toUpperCase`, drop `.trim()`, turn `continue` into `break`, replace a return value) and picks up to 12, spread over different lines first. Each mutant is applied to a clean checkout and the feature tests are run. Surviving mutants are listed with the line and the operator so a reviewer can tell an equivalent mutant from a gap in the tests.

## 6. Assumptions

- Judges run Linux containers with Docker and can reach GitHub and the npm registry while building the image. The image fetches only the single base commit.
- The `node:24-bookworm-slim` image is pinned by digest; zod's `.nvmrc` asks for Node 24.
- The agent phase keeps network access so that real coding agents can reach their own services; the verifier phase has none.
- Upstream novelty is checked against zod `main` as fetched at build time; the commit hash is stored in `novelty.json`.

## 7. Reused components

- Harbor 0.25 task format and CLI (task layout, `nop` and `oracle` agents, reward file convention).
- zod's own test suite, build and vitest configuration, unmodified.
- The SemVer 2.0.0 regular expression recommended on semver.org.
- Vitest's reporter interface for per test results.

## 8. Blueprint sources and model choices

Blueprints are the creative input of the factory: a requirement document, a reference patch and feature tests. Everything after that is automatic, and a blueprint ships only if it passes every gate.

- `catalog` (default): versioned folders in `blueprints/`. The five shipped tasks use it.
- `llm`: drafts a blueprint for a mined opportunity from any OpenAI-compatible chat endpoint (configured only through `TF_LLM_BASE_URL`, `TF_LLM_MODEL`, `TF_LLM_API_KEY`; no keys in files). Drafts go through the same gates. It is covered by unit tests against a local stub server; the shipped tasks were not produced by it.

### Tools and models used to build this project

<!-- KRRISH: declare every coding tool and model used, in your own words, as the participant guide requires. -->
_To be completed by the author before submission._

## 9. Manual fixes and failure cases

Everything that did not pass a gate on the way is in `validation/failures.jsonl`, with the reasoning in `docs/VALIDATION.md` under "Failure cases".
