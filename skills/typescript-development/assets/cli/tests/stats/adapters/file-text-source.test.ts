/** @file Tests for FileTextSource against the real file system. */

import { mkdtemp, rm, writeFile } from "node:fs/promises";
import { tmpdir } from "node:os";
import path from "node:path";

import { afterEach, beforeEach, describe, expect, it } from "vitest";

import { InputError } from "../../../src/shared/errors.ts";
import { FileTextSource } from "../../../src/stats/adapters/file-text-source.ts";

describe("FileTextSource.read", () => {
  let directory = "";

  beforeEach(async () => {
    directory = await mkdtemp(path.join(tmpdir(), "word-stats-"));
  });

  afterEach(async () => {
    await rm(directory, { recursive: true, force: true });
  });

  it("returns the file's UTF-8 text", async () => {
    const file = path.join(directory, "input.txt");
    await writeFile(file, "héllo\n", { encoding: "utf8" });

    const text = await new FileTextSource().read(file);

    expect(text, "file content").toBe("héllo\n");
  });

  it("throws InputError with the reason for a missing file", async () => {
    const missing = path.join(directory, "missing.txt");

    const reading = new FileTextSource().read(missing);

    await expect(reading).rejects.toBeInstanceOf(InputError);
    await expect(reading).rejects.toThrow("ENOENT");
  });
});
