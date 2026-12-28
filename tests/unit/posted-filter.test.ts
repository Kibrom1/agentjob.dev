import { describe, expect, it } from "vitest";
import { buildJobSearchHref, hasActiveFilters, parseJobSearchParams } from "@/lib/search-params";

describe("posted this week filter", () => {
  it("survives the round trip through the URL and counts as a filter", () => {
    const filters = parseJobSearchParams({ posted: "week" });
    expect(filters.postedThisWeek).toBe(true);
    expect(hasActiveFilters(filters)).toBe(true);
    expect(buildJobSearchHref(filters)).toBe("/?posted=week");
  });

  it("ignores other values", () => {
    expect(parseJobSearchParams({ posted: "year" }).postedThisWeek).toBeUndefined();
  });
});
