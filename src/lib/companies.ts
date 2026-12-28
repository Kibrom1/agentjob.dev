export type CompanyRole = { slug: string; title: string; company: string; location: string };

export type Company = {
  name: string;
  anchor: string;
  /** One entry per title, with the number of listings behind it. */
  roles: Array<{ slug: string; title: string; location: string; listings: number }>;
  listings: number;
};

export function companyAnchor(name: string): string {
  return (
    name
      .toLowerCase()
      .normalize("NFKD")
      .replace(/\p{Diacritic}/gu, "")
      .replace(/[^\p{Letter}\p{Number}]+/gu, "-")
      .replace(/^-+|-+$/g, "") || "company"
  );
}

/** Companies with the most open listings first; roles keep the order they arrive in. */
export function groupByCompany(jobs: readonly CompanyRole[]): Company[] {
  const companies = new Map<string, Company>();
  for (const job of jobs) {
    const key = job.company.trim().toLowerCase();
    let company = companies.get(key);
    if (!company) {
      company = { name: job.company, anchor: companyAnchor(job.company), roles: [], listings: 0 };
      companies.set(key, company);
    }
    company.listings += 1;
    const role = company.roles.find((r) => r.title.toLowerCase() === job.title.toLowerCase());
    if (role) role.listings += 1;
    else company.roles.push({ slug: job.slug, title: job.title, location: job.location, listings: 1 });
  }
  return [...companies.values()].sort((a, b) => b.listings - a.listings || a.name.localeCompare(b.name));
}
