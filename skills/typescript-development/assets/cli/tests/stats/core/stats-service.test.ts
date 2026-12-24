/** @file Tests for StatsService. */

import * as fc from "fast-check";
import { describe, expect, it } from "vitest";

import { InputError } from "../../../src/shared/errors.ts";
import type { TextSource } from "../../../src/stats/core/ports.ts";
import { StatsService } from "../../../src/stats/core/stats-service.ts";

/** In-memory TextSource fake keyed by input name. */
class FakeTextSource implements TextSource {
  readonly #texts: ReadonlyMap<string, string>;

  constructor(texts: Record<string, string>) {
    this.#texts = new Map(Object.entries(texts));
  }

  /** Return the stored text or fail like the real adapter. */
  read(name: string): Promise<string> {
    const text = this.#texts.get(name);
    return text === undefined
      ? Promise.reject(new InputError(`Cannot read ${name}`))
      : Promise.resolve(text);
  }
}

describe("StatsService.measure", () => {
  it.each([
    { text: "", lines: 0, words: 0 },
    { text: "one", lines: 1, words: 1 },
    { text: "one two\n", lines: 1, words: 2 },
    { text: "a\n\nb c\nd", lines: 4, words: 4 },
  ])(
    "counts $lines lines and $words words in $text",
    async ({ text, lines, words }) => {
      const service = new StatsService(new FakeTextSource({ input: text }));

      const stats = await service.measure("input");

      expect(stats, "stats for the input").toStrictEqual({
        source: "input",
        lines,
        words,
      });
    },
  );

  it("counts every word whatever whitespace separates them", async () => {
    await fc.assert(
      fc.property(
        fc.array(fc.stringMatching(/^[a-z]+$/u), { minLength: 1 }),
        fc.constantFrom(" ", "\t", "\n", " \n "),
        async (words, separator) => {
          const source = new FakeTextSource({ input: words.join(separator) });

          const stats = await new StatsService(source).measure("input");

          expect(stats.words, "word count").toBe(words.length);
        },
      ),
    );
  });

  it("propagates InputError from the source", async () => {
    const service = new StatsService(new FakeTextSource({}));

    await expect(service.measure("missing")).rejects.toThrow(InputError);
  });
});
