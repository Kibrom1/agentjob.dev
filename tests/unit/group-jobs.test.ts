import { describe, expect, it } from "vitest";
import { groupJobs, otherListingLabels } from "@/lib/group-jobs";
import type { JobSummary } from "@/lib/types";

function job(id: string, title: string, over: Partial<JobSummary> = {}): JobSummary {
  return { id, slug: id, title, company: "Acme", location: id, is_featured: false, ...over } as JobSummary;
}

const ids = (jobs: JobSummary[]) => groupJobs(jobs).map((g) => [g.job.id, ...g.others.map((o) => o.id)]);

describe("groupJobs", () => {
  it("folds the same role into the first listing and keeps the order", () => {
    expect(ids([job("a", "Engineer"), job("b", "Manager"), job("c", " engineer ")])).toEqual([["a", "c"], ["b"]]);
  });

  it("keeps companies apart", () => {
    expect(ids([job("a", "Engineer"), job("b", "Engineer", { company: "Other" })])).toEqual([["a"], ["b"]]);
  });

  it("never folds a featured listing, in either direction", () => {
    const featured = job("f", "Engineer", { is_featured: true });
    expect(ids([job("a", "Engineer"), featured, job("b", "Engineer")])).toEqual([["a", "b"], ["f"]]);
  });
});

describe("otherListingLabels", () => {
  it("numbers a place that is already named", () => {
    expect(otherListingLabels("Paris", ["London", "Paris", "London"])).toEqual(["London", "Paris (listing 2)", "London (listing 2)"]);
  });
});
