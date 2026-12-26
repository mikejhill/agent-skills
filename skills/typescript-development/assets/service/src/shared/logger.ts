/** @file Logging port that services depend on; pino satisfies it. */

/** Structured fields attached to one log entry. */
export type LogContext = Readonly<Record<string, unknown>>;

/** Writes structured diagnostics; the composition root supplies pino. */
export interface Logger {
  /** Record detail useful only while diagnosing. */
  debug(context: LogContext, message: string): void;
  /** Record a normal milestone. */
  info(context: LogContext, message: string): void;
  /** Record a recovered problem. */
  warn(context: LogContext, message: string): void;
  /** Record a failure; pass the error as `err`. */
  error(context: LogContext, message: string): void;
}
