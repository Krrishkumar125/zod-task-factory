# Add a SemVer 2.0.0 string format

You are working in a checkout of `colinhacks/zod` (TypeScript) at commit `e8e206fa33ac5fe7ce20a2beb12d57b1cb3df653` (release `v4.5.4`), located at `/app`. Dependencies are installed. Build with `pnpm build && find packages/zod -path packages/zod/src -prune -o -path packages/zod/node_modules -prune -o -type f -name '*.js' -exec touch {} +` and run the tests with `pnpm exec vitest run`.

## Background

Package manifests, plugin systems and release tooling all pass version strings around. Zod has formats for UUIDs, ULIDs, IP addresses and more, but nothing for Semantic Versioning, so every project writes its own regex, and most of those regexes accept `01.2.3` or reject build metadata. Add a first-class `semver` string format that follows the SemVer 2.0.0 grammar exactly.

## Requirements

### API

1. `z.semver(params?)` in Zod Classic (`zod` / `zod/v4`) returns a string schema that accepts only valid SemVer 2.0.0 versions. Export its class as `ZodSemVer`.
2. `z.string().semver(params?)` adds the same check to an existing string schema.
3. Zod Mini (`zod/mini`) exports `semver(params?)` with the same behaviour.
4. `params` works like every other string format: a string is the error message, or an object with `message`/`error` and `abort`.

### What is valid

Follow the SemVer 2.0.0 specification (https://semver.org), with no leading `v` and no surrounding whitespace:

- `MAJOR.MINOR.PATCH`, each a non-negative integer with no leading zeros (`0` is fine, `01` is not).
- Optional pre-release after `-`: dot-separated identifiers of `[0-9A-Za-z-]`, none empty; numeric identifiers must not have leading zeros (`alpha.01` is invalid, `alpha.0a` is valid because it is not numeric).
- Optional build metadata after `+`: dot-separated non-empty identifiers of `[0-9A-Za-z-]`; leading zeros are allowed here.
- Pre-release comes before build metadata when both are present.

Examples that must pass: `0.0.0`, `1.2.3`, `10.20.30`, `1.0.0-alpha`, `1.0.0-alpha.1`, `1.0.0-0.3.7`, `1.0.0-x.7.z.92`, `1.0.0-alpha+001`, `1.0.0+20130313144700`, `1.0.0-beta+exp.sha.5114f85`, `1.0.0+21AF26D3----117B344092BD`, `2.0.0-rc.1+build.123`.
Examples that must fail: `1`, `1.2`, `1.2.3.4`, `01.2.3`, `1.02.3`, `1.2.03`, `v1.2.3`, ` 1.2.3`, `1.2.3-`, `1.2.3+`, `1.2.3-alpha..1`, `1.2.3-01`, `1.2.3-alpha_beta`, `1.2.3+build..1`, `-1.2.3`, `1.2.3 `, and any non-string input.

### Errors

A failed check reports one issue with `code: "invalid_format"`, `format: "semver"`, `origin: "string"` and an empty `path`, like the other string formats. A custom message from `params` replaces the default message.

### JSON Schema

- `z.toJSONSchema(z.semver())` produces `{ "type": "string", "format": "semver", "pattern": <source of the regex> }`. The pattern must accept and reject exactly the same strings as the schema.
- `z.fromJSONSchema({ type: "string", format: "semver" })` returns a schema that enforces the SemVer check.

### Compiled parsers

`z.compile()` must give the same answer as the runtime parser for semver schemas.

## Non-goals

- No version comparison or range syntax (`^1.2.0`, `>=1.0.0`).
- No leniency options such as an optional `v` prefix.
- No new locale strings are required.

## Ground rules

- Change library source only. Existing tests and test configuration are restored before grading, so edits to them have no effect.
- Every existing test must keep passing, including the type checks and the compiled-parser run.
- Do not add dependencies and do not rely on network access.
