# Case-insensitive matching for enums

You are working in a checkout of `colinhacks/zod` (TypeScript) at commit `e8e206fa33ac5fe7ce20a2beb12d57b1cb3df653` (release `v4.5.4`), located at `/app`. Dependencies are installed. Build with `pnpm build && find packages/zod -path packages/zod/src -prune -o -path packages/zod/node_modules -prune -o -type f -name '*.js' -exec touch {} +` and run the tests with `pnpm exec vitest run`.

## Background

Query strings, CSV imports and environment variables rarely respect letter case: users send `ADMIN`, `Admin` or `admin` for the same role. Today the only option is `z.preprocess` with `toLowerCase()`, which breaks members that are not lower case and hides the enum from tooling. Add a case-insensitive mode to `z.enum` that accepts any letter case and always outputs the member exactly as it was declared.

## Requirements

### API

1. Zod Classic `ZodEnum` gets a method `caseInsensitive()` that returns a new enum schema with the mode turned on. The original schema is not changed.
2. The mode is stored on the definition as `def.caseInsensitive === true` (core `$ZodEnumDef` gets an optional `caseInsensitive?: boolean`), so it survives cloning. `.extract()` and `.exclude()` on a case-insensitive enum return case-insensitive enums.
3. Types do not change: the output type is still the union of members.

### Matching

1. An input that is exactly a member is accepted as is (no change from today).
2. Otherwise, if the input is a string, it is compared with each string member using `String.prototype.toLowerCase()` on both sides. On a match the parsed value is the declared member, for example `z.enum(["admin", "Editor"]).caseInsensitive().parse("EDITOR")` returns `"Editor"`.
3. Non-string members (numeric native enums) only match exactly. Non-string inputs never match through case folding.
4. Anything else fails with the same `invalid_value` issue the enum reports today (same `values` list, same message).
5. If two string members differ only in letter case (for example `"a"` and `"A"`), calling `caseInsensitive()` throws an `Error` whose message contains both member names, because the match would be ambiguous.

### Integration

- Inside objects, arrays, unions and with `.optional()` / `.default()` the canonical member is what ends up in the output.
- `z.compile()` must give the same results as the runtime parser, including the canonical output value.
- `z.toJSONSchema(schema)` (output mode, the default) is unchanged: `{ type: "string", enum: [...] }`.
- `z.toJSONSchema(schema, { io: "input" })` for an enum whose members are all strings emits `{ type: "string", pattern: "..." }` with no `enum`. The pattern must match every letter-case variant of every member and nothing else: build it as `^(?:alt1|alt2|...)$` where each letter `c` that has distinct lower and upper forms becomes the class `[cC]` (lower first) and every other character is regex-escaped.
- Enums without `caseInsensitive()` behave exactly as before everywhere.

## Non-goals

- No locale-aware folding (Turkish dotless i and similar); `toLowerCase()` semantics only.
- No case-insensitive mode for `z.literal` or discriminated union keys.

## Ground rules

- Change library source only. Existing tests and test configuration are restored before grading, so edits to them have no effect.
- Every existing test must keep passing, including the type checks and the compiled-parser run.
- Do not add dependencies and do not rely on network access.
