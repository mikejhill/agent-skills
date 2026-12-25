package com.example.wordstats.stats;

import com.example.wordstats.stats.adapters.FileTextSource;
import com.example.wordstats.stats.core.SummarizeText;

/** Factory for the stats feature: the composition root's only way in. */
public final class StatsFeature {
  /** Not instantiable: static members only. */
  private StatsFeature() {}

  /**
   * Builds the service over files on disk.
   *
   * @return a service that reads UTF-8 files
   */
  public static StatsService forFiles() {
    return withSource(new FileTextSource());
  }

  /**
   * Builds the service over any text source.
   *
   * @param source where texts come from
   * @return the service
   */
  public static StatsService withSource(TextSource source) {
    return new SummarizeText(source);
  }
}
