/** @file Tests for CommandLine. */

import { describe, expect, it } from "vitest";

import { CommandLine } from "../../src/cli/command-line.ts";
import { UsageError } from "../../src/shared/errors.ts";

describe("CommandLine.parse", () => {
  it.each([
    { argv: ["--help"], expected: { kind: "help" } },
    { argv: ["-h", "file.txt"], expected: { kind: "help" } },
    { argv: ["--version"], expected: { kind: "version" } },
    {
      argv: ["a.txt", "b.txt"],
      expected: { kind: "run", inputs: ["a.txt", "b.txt"] },
    },
  ])("parses $argv", ({ argv, expected }) => {
    expect(
      CommandLine.parse(argv),
      `command for ${argv.join(" ")}`,
    ).toStrictEqual(expected);
  });

  it.each([{ argv: [] }, { argv: ["--unknown", "a.txt"] }])(
    "rejects $argv with UsageError",
    ({ argv }) => {
      expect(() => CommandLine.parse(argv)).toThrow(UsageError);
    },
  );
});
