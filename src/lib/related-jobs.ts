import type { JobDetail, JobSummary } from "@/lib/types";

const SIMILAR_LIMIT = 4;

const roleKey = (job: Pick<JobSummary, "company" | "title">) =>
  JSON.stringify([job.company.trim().toLowerCase(), job.title.trim().toLowerCase()]);

/** Other listings of the same company and title, usually other cities. */
export function sameRoleElsewhere(job: JobDetail, candidates: readonly JobSummary[]): JobSummary[] {
  return candidates.filter((other) => other.id !== job.id && roleKey(other) === roleKey(job));
}

/**
 * Other roles from the same category, most shared tags first, then newest
 * (the order the candidates arrive in). One entry per role.
 */
export function similarRoles(job: JobDetail, candidates: readonly JobSummary[]): JobSummary[] {
  const shared = (other: JobSummary) => other.tags.filter((tag) => job.tags.includes(tag)).length;
  const seen = new Set([roleKey(job)]);
  return [...candidates]
    .sort((a, b) => shared(b) - shared(a))
    .filter((other) => {
      const key = roleKey(other);
      if (other.id === job.id || seen.has(key)) return false;
      seen.add(key);
      return true;
    })
    .slice(0, SIMILAR_LIMIT);
}
