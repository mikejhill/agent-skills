#!/usr/bin/env node
/** @file Composition root: wire concrete adapters and run the CLI. */

import { createRequire } from "node:module";
import process from "node:process";

import { Application, type ExitCode } from "./cli/application.ts";
import { PackageMetadata } from "./cli/package-metadata.ts";
import { FileTextSource, StatsService } from "./stats/index.ts";

/** Builds the object graph and runs one invocation. */
class Main {
  /** Run the CLI and return its exit code; unexpected errors propagate. */
  static async run(argv: readonly string[]): Promise<ExitCode> {
    const metadata: unknown = createRequire(import.meta.url)("../package.json");
    const application = new Application({
      service: new StatsService(new FileTextSource()),
      stdout: process.stdout,
      stderr: process.stderr,
      version: PackageMetadata.version(metadata),
    });
    return application.run(argv);
  }
}

process.exitCode = await Main.run(process.argv.slice(2));
