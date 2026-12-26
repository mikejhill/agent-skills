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
