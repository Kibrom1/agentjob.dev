import { describe, expect, it } from "vitest";
import { isRemoteLabel, resolveCountry, resolvePlace } from "@/lib/geo";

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

describe("resolvePlace", () => {
  it("does not give a country code as the region", () => {
    expect(resolvePlace("London, UK")).toEqual({ locality: "London", country: { code: "GB", name: "United Kingdom" } });
    expect(resolvePlace("Austin, TX")?.region).toBe("TX");
  });

  it("does not give a country's name as the town", () => {
    expect(resolvePlace("United States")).toEqual({ country: { code: "US", name: "United States" } });
    expect(resolvePlace("Costa Rica")?.locality).toBeUndefined();
    expect(resolvePlace("Singapore")?.locality).toBe("Singapore");
  });
});

describe("isRemoteLabel with the country first", () => {
  it.each(["US-Remote", "United States - Remote", "Canada – Remote"])("reads %j as an arrangement", (label) => {
    expect(isRemoteLabel(label)).toBe(true);
  });

  it("keeps a city with a remote suffix as a place", () => {
    expect(isRemoteLabel("New York - Remote")).toBe(false);
  });
});
