import { WORKPLACE_LABELS, type JobSearchFilters } from "@/lib/types";

/** A browser-tab title that says what a filtered list holds. */
export function searchTitle(filters: JobSearchFilters, categoryName?: string): string {
  const workplace =
    filters.workplace && filters.workplace !== "unspecified" ? `${WORKPLACE_LABELS[filters.workplace]} ` : "";
  const parts = [`${workplace}${categoryName ?? "AI agent"} jobs`];
  if (filters.query) parts.push(`matching “${filters.query}”`);
  if (filters.tag) parts.push(`tagged ${filters.tag}`);
  if (filters.page > 1) parts.push(`(page ${filters.page})`);
  return parts.join(" ");
}
