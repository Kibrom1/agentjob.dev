import { describe, expect, it } from "vitest";
import { landingFor } from "@/lib/landing";

const categories = [{ slug: "evals", name: "Evals", description: "Measuring agents." }];

describe("landingFor", () => {
  it("describes a single category or remote work, with its own address", () => {
    expect(landingFor({ page: 1, category: "evals" }, categories)).toMatchObject({ heading: "Evals jobs", path: "/?category=evals" });
    expect(landingFor({ page: 1, workplace: "remote" }, categories)?.heading).toBe("Remote AI agent jobs");
  });

  it.each([
    { page: 1 },
    { page: 2, category: "evals" },
    { page: 1, category: "evals", workplace: "remote" as const },
    { page: 1, category: "evals", query: "mcp" },
    { page: 1, category: "unknown" },
    { page: 1, workplace: "onsite" as const },
  ])("leaves %j out of search engines", (filters) => {
    expect(landingFor(filters, categories)).toBeNull();
  });
});
