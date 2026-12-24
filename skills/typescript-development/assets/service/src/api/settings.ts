/** @file Typed settings decoded once from the environment. */

import { z } from "zod";

import { ConfigurationError } from "../shared/errors.ts";

/** Validated service settings. */
export interface Settings {
  readonly host: string;
  readonly port: number;
  readonly logLevel: "debug" | "info" | "warn" | "error";
}

/** Reads settings from untrusted environment variables. */
export class SettingsReader {
  static readonly #schema = z.object({
    HOST: z.string().min(1).default("127.0.0.1"),
    PORT: z.coerce.number().int().min(0).max(65_535).default(3000),
    LOG_LEVEL: z.enum(["debug", "info", "warn", "error"]).default("info"),
  });

  /**
   * Decode settings; the error names each bad variable, never its value.
   *
   * @throws {ConfigurationError} A variable is invalid.
   */
  static read(
    environment: Readonly<Record<string, string | undefined>>,
  ): Settings {
    const result = SettingsReader.#schema.safeParse(environment);
    if (!result.success) {
      const names = result.error.issues.map((issue) => issue.path.join("."));
      throw new ConfigurationError(`Invalid settings: ${names.join(", ")}`);
    }
    const { HOST: host, PORT: port, LOG_LEVEL: logLevel } = result.data;
    return { host, port, logLevel };
  }
}
