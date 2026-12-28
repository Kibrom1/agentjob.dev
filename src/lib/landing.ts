import { buildJobSearchHref } from "@/lib/search-params";
import type { Category, JobSearchFilters, WorkplaceType } from "@/lib/types";

/**
 * The filtered views worth finding in a search engine: one category, or remote
 * or hybrid work. Every other combination repeats their listings.
 */
export const LANDING_WORKPLACES = ["remote", "hybrid"] as const satisfies readonly WorkplaceType[];

const WORKPLACE_COPY: Record<(typeof LANDING_WORKPLACES)[number], { heading: string; description: string }> = {
  remote: {
    heading: "Remote AI agent jobs",
    description: "Open remote roles for engineers who build AI agents, multi-agent systems and LLM infrastructure.",
  },
  hybrid: {
    heading: "Hybrid AI agent jobs",
    description: "Open hybrid roles for engineers who build AI agents, multi-agent systems and LLM infrastructure.",
  },
};

export type Landing = { heading: string; description: string; path: string };

export function landingFor(filters: JobSearchFilters, categories: readonly Category[]): Landing | null {
  const { query, tag, payListed, sortByPay, postedThisWeek, category, workplace, page } = filters;
  if (query || tag || payListed || sortByPay || postedThisWeek || page > 1) return null;
  if (Boolean(category) === Boolean(workplace)) return null;

  const path = buildJobSearchHref(filters);
  if (category) {
    const found = categories.find((c) => c.slug === category);
    if (!found) return null;
    const description = `Open ${found.name} roles for engineers who build AI agents. ${found.description ?? ""}`.trim();
    return { heading: `${found.name} jobs`, description, path };
  }
  const copy = workplace === "remote" || workplace === "hybrid" ? WORKPLACE_COPY[workplace] : null;
  return copy ? { ...copy, path } : null;
}
