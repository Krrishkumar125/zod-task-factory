// Vitest reporter used by the grader. It writes one record per test case with the project name,
// whether it came from the runtime run or the type check run, the file, the full test name and the state.
import { writeFileSync } from "node:fs";
import { relative } from "node:path";

export default class TaskFactoryReporter {
  onInit(vitest) {
    this.root = vitest.config.root;
  }

  onTestRunEnd(testModules, unhandledErrors) {
    const records = [];
    const modules = [];
    for (const mod of testModules) {
      const file = relative(this.root, mod.moduleId).split("\\").join("/");
      const project = mod.project.name || "default";
      const kind = mod.task?.meta?.typecheck ? "typecheck" : "runtime";
      modules.push({ project, kind, file, state: mod.state() });
      for (const test of mod.children.allTests()) {
        const result = test.result();
        records.push({
          project,
          kind,
          file,
          name: test.fullName,
          state: result.state,
          errors: (result.errors ?? []).map((e) => String(e?.message ?? e).slice(0, 400)),
        });
      }
    }
    const out = process.env.TF_REPORT ?? "tf-report.json";
    writeFileSync(
      out,
      JSON.stringify({
        records,
        modules,
        unhandled: (unhandledErrors ?? []).map((e) => String(e?.message ?? e).slice(0, 400)),
      })
    );
  }
}
