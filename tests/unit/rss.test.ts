import { describe, expect, it } from "vitest";
import { buildRss } from "@/lib/rss";

const base = { title: "T & Co", description: "D", siteUrl: "https://x.test/", feedUrl: "https://x.test/feed.xml" };
const job = (slug: string, published_at: string) => ({ slug, title: "<Agent> Engineer", company: "A&B", location: "Paris\u0007", published_at });

describe("buildRss", () => {
  it("escapes text, drops control characters and lists the newest first", () => {
    const xml = buildRss({ ...base, jobs: [job("old", "2026-01-01T00:00:00Z"), job("new", "2026-02-01T00:00:00Z")] });
    expect(xml).toContain("<title>&lt;Agent&gt; Engineer at A&amp;B</title>");
    expect(xml).not.toContain("\u0007");
    expect(xml.indexOf("/jobs/new")).toBeLessThan(xml.indexOf("/jobs/old"));
  });
});

describe("feed item summary", () => {
  it("adds workplace and pay only when the posting states them", () => {
    const stated = { ...job("a", "2026-01-01T00:00:00Z"), workplace_type: "remote" as const, salary_min: 100000, salary_max: 120000, salary_currency: "USD" };
    expect(buildRss({ ...base, jobs: [stated] })).toMatch(/Remote · \$100K/);
    const bare = { ...job("b", "2026-01-01T00:00:00Z"), workplace_type: "unspecified" as const };
    expect(buildRss({ ...base, jobs: [bare] })).not.toContain("Not stated");
  });
});
