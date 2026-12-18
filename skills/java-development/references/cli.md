# Command-Line Interfaces

## Shape

- **picocli** parses arguments: one `@Command` class per command (subcommands as nested commands), `mixinStandardHelpOptions = true` for `--help` and `--version`, and a version provider that reads `Implementation-Version` from the JAR manifest.
- The command class lives in the delivery shell (`…cli`), takes the feature services and both writers through its constructor, and implements `Callable<Integer>`. It routes to features and translates results and errors; it holds no business logic.
- `Main` is the composition root: it builds `PrintWriter`s over `System.out` and `System.err` with UTF-8, wires features through their factories, runs the command, and passes the code to `System.exit`. It is the only class allowed to touch the process streams and exit.
- A public `run(String... args)` method on the command builds the `CommandLine` with the injected writers and returns the exit code, so tests drive the real parser without a process.

## Exit Codes

| Code | Meaning | Source |
| --- | --- | --- |
| 0 | Success | `call()` returns `ExitCode.OK` |
| 1 | Expected failure (`AppException`), message on stderr | `call()` catches `AppException` |
| 2 | Invalid usage | picocli's default for parameter errors |

Keep the codes as constants in one `ExitCode` class. Unexpected exceptions propagate to picocli, which prints the stack trace and returns 1; do not catch them in the command.

## Output

- Data to the injected `out` writer in a stable, parseable format; diagnostics and errors to `err`, prefixed with the program name (`word-stats: cannot read missing.txt`).
- Flush writers before returning; never mix `System.out` with the injected writer.
- Machine-readable output (`--json`) uses a real serializer (Jackson), never string concatenation.

## Packaging

- The `application` plugin sets `mainClass` and produces `installDist`, `distZip`, and `distTar`, with launch scripts for Unix and Windows.
- Put `Implementation-Version` into the JAR manifest from `project.version`.
- A self-contained runtime (`jlink`/`jpackage`) or a native image is a separate, explicit decision.

## Verification

Run the installed distribution, not only the tests:

```sh
./gradlew installDist
build/install/word-stats/bin/word-stats README.md; echo "exit $?"          # 0
build/install/word-stats/bin/word-stats missing.txt; echo "exit $?"        # 1
build/install/word-stats/bin/word-stats --bogus; echo "exit $?"            # 2
build/install/word-stats/bin/word-stats --version                          # project version
```

End-to-end tests that drive this binary as a process belong in their own source set and CI job.
