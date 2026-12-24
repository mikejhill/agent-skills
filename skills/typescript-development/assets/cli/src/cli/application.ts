/** @file Application boundary: run a command and map outcomes to exit codes. */

import { AppError, UsageError } from "../shared/errors.ts";
import type { StatsService } from "../stats/index.ts";
import { type Command, CommandLine } from "./command-line.ts";

/** Destination for text output, such as process.stdout. */
export interface TextWriter {
  /** Write text without adding a newline. */
  write(text: string): unknown;
}

/** Collaborators the application needs, supplied by the composition root. */
export interface ApplicationDependencies {
  readonly service: StatsService;
  readonly stdout: TextWriter;
  readonly stderr: TextWriter;
  readonly version: string;
}

/** Exit codes shared by every command. */
export const ExitCode = {
  success: 0,
  failure: 1,
  usage: 2,
} as const;

/** Exit code values. */
export type ExitCode = (typeof ExitCode)[keyof typeof ExitCode];

/** Parses arguments, runs the use case, and reports results. */
export class Application {
  readonly #deps: ApplicationDependencies;

  constructor(deps: ApplicationDependencies) {
    this.#deps = deps;
  }

  /** Run one invocation and return its exit code; never throws for expected failures. */
  async run(argv: readonly string[]): Promise<ExitCode> {
    try {
      return await this.#dispatch(CommandLine.parse(argv));
    } catch (error: unknown) {
      if (error instanceof UsageError) {
        this.#deps.stderr.write(`${error.message}\n${CommandLine.usage}\n`);
        return ExitCode.usage;
      }
      if (error instanceof AppError) {
        this.#deps.stderr.write(`${error.message}\n`);
        return ExitCode.failure;
      }
      throw error;
    }
  }

  /** Execute a parsed command. */
  async #dispatch(command: Command): Promise<ExitCode> {
    switch (command.kind) {
      case "help":
        this.#deps.stdout.write(`${CommandLine.usage}\n`);
        return ExitCode.success;
      case "version":
        this.#deps.stdout.write(`${this.#deps.version}\n`);
        return ExitCode.success;
      case "run": {
        const results = await Promise.all(
          command.inputs.map(async (input) =>
            this.#deps.service.measure(input),
          ),
        );
        this.#deps.stdout.write(`${JSON.stringify(results)}\n`);
        return ExitCode.success;
      }
    }
  }
}
