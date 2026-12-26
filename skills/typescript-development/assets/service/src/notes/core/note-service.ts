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
