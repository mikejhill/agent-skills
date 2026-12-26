package com.example.wordstats;

import com.example.wordstats.cli.Application;
import com.example.wordstats.stats.StatsFeature;
import java.io.PrintWriter;
import java.nio.charset.StandardCharsets;

/** Composition root: wires the features and owns the process streams and exit code. */
public final class Main {
  /** Not instantiable: static members only. */
  private Main() {}

  /**
   * Runs the command and exits with its code.
   *
   * @param args the command-line arguments
   */
  @SuppressWarnings("SystemOut") // The composition root alone owns the process streams.
  public static void main(String[] args) {
    PrintWriter out = new PrintWriter(System.out, true, StandardCharsets.UTF_8);
    PrintWriter err = new PrintWriter(System.err, true, StandardCharsets.UTF_8);
    System.exit(new Application(StatsFeature.forFiles(), out, err).run(args));
  }
}
