# Services and Workers

Long-running Node processes: HTTP services, queue consumers, and scheduled jobs. Start from the [configuration files](config-files.md), then apply this page. Every file here passes `pnpm verify`.

## Toolset

| Need | Tool |
| --- | --- |
| HTTP server | Fastify, unless the project already has a framework |
| Validation of requests, settings, and payloads | Zod |
| Logging | pino, JSON to stderr |
| HTTP load budget | autocannon, in `scripts/load-test.ts` |
| Real databases and brokers in tests | Testcontainers, in `tests/integration/` |

```bash
pnpm add -E fastify pino zod
pnpm add -D -E autocannon @types/autocannon
```

## Structure

| Path | Responsibility |
| --- | --- |
| `src/<feature>/` | Use cases, ports, and adapters; knows nothing about HTTP |
| `src/api/http-server.ts` | `HttpServer`: lifecycle, health endpoint, and the one place errors become responses |
| `src/api/<feature>-routes.ts` | One class per feature: decode the request, call a use case, return the result |
| `src/api/settings.ts` | `SettingsReader`: environment to a typed `Settings` object |
| `src/shared/logger.ts` | `Logger` port; pino satisfies it without an adapter |
| `src/main.ts` | Reads settings, builds the object graph, starts, waits for a signal, stops |

- **Worker:** the same, with `src/worker/` in place of `api/`. A consumer class takes the queue through a port, handles one message at a time per slot, and finishes the current message on `stop()`. Handlers are idempotent, because brokers redeliver.
- **Scheduled job:** a process that runs once and exits with a code. Schedule it from the platform, not with an in-process timer.

## Rules

- Validate every setting at startup and exit 1 with the names of the bad ones, never their values.
- Decode bodies, parameters, and queue messages from `unknown`. Unknown errors answer 500 with a generic message and are logged once with their cause.
- Give every outgoing call a timeout (`AbortSignal.timeout`), and set body-size and request-time limits on the server.
- Handle SIGTERM and SIGINT: stop accepting work, finish what is in flight, close connections, exit 0.
- Bind to `127.0.0.1` by default. Listening on all interfaces is a setting.

## package.json Changes

Drop `bin`, `exports`, `types`, `files`, and `package:check`, set `"private": true`, remove `src/index.ts` from `knip.json`, and use these scripts:

```json
{
  "start": "node dist/main.js",
  "test:load": "pnpm run build && node scripts/load-test.ts",
  "verify": "pnpm run check && pnpm run test:e2e"
}
```

## .env.example

```text
# Address to listen on
HOST=127.0.0.1
# Port to listen on; 0 picks a free one
PORT=3000
# debug, info, warn, or error
LOG_LEVEL=info
```

Load a local `.env` with `node --env-file-if-exists=.env src/main.ts`; no dotenv package.

## src/main.ts

```typescript
/** @file Composition root: wire concrete adapters and run the service until it is told to stop. */

import { randomUUID } from "node:crypto";
import { once } from "node:events";
import process from "node:process";

import { pino } from "pino";

import { HttpServer } from "./api/http-server.ts";
import { NoteRoutes } from "./api/note-routes.ts";
import { SettingsReader } from "./api/settings.ts";
import { InMemoryNoteRepository, NoteService } from "./notes/index.ts";
import { AppError } from "./shared/errors.ts";

/** Builds the object graph and owns the process lifecycle. */
class Main {
  /** Run the service and return its exit code; unexpected errors propagate. */
  static async run(environment: NodeJS.ProcessEnv): Promise<number> {
    try {
      await Main.#serve(environment);
      return 0;
    } catch (error: unknown) {
      if (error instanceof AppError) {
        process.stderr.write(`${error.message}\n`);
        return 1;
      }
      throw error;
    }
  }

  /** Serve until SIGTERM or SIGINT, then shut down gracefully. */
  static async #serve(environment: NodeJS.ProcessEnv): Promise<void> {
    const settings = SettingsReader.read(environment);
    const logger = pino(
      { level: settings.logLevel, redact: ["*.password", "*.token"] },
      pino.destination({ dest: 2, sync: true }),
    );
    const service = new NoteService({
      repository: new InMemoryNoteRepository(),
      ids: { next: () => randomUUID() },
      logger: logger.child({ component: "notes" }),
    });
    const server = new HttpServer({
      routes: [new NoteRoutes(service)],
      logger: logger.child({ component: "http" }),
    });

    const stopRequested = Promise.race([
      once(process, "SIGTERM"),
      once(process, "SIGINT"),
    ]);
    await server.start(settings.host, settings.port);
    await stopRequested;
    await server.stop();
  }
}

process.exitCode = await Main.run(process.env);
```

## src/shared/logger.ts

```typescript
/** @file Logging port that services depend on; pino satisfies it. */

/** Structured fields attached to one log entry. */
export type LogContext = Readonly<Record<string, unknown>>;

/** Writes structured diagnostics; the composition root supplies pino. */
export interface Logger {
  /** Record detail useful only while diagnosing. */
  debug(context: LogContext, message: string): void;
  /** Record a normal milestone. */
  info(context: LogContext, message: string): void;
  /** Record a recovered problem. */
  warn(context: LogContext, message: string): void;
  /** Record a failure; pass the error as `err`. */
  error(context: LogContext, message: string): void;
}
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

/** Input from outside the process is malformed or out of range. */
export class InputError extends AppError {}

/** A requested item does not exist. */
export class NotFoundError extends AppError {}

/** A setting is missing or invalid. */
export class ConfigurationError extends AppError {}
```

## src/api/settings.ts

```typescript
/** @file Typed settings decoded once from the environment. */

import { z } from "zod";

import { ConfigurationError } from "../shared/errors.ts";

/** Validated service settings. */
export interface Settings {
  readonly host: string;
  readonly port: number;
  readonly logLevel: "debug" | "info" | "warn" | "error";
}

/** Reads settings from untrusted environment variables. */
export class SettingsReader {
  static readonly #schema = z.object({
    HOST: z.string().min(1).default("127.0.0.1"),
    PORT: z.coerce.number().int().min(0).max(65_535).default(3000),
    LOG_LEVEL: z.enum(["debug", "info", "warn", "error"]).default("info"),
  });

  /**
   * Decode settings; the error names each bad variable, never its value.
   *
   * @throws {ConfigurationError} A variable is invalid.
   */
  static read(
    environment: Readonly<Record<string, string | undefined>>,
  ): Settings {
    const result = SettingsReader.#schema.safeParse(environment);
    if (!result.success) {
      const names = result.error.issues.map((issue) => issue.path.join("."));
      throw new ConfigurationError(`Invalid settings: ${names.join(", ")}`);
    }
    const { HOST: host, PORT: port, LOG_LEVEL: logLevel } = result.data;
    return { host, port, logLevel };
  }
}
```

## src/api/http-server.ts

```typescript
/** @file HTTP delivery shell: server lifecycle, health, and error mapping. */

import { type FastifyInstance, type FastifyReply, fastify } from "fastify";

import { InputError, NotFoundError } from "../shared/errors.ts";
import type { Logger } from "../shared/logger.ts";

/** A group of routes a feature adds to the server. */
export interface Routes {
  /** Add the routes to a server. */
  register(server: FastifyInstance): void;
}

/** Collaborators of HttpServer. */
export interface HttpServerDependencies {
  readonly routes: readonly Routes[];
  readonly logger: Logger;
}

/** Owns the Fastify instance and maps errors to responses once. */
export class HttpServer {
  readonly #server: FastifyInstance;
  readonly #logger: Logger;

  constructor({ routes, logger }: HttpServerDependencies) {
    this.#logger = logger;
    this.#server = fastify({ bodyLimit: 65_536, requestTimeout: 10_000 });
    this.#server.setErrorHandler((error, _request, reply) =>
      this.#respondToError(error, reply),
    );
    this.#server.get("/health", () => ({ status: "ok" }));
    for (const group of routes) {
      group.register(this.#server);
    }
  }

  /** The underlying instance, for in-process requests in tests. */
  get instance(): FastifyInstance {
    return this.#server;
  }

  /** Listen for requests and return the bound address. */
  async start(host: string, port: number): Promise<string> {
    const address = await this.#server.listen({ host, port });
    this.#logger.info({ address }, "Server listening");
    return address;
  }

  /** Stop accepting requests and wait for the open ones. */
  async stop(): Promise<void> {
    await this.#server.close();
    this.#logger.info({}, "Server stopped");
  }

  /** Translate an error into a response; log only unexpected ones. */
  #respondToError(error: unknown, reply: FastifyReply): FastifyReply {
    if (error instanceof InputError) {
      return reply.code(400).send({ error: error.message });
    }
    if (error instanceof NotFoundError) {
      return reply.code(404).send({ error: error.message });
    }
    const status = HttpServer.#clientErrorStatus(error);
    if (status !== undefined) {
      return reply.code(status).send({ error: "Invalid request" });
    }
    this.#logger.error({ err: error }, "Request failed");
    return reply.code(500).send({ error: "Internal server error" });
  }

  /** Return the status of a request error Fastify raised, such as bad JSON. */
  static #clientErrorStatus(error: unknown): number | undefined {
    if (
      error instanceof Error &&
      "statusCode" in error &&
      typeof error.statusCode === "number" &&
      error.statusCode >= 400 &&
      error.statusCode < 500
    ) {
      return error.statusCode;
    }
    return undefined;
  }
}
```

## src/api/note-routes.ts

```typescript
/** @file HTTP routes of the notes feature. */

import type { FastifyInstance } from "fastify";
import { z } from "zod";

import type { NoteService } from "../notes/index.ts";
import { InputError } from "../shared/errors.ts";

/** Maps note requests to use cases. */
export class NoteRoutes {
  static readonly #body = z.strictObject({ text: z.string() });
  static readonly #params = z.object({ id: z.string().min(1) });

  readonly #service: NoteService;

  constructor(service: NoteService) {
    this.#service = service;
  }

  /** Add the note routes to a server. */
  register(server: FastifyInstance): void {
    server.post("/notes", async (request, reply) => {
      const { text } = NoteRoutes.#decode(NoteRoutes.#body, request.body);
      return reply.code(201).send(await this.#service.create(text));
    });
    server.get("/notes/:id", async (request) => {
      const { id } = NoteRoutes.#decode(NoteRoutes.#params, request.params);
      return this.#service.get(id);
    });
  }

  /** Validate untrusted input, naming the bad fields. */
  static #decode<T>(schema: z.ZodType<T>, value: unknown): T {
    const result = schema.safeParse(value);
    if (!result.success) {
      throw new InputError(z.prettifyError(result.error), {
        cause: result.error,
      });
    }
    return result.data;
  }
}
```

## src/notes/index.ts

```typescript
/** @file Public surface of the notes feature: the only module other folders import. */

export { InMemoryNoteRepository } from "./adapters/in-memory-note-repository.ts";
export { NoteService } from "./core/note-service.ts";
```

## src/notes/core/note.ts

A value with rules is a class with a private constructor, so an instance is always valid.

```typescript
/** @file The note value object and its rules. */

import { InputError } from "../../shared/errors.ts";

/** A stored note; an instance always satisfies the rules in create. */
export class Note {
  static readonly #maxLength = 280;

  readonly id: string;
  readonly text: string;

  private constructor(id: string, text: string) {
    this.id = id;
    this.text = text;
  }

  /**
   * Create a note from untrimmed text.
   *
   * @throws {InputError} The text is blank or longer than 280 characters.
   */
  static create(id: string, text: string): Note {
    const trimmed = text.trim();
    if (trimmed === "" || trimmed.length > Note.#maxLength) {
      throw new InputError(
        `Note text must be 1 to ${String(Note.#maxLength)} characters, got ${String(trimmed.length)}`,
      );
    }
    return new Note(id, trimmed);
  }
}
```

## src/notes/core/ports.ts

```typescript
/** @file Ports the notes core needs from the outside world. */

import type { Note } from "./note.ts";

/** Stores notes by ID. */
export interface NoteRepository {
  /** Store a note, replacing one with the same ID. */
  save(note: Note): Promise<void>;
  /** Return the note, or undefined when the ID is unknown. */
  find(id: string): Promise<Note | undefined>;
}

/** Produces unique IDs. */
export interface IdGenerator {
  /** Return an ID that was never returned before. */
  next(): string;
}
```

## src/notes/core/note-service.ts

```typescript
/** @file Use cases for creating and reading notes. */

import { NotFoundError } from "../../shared/errors.ts";
import type { Logger } from "../../shared/logger.ts";
import { Note } from "./note.ts";
import type { IdGenerator, NoteRepository } from "./ports.ts";

/** Collaborators of NoteService. */
export interface NoteServiceDependencies {
  readonly repository: NoteRepository;
  readonly ids: IdGenerator;
  readonly logger: Logger;
}

/** Creates and reads notes. */
export class NoteService {
  readonly #deps: NoteServiceDependencies;

  constructor(deps: NoteServiceDependencies) {
    this.#deps = deps;
  }

  /** Validate, store, and return a new note. */
  async create(text: string): Promise<Note> {
    const note = Note.create(this.#deps.ids.next(), text);
    await this.#deps.repository.save(note);
    this.#deps.logger.info({ noteId: note.id }, "Note created");
    return note;
  }

  /**
   * Return a stored note.
   *
   * @throws {NotFoundError} No note has this ID.
   */
  async get(id: string): Promise<Note> {
    const note = await this.#deps.repository.find(id);
    if (note === undefined) {
      throw new NotFoundError(`No note with ID ${id}`);
    }
    return note;
  }
}
```

## src/notes/adapters/in-memory-note-repository.ts

```typescript
/** @file NoteRepository adapter that keeps notes in process memory. */

import type { Note } from "../core/note.ts";
import type { NoteRepository } from "../core/ports.ts";

/** Stores notes in a map; replace with a database adapter to persist them. */
export class InMemoryNoteRepository implements NoteRepository {
  readonly #notes = new Map<string, Note>();

  /** Store the note in memory. */
  save(note: Note): Promise<void> {
    this.#notes.set(note.id, note);
    return Promise.resolve();
  }

  /** Look the note up in memory. */
  find(id: string): Promise<Note | undefined> {
    return Promise.resolve(this.#notes.get(id));
  }
}
```

## tests/support/recording-logger.ts

```typescript
/** @file Logger fake shared by the suites. */

import type { LogContext, Logger } from "../../src/shared/logger.ts";

/** One recorded log call. */
interface LogEntry {
  readonly level: string;
  readonly context: LogContext;
  readonly message: string;
}

/** Logger that records entries for assertions. */
export class RecordingLogger implements Logger {
  readonly entries: LogEntry[] = [];

  /** Record at debug level. */
  debug(context: LogContext, message: string): void {
    this.entries.push({ level: "debug", context, message });
  }

  /** Record at info level. */
  info(context: LogContext, message: string): void {
    this.entries.push({ level: "info", context, message });
  }

  /** Record at warn level. */
  warn(context: LogContext, message: string): void {
    this.entries.push({ level: "warn", context, message });
  }

  /** Record at error level. */
  error(context: LogContext, message: string): void {
    this.entries.push({ level: "error", context, message });
  }
}
```

## tests/support/built-service.ts

```typescript
/** @file Runs the built service in its own process, for the end-to-end and load tests. */

import { type ChildProcess, spawn } from "node:child_process";
import { once } from "node:events";
import process from "node:process";
import { createInterface } from "node:readline";

import { z } from "zod";

/** Starts and stops the built service on a free port. */
export class BuiltService {
  static readonly #listening = z.object({ address: z.url() });
  static readonly #startTimeoutMs = 10_000;
  static readonly #stopTimeoutMs = 5000;
  #child: ChildProcess | undefined;

  /** Start the service and return its address from the startup log entry. */
  async start(): Promise<string> {
    const child = spawn(process.execPath, ["dist/main.js"], {
      env: { PORT: "0" },
      stdio: ["ignore", "ignore", "pipe"],
    });
    this.#child = child;
    const lines = createInterface({
      input: child.stderr,
      signal: AbortSignal.timeout(BuiltService.#startTimeoutMs),
    });
    for await (const line of lines) {
      const entry = BuiltService.#listening.safeParse(JSON.parse(line));
      if (entry.success) {
        // Keep draining, so a full pipe never blocks the service
        child.stderr.resume();
        return entry.data.address;
      }
    }
    throw new Error("Service did not report a listening address");
  }

  /** Request shutdown, forcing it after a deadline; return the exit code, or null when a signal ended it. */
  async stop(): Promise<number | null> {
    const child = this.#child;
    if (child === undefined) {
      return null;
    }
    if (child.exitCode === null && child.signalCode === null) {
      const exited = once(child, "exit");
      child.kill("SIGTERM");
      const force = setTimeout(
        () => child.kill("SIGKILL"),
        BuiltService.#stopTimeoutMs,
      );
      await exited;
      clearTimeout(force);
    }
    return child.exitCode;
  }
}
```

## tests/api/http-server.test.ts

```typescript
/** @file Tests for HttpServer and NoteRoutes through in-process requests. */

import { describe, expect, it } from "vitest";

import { HttpServer, type Routes } from "../../src/api/http-server.ts";
import { NoteRoutes } from "../../src/api/note-routes.ts";
import { InMemoryNoteRepository, NoteService } from "../../src/notes/index.ts";
import { RecordingLogger } from "../support/recording-logger.ts";

/** A server with real routes, an in-memory store, and predictable IDs. */
class ServerHarness {
  readonly logger = new RecordingLogger();
  readonly server: HttpServer;

  constructor(extraRoutes: readonly Routes[] = []) {
    const service = new NoteService({
      repository: new InMemoryNoteRepository(),
      ids: { next: () => "note-1" },
      logger: this.logger,
    });
    this.server = new HttpServer({
      routes: [new NoteRoutes(service), ...extraRoutes],
      logger: this.logger,
    });
  }
}

describe("HttpServer", () => {
  it("creates a note and returns it by ID", async () => {
    const { instance } = new ServerHarness().server;

    const created = await instance.inject({
      method: "POST",
      url: "/notes",
      payload: { text: " hello " },
    });
    const fetched = await instance.inject("/notes/note-1");

    expect(created.statusCode, "create status").toBe(201);
    expect(fetched.json(), "stored note").toStrictEqual({
      id: "note-1",
      text: "hello",
    });
  });

  it.each([
    { name: "a missing field", payload: "{}" },
    { name: "blank text", payload: '{"text":" "}' },
    { name: "malformed JSON", payload: "{" },
  ])("answers 400 for $name", async ({ payload }) => {
    const { instance } = new ServerHarness().server;

    const response = await instance.inject({
      method: "POST",
      url: "/notes",
      headers: { "content-type": "application/json" },
      payload,
    });

    expect(response.statusCode, "status").toBe(400);
  });

  it("answers 404 for an unknown note", async () => {
    const { instance } = new ServerHarness().server;

    const response = await instance.inject("/notes/missing");

    expect(response.statusCode, "status").toBe(404);
  });

  it("hides and logs an unexpected error", async () => {
    const failure = new RangeError("secret detail");
    const { server, logger } = new ServerHarness([
      {
        register: (instance) => {
          instance.get("/fail", async () => Promise.reject(failure));
        },
      },
    ]);

    const response = await server.instance.inject("/fail");

    expect(response.statusCode, "status").toBe(500);
    expect(response.body, "body").not.toContain("secret detail");
    expect(logger.entries, "log entries").toStrictEqual([
      { level: "error", context: { err: failure }, message: "Request failed" },
    ]);
  });

  it("listens on a free port and stops", async () => {
    const { server } = new ServerHarness();
    const address = await server.start("127.0.0.1", 0);

    const response = await fetch(`${address}/health`);
    await server.stop();

    expect(await response.json(), "health").toStrictEqual({ status: "ok" });
    await expect(fetch(`${address}/health`), "after stop").rejects.toThrow(
      "fetch failed",
    );
  });
});
```

## tests/api/settings.test.ts

```typescript
/** @file Tests for SettingsReader. */

import { describe, expect, it } from "vitest";

import { SettingsReader } from "../../src/api/settings.ts";
import { ConfigurationError } from "../../src/shared/errors.ts";

describe("SettingsReader.read", () => {
  it("applies defaults", () => {
    expect(SettingsReader.read({}), "settings").toStrictEqual({
      host: "127.0.0.1",
      port: 3000,
      logLevel: "info",
    });
  });

  it.each([
    { name: "PORT", value: "70000" },
    { name: "LOG_LEVEL", value: "loud" },
  ])("rejects $name without echoing its value", ({ name, value }) => {
    expect(() => SettingsReader.read({ [name]: value })).toThrow(
      new ConfigurationError(`Invalid settings: ${name}`),
    );
  });
});
```

## tests/notes/core/note.test.ts

```typescript
/** @file Tests for Note. */

import { describe, expect, it } from "vitest";

import { Note } from "../../../src/notes/core/note.ts";
import { InputError } from "../../../src/shared/errors.ts";

describe("Note.create", () => {
  it.each([{ length: 1 }, { length: 280 }])(
    "accepts $length characters",
    ({ length }) => {
      const text = "x".repeat(length);

      expect(Note.create("id", text).text, "text").toBe(text);
    },
  );

  it.each([{ length: 0 }, { length: 281 }])(
    "rejects $length characters",
    ({ length }) => {
      expect(() => Note.create("id", "x".repeat(length))).toThrow(InputError);
    },
  );
});
```

## tests/e2e/service.test.ts

```typescript
/** @file End-to-end tests of the built service in a separate process. */

import process from "node:process";

import { afterEach, beforeEach, describe, expect, it } from "vitest";

import { BuiltService } from "../support/built-service.ts";

describe("notes-service", () => {
  let service = new BuiltService();

  beforeEach(() => {
    service = new BuiltService();
  });

  afterEach(async () => {
    await service.stop();
  });

  it("serves requests", async () => {
    const address = await service.start();

    const response = await fetch(`${address}/health`);

    expect(response.status, "health status").toBe(200);
  });

  // Windows ends the process on kill() without delivering a signal
  it.skipIf(process.platform === "win32")("exits 0 on SIGTERM", async () => {
    await service.start();

    const code = await service.stop();

    expect(code, "exit code").toBe(0);
  });
});
```

## scripts/load-test.ts

```typescript
/** @file Check the built service against its latency and error budgets under load. */

import process from "node:process";

import autocannon from "autocannon";

import { BuiltService } from "../tests/support/built-service.ts";

/** Limits a load run must stay within. */
interface LoadBudget {
  readonly p99Ms: number;
  readonly minRequestsPerSecond: number;
}

/** Loads one endpoint of the built service and compares the result with a budget. */
class LoadTest {
  readonly #budget: LoadBudget;

  constructor(budget: LoadBudget) {
    this.#budget = budget;
  }

  /** Return 0 when the run is within budget, else 1. */
  async run(): Promise<number> {
    const service = new BuiltService();
    try {
      const address = await service.start();
      const result = await autocannon({
        url: `${address}/health`,
        connections: 20,
        duration: 5,
      });
      const report = {
        p99Ms: result.latency.p99,
        requestsPerSecond: result.requests.average,
        failures: result.errors + result.non2xx,
      };
      process.stdout.write(`${JSON.stringify(report)}\n`);
      const isWithinBudget =
        report.failures === 0 &&
        report.p99Ms <= this.#budget.p99Ms &&
        report.requestsPerSecond >= this.#budget.minRequestsPerSecond;
      return isWithinBudget ? 0 : 1;
    } finally {
      await service.stop();
    }
  }
}

process.exitCode = await new LoadTest({
  p99Ms: 50,
  minRequestsPerSecond: 500,
}).run();
```
