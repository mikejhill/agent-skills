/** @file Error hierarchy for expected application failures. */

/** Base class for every expected application failure. */
export class AppError extends Error {
  /** Name the subclass so logs and stack traces identify the failure. */
  override get name(): string {
    return this.constructor.name;
  }
}

/** Input from outside the process is malformed or out of range. */
export class InputError extends AppError {}

/** A requested item does not exist. */
export class NotFoundError extends AppError {}

/** A setting is missing or invalid. */
export class ConfigurationError extends AppError {}
