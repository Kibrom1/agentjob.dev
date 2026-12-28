import { describe, expect, it } from "vitest";
import { resultRange } from "@/components/pagination";

describe("resultRange", () => {
  it.each([
    [1, 238, "1–20 of 238"],
    [12, 238, "221–238 of 238"],
    [2, 1500, "21–40 of 1,500"],
    [99, 238, "Page 99"],
  ])("page %i of %i results", (page, total, expected) => {
    expect(resultRange(page, 20, total)).toBe(expected);
  });
});
