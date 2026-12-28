import { describe, expect, it } from "vitest";
import { moveCompanyIntroLast, tidyMarkdown } from "@/lib/description";

const role = "## **About the role**\n\n" + "You will build agents. ".repeat(12).trim();

describe("moveCompanyIntroLast", () => {
  it.each(["## **About Anthropic**", "**About Databricks**", "# **About Us**", "## **Who are we?**", "**About Us:**"])(
    "moves an opening %s section after the role",
    (heading) => {
      expect(moveCompanyIntroLast(`${heading}\n\nWe are great.\n\n${role}`)).toBe(`${role}\n\n${heading}\n\nWe are great.`);
    },
  );

  it.each([
    ["the intro is not first", `${role}\n\n**About OpenAI**\n\nText.`],
    ["no later heading says where it ends", "**About Us**\n\n" + "Everything in one section. ".repeat(20)],
    ["too little would be left", "**About Us**\n\nWe are great.\n\n## Apply\n\nNow."],
    ["the heading is about the role", `${role}`],
  ])("leaves the text alone when %s", (_why, text) => {
    expect(moveCompanyIntroLast(text)).toBe(text);
  });
});

describe("tidyMarkdown", () => {
  it.each([
    ["**Field of study:**A field", "**Field of study:** A field"],
    ["***PLEASE NOTE:****Our policy*", "***PLEASE NOTE:*** *Our policy*"],
    ["**PLEASE NOTE:***Our policy*", "**PLEASE NOTE:** *Our policy*"],
    ["Text ****: more", "Text : more"],
    ["**PLEASE NOTE****:**Due to", "**PLEASE NOTE:** Due to"],
    ["## \nBody", "Body"],
  ])("repairs %j", (input, expected) => {
    expect(tidyMarkdown(input)).toBe(expected);
  });

  it.each(["**bold** text", "a **b**c", "**Note:** fine", "- item (**x**)", "## Heading\n\nBody"])("leaves %j alone", (text) => {
    expect(tidyMarkdown(text)).toBe(text);
  });
});
