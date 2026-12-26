package com.example.wordstats.stats.core;

import static org.assertj.core.api.Assertions.assertThat;

import com.example.wordstats.stats.TextStats;
import net.jqwik.api.ForAll;
import net.jqwik.api.Property;
import org.junit.jupiter.api.Test;

/** Behaviour of the pure counting rules. */
class WordCounterTest {
  private final WordCounter counter = new WordCounter();

  @Test
  void emptyTextHasNoLinesWordsOrCharacters() {
    assertThat(counter.count("")).isEqualTo(new TextStats(0, 0, 0));
  }

  @Test
  void countsWordsAcrossLinesAndRepeatedWhitespace() {
    assertThat(counter.count("one  two\nthree\n")).isEqualTo(new TextStats(2, 3, 15));
  }

  @Test
  void whitespaceOnlyTextHasNoWords() {
    assertThat(counter.count(" \n\t").words()).isZero();
  }

  @Test
  void countsCodePointsNotUtf16Units() {
    assertThat(counter.count("😀").characters()).isEqualTo(1);
  }

  @Property
  void wordsNeverExceedCharacters(@ForAll String text) {
    TextStats stats = counter.count(text);
    assertThat(stats.words()).isLessThanOrEqualTo(stats.characters());
  }
}
