/** @file End-to-end tests of the built CLI in a separate process. */

import { spawnSync } from "node:child_process";
import { mkdtemp, rm, writeFile } from "node:fs/promises";
import { tmpdir } from "node:os";
import path from "node:path";
import process from "node:process";

import { afterEach, beforeEach, describe, expect, it } from "vitest";

/** Observable result of one CLI process. */
interface CliResult {
  readonly code: number | null;
  readonly stdout: string;
  readonly stderr: string;
}

/** Runs the built entry point the way a user would, without a shell. */
class BuiltCli {
  static readonly #entry = path.resolve("dist/main.js");

  /** Run the CLI in a directory and capture its result. */
  static run(directory: string, argv: readonly string[]): CliResult {
    const result = spawnSync(process.execPath, [BuiltCli.#entry, ...argv], {
      cwd: directory,
      encoding: "utf8",
      timeout: 10_000,
    });
    return {
      code: result.status,
      stdout: result.stdout,
      stderr: result.stderr,
    };
  }
}

describe("word-stats", () => {
  let directory = "";

  beforeEach(async () => {
    directory = await mkdtemp(path.join(tmpdir(), "word-stats-e2e-"));
  });

  afterEach(async () => {
    await rm(directory, { recursive: true, force: true });
  });

  it("prints JSON statistics for a file", async () => {
    await writeFile(path.join(directory, "in.txt"), "a b\n", {
      encoding: "utf8",
    });

    const result = BuiltCli.run(directory, ["in.txt"]);

    expect(result, "process result").toStrictEqual({
      code: 0,
      stdout: '[{"source":"in.txt","lines":1,"words":2}]\n',
      stderr: "",
    });
  });

  it.each([
    { argv: ["missing.txt"], code: 1, message: "Cannot read missing.txt" },
    { argv: ["--unknown"], code: 2, message: "Usage: word-stats" },
  ])("exits $code for $argv", ({ argv, code, message }) => {
    const result = BuiltCli.run(directory, argv);

    expect(result.code, "exit code").toBe(code);
    expect(result.stdout, "stdout").toBe("");
    expect(result.stderr, "stderr").toContain(message);
  });
});
