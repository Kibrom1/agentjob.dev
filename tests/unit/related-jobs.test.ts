import { describe, expect, it } from "vitest";
import { sameRoleElsewhere, similarRoles } from "@/lib/related-jobs";
import type { JobDetail, JobSummary } from "@/lib/types";

const job = (id: string, title: string, tags: string[] = [], company = "Acme") => ({ id, title, company, tags }) as unknown as JobSummary;
const current = job("self", "Agent Engineer", ["MCP", "RAG"]) as unknown as JobDetail;

describe("related roles", () => {
  it("finds other listings of the same role only", () => {
    const found = sameRoleElsewhere(current, [job("self", "Agent Engineer"), job("a", " agent engineer "), job("b", "Agent Engineer", [], "Other")]);
    expect(found.map((j) => j.id)).toEqual(["a"]);
  });

  it("ranks by shared tags, lists each role once and leaves out the current one", () => {
    const found = similarRoles(current, [
      job("copy", "Agent Engineer"),
      job("plain", "Platform Engineer"),
      job("close", "Tooling Engineer", ["MCP", "RAG"]),
      job("close-copy", "Tooling Engineer", ["MCP"]),
    ]);
    expect(found.map((j) => j.id)).toEqual(["close", "plain"]);
  });
});
