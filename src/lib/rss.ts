import type { JobSummary } from "@/lib/types";

const ENTITIES: Record<string, string> = { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&apos;" };

/** Escapes text for XML and drops the control characters XML 1.0 forbids. */
export function escapeXml(value: string): string {
  // eslint-disable-next-line no-control-regex
  return value.replace(/[\x00-\x08\x0B\x0C\x0E-\x1F]/g, "").replace(/[&<>"']/g, (char) => ENTITIES[char]!);
}

type FeedInput = {
  title: string;
  description: string;
  siteUrl: string;
  feedUrl: string;
  jobs: ReadonlyArray<Pick<JobSummary, "slug" | "title" | "company" | "location" | "published_at">>;
};

/** RSS 2.0, newest first. */
export function buildRss({ title, description, siteUrl, feedUrl, jobs }: FeedInput): string {
  const items = [...jobs]
    .sort((a, b) => Date.parse(b.published_at) - Date.parse(a.published_at))
    .map((job) => {
      const url = escapeXml(new URL(`/jobs/${job.slug}`, siteUrl).toString());
      return [
        "<item>",
        `<title>${escapeXml(`${job.title} at ${job.company}`)}</title>`,
        `<link>${url}</link>`,
        `<guid isPermaLink="true">${url}</guid>`,
        `<pubDate>${new Date(job.published_at).toUTCString()}</pubDate>`,
        `<description>${escapeXml(`${job.company} · ${job.location}`)}</description>`,
        "</item>",
      ].join("");
    })
    .join("");

  return (
    '<?xml version="1.0" encoding="UTF-8"?>' +
    '<rss version="2.0" xmlns:atom="http://www.w3.org/2005/Atom"><channel>' +
    `<title>${escapeXml(title)}</title>` +
    `<link>${escapeXml(siteUrl)}</link>` +
    `<description>${escapeXml(description)}</description>` +
    `<atom:link href="${escapeXml(feedUrl)}" rel="self" type="application/rss+xml"/>` +
    items +
    "</channel></rss>"
  );
}
