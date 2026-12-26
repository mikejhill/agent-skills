package com.example.wordstats.stats;

/**
 * Counts for one text.
 *
 * @param lines number of lines
 * @param words number of words
 * @param characters number of characters
 */
public record TextStats(int lines, int words, int characters) {
  /** Rejects negative counts, so holding a value means it is valid. */
  public TextStats {
    if (lines < 0 || words < 0 || characters < 0) {
      throw new IllegalArgumentException("counts must not be negative");
    }
  }
}
