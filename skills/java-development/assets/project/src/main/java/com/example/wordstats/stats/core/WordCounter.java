package com.example.wordstats.stats.core;

import com.example.wordstats.stats.TextStats;
import java.util.regex.Pattern;

/** Pure counting rules: no I/O, no clock, no globals. */
final class WordCounter {
  private static final Pattern WHITESPACE = Pattern.compile("\\s+");

  /**
   * Counts a text.
   *
   * @param text the text to count
   * @return its counts
   */
  TextStats count(String text) {
    if (text.isEmpty()) {
      return new TextStats(0, 0, 0);
    }
    String trimmed = text.strip();
    int words = trimmed.isEmpty() ? 0 : WHITESPACE.split(trimmed).length;
    int lines = (int) text.lines().count();
    return new TextStats(lines, words, text.codePointCount(0, text.length()));
  }
}
