import { expect, expectTypeOf, test } from "vitest";
import * as z from "zod/v4";
import * as zm from "zod/mini";

test("collapses inner runs and trims the ends", () => {
  expect(z.string().collapseWhitespace().parse("  a \t\n b   c ")).toBe("a b c");
});

test("handles carriage returns, blank lines and many spaces", () => {
  expect(z.string().collapseWhitespace().parse("one  two \r\n three\n\n\n  four  ")).toBe("one two three four");
});

test("treats Unicode spaces as whitespace", () => {
  expect(z.string().collapseWhitespace().parse("a\u00a0\u00a0b\u2003c")).toBe("a b c");
});

test("leaves zero-width characters alone", () => {
  expect(z.string().collapseWhitespace().parse("a\u200bb")).toBe("a\u200bb");
});

test("whitespace-only strings become empty", () => {
  expect(z.string().collapseWhitespace().parse(" \n\t ")).toBe("");
  expect(z.string().collapseWhitespace({ preserveNewlines: true }).parse(" \n\t ")).toBe("");
});

test("strings without extra whitespace are unchanged", () => {
  expect(z.string().collapseWhitespace().parse("already clean")).toBe("already clean");
  expect(z.string().collapseWhitespace().parse("")).toBe("");
});

test("preserveNewlines keeps one break as a newline", () => {
  expect(z.string().collapseWhitespace({ preserveNewlines: true }).parse("  a \t\n b   c ")).toBe("a\nb c");
});

test("preserveNewlines keeps paragraphs as a blank line", () => {
  const schema = z.string().collapseWhitespace({ preserveNewlines: true });
  expect(schema.parse("one  two \r\n three\n\n\n  four  ")).toBe("one two\nthree\n\nfour");
  expect(schema.parse("p1\n \n p2")).toBe("p1\n\np2");
});

test("preserveNewlines normalises CRLF and lone CR", () => {
  const schema = z.string().collapseWhitespace({ preserveNewlines: true });
  expect(schema.parse("a\r\nb\rc")).toBe("a\nb\nc");
  expect(schema.parse("a\r\n\r\nb")).toBe("a\n\nb");
  expect(schema.parse("a\r\rb")).toBe("a\n\nb");
});

test("preserveNewlines false behaves like the default", () => {
  expect(z.string().collapseWhitespace({ preserveNewlines: false }).parse("a\n\nb")).toBe("a b");
});

test("later checks see the collapsed value, earlier checks see the raw value", () => {
  const after = z.string().collapseWhitespace().max(3);
  expect(after.safeParse("  a   b  ").success).toBe(true);
  const before = z.string().max(3).collapseWhitespace();
  expect(before.safeParse("  a   b  ").success).toBe(false);
  const minAfter = z.string().collapseWhitespace().min(2);
  expect(minAfter.safeParse("   x   ").success).toBe(false);
});

test("output type stays string", () => {
  const schema = z.string().collapseWhitespace();
  expectTypeOf<z.output<typeof schema>>().toEqualTypeOf<string>();
  expectTypeOf(schema).toEqualTypeOf<z.ZodString>();
});

test("works inside objects", () => {
  const schema = z.object({ name: z.string().collapseWhitespace() });
  expect(schema.parse({ name: "  Ada \n Lovelace " })).toEqual({ name: "Ada Lovelace" });
});

test("standalone check in classic and mini", () => {
  expect(z.string().check(z.collapseWhitespace()).parse(" x   y ")).toBe("x y");
  expect(z.string().check(z.collapseWhitespace({ preserveNewlines: true })).parse("x \n\n y")).toBe("x\n\ny");
  expect(zm.string().check(zm.collapseWhitespace()).parse(" x   y ")).toBe("x y");
  expect(zm.string().check(zm.collapseWhitespace({ preserveNewlines: true })).parse(" x \n y ")).toBe("x\ny");
});

test("non-strings still fail as before", () => {
  expect(z.string().collapseWhitespace().safeParse(5).success).toBe(false);
});

test("compiled parser gives the same output", () => {
  const schema = z.object({
    a: z.string().collapseWhitespace(),
    b: z.string().collapseWhitespace({ preserveNewlines: true }).min(1),
  });
  const fast = z.compile(schema);
  const inputs = [
    { a: "  a  b ", b: "x\r\n\r\ny" },
    { a: "", b: "   " },
    { a: 1, b: "z" },
  ];
  for (const input of inputs) expect(fast.safeParse(input)).toEqual(schema.safeParse(input));
  expect(fast.parse({ a: " p   q ", b: "m\n\n\nn" })).toEqual({ a: "p q", b: "m\n\nn" });
});

test("toJSONSchema output does not change", () => {
  expect(z.toJSONSchema(z.string().collapseWhitespace())).toEqual(z.toJSONSchema(z.string()));
});
