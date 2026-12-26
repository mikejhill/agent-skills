/** @file Runs the built service in its own process, for the end-to-end and load tests. */

import { type ChildProcess, spawn } from "node:child_process";
import { once } from "node:events";
import process from "node:process";
import { createInterface } from "node:readline";

import { z } from "zod";

/** Starts and stops the built service on a free port. */
export class BuiltService {
  static readonly #listening = z.object({ address: z.url() });
  static readonly #startTimeoutMs = 10_000;
  static readonly #stopTimeoutMs = 5000;
  #child: ChildProcess | undefined;

  /** Start the service and return its address from the startup log entry. */
  async start(): Promise<string> {
    const child = spawn(process.execPath, ["dist/main.js"], {
      env: { PORT: "0" },
      stdio: ["ignore", "ignore", "pipe"],
    });
    this.#child = child;
    const lines = createInterface({
      input: child.stderr,
      signal: AbortSignal.timeout(BuiltService.#startTimeoutMs),
    });
    for await (const line of lines) {
      const entry = BuiltService.#listening.safeParse(JSON.parse(line));
      if (entry.success) {
        // Keep draining, so a full pipe never blocks the service
        child.stderr.resume();
        return entry.data.address;
      }
    }
    throw new Error("Service did not report a listening address");
  }

  /** Request shutdown, forcing it after a deadline; return the exit code, or null when a signal ended it. */
  async stop(): Promise<number | null> {
    const child = this.#child;
    if (child === undefined) {
      return null;
    }
    if (child.exitCode === null && child.signalCode === null) {
      const exited = once(child, "exit");
      child.kill("SIGTERM");
      const force = setTimeout(
        () => child.kill("SIGKILL"),
        BuiltService.#stopTimeoutMs,
      );
      await exited;
      clearTimeout(force);
    }
    return child.exitCode;
  }
}
