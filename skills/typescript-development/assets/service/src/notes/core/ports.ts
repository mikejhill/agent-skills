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
