import { expect, expectTypeOf, test } from "vitest";
import * as z from "zod/v4";
import * as zm from "zod/mini";

const VALID = [
  "0.0.0",
  "1.2.3",
  "10.20.30",
  "0.0.1",
  "2.3.14",
  "1.0.0-1",
  "1.0.0-19.12",
  "1.0.0-alpha",
  "1.0.0-alpha.1",
  "1.0.0-0.3.7",
  "1.0.0-x.7.z.92",
  "1.0.0-alpha+001",
  "1.0.0+20130313144700",
  "1.0.0-beta+exp.sha.5114f85",
  "1.0.0+21AF26D3----117B344092BD",
  "2.0.0-rc.1+build.123",
  "1.0.0-alpha.0a",
  "1.0.0-alpha-a.b-c-somethinglong+build.1-aef.1-its-okay",
];

const INVALID = [
  "1",
  "1.2",
  "1.2.3.4",
  "01.2.3",
  "1.02.3",
  "1.2.03",
  "v1.2.3",
  " 1.2.3",
  "1.2.3 ",
  "1.2.3-",
  "1.2.3+",
  "1.2.3-alpha..1",
  "1.2.3-01",
  "1.2.3-alpha.01",
  "1.2.3-alpha_beta",
  "1.2.3+build..1",
  "-1.2.3",
  "",
];

test.each(VALID)("z.semver() accepts %s", (value) => {
  expect(z.semver().safeParse(value).success).toBe(true);
});

test.each(INVALID)("z.semver() rejects %j", (value) => {
  expect(z.semver().safeParse(value).success).toBe(false);
});

test("a failed semver check does not stop later checks, like other string formats", () => {
  const codes = (r: { error?: z.ZodError }) => r.error!.issues.map((i) => i.code);
  expect(codes(z.string().semver().max(3).safeParse("not semver"))).toEqual(["invalid_format", "too_big"]);
  expect(codes(z.semver().max(3).safeParse("not semver"))).toEqual(["invalid_format", "too_big"]);
  expect(codes(z.string().email().max(3).safeParse("not semver"))).toEqual(["invalid_format", "too_big"]);
});

test("z.semver() rejects non-string input", () => {
  for (const value of [123, null, undefined, {}, ["1.2.3"]]) {
    expect(z.semver().safeParse(value).success).toBe(false);
  }
});

test("z.semver() returns the input unchanged and infers string", () => {
  const schema = z.semver();
  expect(schema.parse("1.0.0-rc.1+b.2")).toBe("1.0.0-rc.1+b.2");
  expectTypeOf<z.infer<typeof schema>>().toEqualTypeOf<string>();
  expect(schema).toBeInstanceOf(z.ZodSemVer);
});

test("z.string().semver() applies the same check", () => {
  const schema = z.string().semver();
  for (const value of VALID) expect(schema.safeParse(value).success).toBe(true);
  for (const value of INVALID) expect(schema.safeParse(value).success).toBe(false);
});

test("issue shape matches the other string formats", () => {
  const result = z.semver().safeParse("1.2");
  expect(result.success).toBe(false);
  expect(result.error!.issues).toHaveLength(1);
  expect(result.error!.issues[0]).toMatchObject({
    code: "invalid_format",
    format: "semver",
    origin: "string",
    path: [],
  });
});

test("custom messages are used", () => {
  expect(z.semver("bad version").safeParse("x").error!.issues[0].message).toBe("bad version");
  expect(z.semver({ message: "nope" }).safeParse("x").error!.issues[0].message).toBe("nope");
  expect(z.string().semver("method message").safeParse("x").error!.issues[0].message).toBe("method message");
});

test("works inside objects with the right path", () => {
  const schema = z.object({ version: z.semver() });
  const result = schema.safeParse({ version: "1.0" });
  expect(result.error!.issues[0].path).toEqual(["version"]);
  expect(schema.parse({ version: "3.1.4" })).toEqual({ version: "3.1.4" });
});

test("zod/mini exports semver()", () => {
  const schema = zm.semver();
  expect(schema.safeParse("1.2.3-beta.2").success).toBe(true);
  expect(schema.safeParse("1.2").success).toBe(false);
  expect(zm.safeParse(zm.semver("mini message"), "x").error!.issues[0].message).toBe("mini message");
});

test("toJSONSchema emits format and an equivalent pattern", () => {
  const json = z.toJSONSchema(z.semver()) as Record<string, unknown>;
  expect(json.type).toBe("string");
  expect(json.format).toBe("semver");
  expect(typeof json.pattern).toBe("string");
  const re = new RegExp(json.pattern as string);
  for (const value of VALID) expect(re.test(value)).toBe(true);
  for (const value of INVALID) expect(re.test(value)).toBe(false);
});

test("fromJSONSchema maps format semver to the check", () => {
  const schema = z.fromJSONSchema({ type: "string", format: "semver" });
  expect(schema.safeParse("4.5.6").success).toBe(true);
  expect(schema.safeParse("4.5").success).toBe(false);
  expect(schema.safeParse("01.0.0").success).toBe(false);
});

test("compiled parser agrees with the runtime parser", () => {
  const schema = z.object({ v: z.semver() });
  const fast = z.compile(schema);
  for (const value of [...VALID, ...INVALID]) {
    expect(fast.safeParse({ v: value }).success).toBe(schema.safeParse({ v: value }).success);
  }
});
