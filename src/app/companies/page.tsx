import type { Metadata, Route } from "next";
import Link from "next/link";
import { SubscribeCard } from "@/components/subscribe-card";
import { groupByCompany } from "@/lib/companies";
import { formatLocationSummary } from "@/lib/format";
import { listLiveCompanyRoles } from "@/lib/jobs";
import { pageMetadata } from "@/lib/page-metadata";

export const metadata: Metadata = pageMetadata({
  title: "Companies hiring AI agent engineers",
  description: "Every company with an open role on the board, and the roles each one is hiring for.",
  path: "/companies",
});

export const dynamic = "force-dynamic";

export default async function CompaniesPage() {
  const companies = groupByCompany(await listLiveCompanyRoles());

  return (
    <div className="mx-auto max-w-3xl px-4 py-12 sm:px-6">
      <h1 className="text-3xl font-semibold tracking-tight">Companies hiring</h1>
      {companies.length === 0 ? (
        <p className="mt-4 text-zinc-600 dark:text-zinc-400">No open roles right now.</p>
      ) : (
        <>
          <ul className="mt-6 flex flex-wrap gap-2 text-sm">
            {companies.map((company) => (
              <li key={company.anchor}>
                <a
                  href={`#${company.anchor}`}
                  className="inline-flex rounded-full border border-zinc-200 px-3 py-1 hover:border-zinc-400 dark:border-zinc-800 dark:hover:border-zinc-600"
                >
                  {company.name} · {company.listings}
                </a>
              </li>
            ))}
          </ul>
          {companies.map((company) => (
            <section key={company.anchor} id={company.anchor} aria-labelledby={`${company.anchor}-heading`} className="scroll-mt-20 pt-10">
              <h2 id={`${company.anchor}-heading`} className="text-xl font-semibold tracking-tight">
                {company.name}
              </h2>
              <ul className="mt-3 divide-y divide-zinc-100 dark:divide-zinc-800">
                {company.roles.map((role) => (
                  <li key={role.slug} className="py-2">
                    <Link href={`/jobs/${role.slug}` as Route} prefetch={false} className="hover:underline">
                      {role.title}
                    </Link>
                    <span className="text-sm text-zinc-500 dark:text-zinc-400">
                      {" · "}
                      {role.listings > 1 ? `${role.listings} listings` : formatLocationSummary(role.location).display || role.location}
                    </span>
                  </li>
                ))}
              </ul>
            </section>
          ))}
          <div className="mt-12">
            <SubscribeCard source="website" idPrefix="companies-digest" />
          </div>
        </>
      )}
    </div>
  );
}
