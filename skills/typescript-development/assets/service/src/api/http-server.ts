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
