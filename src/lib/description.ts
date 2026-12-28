const INTRO_HEADING =
  /^\s*(?:#{1,6}\s*)?[*_]{0,2}\s*(?:who (?:are we|we are)\??|about (?:us|the company|anthropic|openai|databricks|vercel|scale(?: ai)?|langchain|llamaindex|cohere))\s*:?\s*[*_]{0,2}\s*:?\s*$/i;
const HEADING = /^\s*(?:#{1,6}\s|\*\*[^\n]{0,80}\*\*\s*:?\s*$)/;
/** Below this there is no role description left to move up. */
const MIN_REMAINDER = 200;

/**
 * Many postings open with several paragraphs about the company, which pushes
 * the role below the fold. Moves such an opening section to the end. Display
 * only, and only when a later heading marks where the section stops.
 */
export function moveCompanyIntroLast(markdown: string): string {
  const lines = markdown.split("\n");
  if (!INTRO_HEADING.test(lines[0] ?? "")) return markdown;
  const next = lines.findIndex((line, index) => index > 0 && HEADING.test(line) && !INTRO_HEADING.test(line));
  if (next === -1) return markdown;

  const rest = lines.slice(next).join("\n").trim();
  if (rest.length < MIN_REMAINDER) return markdown;
  return `${rest}\n\n${lines.slice(0, next).join("\n").trim()}`;
}

/** Bold ending in punctuation and run into the next word, which Markdown then shows as literal asterisks. */
const RUN_ON_BOLD = /(\*\*(?=[^\s*])[^*\n]*?[^\p{L}\p{N}\s*]\*\*)(?=[\p{L}\p{N}]|\*[^*\s])/gu;

const BOLD_ITALIC_BEFORE_ITALIC = /(\*\*\*[^*\s][^*\n]*?\*\*\*)(?=\*[^*\s])/g;

/**
 * Repairs Markdown converted from job-board HTML: bold run into the next word,
 * and bold or headings with nothing in them.
 */
export function tidyMarkdown(markdown: string): string {
  return markdown
    .replace(BOLD_ITALIC_BEFORE_ITALIC, "$1 ")
    // Two bold runs side by side are one.
    .replace(/(?<=[^\s*])\*{4}(?=[^\s*])/g, "")
    .replace(/(?<=^|\s)\*{4,}(?=[\s:.,;]|$)/gm, "")
    .replace(RUN_ON_BOLD, "$1 ")
    .replace(/^#{1,6}[ \t]*(?:\*\*[ \t]*\*\*)?[ \t]*$\n?/gm, "");
}
