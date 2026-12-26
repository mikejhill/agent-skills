/** @file Count words in free text. */

/** Keeps the current text and its word count. */
export class WordCounter {
  #text = "";

  /** Replace the text to count. */
  update(text: string): void {
    this.#text = text;
  }

  /** Number of whitespace-separated words in the current text. */
  get count(): number {
    return this.#text.split(/\s+/u).filter((word) => word !== "").length;
  }
}
