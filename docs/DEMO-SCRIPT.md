# Walkthrough video script

Target length: 4 to 5 minutes. Screen recording of a terminal and an editor, voice over.

## 1. The problem (30 seconds)

Training and evaluating coding agents needs tasks that look like real feature work, run the same way every time, and prove that the tests really measure the feature. Writing them by hand is slow and easy to get wrong.

Show the five rows of the task table in the README.

## 2. One task, end to end (60 seconds)

Open `tasks/enum-case-insensitive/`.

* `instruction.md`: the requirement in plain words, no hints about where the code goes.
* `task.toml`: the 40 character base commit of zod v4.5.4.
* `tests/feature/...`: the hidden tests, and `tests/fail_to_pass.json` with the 48 ids that were measured to flip.
* `tests/test.sh`: restores the original tests, adds the feature tests, builds, runs vitest, grades.

## 3. Proof it works (90 seconds)

Run `make judge` (or show a recorded run) and the table it prints: nop gets 0.0 on every task, oracle gets 1.0 on every task.

Open `validation/summary.json` and point at fail to pass, pass to pass (7847 existing tests), mutation score and the accepted flag.

## 4. Proof the tests are strong (60 seconds)

Open `validation/tasks/<id>/mutation/mutation.json`. Explain: the factory breaks the reference solution on purpose (flipped comparisons, removed branches, wrong defaults) and checks that the hidden tests catch it. Show one killed mutant and, if present, a survivor and why it is harmless.

## 5. Variation and honesty (45 seconds)

Open `validation/variation.json`: five different subsystems, low pairwise similarity.

Open `validation/failures.jsonl`: the factory also rejects tasks. Show the novelty false positive on `array-unique-check` and how it was fixed, and the build freshness issue in the treeshake test.

## 6. Close (15 seconds)

Everything runs offline in Docker from one pinned image, with free tools only. Repository link and how to run it are in the README.
