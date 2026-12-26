/** @file TextSource adapter backed by the local file system. */

import { readFile } from "node:fs/promises";

import { InputError } from "../../shared/errors.ts";
import type { TextSource } from "../core/ports.ts";

/** Reads UTF-8 text files from disk. */
export class FileTextSource implements TextSource {
  /** Return the file's text, translating file-system failures into InputError. */
  async read(name: string): Promise<string> {
    try {
      return await readFile(name, { encoding: "utf8" });
    } catch (error: unknown) {
      throw new InputError(`Cannot read ${name}: ${String(error)}`, {
        cause: error,
      });
    }
  }
}
