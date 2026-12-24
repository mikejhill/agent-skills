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
