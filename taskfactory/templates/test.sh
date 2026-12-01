#!/bin/bash
# Verifier for this task. Runs inside the task container after the agent (or the oracle) has finished.
set -uo pipefail

BASE_COMMIT="${base_commit}"
LOGS=/logs/verifier
mkdir -p "$$LOGS"
cd /app

# 1. Put every existing test file and test config back to the base commit, so a solution cannot pass by editing tests.
git checkout -q "$$BASE_COMMIT" -- ${protected_pathspecs} 2>>"$$LOGS/restore.log" || echo "restore warning (see restore.log)"

# 2. Add the hidden feature tests at their repository paths.
cp -R /tests/feature/. /app/

# 3. Build (some existing tests read the built bundles) and run the whole suite with the grader's reporter.
(${build_command}) >"$$LOGS/build.log" 2>&1 || echo "build failed (see build.log); running tests anyway"
TF_REPORT="$$LOGS/report.json" ${test_command} --reporter=/tests/reporter.mjs >"$$LOGS/tests.log" 2>&1
echo "test runner exit code: $$?"

# 4. Grade with the official reward rule.
node /tests/grade.mjs "$$LOGS/report.json" /tests/fail_to_pass.json /tests/pass_to_pass.json "$$LOGS/reward.txt" "$$LOGS/grade.json"
