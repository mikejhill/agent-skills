/** @file Error hierarchy for expected application failures. */

/** Base class for every expected application failure. */
export class AppError extends Error {
  /** Name the subclass so logs and stack traces identify the failure. */
  override get name(): string {
    return this.constructor.name;
  }
}

/** Input cannot be read or is not valid text. */
export class InputError extends AppError {}

/** Command-line arguments are missing or invalid. */
export class UsageError extends AppError {}
