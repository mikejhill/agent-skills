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
