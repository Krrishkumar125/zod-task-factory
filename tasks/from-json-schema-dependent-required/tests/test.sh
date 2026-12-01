#!/bin/bash
# Verifier for this task. Runs inside the task container after the agent (or the oracle) has finished.
set -uo pipefail

BASE_COMMIT="e8e206fa33ac5fe7ce20a2beb12d57b1cb3df653"
LOGS=/logs/verifier
mkdir -p "$LOGS"
cd /app

# 1. Put every existing test file and test config back to the base commit, so a solution cannot pass by editing tests.
#    One pathspec at a time: git refuses the whole checkout when any single pathspec matches nothing.
for spec in '*.test.ts' vitest.config.ts vitest.compile.config.ts vitest.root.mjs 'packages/*/vitest.config.ts' scripts/fail-on-console.ts scripts/enable-compile.ts; do
  git checkout -q "$BASE_COMMIT" -- "$spec" 2>>"$LOGS/restore.log" || echo "nothing to restore for $spec" >>"$LOGS/restore.log"
done
if ! git diff --quiet "$BASE_COMMIT" -- '*.test.ts' vitest.config.ts vitest.compile.config.ts vitest.root.mjs 'packages/*/vitest.config.ts' scripts/fail-on-console.ts scripts/enable-compile.ts; then
  echo "protected files still differ from the base commit" | tee -a "$LOGS/restore.log"
fi

# 2. Add the hidden feature tests at their repository paths.
cp -R /tests/feature/. /app/

# 3. Build (some existing tests read the built bundles) and run the whole suite with the grader's reporter.
(pnpm build && find packages/zod -path packages/zod/src -prune -o -path packages/zod/node_modules -prune -o -type f -name '*.js' -exec touch {} +) >"$LOGS/build.log" 2>&1 || echo "build failed (see build.log); running tests anyway"
TF_REPORT="$LOGS/report.json" pnpm exec vitest run --reporter=/tests/reporter.mjs >"$LOGS/tests.log" 2>&1
echo "test runner exit code: $?"

# 4. Grade with the official reward rule.
node /tests/grade.mjs "$LOGS/report.json" /tests/fail_to_pass.json /tests/pass_to_pass.json "$LOGS/reward.txt" "$LOGS/grade.json"
