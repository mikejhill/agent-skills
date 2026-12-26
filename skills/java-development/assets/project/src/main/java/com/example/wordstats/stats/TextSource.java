package com.example.wordstats.stats;

/** Port: reads the text named by a location. */
public interface TextSource {
  /**
   * Reads the whole text.
   *
   * @param location where the text lives, such as a file path
   * @return the text
   * @throws TextUnavailableException when the text cannot be read
   */
  String read(String location) throws TextUnavailableException;
}
