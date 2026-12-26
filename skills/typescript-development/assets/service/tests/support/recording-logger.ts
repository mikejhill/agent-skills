/** @file Logger fake shared by the suites. */

import type { LogContext, Logger } from "../../src/shared/logger.ts";

/** One recorded log call. */
interface LogEntry {
  readonly level: string;
  readonly context: LogContext;
  readonly message: string;
}

/** Logger that records entries for assertions. */
export class RecordingLogger implements Logger {
  readonly entries: LogEntry[] = [];

  /** Record at debug level. */
  debug(context: LogContext, message: string): void {
    this.entries.push({ level: "debug", context, message });
  }

  /** Record at info level. */
  info(context: LogContext, message: string): void {
    this.entries.push({ level: "info", context, message });
  }

  /** Record at warn level. */
  warn(context: LogContext, message: string): void {
    this.entries.push({ level: "warn", context, message });
  }

  /** Record at error level. */
  error(context: LogContext, message: string): void {
    this.entries.push({ level: "error", context, message });
  }
}
