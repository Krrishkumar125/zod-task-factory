# Support dependentRequired in z.fromJSONSchema

You are working in a checkout of `colinhacks/zod` (TypeScript) at commit `e8e206fa33ac5fe7ce20a2beb12d57b1cb3df653` (release `v4.5.4`), located at `/app`. Dependencies are installed. Build with `pnpm build && find packages/zod -path packages/zod/src -prune -o -path packages/zod/node_modules -prune -o -type f -name '*.js' -exec touch {} +` and run the tests with `pnpm exec vitest run`.

## Background

`z.fromJSONSchema()` throws `"dependentSchemas and dependentRequired are not supported"` as soon as a schema uses `dependentRequired`. That keyword is common in real API schemas ("if `credit_card` is present, `billing_address` is required"), so whole OpenAPI documents fail to import because of one property rule. Implement `dependentRequired` (JSON Schema 2020-12, section 6.5.4). `dependentSchemas` stays unsupported.

## Requirements

### Accepted input

- `dependentRequired` must be an object whose values are arrays of strings. Anything else (an array, a string, a value that is not an array, an array that holds a non-string) makes `fromJSONSchema` throw an `Error` whose message contains `dependentRequired` and explains the expected shape (it must not say the keyword is unsupported).
- `dependentSchemas` must still throw, now with a message that names only `dependentSchemas` (it must not claim `dependentRequired` is unsupported).

### Validation

- The rule only applies when the data is a plain object (not `null`, not an array). Other values are validated by the rest of the schema as before; the keyword alone never rejects them.
- For each entry `property: [dep1, dep2, ...]`, if the data has `property` as an own property, then every listed dependency must also be an own property. A property that is present with the value `undefined` or `null` counts as present.
- Presence is judged on the input data, before defaults or transforms of the converted object schema fill anything in.
- Each missing dependency produces its own issue:
  - `code: "custom"`
  - `path: [dependency name]` (prefixed by the parent path when nested)
  - `message: 'Property "<dependency>" is required when "<property>" is present'`
  - `params: { keyword: "dependentRequired", property: "<property>", dependency: "<dependency>" }`
- Issues are reported in the order of the `dependentRequired` entries, then the order of each dependency list. Other issues from the object schema (wrong types, missing `required` properties) are still reported in the same parse. The issues are not aborting: when the imported schema is nested in another schema, the checks and refinements of the enclosing schema still run.
- Empty dependency lists are allowed and never fail.
- The keyword works at any depth (inside `properties`, `items`, `$defs` referenced by `$ref`) and next to `type`, `properties`, `required` and `additionalProperties`.

### Round trip

`z.toJSONSchema(z.fromJSONSchema(schema))` must include the original `dependentRequired` value unchanged on the same object.

## Non-goals

- `dependentSchemas`, `if`/`then`/`else`, `unevaluatedProperties` stay unsupported.
- No new Zod Classic API; this is only about importing JSON Schema.

## Ground rules

- Change library source only. Existing tests and test configuration are restored before grading, so edits to them have no effect.
- Every existing test must keep passing, including the type checks and the compiled-parser run.
- Do not add dependencies and do not rely on network access.
