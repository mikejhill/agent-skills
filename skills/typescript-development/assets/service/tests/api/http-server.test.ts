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
