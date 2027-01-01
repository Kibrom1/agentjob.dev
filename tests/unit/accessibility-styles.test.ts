import { readdirSync, readFileSync } from "node:fs";
import { join } from "node:path";
import { describe, expect, it } from "vitest";

const files = (dir: string): string[] =>
  readdirSync(dir, { withFileTypes: true }).flatMap((entry) =>
    entry.isDirectory() ? files(join(dir, entry.name)) : entry.name.endsWith(".tsx") ? [join(dir, entry.name)] : [],
  );

const lines = files("src").flatMap((file) =>
  readFileSync(file, "utf8")
    .split("\n")
    .map((line, index) => ({ at: `${file}:${index + 1}`, line })),
);

describe("muted text contrast", () => {
  // zinc-500 on the dark background is 4.1:1, under the 4.5:1 that small text needs.
  it("always gives zinc-500 text a lighter dark-mode colour", () => {
    const missing = lines.filter(
      ({ line }) => /(?<![:\w-])text-zinc-500(?![\w-])/.test(line) && !line.includes("dark:text-"),
    );
    expect(missing.map((entry) => entry.at)).toEqual([]);
  });
});
