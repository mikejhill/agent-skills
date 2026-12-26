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
