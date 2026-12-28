import { describe, expect, it } from "vitest";
import { searchTitle } from "@/lib/search-title";

describe("searchTitle", () => {
  it.each([
    [{ page: 1, workplace: "remote" as const }, undefined, "Remote AI agent jobs"],
    [{ page: 2 }, undefined, "AI agent jobs (page 2)"],
    [{ page: 1, query: "mcp", tag: "RAG" }, "Evals", "Evals jobs matching “mcp” tagged RAG"],
    [{ page: 1, workplace: "unspecified" as const }, undefined, "AI agent jobs"],
  ])("describes %j", (filters, category, expected) => {
    expect(searchTitle(filters, category)).toBe(expected);
  });
});
