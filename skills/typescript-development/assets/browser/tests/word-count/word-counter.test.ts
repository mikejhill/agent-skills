/** @file Tests for WordCounter. */

import { describe, expect, it } from "vitest";

import { WordCounter } from "../../src/word-count/index.ts";

describe("WordCounter.count", () => {
  it.each([
    { text: "", count: 0 },
    { text: "one", count: 1 },
    { text: " one\n two ", count: 2 },
  ])("is $count for $text", ({ text, count }) => {
    const counter = new WordCounter();

    counter.update(text);

    expect(counter.count, "word count").toBe(count);
  });
});
