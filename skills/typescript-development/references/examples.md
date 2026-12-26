# Examples

**Contents:** [Decode External Data in an Adapter](#decode-external-data-in-an-adapter), [Outcomes the Caller Must Handle](#outcomes-the-caller-must-handle), [Procedural to Class-First Refactor](#procedural-to-class-first-refactor)

## Decode External Data in an Adapter

`response.json() as User[]` compiles and proves nothing. The adapter owns the schema, so nothing past it sees unchecked data.

```typescript
/** @file Users as the core sees them, and the port that supplies them. */

/** A decoded user; holding one means its fields were checked. */
export interface User {
  readonly id: string;
  readonly active: boolean;
}

/** Supplies users from some directory. */
export interface UserSource {
  /** Return every user. */
  load(): Promise<readonly User[]>;
}
```

```typescript
/** @file UserSource adapter backed by the directory's HTTP API. */

import { z } from "zod";

import { InputError } from "../../shared/errors.ts";
import type { User, UserSource } from "../core/ports.ts";

/** Loads users over HTTP and rejects malformed payloads. */
export class HttpUserSource implements UserSource {
  static readonly #timeoutMs = 5000;
  static readonly #schema = z.array(
    z.object({ id: z.string().min(1), active: z.boolean() }).readonly(),
  );

  readonly #url: URL;

  constructor(url: URL) {
    this.#url = url;
  }

  /** Fetch and decode the user list. */
  async load(): Promise<readonly User[]> {
    const response = await fetch(this.#url, {
      signal: AbortSignal.timeout(HttpUserSource.#timeoutMs),
    });
    if (!response.ok) {
      throw new InputError(
        `User directory answered ${String(response.status)}, expected 200`,
      );
    }

    const payload: unknown = await response.json();
    const result = HttpUserSource.#schema.safeParse(payload);
    if (!result.success) {
      throw new InputError("User directory sent an invalid user list", {
        cause: result.error,
      });
    }
    return result.data;
  }
}
```

## Outcomes the Caller Must Handle

A discriminated union with an exhaustive `switch`; adding a variant fails the type check and the lint until it is handled.

```typescript
/** @file Render operation outcomes as text. */

/** Result of an operation whose failure the caller must handle. */
export type Outcome<T> =
  | { readonly kind: "success"; readonly value: T }
  | { readonly kind: "failure"; readonly message: string };

/** Formats outcomes with a renderer for the value type. */
export class OutcomeFormatter<T> {
  readonly #render: (value: T) => string;

  constructor(render: (value: T) => string) {
    this.#render = render;
  }

  /** Return display text; a new variant fails the lint until handled. */
  format(outcome: Outcome<T>): string {
    switch (outcome.kind) {
      case "success":
        return this.#render(outcome.value);
      case "failure":
        return `Failed: ${outcome.message}`;
    }
  }
}
```

## Procedural to Class-First Refactor

### Before

```typescript
import fs from "fs";

export function scan(dir: string) {
  const results: any[] = [];
  for (const name of fs.readdirSync(dir)) {
    if (name.endsWith(".json")) {
      try {
        const data = JSON.parse(fs.readFileSync(dir + "/" + name, "utf8"));
        if (data.enabled) {
          console.log("Found: " + name);
          results.push(name);
        }
      } catch (e) {}
    }
  }
  return results;
}

scan("/data/config");
```

### Rules Applied

| Before | After | Rule |
| --- | --- | --- |
| Exported function | `ConfigScanner` with settings and collaborators in its constructor | Class-first design |
| Call at import time with a hard-coded path | Settings injected by the composition root | No import-time work |
| `any` from `JSON.parse` | `unknown`, narrowed before use | Strict typing |
| `catch (e) {}` | Logged with the error and the file | Never swallow |
| `console.log` | Injected `Logger` | Output discipline |
| Synchronous `fs`, joined strings | `node:fs/promises`, `path.join` | Prefer the platform |

### After

`Logger` is the port in [assets/service/src/shared/logger.ts](../assets/service/src/shared/logger.ts).

```typescript
/** @file Find JSON configuration files that are enabled. */

import { glob, readFile } from "node:fs/promises";
import path from "node:path";

import type { Logger } from "../shared/logger.ts";

/** Settings of one scan. */
export interface ConfigScannerSettings {
  readonly directory: string;
  readonly pattern: string;
}

/** Collaborators of ConfigScanner. */
export interface ConfigScannerDependencies {
  readonly logger: Logger;
}

/** Scans a directory for configuration files with `"enabled": true`. */
export class ConfigScanner {
  readonly #settings: ConfigScannerSettings;
  readonly #logger: Logger;

  constructor(
    settings: ConfigScannerSettings,
    { logger }: ConfigScannerDependencies,
  ) {
    this.#settings = settings;
    this.#logger = logger;
  }

  /** Return the names of enabled files in alphabetical order. */
  async scan(): Promise<readonly string[]> {
    const { directory, pattern } = this.#settings;

    // Collect enabled files
    const enabled: string[] = [];
    for await (const name of glob(pattern, { cwd: directory })) {
      if (await this.#isEnabled(path.join(directory, name))) {
        enabled.push(name);
      }
    }

    // Report
    this.#logger.info({ directory, count: enabled.length }, "Scan finished");
    return enabled.toSorted((left, right) => left.localeCompare(right));
  }

  /** Return whether one file is enabled; an unreadable file is not. */
  async #isEnabled(file: string): Promise<boolean> {
    try {
      const data: unknown = JSON.parse(
        await readFile(file, { encoding: "utf8" }),
      );
      return (
        typeof data === "object" &&
        data !== null &&
        "enabled" in data &&
        data.enabled === true
      );
    } catch (error: unknown) {
      this.#logger.warn({ err: error, file }, "Skipping unreadable file");
      return false;
    }
  }
}
```

```typescript
/** @file Tests for ConfigScanner against a temporary directory. */

import { mkdtemp, rm, writeFile } from "node:fs/promises";
import { tmpdir } from "node:os";
import path from "node:path";

import { afterEach, beforeEach, describe, expect, it } from "vitest";

import { ConfigScanner } from "../../src/config-scan/config-scanner.ts";
import { RecordingLogger } from "../support/recording-logger.ts";

describe("ConfigScanner.scan", () => {
  let directory = "";

  beforeEach(async () => {
    directory = await mkdtemp(path.join(tmpdir(), "config-scan-"));
  });

  afterEach(async () => {
    await rm(directory, { recursive: true, force: true });
  });

  it("returns only enabled files and logs the unreadable one", async () => {
    const files = {
      "b.json": '{"enabled":true}',
      "a.json": '{"enabled":true}',
      "off.json": '{"enabled":false}',
      "bad.json": "not json",
    };
    await Promise.all(
      Object.entries(files).map(async ([name, text]) =>
        writeFile(path.join(directory, name), text, { encoding: "utf8" }),
      ),
    );
    const logger = new RecordingLogger();
    const scanner = new ConfigScanner(
      { directory, pattern: "*.json" },
      { logger },
    );

    const enabled = await scanner.scan();

    expect(enabled, "enabled files").toStrictEqual(["a.json", "b.json"]);
    expect(
      logger.entries.map((entry) => entry.level),
      "log levels",
    ).toStrictEqual(["warn", "info"]);
  });
});
```
