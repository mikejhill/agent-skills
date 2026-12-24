# CLI and Library Templates

Copy-paste skeletons for a small CLI that is also a library. Replace `word-stats` and the domain names. Every file here passes `pnpm verify` with the [configuration files](config-files.md). Services and browser apps have their own skeletons in [service.md](service.md) and [browser.md](browser.md).

The project shows the feature layout with layers inside a feature: `stats/` (with `core/` and `adapters/`), `cli/` (the delivery shell), `shared/`, and `main.ts` as the composition root. A one-feature tool may stay flat until a second feature appears.

## src/index.ts

Libraries only. Re-export the deliberate public surface.

```typescript
/** @file Public API of the word-stats library. */

export { AppError, InputError, UsageError } from "./shared/errors.ts";
export {
  FileTextSource,
  StatsService,
  type TextSource,
  type TextStats,
} from "./stats/index.ts";
```

## src/main.ts

Composition root and `bin` entry. An unexpected error rejects the final `await`, so Node prints the stack trace and exits 1.

```typescript
#!/usr/bin/env node
/** @file Composition root: wire concrete adapters and run the CLI. */

import { createRequire } from "node:module";
import process from "node:process";

import { Application, type ExitCode } from "./cli/application.ts";
import { PackageMetadata } from "./cli/package-metadata.ts";
import { FileTextSource, StatsService } from "./stats/index.ts";

/** Builds the object graph and runs one invocation. */
class Main {
  /** Run the CLI and return its exit code; unexpected errors propagate. */
  static async run(argv: readonly string[]): Promise<ExitCode> {
    const metadata: unknown = createRequire(import.meta.url)("../package.json");
    const application = new Application({
      service: new StatsService(new FileTextSource()),
      stdout: process.stdout,
      stderr: process.stderr,
      version: PackageMetadata.version(metadata),
    });
    return application.run(argv);
  }
}

process.exitCode = await Main.run(process.argv.slice(2));
```

## src/shared/errors.ts

```typescript
/** @file Error hierarchy for expected application failures. */

/** Base class for every expected application failure. */
export class AppError extends Error {
  /** Name the subclass so logs and stack traces identify the failure. */
  override get name(): string {
    return this.constructor.name;
  }
}

/** Input cannot be read or is not valid text. */
export class InputError extends AppError {}

/** Command-line arguments are missing or invalid. */
export class UsageError extends AppError {}
```

## src/stats/index.ts

The feature's public surface: the only file other folders import.

```typescript
/** @file Public surface of the stats feature: the only module other features import. */

export { FileTextSource } from "./adapters/file-text-source.ts";
export type { TextStats } from "./core/models.ts";
export type { TextSource } from "./core/ports.ts";
export { StatsService } from "./core/stats-service.ts";
```

## src/stats/core/models.ts

```typescript
/** @file Value objects returned by the statistics use case. */

/** Line and word counts for one text input. */
export interface TextStats {
  readonly source: string;
  readonly lines: number;
  readonly words: number;
}
```

## src/stats/core/ports.ts

```typescript
/** @file Ports the core needs from the outside world. */

/** Supplies the text content of a named input. */
export interface TextSource {
  /** Return the full text of the input, or throw an InputError. */
  read(name: string): Promise<string>;
}
```

## src/stats/core/stats-service.ts

```typescript
/** @file Use case that measures text inputs. */

import type { TextStats } from "./models.ts";
import type { TextSource } from "./ports.ts";

/** Counts lines and words in inputs read through a TextSource. */
export class StatsService {
  readonly #source: TextSource;

  constructor(source: TextSource) {
    this.#source = source;
  }

  /** Return the line and word counts of one input. */
  async measure(name: string): Promise<TextStats> {
    const text = await this.#source.read(name);
    return {
      source: name,
      lines: StatsService.#countLines(text),
      words: StatsService.#countWords(text),
    };
  }

  /** Count lines, treating a final line without a newline as a line. */
  static #countLines(text: string): number {
    if (text === "") {
      return 0;
    }
    const breaks = text.split("\n").length - 1;
    return text.endsWith("\n") ? breaks : breaks + 1;
  }

  /** Count whitespace-separated words. */
  static #countWords(text: string): number {
    return text.split(/\s+/u).filter((word) => word !== "").length;
  }
}
```

## src/stats/adapters/file-text-source.ts

One technology per adapter; it translates technology errors into domain errors.

```typescript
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
      throw new InputError(
        `Cannot read ${name}: ${FileTextSource.#reason(error)}`,
        { cause: error },
      );
    }
  }

  /** Describe a caught file-system error without assuming its shape. */
  static #reason(error: unknown): string {
    if (
      error instanceof Error &&
      "code" in error &&
      typeof error.code === "string"
    ) {
      return error.code;
    }
    return "unknown error";
  }
}
```

## src/cli/command-line.ts

```typescript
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
```

## src/cli/package-metadata.ts

```typescript
/** @file Decode the package.json fields the CLI reports. */

/** Reads validated fields from untrusted package metadata. */
export class PackageMetadata {
  /** Return the version, or "unknown" when the metadata has none. */
  static version(metadata: unknown): string {
    if (
      typeof metadata === "object" &&
      metadata !== null &&
      "version" in metadata &&
      typeof metadata.version === "string"
    ) {
      return metadata.version;
    }
    return "unknown";
  }
}
```

## src/cli/application.ts

Routes commands to features and maps outcomes to exit codes once.

```typescript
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
```

## tests/setup.ts

```typescript
/** @file Per-test cleanup that Vitest options do not cover. */

import { afterEach, vi } from "vitest";

afterEach(() => {
  vi.useRealTimers();
});
```

## tests/stats/core/stats-service.test.ts

Use cases are tested with in-memory fakes of their ports.

```typescript
/** @file Tests for StatsService. */

import * as fc from "fast-check";
import { describe, expect, it } from "vitest";

import { InputError } from "../../../src/shared/errors.ts";
import type { TextSource } from "../../../src/stats/core/ports.ts";
import { StatsService } from "../../../src/stats/core/stats-service.ts";

/** In-memory TextSource fake keyed by input name. */
class FakeTextSource implements TextSource {
  readonly #texts: ReadonlyMap<string, string>;

  constructor(texts: Record<string, string>) {
    this.#texts = new Map(Object.entries(texts));
  }

  /** Return the stored text or fail like the real adapter. */
  read(name: string): Promise<string> {
    const text = this.#texts.get(name);
    return text === undefined
      ? Promise.reject(new InputError(`Cannot read ${name}`))
      : Promise.resolve(text);
  }
}

describe("StatsService.measure", () => {
  it.each([
    { text: "", lines: 0, words: 0 },
    { text: "one", lines: 1, words: 1 },
    { text: "one two\n", lines: 1, words: 2 },
    { text: "a\n\nb c\nd", lines: 4, words: 4 },
  ])(
    "counts $lines lines and $words words in $text",
    async ({ text, lines, words }) => {
      const service = new StatsService(new FakeTextSource({ input: text }));

      const stats = await service.measure("input");

      expect(stats, "stats for the input").toStrictEqual({
        source: "input",
        lines,
        words,
      });
    },
  );

  it("counts every word whatever whitespace separates them", async () => {
    await fc.assert(
      fc.property(
        fc.array(fc.stringMatching(/^[a-z]+$/u), { minLength: 1 }),
        fc.constantFrom(" ", "\t", "\n", " \n "),
        async (words, separator) => {
          const source = new FakeTextSource({ input: words.join(separator) });

          const stats = await new StatsService(source).measure("input");

          expect(stats.words, "word count").toBe(words.length);
        },
      ),
    );
  });

  it("propagates InputError from the source", async () => {
    const service = new StatsService(new FakeTextSource({}));

    await expect(service.measure("missing")).rejects.toThrow(InputError);
  });
});
```

## tests/stats/adapters/file-text-source.test.ts

Adapters are tested against the real technology, here a temporary directory.

```typescript
/** @file Tests for FileTextSource against the real file system. */

import { mkdtemp, rm, writeFile } from "node:fs/promises";
import { tmpdir } from "node:os";
import { join } from "node:path";

import { afterEach, beforeEach, describe, expect, it } from "vitest";

import { InputError } from "../../../src/shared/errors.ts";
import { FileTextSource } from "../../../src/stats/adapters/file-text-source.ts";

describe("FileTextSource.read", () => {
  let directory = "";

  beforeEach(async () => {
    directory = await mkdtemp(join(tmpdir(), "word-stats-"));
  });

  afterEach(async () => {
    await rm(directory, { recursive: true, force: true });
  });

  it("returns the file's UTF-8 text", async () => {
    const path = join(directory, "input.txt");
    await writeFile(path, "héllo\n", { encoding: "utf8" });

    const text = await new FileTextSource().read(path);

    expect(text, "file content").toBe("héllo\n");
  });

  it("throws InputError naming the code for a missing file", async () => {
    const path = join(directory, "missing.txt");

    await expect(new FileTextSource().read(path)).rejects.toThrow(
      new InputError(`Cannot read ${path}: ENOENT`),
    );
  });
});
```

## tests/cli/command-line.test.ts

```typescript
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
```

## tests/cli/package-metadata.test.ts

```typescript
/** @file Tests for PackageMetadata. */

import { describe, expect, it } from "vitest";

import { PackageMetadata } from "../../src/cli/package-metadata.ts";

describe("PackageMetadata.version", () => {
  it("returns the declared version", () => {
    expect(PackageMetadata.version({ version: "1.2.3" }), "version").toBe(
      "1.2.3",
    );
  });

  it.each([{ metadata: null }, { metadata: "1.2.3" }, { metadata: {} }])(
    "returns unknown for $metadata",
    ({ metadata }) => {
      expect(PackageMetadata.version(metadata), "version").toBe("unknown");
    },
  );
});
```

## tests/cli/application.test.ts

```typescript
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
```

## tests/e2e/cli.test.ts

```typescript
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
```

## tests/performance/stats-service.bench.ts

```typescript
/** @file Performance budgets for StatsService. */

import { describe, expect, it } from "vitest";

import { StatsService, type TextSource } from "../../src/stats/index.ts";

/** Serves one large text from memory, so only the use case is measured. */
class LargeTextSource implements TextSource {
  readonly #text = "lorem ipsum dolor\n".repeat(10_000);

  /** Return the same text for every name. */
  read(): Promise<string> {
    return Promise.resolve(this.#text);
  }
}

describe("StatsService.measure", () => {
  it("handles 10,000 lines within the budget", async ({ bench }) => {
    const service = new StatsService(new LargeTextSource());

    const result = await bench("measure 10,000 lines", async () => {
      await service.measure("input");
    }).run();

    expect(result.latency.p99, "p99 latency in ms").toBeLessThan(50);
  });
});
```

## scripts/count-sources.ts

A Script-mode file: run with `node scripts/count-sources.ts`.

```typescript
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
```
