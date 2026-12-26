package com.example.wordstats.shared;

import java.io.Serial;

/** Base class of every expected failure; callers report these without a stack trace. */
public abstract class AppException extends Exception {
  @Serial private static final long serialVersionUID = 1L;

  /**
   * Creates an exception with a message and its cause.
   *
   * @param message what failed, for the user
   * @param cause the underlying failure
   */
  protected AppException(String message, Throwable cause) {
    super(message, cause);
  }
}
