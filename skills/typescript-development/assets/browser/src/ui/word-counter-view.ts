/** @file View that connects the word counter to the page. */

import type { WordCounter } from "../word-count/index.ts";

/** Renders the input and live count into a container. */
export class WordCounterView {
  readonly #counter: WordCounter;
  readonly #input = document.createElement("textarea");
  readonly #output = document.createElement("output");

  constructor(counter: WordCounter) {
    this.#counter = counter;
  }

  /** Attach the view to a container and start listening. */
  mount(container: Element): void {
    const heading = document.createElement("h1");
    heading.textContent = "Word Counter";
    const label = document.createElement("label");
    label.textContent = "Text";
    this.#input.id = "text";
    label.htmlFor = this.#input.id;
    this.#input.addEventListener("input", () => {
      this.#counter.update(this.#input.value);
      this.#render();
    });

    container.replaceChildren(heading, label, this.#input, this.#output);
    this.#render();
  }

  /** Show the current count. */
  #render(): void {
    this.#output.textContent = `Words: ${String(this.#counter.count)}`;
  }
}
