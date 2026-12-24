/** @file Tests for WordCounterView in a simulated DOM. */

import { describe, expect, it } from "vitest";

import { WordCounterView } from "../../src/ui/word-counter-view.ts";
import { WordCounter } from "../../src/word-count/index.ts";

/** A mounted view that is driven the way a user would. */
class ViewHarness {
  readonly #container = document.createElement("div");

  constructor() {
    new WordCounterView(new WordCounter()).mount(this.#container);
  }

  /** Text of the live count. */
  get count(): string | null | undefined {
    return this.#container.querySelector("output")?.textContent;
  }

  /** Replace the input's text as typing does. */
  type(text: string): void {
    const input = this.#container.querySelector("textarea");
    if (input === null) {
      throw new Error("View has no text input");
    }
    input.value = text;
    input.dispatchEvent(new Event("input"));
  }
}

describe("WordCounterView", () => {
  it("updates the count while the user types", () => {
    const view = new ViewHarness();

    view.type("a b");

    expect(view.count, "count").toBe("Words: 2");
  });
});
