/** @file Use case that measures text inputs. */

import type { TextStats } from "./models.ts";
import type { TextSource } from "./ports.ts";

/** Counts lines and words in inputs read through a TextSource. */
export class StatsService {
  readonly #source: TextSource;

  constructor(source: TextSource) {
    this.#source = source;
  }

  /** Return the line and word counts of one input. */
  async measure(name: string): Promise<TextStats> {
    const text = await this.#source.read(name);
    return {
      source: name,
      lines: StatsService.#countLines(text),
      words: StatsService.#countWords(text),
    };
  }

  /** Count lines, treating a final line without a newline as a line. */
  static #countLines(text: string): number {
    if (text === "") {
      return 0;
    }
    const breaks = text.split("\n").length - 1;
    return text.endsWith("\n") ? breaks : breaks + 1;
  }

  /** Count whitespace-separated words. */
  static #countWords(text: string): number {
    return text.split(/\s+/u).filter((word) => word !== "").length;
  }
}
