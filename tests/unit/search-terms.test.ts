import { describe, expect, it } from "vitest";
import { expandSearchQuery } from "@/lib/search-terms";

describe("expandSearchQuery", () => {
  it.each([
    ["k8s", "kubernetes"],
    ["Sr engineer SF", 'senior engineer "san francisco"'],
    ["Front End", 'frontend or "front end"'],
    ["python", "python"],
    ['"sr sf"', '"sr sf"'],
    ["-k8s", "-k8s"],
  ])("sends %j as %j", (typed, sent) => {
    expect(expandSearchQuery(typed)).toBe(sent);
  });
});
