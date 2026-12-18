# FullProject Templates

Copy-paste skeletons for a FullProject, here a small CLI that is also a library. Replace `word-stats` and the domain names. Every file here passes `pnpm check` with the configuration in [project-setup.md](project-setup.md), on Node 26 and pnpm 12.

The project shows the feature layout with layers inside a feature: `stats/` (the feature, with `core/` and `adapters/`), `cli/` (the delivery shell), `shared/`, and `main.ts` as the composition root. A real one-feature tool may stay flat until a second feature appears; the template shows the structure it grows into.

## src/index.ts

Libraries only. Re-export the deliberate public surface from each feature's `index.ts` and `shared/`.

```typescript
/** @file Public API of the word-stats library. */

export { AppError, InputError, UsageError } from "./shared/errors.js";
export {
  FileTextSource,
  StatsService,
  type TextSource,
  type TextStats,
} from "./stats/index.js";
```

## src/main.ts

Composition root and `bin` entry: the only module with start-up side effects. It imports features only through their `index.ts` and decodes package metadata instead of casting it.

```typescript
#!/usr/bin/env node
/** @file Composition root: wire concrete adapters and run the CLI. */

import { createRequire } from "node:module";

import { Application, ExitCode } from "./cli/application.js";
import { FileTextSource, StatsService } from "./stats/index.js";

const metadata: unknown = createRequire(import.meta.url)("../package.json");
const version =
  typeof metadata === "object" &&
  metadata !== null &&
  "version" in metadata &&
  typeof metadata.version === "string"
    ? metadata.version
    : "unknown";

const application = new Application({
  service: new StatsService(new FileTextSource()),
  stdout: process.stdout,
  stderr: process.stderr,
  version,
});

application.run(process.argv.slice(2)).then(
  (code) => {
    process.exitCode = code;
  },
  (error: unknown) => {
    process.stderr.write(
      `${error instanceof Error ? (error.stack ?? error.message) : String(error)}\n`,
    );
    process.exitCode = ExitCode.failure;
  },
);
```

## src/shared/errors.ts

Shared by every feature; `shared/` imports no feature.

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

export { FileTextSource } from "./adapters/file-text-source.js";
export type { TextStats } from "./core/models.js";
export type { TextSource } from "./core/ports.js";
export { StatsService } from "./core/stats-service.js";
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

Ports are narrow interfaces named for the core's need.

```typescript
/** @file Ports the core needs from the outside world. */

/** Supplies the text content of a named input. */
export interface TextSource {
  /** Return the full text of the input, or throw an InputError. */
  read(name: string): Promise<string>;
}
```

## src/stats/core/stats-service.ts

A use case: a class with injected ports and `#private` state.

```typescript
/** @file Use case that measures text inputs. */

import type { TextStats } from "./models.js";
import type { TextSource } from "./ports.js";

/** Count lines and words in inputs read through a TextSource. */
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

import { InputError } from "../../shared/errors.js";
import type { TextSource } from "../core/ports.js";

/** Read UTF-8 text files from disk. */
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

The delivery shell. Parsing is a stateless function: typescript-eslint rejects static-only classes. See [cli.md](cli.md).

```typescript
/** @file Parse command-line arguments into a typed command. */

import { parseArgs } from "node:util";

import { UsageError } from "../shared/errors.js";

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

/** Usage text shown for --help and after usage errors. */
export const USAGE = "Usage: word-stats [--help] [--version] <file>...";

/** Turn argv (without the node and script paths) into a Command; throws UsageError. */
export function parseCommandLine(argv: readonly string[]): Command {
  const { values, positionals } = tokenize(argv);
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

/** Run node:util parseArgs, translating its errors into UsageError. */
function tokenize(argv: readonly string[]): RawArguments {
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
```

## src/cli/application.ts

Routes commands to features and maps outcomes to exit codes once, at the boundary; streams are injected.

```typescript
/** @file Application boundary: run a command and map outcomes to exit codes. */

import { AppError, UsageError } from "../shared/errors.js";
import type { StatsService } from "../stats/index.js";
import { type Command, parseCommandLine, USAGE } from "./command-line.js";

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

/** Parse arguments, run the use case, and report results. */
export class Application {
  readonly #deps: ApplicationDependencies;

  constructor(deps: ApplicationDependencies) {
    this.#deps = deps;
  }

  /** Run one invocation and return its exit code; never throws for expected failures. */
  async run(argv: readonly string[]): Promise<ExitCode> {
    try {
      return await this.#dispatch(parseCommandLine(argv));
    } catch (error: unknown) {
      if (error instanceof UsageError) {
        this.#deps.stderr.write(`${error.message}\n${USAGE}\n`);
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
        this.#deps.stdout.write(`${USAGE}\n`);
        return ExitCode.success;
      case "version":
        this.#deps.stdout.write(`${this.#deps.version}\n`);
        return ExitCode.success;
      case "run": {
        const results = await Promise.all(
          command.inputs.map((input) => this.#deps.service.measure(input)),
        );
        this.#deps.stdout.write(`${JSON.stringify(results)}\n`);
        return ExitCode.success;
      }
    }
  }
}
```

## tests/setup.ts

Shared per-test cleanup, registered in `vitest.config.ts` `setupFiles`.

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

import { describe, expect, it } from "vitest";

import { InputError } from "../../../src/shared/errors.js";
import type { TextSource } from "../../../src/stats/core/ports.js";
import { StatsService } from "../../../src/stats/core/stats-service.js";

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

      expect(stats, "stats for the input").toEqual({
        source: "input",
        lines,
        words,
      });
    },
  );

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

import { FileTextSource } from "../../../src/stats/adapters/file-text-source.js";
import { InputError } from "../../../src/shared/errors.js";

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
/** @file Tests for parseCommandLine. */

import { describe, expect, it } from "vitest";

import { parseCommandLine } from "../../src/cli/command-line.js";
import { UsageError } from "../../src/shared/errors.js";

describe("parseCommandLine", () => {
  it.each([
    { argv: ["--help"], expected: { kind: "help" } },
    { argv: ["-h", "file.txt"], expected: { kind: "help" } },
    { argv: ["--version"], expected: { kind: "version" } },
    {
      argv: ["a.txt", "b.txt"],
      expected: { kind: "run", inputs: ["a.txt", "b.txt"] },
    },
  ])("parses $argv", ({ argv, expected }) => {
    expect(parseCommandLine(argv), `command for ${argv.join(" ")}`).toEqual(
      expected,
    );
  });

  it.each([{ argv: [] }, { argv: ["--unknown", "a.txt"] }])(
    "rejects $argv with UsageError",
    ({ argv }) => {
      expect(() => parseCommandLine(argv)).toThrow(UsageError);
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
} from "../../src/cli/application.js";
import { InputError } from "../../src/shared/errors.js";
import { StatsService, type TextSource } from "../../src/stats/index.js";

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

/** Build an Application around a stub source with captured streams. */
function buildApplication(outcome: string | Error): {
  app: Application;
  stdout: CapturedWriter;
  stderr: CapturedWriter;
} {
  const stdout = new CapturedWriter();
  const stderr = new CapturedWriter();
  const service = new StatsService(new StubTextSource(outcome));
  return {
    app: new Application({ service, stdout, stderr, version: "1.2.3" }),
    stdout,
    stderr,
  };
}

describe("Application.run", () => {
  it("writes JSON results to stdout and exits 0", async () => {
    const { app, stdout, stderr } = buildApplication("a b\n");

    const code = await app.run(["in.txt"]);

    expect(code, "exit code").toBe(ExitCode.success);
    expect(JSON.parse(stdout.text), "stdout JSON").toEqual([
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
      const { app, stdout } = buildApplication(new Error("must not be read"));

      const code = await app.run(argv);

      expect(code, "exit code").toBe(ExitCode.success);
      expect(stdout.text, "stdout").toContain(expected);
    },
  );

  it("reports a usage error on stderr with exit 2", async () => {
    const { app, stdout, stderr } = buildApplication("");

    const code = await app.run([]);

    expect(code, "exit code").toBe(ExitCode.usage);
    expect(stderr.text, "stderr").toContain("Usage: word-stats");
    expect(stdout.text, "stdout").toBe("");
  });

  it("reports an AppError on stderr with exit 1", async () => {
    const { app, stderr } = buildApplication(
      new InputError("Cannot read in.txt: ENOENT"),
    );

    const code = await app.run(["in.txt"]);

    expect(code, "exit code").toBe(ExitCode.failure);
    expect(stderr.text, "stderr").toBe("Cannot read in.txt: ENOENT\n");
  });

  it("rethrows unexpected errors to the bootstrap", async () => {
    const { app } = buildApplication(new RangeError("bug"));

    await expect(app.run(["in.txt"])).rejects.toThrow(RangeError);
  });
});
```

## scripts/count-sources.ts

A Script-mode file: run with `node scripts/count-sources.ts`.

```typescript
/** @file Print the number of TypeScript source files under src/. */

import { readdir } from "node:fs/promises";

/** Count .ts files under a directory tree. */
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
