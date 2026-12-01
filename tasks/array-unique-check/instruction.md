# Add a uniqueness check for arrays

You are working in a checkout of `colinhacks/zod` (TypeScript) at commit `e8e206fa33ac5fe7ce20a2beb12d57b1cb3df653` (release `v4.5.4`), located at `/app`. Dependencies are installed. Build with `pnpm build && find packages/zod -path packages/zod/src -prune -o -path packages/zod/node_modules -prune -o -type f -name '*.js' -exec touch {} +` and run the tests with `pnpm exec vitest run`.

## Background

"No duplicates" is one of the most common rules people write by hand with `.refine()`: tag lists, selected ids, email recipients. A hand-written refine usually reports one vague issue for the whole array, compares objects by reference (so it never finds duplicates after parsing), and cannot say which item was the repeat. Add a built-in uniqueness check that does this properly.

## Requirements

### API

1. Zod Classic: `z.array(item).unique(params?)` returns a new array schema with the check added (same chaining style as `.min()`/`.max()`).
2. The check is also available on its own as `z.unique(params?)` in Zod Classic and in Zod Mini (`zod/mini`), for use with `.check(...)`, for example `zm.array(zm.string()).check(zm.unique())`.
3. `params` is either a string (the error message) or an object with:
   - `by?: (item) => unknown`: compare the value this function returns instead of the whole item. In Classic its parameter is typed as the array's output item type.
   - `message` / `error` and `abort`, as for other checks.

### Equality

Two compared values are duplicates when they are deeply equal:

- Primitives use SameValueZero: `NaN` equals `NaN`, `0` equals `-0`, and values of different types are never equal (`1` and `"1"` differ).
- Arrays are equal when they have the same length and their items are deeply equal in order.
- Plain objects (prototype `Object.prototype` or `null`) are equal when they have the same own enumerable keys, in any order, with deeply equal values.
- `Date` objects are equal when `getTime()` is equal.
- Any other object (class instances, `Map`, `Set`, functions) and symbols compare by identity.

The check runs on the parsed output, so transforms and defaults on the item schema apply before comparison.

### Issues

- The first occurrence of a value is never reported. Every later occurrence produces its own issue, so `[1, 2, 1, 1]` gives two issues.
- Each issue has `code: "custom"`, `path: [index of the repeat]` (prefixed by the array's own path when nested), `params: { reason: "duplicate", firstIndex: <index of the first occurrence> }`, and the duplicate item as `input` when input reporting is on.
- The default message is `"Duplicate item"`. A message or error map given in `params` replaces it.
- An array with no duplicates (including an empty array) passes and is returned unchanged.

### Other

- `z.compile()` must give the same answer as the runtime parser for schemas that use the check.
- The check does not change `z.toJSONSchema()` output.

## Non-goals

- No `uniqueItems` support in `z.toJSONSchema` or `z.fromJSONSchema`.
- No uniqueness for `Set` or `Map` schemas (they are unique by construction).

## Ground rules

- Change library source only. Existing tests and test configuration are restored before grading, so edits to them have no effect.
- Every existing test must keep passing, including the type checks and the compiled-parser run.
- Do not add dependencies and do not rely on network access.
