package com.example.wordstats.stats;

import java.util.HashMap;
import java.util.Map;

/** In-memory fake of {@link TextSource}: honours the same contract and errors. */
public final class InMemoryTextSource implements TextSource {
  /** Creates an empty source. */
  public InMemoryTextSource() {}

  private final Map<String, String> texts = new HashMap<>();

  /**
   * Stores a text at a location.
   *
   * @param location the location
   * @param text the text
   * @return this fake, for chaining
   */
  public InMemoryTextSource with(String location, String text) {
    texts.put(location, text);
    return this;
  }

  @Override
  public String read(String location) throws TextUnavailableException {
    String text = texts.get(location);
    if (text == null) {
      throw new TextUnavailableException(location, new IllegalStateException("no such text"));
    }
    return text;
  }
}
