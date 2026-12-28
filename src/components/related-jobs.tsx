import Link from "next/link";
import type { Route } from "next";
import { formatLocationSummary, formatSalaryRange } from "@/lib/format";
import { searchJobs } from "@/lib/jobs";
import { sameRoleElsewhere, similarRoles } from "@/lib/related-jobs";
import type { JobDetail, JobSummary } from "@/lib/types";

/** Where to go next from a job page. Extra to the listing, so a failed lookup shows nothing. */
export async function RelatedJobs({ job }: { job: JobDetail }) {
  let elsewhere: JobSummary[];
  let similar: JobSummary[];
  try {
    const [byTitle, byCategory] = await Promise.all([
      searchJobs({ query: job.title, page: 1 }),
      searchJobs({ category: job.category_slug, page: 1 }),
    ]);
    elsewhere = sameRoleElsewhere(job, byTitle.jobs);
    similar = similarRoles(job, byCategory.jobs);
  } catch {
    return null;
  }

  return (
    <>
      <RoleList id="same-role" heading="Same role, other locations" jobs={elsewhere} describe={(other) => formatLocationSummary(other.location).display || other.location} />
      <RoleList id="similar-roles" heading="Similar roles" jobs={similar} describe={(other) => `${other.company} · ${formatLocationSummary(other.location).display || other.location}`} />
    </>
  );
}

type RoleListProps = {
  id: string;
  heading: string;
  jobs: JobSummary[];
  describe: (job: JobSummary) => string;
};

function RoleList({ id, heading, jobs, describe }: RoleListProps) {
  if (jobs.length === 0) return null;
  return (
    <section aria-labelledby={`${id}-heading`} className="border-t border-zinc-200 py-8 dark:border-zinc-800">
      <h2 id={`${id}-heading`} className="text-lg font-semibold tracking-tight">
        {heading}
      </h2>
      <ul className="mt-3 divide-y divide-zinc-100 dark:divide-zinc-800">
        {jobs.map((other) => {
          const where = describe(other);
          const salary = formatSalaryRange(other.salary_min, other.salary_max, other.salary_currency);
          return (
            <li key={other.id} className="py-3">
              <Link href={`/jobs/${other.slug}` as Route} prefetch={false} className="font-medium hover:underline">
                {other.title}
              </Link>
              <p className="text-sm text-zinc-600 dark:text-zinc-400">
                {[where, salary].filter(Boolean).join(" · ")}
              </p>
            </li>
          );
        })}
      </ul>
    </section>
  );
}
