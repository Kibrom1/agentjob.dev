import { describe, expect, it } from "vitest";
import { isRemoteLabel, resolveCountry } from "@/lib/geo";

describe("resolveCountry", () => {
  it.each([
    ["US Remote", "US"],
    ["Remote US", "US"],
    ["Canada Remote", "CA"],
    ["NYC", "US"],
    ["SF", "US"],
    ["San Francisco Bay Area", "US"],
    ["Sunnyvale", "US"],
    ["Seoul", "KR"],
    ["Madrid, ES", "ES"],
    ["Warsaw, IN", "US"],
  ])("reads %j as %s", (location, code) => {
    expect(resolveCountry(location)?.code).toBe(code);
  });

  it("does not guess when no country is named", () => {
    expect(resolveCountry("Remote")).toBeNull();
    expect(resolveCountry("Remote, North America")).toBeNull();
  });
});

describe("isRemoteLabel", () => {
  it("treats a country followed by Remote as an arrangement, not a place", () => {
    expect(isRemoteLabel("US Remote")).toBe(true);
    expect(isRemoteLabel("Remote - US")).toBe(true);
    expect(isRemoteLabel("San Francisco Remote")).toBe(false);
  });
});
