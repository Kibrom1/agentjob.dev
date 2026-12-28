import { describe, expect, it } from "vitest";
import { companyAnchor, groupByCompany } from "@/lib/companies";

const role = (slug: string, title: string, company: string) => ({ slug, title, company, location: "x" });

describe("companies page", () => {
  it("orders by open listings and folds city copies of a role", () => {
    const [first, second] = groupByCompany([
      role("a", "Engineer", "Solo"),
      role("b", "Agent Engineer", "Scale AI"),
      role("c", "Agent Engineer", "scale ai"),
    ]);
    expect(first).toMatchObject({ name: "Scale AI", listings: 2, roles: [{ slug: "b", listings: 2 }] });
    expect(second?.name).toBe("Solo");
  });

  it("makes a usable anchor", () => {
    expect(companyAnchor("Scale AI, Inc.")).toBe("scale-ai-inc");
    expect(companyAnchor("***")).toBe("company");
  });
});
