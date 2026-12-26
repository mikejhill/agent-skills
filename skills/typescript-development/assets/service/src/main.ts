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
