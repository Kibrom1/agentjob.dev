import { formatLocationSummary, formatSalaryRange } from "@/lib/format";
import { WORKPLACE_LABELS, type JobSummary } from "@/lib/types";

const ENTITIES: Record<string, string> = { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&apos;" };

/** Escapes text for XML and drops the control characters XML 1.0 forbids. */
export function escapeXml(value: string): string {
  return value.replace(/[\x00-\x08\x0B\x0C\x0E-\x1F]/g, "").replace(/[&<>"']/g, (char) => ENTITIES[char]!);
}

type FeedExtras = Partial<Pick<JobSummary, "workplace_type" | "salary_min" | "salary_max" | "salary_currency">>;

/** "Company · place · workplace · pay", leaving out what a posting does not state. */
function summary(job: FeedInput["jobs"][number]): string {
  const workplace = job.workplace_type && job.workplace_type !== "unspecified" ? WORKPLACE_LABELS[job.workplace_type] : null;
  const pay = formatSalaryRange(job.salary_min ?? null, job.salary_max ?? null, job.salary_currency ?? "USD");
  const place = formatLocationSummary(job.location).display || job.location;
  return [job.company, place, workplace, pay].filter(Boolean).join(" · ");
}

type FeedInput = {
  title: string;
  description: string;
  siteUrl: string;
  feedUrl: string;
  jobs: ReadonlyArray<Pick<JobSummary, "slug" | "title" | "company" | "location" | "published_at"> & FeedExtras>;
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
        `<description>${escapeXml(summary(job))}</description>`,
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
