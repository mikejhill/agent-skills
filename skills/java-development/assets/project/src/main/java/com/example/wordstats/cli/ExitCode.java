package com.example.wordstats.cli;

/** Process exit codes shared by every command. */
public final class ExitCode {
  /** The command succeeded. */
  public static final int OK = 0;

  /** An expected failure, reported on stderr. */
  public static final int FAILURE = 1;

  /** The command line was invalid. */
  public static final int USAGE = 2;

  /** Not instantiable: static members only. */
  private ExitCode() {}
}
