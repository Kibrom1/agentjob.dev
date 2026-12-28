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
  "front end": "frontend or \"front end\"",
  "front-end": "frontend or \"front end\"",
  "back end": "backend or \"back end\"",
  "back-end": "backend or \"back end\"",
  "full stack": "fullstack or \"full stack\"",
};

/** The query to send to the database; what the person typed stays on screen. */
export function expandSearchQuery(query: string): string {
  const phrase = PHRASES[query.trim().toLowerCase()];
  if (phrase) return phrase;
  // Quoted searches are taken literally.
  if (query.includes('"')) return query;
  return query
    .split(/\s+/)
    .map((word) => ALIASES[word.toLowerCase()] ?? word)
    .join(" ");
}
