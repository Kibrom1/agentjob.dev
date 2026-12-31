import { describe, expect, it } from "vitest";
import { expandSearchQuery } from "@/lib/search-terms";

describe("expandSearchQuery", () => {
  it.each([
    ["k8s", "kubernetes"],
    ["agent engineer SF", 'agent engineer "san francisco"'],
    ["Senior", "senior or sr"],
    ["SF", 'sf or "san francisco"'],
    ["Front End", 'frontend or "front end"'],
    ["python", "python"],
    ["fullstack", 'fullstack or "full stack"'],
    ["Back-End engineer", 'backend engineer or "back end" engineer'],
    ["multiagent", 'multiagent or "multi agent"'],
    ["multi-agent k8s", 'multiagent kubernetes or "multi agent" kubernetes'],
    [
      "fullstack multi agent",
      'fullstack multiagent or fullstack "multi agent" or "full stack" multiagent or "full stack" "multi agent"',
    ],
    ["python -backend", "python -backend"],
    ['"backend"', '"backend"'],
    ["backendless", "backendless"],
    ['"sr sf"', '"sr sf"'],
    ["-k8s", "-k8s"],
    ["Software Engineer - Agents", "Software Engineer Agents"],
    ["engineer -- agents -", "engineer agents"],
    ["- backend", 'backend or "back end"'],
    ["Full-Stack Engineer - SF", 'fullstack Engineer "san francisco" or "full stack" Engineer "san francisco"'],
  ])("sends %j as %j", (typed, sent) => {
    expect(expandSearchQuery(typed)).toBe(sent);
  });

  it("leaves a query alone rather than let the database cut it off", () => {
    const long = `backend ${"x".repeat(150)}`;
    expect(expandSearchQuery(long)).toBe(long);
  });
});
