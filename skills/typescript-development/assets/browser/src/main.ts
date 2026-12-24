/** @file Composition root: build the app and mount it on the page. */

import { WordCounterView } from "./ui/word-counter-view.ts";
import { WordCounter } from "./word-count/index.ts";

/** Builds the object graph and mounts the view. */
class Main {
  /** Start the app; a missing mount point is a programming error. */
  static run(page: Document): void {
    const container = page.querySelector("#app");
    if (container === null) {
      throw new Error("Page has no #app element");
    }
    new WordCounterView(new WordCounter()).mount(container);
  }
}

Main.run(document);
