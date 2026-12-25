package com.example.wordstats.stats.core;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import com.example.wordstats.stats.InMemoryTextSource;
import com.example.wordstats.stats.StatsFeature;
import com.example.wordstats.stats.TextStats;
import com.example.wordstats.stats.TextUnavailableException;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;

/** The summarise use case against the in-memory fake. */
class SummarizeTextTest {
  private final InMemoryTextSource source = new InMemoryTextSource().with("a.txt", "hello world");

  @Test
  void summarizesTheTextAtALocation() throws TextUnavailableException {
    assertThat(StatsFeature.withSource(source).summarize("a.txt"))
        .isEqualTo(new TextStats(1, 2, 11));
  }

  @Test
  void reportsAMissingText() {
    assertThatThrownBy(() -> new SummarizeText(source).summarize("missing.txt"))
        .isInstanceOf(TextUnavailableException.class)
        .hasMessage("cannot read missing.txt");
  }

  @ParameterizedTest
  @CsvSource({"-1, 0, 0", "0, -1, 0", "0, 0, -1"})
  void rejectsNegativeCounts(int lines, int words, int characters) {
    assertThatThrownBy(() -> new TextStats(lines, words, characters))
        .isInstanceOf(IllegalArgumentException.class);
  }
}
