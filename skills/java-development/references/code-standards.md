# Code Standards

Rules for writing and reviewing Java. Tooling enforces most of them; the rest are review rules. Kotlin equivalents are in [profiles.md](profiles.md#kotlin).

## Documentation

- One public top-level type per file; its Javadoc is the file's purpose statement. Every package has a `package-info.java` with a one-sentence purpose and `@NullMarked`.
- Every type, constructor, and method has Javadoc, private members included, and records document their components with `@param` (Checkstyle `MissingJavadocType` and `MissingJavadocMethod` at scope `private`). Test methods annotated `@Test`, `@ParameterizedTest`, `@Property`, or `@ArchTest` and `@Override` methods are exempt; name tests as sentences instead.
- One sentence by default. Add `@param`, `@return`, and `@throws` where doclint requires them, and say what the signature does not: units, ranges, side effects, ownership.
- Use `{@link}` and `{@code}`, not HTML. Keep traditional `/** */` comments: Markdown doc comments (`///`) are not read by Checkstyle's Javadoc checks.
- Comments inside methods are short logical headers or explain a workaround, a surprising behaviour, or a deliberate rule exception (`// picocli assigns this field reflectively.`).

## Design

### Rules

- **Constructor injection.** Collaborators arrive through the constructor into `private final` fields. No field or setter injection, no service locators, no singletons.
- **Records for values.** Validate in the compact constructor so holding a value means it is valid; copy mutable inputs (`List.copyOf`).
- **Interfaces for ports**, named for the core's need (`TextSource`), declared in the feature that consumes them.
- **`final` by default.** Classes not designed for extension are `final`; prefer composition to inheritance. Sealed interfaces model closed alternatives.
- **Small surface.** Members as private as possible; package-private where the feature's own package needs access.
- **No mutable static state** and no work in static initializers. Constants are `private static final` and immutable.
- **Utility classes** are rare: a stateless, pure helper may be a final class with a private constructor and static methods. Anything with state, collaborators, or a reason to fake it is an instance class.
- **Guard clauses** at method entry; at most 3 levels of nesting and cyclomatic complexity 10.
- **Time and randomness** come from injected `Clock` and `RandomGenerator`; never `Instant.now()` or `new Random()` in the core.
- **Concurrency** uses `java.util.concurrent` and virtual threads through an injected `ExecutorService`; never raw `Thread` subclasses or `synchronized` on public objects.

### Dependency direction

- `core` uses its own feature, `shared`, JSpecify, and the JDK packages `java.lang`, `java.math`, `java.text`, `java.time`, and `java.util`. It never imports `adapters`, another feature, frameworks, third-party libraries, `java.io`, `java.nio`, `java.net`, or `java.sql`.
- `adapters` implement ports and translate technology errors into the feature's errors.
- The feature's root package exposes the public types and a factory; `Main` wires features and adapters together.
- ArchUnit enforces this ([templates.md](templates.md#architecturetestjava)).

### Side effects

Design side effects to survive crashes and replays:

- Persist the intended next state before performing the effect, so a crash leaves a retryable step rather than a duplicate.
- Store waits and retry times as data in the aggregate; a scheduled job only wakes the code that recomputes what may happen now.
- Make inputs idempotent: record applied event ids and reject events older than the step they answer.
- Use a transaction port (`TransactionRunner`) for decisions spanning several repositories, and re-read state inside the transaction.

## Naming

| Kind | Style | Example |
| --- | --- | --- |
| Package | lowercase, one word per segment, domain noun | `com.example.wordstats.stats.adapters` |
| Class, record, interface | PascalCase noun | `TextStats`, `FileTextSource` |
| Use case | Verb phrase | `SummarizeText` |
| Port | The capability the core needs | `TextSource` |
| Adapter | Technology plus port | `FileTextSource`, `JdbcTaskRepository` |
| Exception | The failure, ending in `Exception` | `TextUnavailableException` |
| Method | camelCase verb; accessors without `get` on records | `summarize`, `lines()` |
| Constant | UPPER_SNAKE_CASE | `WHITESPACE` |
| Test method | camelCase sentence | `reportsAMissingText` |

Acronyms are words: `HttpClient`, `JsonCodec` (Checkstyle `AbbreviationAsWordInName`).

## Types and Nulls

- Everything is non-null unless annotated `@Nullable` (JSpecify); NullAway proves it at compile time. Put `@Nullable` on the type use: `@Nullable String`.
- Never return `null` for collections, arrays, or `Optional`. Use `Optional` only as a return type for "may be absent", never as a field or parameter.
- Prefer immutable collections (`List.of`, `List.copyOf`, `Collectors.toUnmodifiableList()` or `Stream.toList()`).
- Use `var` only when the right-hand side names the type.
- Model alternatives with sealed interfaces and records; `switch` over them exhaustively without a `default`.
- Decode external input at the boundary into validated records. A cast is not validation.

## Errors

- Expected, recoverable failures extend one checked `AppException` in `shared`, one subclass per failure, each with a message for the user and the cause.
- Programming errors (`IllegalArgumentException`, `IllegalStateException`, `NullPointerException` from `Objects.requireNonNull`) stay unchecked and are not caught.
- Adapters catch the narrowest technology exception and rethrow the feature's error with the cause. Never catch `Exception`, `RuntimeException`, or `Throwable` outside the composition root (Checkstyle `IllegalCatch`, Error Prone `CatchingUnchecked`).
- Never swallow: every catch rethrows, returns a meaningful result, or reports. Restore the interrupt flag when catching `InterruptedException`.
- The delivery shell translates `AppException` into an exit code or response once.

## Logging and Output

- Program output (what the user asked for) goes to an injected `PrintWriter`.
- Diagnostics go to a logger: `System.Logger` (`System.getLogger(Foo.class.getName())`) in libraries and small tools; SLF4J with Logback in services that need structured logs. Never log and rethrow the same error.
- `System.out`, `System.err`, and `System.exit` appear only in `Main` (Error Prone `SystemOut`, `SystemExitOutsideMain`), with a suppression comment stating why.

## Suppressions

Suppress one named check at one site, with the reason on the same line:

```java
@SuppressWarnings("FieldCanBeFinal") // picocli assigns this field reflectively.
```

Never suppress a whole class or turn a check off project-wide without a comment in the build file giving the reason.

## General Practices

- Prefer the JDK over a dependency; add a library only for real capability (picocli, Jackson, a database driver).
- Resources in try-with-resources; files read and written with an explicit charset.
- `equals`, `hashCode`, and `toString` come from records; hand-written ones are a review flag.
- No reflection, `Unsafe`, or bytecode manipulation in application code.
