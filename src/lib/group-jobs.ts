import type { JobSummary } from "@/lib/types";

export type JobGroup = {
  job: JobSummary;
  /** Further listings of the same role, typically one per city. */
  others: JobSummary[];
};

/**
 * Folds listings with the same company and title into the first one, keeping
 * the order. Works on one page of results, so the result count still counts
 * listings. Featured listings are paid placements and are never folded.
 */
export function groupJobs(jobs: readonly JobSummary[]): JobGroup[] {
  const groups: JobGroup[] = [];
  const byRole = new Map<string, JobGroup>();
  for (const job of jobs) {
    const key = JSON.stringify([job.company.trim().toLowerCase(), job.title.trim().toLowerCase()]);
    const existing = job.is_featured ? undefined : byRole.get(key);
    if (existing) {
      existing.others.push(job);
      continue;
    }
    const group: JobGroup = { job, others: [] };
    groups.push(group);
    if (!job.is_featured) byRole.set(key, group);
  }
  return groups;
}
