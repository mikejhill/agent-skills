package com.example.wordstats.cli;

import static org.assertj.core.api.Assertions.assertThat;

import com.example.wordstats.stats.InMemoryTextSource;
import com.example.wordstats.stats.StatsFeature;
import java.io.PrintWriter;
import java.io.StringWriter;
import org.junit.jupiter.api.Test;

/** The command through its public run method, with captured streams. */
class ApplicationTest {
  private final StringWriter out = new StringWriter();
  private final StringWriter err = new StringWriter();
  private final Application application =
      new Application(
          StatsFeature.withSource(new InMemoryTextSource().with("a.txt", "one two\n")),
          new PrintWriter(out),
          new PrintWriter(err));

  @Test
  void printsCountsForEachFile() {
    assertThat(application.run("a.txt")).isEqualTo(ExitCode.OK);
    assertThat(out).hasToString("1 2 8 a.txt" + System.lineSeparator());
  }

  @Test
  void reportsAnUnreadableFileOnStderr() {
    assertThat(application.run("missing.txt")).isEqualTo(ExitCode.FAILURE);
    assertThat(err.toString()).contains("word-stats: cannot read missing.txt");
    assertThat(out.toString()).isEmpty();
  }

  @Test
  void rejectsAMissingArgumentAsAUsageError() {
    assertThat(application.run()).isEqualTo(ExitCode.USAGE);
    assertThat(err.toString()).contains("Missing required parameter");
  }

  @Test
  void printsTheVersion() {
    assertThat(application.run("--version")).isEqualTo(ExitCode.OK);
    assertThat(out.toString()).isNotBlank();
  }
}
