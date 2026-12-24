/** @file Parse command-line arguments into a typed command. */

import { parseArgs } from "node:util";

import { UsageError } from "../shared/errors.ts";

/** A parsed request to the application. */
export type Command =
  | { readonly kind: "help" }
  | { readonly kind: "version" }
  | { readonly kind: "run"; readonly inputs: readonly string[] };

/** Options and positionals as returned by parseArgs. */
interface RawArguments {
  readonly values: {
    readonly help?: boolean | undefined;
    readonly version?: boolean | undefined;
  };
  readonly positionals: readonly string[];
}

/** Turns argv into commands; never touches the process. */
export class CommandLine {
  /** Usage text shown for --help and after usage errors. */
  static readonly usage = "Usage: word-stats [--help] [--version] <file>...";

  /**
   * Parse argv without the node and script paths.
   *
   * @throws {UsageError} An option is unknown or no input file is given.
   */
  static parse(argv: readonly string[]): Command {
    const { values, positionals } = CommandLine.#tokenize(argv);
    if (values.help === true) {
      return { kind: "help" };
    }
    if (values.version === true) {
      return { kind: "version" };
    }
    if (positionals.length === 0) {
      throw new UsageError("At least one input file is required");
    }
    return { kind: "run", inputs: positionals };
  }

  /** Split argv into options and positionals, translating parser errors. */
  static #tokenize(argv: readonly string[]): RawArguments {
    try {
      return parseArgs({
        args: [...argv],
        strict: true,
        allowPositionals: true,
        options: {
          help: { type: "boolean", short: "h" },
          version: { type: "boolean" },
        },
      });
    } catch (error: unknown) {
      const message = error instanceof Error ? error.message : String(error);
      throw new UsageError(message, { cause: error });
    }
  }
}
