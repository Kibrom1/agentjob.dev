import Link from "next/link";
import type { Route } from "next";

type PaginationProps = {
  page: number;
  pageCount: number;
  total: number;
  pageSize: number;
  hrefForPage: (page: number) => Route;
};

/** "21–40 of 238", falling back to the page number past the last result. */
export function resultRange(page: number, pageSize: number, total: number): string {
  const first = (page - 1) * pageSize + 1;
  if (first > total) return `Page ${page}`;
  return `${first}–${Math.min(page * pageSize, total)} of ${total.toLocaleString("en-US")}`;
}

const LINK_CLASSES =
  "inline-flex h-9 items-center rounded-lg border border-zinc-200 px-3 text-sm font-medium transition-colors hover:border-zinc-400 dark:border-zinc-800 dark:hover:border-zinc-600";
const DISABLED_CLASSES =
  "inline-flex h-9 items-center rounded-lg border border-zinc-100 px-3 text-sm text-zinc-300 dark:border-zinc-900 dark:text-zinc-700";

export function Pagination({ page, pageCount, total, pageSize, hrefForPage }: PaginationProps) {
  if (pageCount <= 1) return null;

  const hasPrevious = page > 1;
  const hasNext = page < pageCount;

  return (
    <nav aria-label="Pagination" className="flex items-center justify-between gap-4">
      {hasPrevious ? (
        <Link href={hrefForPage(page - 1)} rel="prev" className={LINK_CLASSES}>
          ← Newer
        </Link>
      ) : (
        <span aria-hidden="true" className={DISABLED_CLASSES}>
          ← Newer
        </span>
      )}
      <p className="font-mono text-xs text-zinc-500 dark:text-zinc-400">
        {resultRange(page, pageSize, total)}
      </p>
      {hasNext ? (
        <Link href={hrefForPage(page + 1)} rel="next" className={LINK_CLASSES}>
          Older →
        </Link>
      ) : (
        <span aria-hidden="true" className={DISABLED_CLASSES}>
          Older →
        </span>
      )}
    </nav>
  );
}
