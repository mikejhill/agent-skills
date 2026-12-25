package com.example.wordstats.stats.adapters;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import com.example.wordstats.stats.TextUnavailableException;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

/** The file adapter against a real temporary directory. */
class FileTextSourceTest {
  @TempDir Path directory;

  @Test
  void readsUtf8Text() throws IOException, TextUnavailableException {
    Path file = Files.writeString(directory.resolve("a.txt"), "héllo", StandardCharsets.UTF_8);
    assertThat(new FileTextSource().read(file.toString())).isEqualTo("héllo");
  }

  @Test
  void translatesAMissingFileIntoTheFeatureError() {
    String missing = directory.resolve("missing.txt").toString();
    assertThatThrownBy(() -> new FileTextSource().read(missing))
        .isInstanceOf(TextUnavailableException.class)
        .hasCauseInstanceOf(IOException.class);
  }
}
