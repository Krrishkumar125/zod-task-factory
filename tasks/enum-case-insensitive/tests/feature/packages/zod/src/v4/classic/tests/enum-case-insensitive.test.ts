import { expect, expectTypeOf, test } from "vitest";
import * as z from "zod/v4";

const Role = z.enum(["admin", "Editor", "viewer"]);

test("caseInsensitive() accepts any letter case and outputs the declared member", () => {
  const schema = Role.caseInsensitive();
  expect(schema.parse("ADMIN")).toBe("admin");
  expect(schema.parse("aDmIn")).toBe("admin");
  expect(schema.parse("editor")).toBe("Editor");
  expect(schema.parse("EDITOR")).toBe("Editor");
  expect(schema.parse("Viewer")).toBe("viewer");
});

test("exact members still pass unchanged", () => {
  const schema = Role.caseInsensitive();
  expect(schema.parse("admin")).toBe("admin");
  expect(schema.parse("Editor")).toBe("Editor");
});

test("the original enum is not changed", () => {
  Role.caseInsensitive();
  expect(Role.safeParse("ADMIN").success).toBe(false);
  expect(Role.parse("admin")).toBe("admin");
});

test("the mode is stored on the definition", () => {
  expect(Role.caseInsensitive()._zod.def.caseInsensitive).toBe(true);
  expect(Role._zod.def.caseInsensitive).not.toBe(true);
});

test("types are unchanged", () => {
  const schema = Role.caseInsensitive();
  expectTypeOf<z.output<typeof schema>>().toEqualTypeOf<"admin" | "Editor" | "viewer">();
  expectTypeOf(schema).toEqualTypeOf<typeof Role>();
});

test("non-members fail with the usual invalid_value issue", () => {
  const schema = Role.caseInsensitive();
  const plain = Role.safeParse("owner");
  const result = schema.safeParse("owner");
  expect(result.success).toBe(false);
  expect(result.error!.issues).toEqual(plain.error!.issues);
  expect(result.error!.issues[0]).toMatchObject({ code: "invalid_value", values: ["admin", "Editor", "viewer"] });
});

test("partial and padded strings do not match", () => {
  const schema = Role.caseInsensitive();
  for (const value of ["adm", "admins", " admin", "admin ", "", "ADMIN\n"]) {
    expect(schema.safeParse(value).success).toBe(false);
  }
});

test("non-string inputs never match through folding", () => {
  const schema = Role.caseInsensitive();
  for (const value of [1, null, undefined, {}, ["admin"], true]) {
    expect(schema.safeParse(value).success).toBe(false);
  }
});

test("numeric native enum members only match exactly", () => {
  enum Level {
    Low = 1,
    High = "HIGH",
  }
  const schema = z.enum(Level).caseInsensitive();
  expect(schema.parse(1)).toBe(1);
  expect(schema.parse("high")).toBe("HIGH");
  expect(schema.safeParse("1").success).toBe(false);
});

test("members that differ only in case are rejected when the mode is turned on", () => {
  expect(() => z.enum(["a", "A"]).caseInsensitive()).toThrow(Error);
  expect(() => z.enum(["Red", "green", "RED"]).caseInsensitive()).toThrow(/Red[\s\S]*RED|RED[\s\S]*Red/);
  expect(() => z.enum(["a", "A"])).not.toThrow();
});

test("extract and exclude keep the mode", () => {
  const schema = Role.caseInsensitive();
  expect(schema.extract(["admin"]).parse("ADMIN")).toBe("admin");
  expect(schema.exclude(["admin"]).parse("VIEWER")).toBe("viewer");
  expect(schema.exclude(["admin"]).safeParse("ADMIN").success).toBe(false);
});

test("canonical values flow through objects, arrays, optional and default", () => {
  const schema = z.object({
    role: Role.caseInsensitive(),
    extra: z.array(Role.caseInsensitive()),
    maybe: Role.caseInsensitive().optional(),
    fallback: Role.caseInsensitive().default("viewer"),
  });
  expect(schema.parse({ role: "EDITOR", extra: ["ADMIN", "viewer"], maybe: "Viewer" })).toEqual({
    role: "Editor",
    extra: ["admin", "viewer"],
    maybe: "viewer",
    fallback: "viewer",
  });
});

test("works as a union option", () => {
  const schema = z.union([Role.caseInsensitive(), z.number()]);
  expect(schema.parse("ADMIN")).toBe("admin");
  expect(schema.parse(3)).toBe(3);
});

test("compiled parser gives the same results, including the canonical value", () => {
  const schema = z.object({ role: Role.caseInsensitive(), list: z.array(Role.caseInsensitive()) });
  const fast = z.compile(schema);
  const inputs = [
    { role: "ADMIN", list: ["editor"] },
    { role: "admin", list: [] },
    { role: "nobody", list: [] },
    { role: "Editor", list: ["VIEWER", "x"] },
    { role: 5, list: [] },
  ];
  for (const input of inputs) {
    expect(fast.safeParse(input)).toEqual(schema.safeParse(input));
  }
  expect(fast.parse({ role: "EDITOR", list: ["ADMIN"] })).toEqual({ role: "Editor", list: ["admin"] });
});

test("toJSONSchema output mode keeps the enum", () => {
  const json = z.toJSONSchema(Role.caseInsensitive()) as Record<string, unknown>;
  expect(json.type).toBe("string");
  expect(json.enum).toEqual(["admin", "Editor", "viewer"]);
});

test("toJSONSchema input mode emits a case-insensitive pattern", () => {
  const json = z.toJSONSchema(z.enum(["a.b", "Go"]).caseInsensitive(), { io: "input" }) as Record<string, unknown>;
  expect(json.type).toBe("string");
  expect(json.enum).toBeUndefined();
  expect(json.pattern).toBe("^(?:[aA]\\.[bB]|[gG][oO])$");
  const re = new RegExp(json.pattern as string);
  for (const ok of ["a.b", "A.B", "go", "GO", "gO"]) expect(re.test(ok)).toBe(true);
  for (const bad of ["axb", "a.bc", "goo", ""]) expect(re.test(bad)).toBe(false);
});

test("toJSONSchema input mode for a plain enum is unchanged", () => {
  const json = z.toJSONSchema(Role, { io: "input" }) as Record<string, unknown>;
  expect(json.enum).toEqual(["admin", "Editor", "viewer"]);
});
