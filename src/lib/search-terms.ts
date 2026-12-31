import { SEARCH_QUERY_MAX_LENGTH } from "@/lib/validation";

/** Shorthand people type, rewritten to the words postings use. */
const ALIASES: Record<string, string> = {
  k8s: "kubernetes",
  sf: '"san francisco"',
  nyc: '"new york"',
};

/** Whole searches that have a second spelling worth matching too. */
const PHRASES: Record<string, string> = {
  // Titles use both, so neither spelling may replace the other.
  sr: "senior or sr",
  senior: "senior or sr",
  jr: "junior or jr",
  junior: "junior or jr",
  sf: 'sf or "san francisco"',
  nyc: 'nyc or "new york"',
};

/**
 * Compounds that postings write joined, spaced or hyphenated. The database
 * treats the joined form as a different word; the quoted spaced form also
 * matches the hyphenated one. A leading "-" (an excluded word) is left alone.
 */
const COMPOUNDS = [
  ["full", "stack"],
  ["back", "end"],
  ["front", "end"],
  ["multi", "agent"],
].map(([first, second]) => ({
  pattern: new RegExp(`(?<![\\w-])${first}[\\s-]?${second}(?![\\w-])`, "gi"),
  spellings: [`${first}${second}`, `"${first} ${second}"`],
}));

/**
 * The search syntax has no parentheses, so each spelling repeats the whole
 * query: "a backend role" or "a back end role".
 */
function withSpellings(query: string): string {
  let variants = [query];
  for (const { pattern, spellings } of COMPOUNDS) {
    variants = variants.flatMap((variant) => {
      const rewritten = new Set(spellings.map((spelling) => variant.replace(pattern, spelling)));
      return rewritten.size > 1 ? [...rewritten] : [variant];
    });
  }
  if (variants.length === 1) return query;
  const expanded = variants.join(" or ");
  // The database cuts longer queries off, which could leave half a word.
  return expanded.length <= SEARCH_QUERY_MAX_LENGTH ? expanded : query;
}

/**
 * A dash standing on its own, as in a pasted title ("Engineer - Agents"). The
 * database reads it as "exclude the next word"; only "-word" means that here.
 */
const LOOSE_DASH = /(?<=^|\s)-+(?=\s|$)/g;

/** The query to send to the database; what the person typed stays on screen. */
export function expandSearchQuery(typed: string): string {
  const query = typed.replace(LOOSE_DASH, " ").replace(/\s+/g, " ").trim();
  const phrase = PHRASES[query.trim().toLowerCase()];
  if (phrase) return phrase;
  // Quoted searches are taken literally.
  if (query.includes('"')) return query;
  const aliased = query
    .split(/\s+/)
    .map((word) => ALIASES[word.toLowerCase()] ?? word)
    .join(" ");
  return withSpellings(aliased);
}
