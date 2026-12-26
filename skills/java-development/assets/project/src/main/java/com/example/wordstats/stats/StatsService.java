package com.example.wordstats.stats;

/** Use case: summarise the text at a location. */
public interface StatsService {
  /**
   * Counts lines, words, and characters.
   *
   * @param location where the text lives
   * @return the counts
   * @throws TextUnavailableException when the text cannot be read
   */
  TextStats summarize(String location) throws TextUnavailableException;
}
