import type { JobSummary } from "@/lib/types";

type Groupable = Pick<JobSummary, "company" | "title" | "is_featured">;

export type JobGroup<T extends Groupable = JobSummary> = {
  job: T;
  /** Further listings of the same role, typically one per city. */
  others: T[];
};

/**
 * Folds listings with the same company and title into the first one, keeping
 * the order. Works on one page of results, so the result count still counts
 * listings. Featured listings are paid placements and are never folded.
 */
export function groupJobs<T extends Groupable>(jobs: readonly T[]): JobGroup<T>[] {
  const groups: JobGroup<T>[] = [];
  const byRole = new Map<string, JobGroup<T>>();
  for (const job of jobs) {
    const key = JSON.stringify([job.company.trim().toLowerCase(), job.title.trim().toLowerCase()]);
    const existing = job.is_featured ? undefined : byRole.get(key);
    if (existing) {
      existing.others.push(job);
      continue;
    }
    const group: JobGroup<T> = { job, others: [] };
    groups.push(group);
    if (!job.is_featured) byRole.set(key, group);
  }
  return groups;
}

/**
 * Labels for a role's other listings, one per place. A second listing in a
 * place already named is numbered, so two identical links never sit together.
 */
export function otherListingLabels(first: string, others: readonly string[]): string[] {
  const seen = new Map<string, number>([[first, 1]]);
  return others.map((place) => {
    const count = (seen.get(place) ?? 0) + 1;
    seen.set(place, count);
    return count === 1 ? place : `${place} (listing ${count})`;
  });
}
