# Command-Line Interfaces

How to build CLI parsing and the entry point. The complete files and their tests are in `assets/cli/`.

## Structure

| File | Responsibility |
| --- | --- |
| [src/cli/command-line.ts](../assets/cli/src/cli/command-line.ts) | `CommandLine.parse(argv)`: returns a `Command` union; throws `UsageError` |
| [src/cli/application.ts](../assets/cli/src/cli/application.ts) | `Application` class: dispatches a `Command` to use cases, writes results, maps outcomes to exit codes |
| [src/cli/package-metadata.ts](../assets/cli/src/cli/package-metadata.ts) | `PackageMetadata.version(metadata)`: decodes the version from `package.json` |
| [src/main.ts](../assets/cli/src/main.ts) | Composition root: `Main.run` constructs adapters, services, and `Application`; the last line sets `process.exitCode` from it |

`package.json` `bin` points at `dist/main.js`; `src/main.ts` starts with `#!/usr/bin/env node`, which `tsc` keeps.

## Rules

- Use `node:util` `parseArgs` with `strict: true` unless the user asks for a framework or the project already has Commander or yargs whose subcommands justify it.
- Parsing receives `argv` as a parameter and never reads `process`, writes output, or exits; help and version are `Command` variants too.
- Turn parser errors and missing arguments into `UsageError`; semantic validation (bounds, combinations) belongs to the domain values.
- `Application` gets its streams, version, and services injected; `run(argv): Promise<ExitCode>` never throws for expected failures and lets the unexpected ones reject.
- Help and version need no input and touch no external resource.
- Results go to stdout (JSON by default for tools agents call); diagnostics, warnings, progress, and usage-after-error go to stderr. Never mix diagnostics into JSON output.
- Set `process.exitCode`; never call `process.exit()`, which cuts off pending writes and cleanup.
- Read the version from `package.json` resolved from `import.meta.url` and decode it; test it from the built and the installed layout.
- Configuration precedence is explicit: defaults, then file, then environment, then arguments. Decode each as `unknown`.
- Offer `--verbose` or `--log-level` once the tool logs anything beyond errors.
- Subcommands: one `Command` variant and one handler method or class per subcommand.

## Exit Codes

| Code | Meaning |
| --- | --- |
| 0 | Success, help, version |
| 1 | Handled `AppError`, or an unexpected error that Node reports with its stack trace on stderr |
| 2 | Usage error: unknown option, missing or malformed argument |
| 130 | Interrupted (SIGINT), when the tool installs a handler for cleanup |

Preserve an existing tool's documented exit codes.

## Testing CLIs

- Parser: each valid form, defaults, every usage error, help and version alongside other arguments.
- Application: stub services and captured writers; assert exit code, stdout, and stderr for success, usage error, `AppError`, and an unexpected error rejecting.
- Built binary: after `pnpm build`, run `dist/main.js` through `execFile(process.execPath, [...])` (no shell) from another working directory, in `tests/e2e/` ([example](../assets/cli/tests/e2e/cli.test.ts)); check codes 0, 1, and 2 and that stdout stays clean.
- Installed binary: install the packed tarball in a temporary project and run its `bin` ([profiles.md](profiles.md#packaging-verification)). Nothing may rely on source paths or devDependencies.
