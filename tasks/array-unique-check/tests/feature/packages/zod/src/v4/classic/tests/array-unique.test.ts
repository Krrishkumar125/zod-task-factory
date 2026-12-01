import { expect, expectTypeOf, test } from "vitest";
import * as z from "zod/v4";
import * as zm from "zod/mini";

test("accepts arrays without duplicates and returns them unchanged", () => {
  const schema = z.array(z.number()).unique();
  expect(schema.parse([1, 2, 3])).toEqual([1, 2, 3]);
  expect(schema.parse([])).toEqual([]);
});

test("reports every repeat after the first occurrence", () => {
  const result = z.array(z.number()).unique().safeParse([1, 2, 1, 1]);
  expect(result.success).toBe(false);
  expect(result.error!.issues).toEqual([
    expect.objectContaining({ code: "custom", path: [2], params: { reason: "duplicate", firstIndex: 0 } }),
    expect.objectContaining({ code: "custom", path: [3], params: { reason: "duplicate", firstIndex: 0 } }),
  ]);
});

test("default message is Duplicate item", () => {
  const result = z.array(z.string()).unique().safeParse(["a", "a"]);
  expect(result.error!.issues[0].message).toBe("Duplicate item");
});

test("custom messages replace the default", () => {
  expect(z.array(z.string()).unique("no repeats").safeParse(["a", "a"]).error!.issues[0].message).toBe("no repeats");
  expect(
    z.array(z.string()).unique({ message: "repeat" }).safeParse(["b", "b"]).error!.issues[0].message
  ).toBe("repeat");
});

test("firstIndex points at the first occurrence of each value", () => {
  const result = z.array(z.string()).unique().safeParse(["x", "y", "z", "y", "x"]);
  expect(result.error!.issues.map((i) => [i.path, (i as any).params.firstIndex])).toEqual([
    [[3], 1],
    [[4], 0],
  ]);
});

test("primitives use SameValueZero and never match across types", () => {
  const schema = z.array(z.any()).unique();
  expect(schema.safeParse([Number.NaN, Number.NaN]).success).toBe(false);
  expect(schema.safeParse([0, -0]).success).toBe(false);
  expect(schema.safeParse([1, "1", true, 1n, null, undefined]).success).toBe(true);
  expect(schema.safeParse([null, null]).success).toBe(false);
  expect(schema.safeParse([undefined, undefined]).success).toBe(false);
});

test("plain objects are compared deeply and key order does not matter", () => {
  const schema = z.array(z.object({ a: z.number(), b: z.number() })).unique();
  const result = schema.safeParse([
    { a: 1, b: 2 },
    { b: 2, a: 1 },
  ]);
  expect(result.success).toBe(false);
  expect(result.error!.issues[0].path).toEqual([1]);
  expect(schema.safeParse([{ a: 1, b: 2 }, { a: 1, b: 3 }]).success).toBe(true);
});

test("key order does not matter for objects that reach the check unchanged", () => {
  const schema = z.array(z.record(z.string(), z.any())).unique();
  const result = schema.safeParse([
    { a: 1, b: { c: 2, d: 3 } },
    { b: { d: 3, c: 2 }, a: 1 },
  ]);
  expect(result.success).toBe(false);
  expect(result.error!.issues).toHaveLength(1);
  expect(result.error!.issues[0].path).toEqual([1]);
  expect(z.array(z.any()).unique().safeParse([{ x: 1, y: 2 }, { y: 2, x: 1 }]).success).toBe(false);
});

test("distinct bigints and booleans are not duplicates of each other", () => {
  expect(z.array(z.bigint()).unique().safeParse([1n, 2n, 3n]).success).toBe(true);
  expect(z.array(z.bigint()).unique().safeParse([1n, 2n, 1n]).error!.issues[0].path).toEqual([2]);
  expect(z.array(z.boolean()).unique().safeParse([true, false]).success).toBe(true);
  expect(z.array(z.boolean()).unique().safeParse([false, true, false]).error!.issues[0].path).toEqual([2]);
});

test("nested arrays and objects are compared deeply", () => {
  const schema = z.array(z.any()).unique();
  expect(schema.safeParse([[1, [2, { x: 3 }]], [1, [2, { x: 3 }]]]).success).toBe(false);
  expect(schema.safeParse([[1, 2], [2, 1]]).success).toBe(true);
  expect(schema.safeParse([{ x: [1] }, { x: [1, 1] }]).success).toBe(true);
  expect(schema.safeParse([{ a: 1 }, { a: 1, b: undefined }]).success).toBe(true);
});

test("dates compare by time", () => {
  const schema = z.array(z.date()).unique();
  expect(schema.safeParse([new Date(5), new Date(5)]).success).toBe(false);
  expect(schema.safeParse([new Date(5), new Date(6)]).success).toBe(true);
});

test("class instances, maps and symbols compare by identity", () => {
  class Point {
    constructor(public x: number) {}
  }
  const schema = z.array(z.any()).unique();
  const p = new Point(1);
  expect(schema.safeParse([new Point(1), new Point(1)]).success).toBe(true);
  expect(schema.safeParse([p, p]).success).toBe(false);
  expect(schema.safeParse([new Map(), new Map()]).success).toBe(true);
  const s = Symbol("s");
  expect(schema.safeParse([s, s]).success).toBe(false);
  expect(schema.safeParse([Symbol("s"), Symbol("s")]).success).toBe(true);
});

test("by compares a derived value and is typed with the item output", () => {
  const user = z.object({ id: z.number(), name: z.string() });
  const schema = z.array(user).unique({
    by: (u) => {
      expectTypeOf(u).toEqualTypeOf<{ id: number; name: string }>();
      return u.id;
    },
  });
  expect(schema.safeParse([{ id: 1, name: "a" }, { id: 2, name: "a" }]).success).toBe(true);
  const result = schema.safeParse([
    { id: 1, name: "a" },
    { id: 1, name: "b" },
  ]);
  expect(result.error!.issues[0]).toMatchObject({ path: [1], params: { reason: "duplicate", firstIndex: 0 } });
});

test("by can return objects, which are compared deeply", () => {
  const schema = z.array(z.object({ a: z.string(), b: z.string(), c: z.number() })).unique({
    by: (item) => ({ a: item.a.toLowerCase(), b: item.b }),
  });
  expect(
    schema.safeParse([
      { a: "X", b: "y", c: 1 },
      { a: "x", b: "y", c: 2 },
    ]).success
  ).toBe(false);
});

test("comparison happens after item transforms", () => {
  const schema = z.array(z.string().trim().toLowerCase()).unique();
  const result = schema.safeParse(["Hello", "  hello "]);
  expect(result.success).toBe(false);
  expect(result.error!.issues[0].path).toEqual([1]);
});

test("paths are prefixed when the array is nested", () => {
  const schema = z.object({ tags: z.array(z.string()).unique() });
  const result = schema.safeParse({ tags: ["a", "b", "a"] });
  expect(result.error!.issues[0].path).toEqual(["tags", 2]);
});

test("reportInput includes the duplicate item", () => {
  const result = z.array(z.number()).unique().safeParse([7, 7], { reportInput: true });
  expect(result.error!.issues[0].input).toBe(7);
});

test("unique() keeps other array checks and chaining", () => {
  const schema = z.array(z.number()).min(2).unique().max(3);
  expect(schema.safeParse([1, 2]).success).toBe(true);
  expect(schema.safeParse([1, 1]).success).toBe(false);
  expect(schema.safeParse([1, 2, 3, 4]).success).toBe(false);
  expectTypeOf(schema).toEqualTypeOf<z.ZodArray<z.ZodNumber>>();
});

test("z.unique() works as a standalone check in classic and mini", () => {
  expect(z.array(z.string()).check(z.unique()).safeParse(["a", "a"]).success).toBe(false);
  const mini = zm.array(zm.string()).check(zm.unique());
  expect(mini.safeParse(["a", "b"]).success).toBe(true);
  const result = mini.safeParse(["a", "b", "a"]);
  expect(result.success).toBe(false);
  expect(result.error!.issues[0]).toMatchObject({ path: [2], params: { reason: "duplicate", firstIndex: 0 } });
});

test("compiled parser agrees with the runtime parser", () => {
  const schema = z.object({ ids: z.array(z.number()).unique() });
  const fast = z.compile(schema);
  for (const ids of [[], [1], [1, 2], [1, 1], [3, 2, 3]]) {
    expect(fast.safeParse({ ids }).success).toBe(schema.safeParse({ ids }).success);
  }
});

test("toJSONSchema output is unchanged by the check", () => {
  expect(z.toJSONSchema(z.array(z.number()).unique())).toEqual(z.toJSONSchema(z.array(z.number())));
});
