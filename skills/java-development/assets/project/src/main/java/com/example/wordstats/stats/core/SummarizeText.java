package com.example.wordstats.stats.core;

import com.example.wordstats.stats.StatsService;
import com.example.wordstats.stats.TextSource;
import com.example.wordstats.stats.TextStats;
import com.example.wordstats.stats.TextUnavailableException;

/** Reads a text through the port and counts it. */
public final class SummarizeText implements StatsService {
  private final TextSource source;
  private final WordCounter counter = new WordCounter();

  /**
   * Creates the use case.
   *
   * @param source where texts come from
   */
  public SummarizeText(TextSource source) {
    this.source = source;
  }

  @Override
  public TextStats summarize(String location) throws TextUnavailableException {
    return counter.count(source.read(location));
  }
}
