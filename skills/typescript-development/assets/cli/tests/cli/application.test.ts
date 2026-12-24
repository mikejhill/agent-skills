/** @file Tests for Application exit codes and output streams. */

import { describe, expect, it } from "vitest";

import {
  Application,
  ExitCode,
  type TextWriter,
} from "../../src/cli/application.ts";
import { InputError } from "../../src/shared/errors.ts";
import { StatsService, type TextSource } from "../../src/stats/index.ts";

/** TextWriter that records everything written to it. */
class CapturedWriter implements TextWriter {
  text = "";

  /** Append text to the captured output. */
  write(text: string): void {
    this.text += text;
  }
}

/** TextSource fake that serves fixed text or a fixed failure. */
class StubTextSource implements TextSource {
  readonly #outcome: string | Error;

  constructor(outcome: string | Error) {
    this.#outcome = outcome;
  }

  /** Resolve with the text or reject with the error. */
  read(): Promise<string> {
    return typeof this.#outcome === "string"
      ? Promise.resolve(this.#outcome)
      : Promise.reject(this.#outcome);
  }
}

/** An Application around a stub source, with captured streams. */
class ApplicationHarness {
  readonly stdout = new CapturedWriter();
  readonly stderr = new CapturedWriter();
  readonly app: Application;

  constructor(outcome: string | Error) {
    this.app = new Application({
      service: new StatsService(new StubTextSource(outcome)),
      stdout: this.stdout,
      stderr: this.stderr,
      version: "1.2.3",
    });
  }
}

describe("Application.run", () => {
  it("writes JSON results to stdout and exits 0", async () => {
    const { app, stdout, stderr } = new ApplicationHarness("a b\n");

    const code = await app.run(["in.txt"]);

    expect(code, "exit code").toBe(ExitCode.success);
    expect(JSON.parse(stdout.text), "stdout JSON").toStrictEqual([
      { source: "in.txt", lines: 1, words: 2 },
    ]);
    expect(stderr.text, "stderr").toBe("");
  });

  it.each([
    { argv: ["--help"], expected: "Usage: word-stats" },
    { argv: ["--version"], expected: "1.2.3" },
  ])(
    "answers $argv on stdout without reading input",
    async ({ argv, expected }) => {
      const { app, stdout } = new ApplicationHarness(
        new Error("must not be read"),
      );

      const code = await app.run(argv);

      expect(code, "exit code").toBe(ExitCode.success);
      expect(stdout.text, "stdout").toContain(expected);
    },
  );

  it("reports a usage error on stderr with exit 2", async () => {
    const { app, stdout, stderr } = new ApplicationHarness("");

    const code = await app.run([]);

    expect(code, "exit code").toBe(ExitCode.usage);
    expect(stderr.text, "stderr").toContain("Usage: word-stats");
    expect(stdout.text, "stdout").toBe("");
  });

  it("reports an AppError on stderr with exit 1", async () => {
    const { app, stderr } = new ApplicationHarness(
      new InputError("Cannot read in.txt: ENOENT"),
    );

    const code = await app.run(["in.txt"]);

    expect(code, "exit code").toBe(ExitCode.failure);
    expect(stderr.text, "stderr").toBe("Cannot read in.txt: ENOENT\n");
  });

  it("rethrows unexpected errors to the bootstrap", async () => {
    const { app } = new ApplicationHarness(new RangeError("bug"));

    await expect(app.run(["in.txt"])).rejects.toThrow(RangeError);
  });
});
