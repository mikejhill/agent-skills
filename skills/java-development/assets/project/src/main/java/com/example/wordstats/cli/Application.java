package com.example.wordstats.cli;

import com.example.wordstats.shared.AppException;
import com.example.wordstats.stats.StatsService;
import com.example.wordstats.stats.TextStats;
import java.io.PrintWriter;
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;
import java.util.concurrent.Callable;
import picocli.CommandLine;
import picocli.CommandLine.Command;
import picocli.CommandLine.Parameters;

/** The {@code word-stats} command: prints line, word, and character counts per file. */
@Command(
    name = "word-stats",
    mixinStandardHelpOptions = true,
    versionProvider = Application.Version.class,
    description = "Print line, word, and character counts for each file.")
public final class Application implements Callable<Integer> {
  private final StatsService service;
  private final PrintWriter out;
  private final PrintWriter err;

  @SuppressWarnings("FieldCanBeFinal") // picocli assigns this field reflectively.
  @Parameters(arity = "1..*", paramLabel = "FILE", description = "Files to count.")
  private List<String> files = new ArrayList<>();

  /**
   * Creates the command.
   *
   * @param service the stats use case
   * @param out program output
   * @param err diagnostics
   */
  public Application(StatsService service, PrintWriter out, PrintWriter err) {
    this.service = service;
    this.out = out;
    this.err = err;
  }

  /**
   * Parses arguments and runs the command.
   *
   * @param args the command-line arguments
   * @return the process exit code
   */
  public int run(String... args) {
    // picocli returns 2 (usage) for invalid arguments and the call() result otherwise.
    return new CommandLine(this).setOut(out).setErr(err).execute(args);
  }

  @Override
  public Integer call() {
    try {
      for (String file : files) {
        TextStats stats = service.summarize(file);
        out.printf("%d %d %d %s%n", stats.lines(), stats.words(), stats.characters(), file);
      }
      out.flush();
      return ExitCode.OK;
    } catch (AppException e) {
      err.printf("word-stats: %s%n", e.getMessage());
      err.flush();
      return ExitCode.FAILURE;
    }
  }

  /** Reads the version from the JAR manifest. */
  static final class Version implements CommandLine.IVersionProvider {
    @Override
    public String[] getVersion() {
      String version = Application.class.getPackage().getImplementationVersion();
      return new String[] {Objects.requireNonNullElse(version, "unknown")};
    }
  }
}
