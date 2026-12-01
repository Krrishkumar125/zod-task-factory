import { expect, test } from "vitest";
import * as z from "zod/v4";

const payment = {
  type: "object",
  properties: {
    name: { type: "string" },
    credit_card: { type: "string" },
    billing_address: { type: "string" },
    cvv: { type: "string" },
  },
  required: ["name"],
  dependentRequired: { credit_card: ["billing_address", "cvv"] },
} as const;

test("no longer throws for dependentRequired", () => {
  expect(() => z.fromJSONSchema(payment as any)).not.toThrow();
});

test("passes when the trigger property is absent", () => {
  const schema = z.fromJSONSchema(payment as any);
  expect(schema.safeParse({ name: "a" }).success).toBe(true);
  expect(schema.safeParse({ name: "a", billing_address: "x" }).success).toBe(true);
});

test("passes when all dependencies are present", () => {
  const schema = z.fromJSONSchema(payment as any);
  expect(schema.safeParse({ name: "a", credit_card: "4", billing_address: "x", cvv: "1" }).success).toBe(true);
});

test("reports one issue per missing dependency with path, message and params", () => {
  const schema = z.fromJSONSchema(payment as any);
  const result = schema.safeParse({ name: "a", credit_card: "4" });
  expect(result.success).toBe(false);
  expect(result.error!.issues).toEqual([
    expect.objectContaining({
      code: "custom",
      path: ["billing_address"],
      message: 'Property "billing_address" is required when "credit_card" is present',
      params: { keyword: "dependentRequired", property: "credit_card", dependency: "billing_address" },
    }),
    expect.objectContaining({
      code: "custom",
      path: ["cvv"],
      message: 'Property "cvv" is required when "credit_card" is present',
      params: { keyword: "dependentRequired", property: "credit_card", dependency: "cvv" },
    }),
  ]);
});

test("only the missing dependency is reported", () => {
  const schema = z.fromJSONSchema(payment as any);
  const result = schema.safeParse({ name: "a", credit_card: "4", cvv: "1" });
  expect(result.error!.issues.map((i) => i.path)).toEqual([["billing_address"]]);
});

test("a present dependency does not hide a later missing one", () => {
  const schema = z.fromJSONSchema(payment as any);
  const result = schema.safeParse({ name: "a", credit_card: "4", billing_address: "x" });
  expect(result.error!.issues.map((i) => i.path)).toEqual([["cvv"]]);
});

test("present with undefined or null counts as present", () => {
  const schema = z.fromJSONSchema({
    type: "object",
    dependentRequired: { a: ["b"] },
  } as any);
  expect(schema.safeParse({ a: 1, b: null }).success).toBe(true);
  expect(schema.safeParse({ a: 1, b: undefined }).success).toBe(true);
  expect(schema.safeParse({ a: undefined }).success).toBe(false);
});

test("issues follow entry order, then dependency order", () => {
  const schema = z.fromJSONSchema({
    type: "object",
    dependentRequired: { b: ["y", "x"], a: ["z"] },
  } as any);
  const result = schema.safeParse({ a: 1, b: 2 });
  expect(result.error!.issues.map((i) => i.path[0])).toEqual(["y", "x", "z"]);
});

test("other object issues are still reported in the same parse", () => {
  const schema = z.fromJSONSchema(payment as any);
  const result = schema.safeParse({ credit_card: "4", billing_address: "x", cvv: 5 });
  expect(result.success).toBe(false);
  const paths = result.error!.issues.map((i) => i.path.join("."));
  expect(paths).toContain("name");
  expect(paths).toContain("cvv");
});

test("issues do not abort refinements of an enclosing schema", () => {
  const inner = z.fromJSONSchema({ type: "object", dependentRequired: { a: ["b"] } } as any);
  const outer = z.object({ card: inner }).refine(() => false, "outer rule");
  const result = outer.safeParse({ card: { a: 1 } });
  expect(result.error!.issues.map((i) => [i.message, i.path])).toEqual([
    ['Property "b" is required when "a" is present', ["card", "b"]],
    ["outer rule", []],
  ]);
});

test("presence is judged on the input, before property defaults", () => {
  const schema = z.fromJSONSchema({
    type: "object",
    properties: { a: { type: "string" }, b: { type: "string", default: "filled" } },
    dependentRequired: { a: ["b"] },
  } as any);
  const result = schema.safeParse({ a: "x" });
  expect(result.success).toBe(false);
  expect(result.error!.issues[0].path).toEqual(["b"]);
});

test("non-object data is not rejected by the keyword alone", () => {
  const schema = z.fromJSONSchema({ dependentRequired: { a: ["b"] } } as any);
  for (const value of ["text", 5, null, [1, 2], true]) {
    expect(schema.safeParse(value).success).toBe(true);
  }
});

test("empty dependency lists never fail", () => {
  const schema = z.fromJSONSchema({ type: "object", dependentRequired: { a: [] } } as any);
  expect(schema.safeParse({ a: 1 }).success).toBe(true);
});

test("works in nested properties and items with prefixed paths", () => {
  const schema = z.fromJSONSchema({
    type: "object",
    properties: {
      orders: {
        type: "array",
        items: { type: "object", dependentRequired: { coupon: ["campaign"] } },
      },
    },
  } as any);
  const result = schema.safeParse({ orders: [{}, { coupon: "X" }] });
  expect(result.success).toBe(false);
  expect(result.error!.issues[0].path).toEqual(["orders", 1, "campaign"]);
});

test("works through $defs and $ref", () => {
  const schema = z.fromJSONSchema({
    type: "object",
    properties: { contact: { $ref: "#/$defs/contact" } },
    $defs: { contact: { type: "object", dependentRequired: { phone: ["country"] } } },
  } as any);
  expect(schema.safeParse({ contact: { phone: "1" } }).success).toBe(false);
  expect(schema.safeParse({ contact: { phone: "1", country: "IN" } }).success).toBe(true);
});

test("invalid dependentRequired values throw an error naming the keyword", () => {
  for (const bad of [["a"], "a", { a: "b" }, { a: [1] }, { a: null }]) {
    let message = "";
    try {
      z.fromJSONSchema({ type: "object", dependentRequired: bad } as any);
    } catch (e) {
      message = (e as Error).message;
    }
    expect(message).toMatch(/dependentRequired/);
    expect(message).not.toMatch(/not supported/);
  }
});

test("dependentSchemas still throws, naming only dependentSchemas", () => {
  let message = "";
  try {
    z.fromJSONSchema({ type: "object", dependentSchemas: { a: { required: ["b"] } } } as any);
  } catch (e) {
    message = (e as Error).message;
  }
  expect(message).toMatch(/dependentSchemas/);
  expect(message).not.toMatch(/dependentRequired/);
});

test("toJSONSchema round trip keeps dependentRequired", () => {
  const schema = z.fromJSONSchema(payment as any);
  const json = z.toJSONSchema(schema) as Record<string, unknown>;
  expect(json.dependentRequired).toEqual({ credit_card: ["billing_address", "cvv"] });
  const props = json.properties as Record<string, unknown>;
  expect(Object.keys(props)).toEqual(["name", "credit_card", "billing_address", "cvv"]);
});
