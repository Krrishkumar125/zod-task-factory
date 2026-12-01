# Add a collapseWhitespace string transform

You are working in a checkout of `colinhacks/zod` (TypeScript) at commit `e8e206fa33ac5fe7ce20a2beb12d57b1cb3df653` (release `v4.5.4`), located at `/app`. Dependencies are installed. Build with `pnpm build && find packages/zod -path packages/zod/src -prune -o -path packages/zod/node_modules -prune -o -type f -name '*.js' -exec touch {} +` and run the tests with `pnpm exec vitest run`.

## Background

Names, titles and search queries pasted from documents arrive with double spaces, tabs and stray line breaks. `.trim()` only fixes the ends. Add a `collapseWhitespace` transform that normalises the inside of the string too, with an option that keeps paragraph structure for multi-line text.

## Requirements

### API

1. Zod Classic: `z.string().collapseWhitespace(params?)` returns a new string schema with the transform added, like `.trim()`.
2. A standalone check `collapseWhitespace(params?)` is exported from Zod Classic (`z.collapseWhitespace`) and Zod Mini (`zod/mini`), for use with `.check(...)`.
3. `params` is optional: `{ preserveNewlines?: boolean }`, default `false`.

### Behaviour

"Whitespace" means what the JavaScript regex class `\s` matches (spaces, tabs, line breaks, no-break space and the other Unicode spaces).

- Default mode: remove leading and trailing whitespace, then replace every remaining run of one or more whitespace characters with a single space `" "`.
- `preserveNewlines: true`:
  1. Remove leading and trailing whitespace.
  2. Normalise line endings: `\r\n` and lone `\r` become `\n`.
  3. Replace every run of whitespace with: `" "` if the run has no `\n`; `"\n"` if it has exactly one `\n`; `"\n\n"` if it has two or more. Other whitespace inside a run (spaces, tabs) is dropped.
- It is an overwrite transform, like `.trim()`: the output type stays `string`, and checks added after it (for example `.min()`, `.regex()`) see the collapsed value. Checks added before it see the raw value.
- A string with only whitespace becomes `""`.

Examples:

| Input | Default | `preserveNewlines: true` |
|---|---|---|
| `"  a \t\n b   c "` | `"a b c"` | `"a\nb c"` |
| `"one  two \r\n three\n\n\n  four  "` | `"one two three four"` | `"one two\nthree\n\nfour"` |
| `"a\u00a0\u00a0b"` | `"a b"` | `"a b"` |
| `" \n\t "` | `""` | `""` |

### Other

- `z.compile()` must give the same output as the runtime parser.
- `z.toJSONSchema()` output does not change.

## Non-goals

- No removal of zero-width characters (they are not matched by `\s`).
- No Unicode normalisation; use `.normalize()` for that.

## Ground rules

- Change library source only. Existing tests and test configuration are restored before grading, so edits to them have no effect.
- Every existing test must keep passing, including the type checks and the compiled-parser run.
- Do not add dependencies and do not rely on network access.
