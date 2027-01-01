import { describe, expect, it } from "vitest";
import { z } from "@/lib/zod";

describe("zod in the browser", () => {
  it("does not probe for eval, which the CSP would report", () => {
    expect(z.config().jitless).toBe(true);
  });
});
