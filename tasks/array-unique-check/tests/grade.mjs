// Grader for one task. Usage: node grade.mjs <report.json> <fail_to_pass.json> <pass_to_pass.json> <reward.txt> <details.json>
// Reward rule from the participant guide: if any regression test fails the reward is 0; otherwise it is
// the share of feature tests that pass (1 when all pass). A missing report means the run crashed, so no
// reward is written and Harbor records a null reward.
import { existsSync, readFileSync, writeFileSync } from "node:fs";

export function testIds(records) {
  const seen = new Map();
  const states = new Map();
  for (const r of records) {
    const base = `${r.project}|${r.kind}|${r.file}::${r.name}`;
    const n = (seen.get(base) ?? 0) + 1;
    seen.set(base, n);
    states.set(n === 1 ? base : `${base}#${n}`, r.state);
  }
  return states;
}

export function grade(states, failToPass, passToPass, unhandled = []) {
  // Errors outside any test (for example a type error in library source) fail the run as a whole,
  // so they count as a broken regression.
  const regressions = passToPass.filter((id) => states.get(id) !== "passed");
  if (unhandled.length > 0) regressions.push(`unhandled errors: ${unhandled.length}`);
  const featurePassed = failToPass.filter((id) => states.get(id) === "passed");
  const featureFailed = failToPass.filter((id) => states.get(id) !== "passed");
  let reward;
  if (regressions.length > 0) reward = 0;
  else if (failToPass.length === 0) reward = 0;
  else reward = featurePassed.length / failToPass.length;
  return { reward, regressions, featurePassed, featureFailed };
}

function main(argv) {
  const [reportPath, f2pPath, p2pPath, rewardPath, detailsPath] = argv;
  if (!existsSync(reportPath)) {
    console.error(`grade: no test report at ${reportPath}; the test run did not finish`);
    process.exit(2);
  }
  const report = JSON.parse(readFileSync(reportPath, "utf8"));
  const failToPass = JSON.parse(readFileSync(f2pPath, "utf8"));
  const passToPass = JSON.parse(readFileSync(p2pPath, "utf8"));
  const result = grade(testIds(report.records), failToPass, passToPass, report.unhandled ?? []);
  const reward = Math.round(result.reward * 10000) / 10000;
  writeFileSync(rewardPath, `${reward}\n`);
  writeFileSync(
    detailsPath,
    JSON.stringify(
      {
        reward,
        feature_total: failToPass.length,
        feature_passed: result.featurePassed.length,
        feature_failed: result.featureFailed.slice(0, 200),
        regression_total: passToPass.length,
        regression_failed: result.regressions.slice(0, 200),
        regression_failed_count: result.regressions.length,
        unhandled_errors: report.unhandled ?? [],
      },
      null,
      2
    )
  );
  console.log(
    `reward=${reward} feature ${result.featurePassed.length}/${failToPass.length} regressions failed ${result.regressions.length}/${passToPass.length}`
  );
}

if (import.meta.url === `file://${process.argv[1]}`) main(process.argv.slice(2));
