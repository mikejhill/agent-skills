/** @file Print the number of TypeScript source files under src/. */

import { readdir } from "node:fs/promises";
import process from "node:process";

/** Counts .ts files under a directory tree. */
class SourceCounter {
  readonly #root: string;

  constructor(root: string) {
    this.#root = root;
  }

  /** Return the number of .ts files below the root. */
  async count(): Promise<number> {
    const entries = await readdir(this.#root, { recursive: true });
    return entries.filter((entry) => entry.endsWith(".ts")).length;
  }
}

process.stdout.write(`${String(await new SourceCounter("src").count())}\n`);
