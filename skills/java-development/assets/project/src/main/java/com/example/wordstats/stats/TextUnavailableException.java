package com.example.wordstats.stats;

import com.example.wordstats.shared.AppException;
import java.io.Serial;

/** A text could not be read from its location. */
public final class TextUnavailableException extends AppException {
  @Serial private static final long serialVersionUID = 1L;

  /**
   * Creates the exception for one location.
   *
   * @param location the location that failed
   * @param cause the underlying failure
   */
  public TextUnavailableException(String location, Throwable cause) {
    super("cannot read " + location, cause);
  }
}
