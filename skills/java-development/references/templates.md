# Templates

Skeletons for a FullProject, taken from a project that passes `./gradlew check`. Replace `com.example.wordstats` and the feature names; keep the structure. Build configuration is in [project-setup.md](project-setup.md).

The example is a CLI, `word-stats`, with one feature (`stats`) at the "layers inside features" stage, a delivery shell (`cli`), and `shared`.

## Main.java

`src/main/java/com/example/wordstats/Main.java`

```java
package com.example.wordstats;

import com.example.wordstats.cli.Application;
import com.example.wordstats.stats.StatsFeature;
import java.io.PrintWriter;
import java.nio.charset.StandardCharsets;

/** Composition root: wires the features and owns the process streams and exit code. */
public final class Main {
  /** Not instantiable: static members only. */
  private Main() {}

  /**
   * Runs the command and exits with its code.
   *
   * @param args the command-line arguments
   */
  @SuppressWarnings("SystemOut") // The composition root alone owns the process streams.
  public static void main(String[] args) {
    PrintWriter out = new PrintWriter(System.out, true, StandardCharsets.UTF_8);
    PrintWriter err = new PrintWriter(System.err, true, StandardCharsets.UTF_8);
    System.exit(new Application(StatsFeature.forFiles(), out, err).run(args));
  }
}
```

## Application.java

`src/main/java/com/example/wordstats/cli/Application.java`

```java
package com.example.wordstats.cli;

import com.example.wordstats.shared.AppException;
import com.example.wordstats.stats.StatsService;
import com.example.wordstats.stats.TextStats;
import java.io.PrintWriter;
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;
import java.util.concurrent.Callable;
import picocli.CommandLine;
import picocli.CommandLine.Command;
import picocli.CommandLine.Parameters;

/** The {@code word-stats} command: prints line, word, and character counts per file. */
@Command(
    name = "word-stats",
    mixinStandardHelpOptions = true,
    versionProvider = Application.Version.class,
    description = "Print line, word, and character counts for each file.")
public final class Application implements Callable<Integer> {
  private final StatsService service;
  private final PrintWriter out;
  private final PrintWriter err;

  @SuppressWarnings("FieldCanBeFinal") // picocli assigns this field reflectively.
  @Parameters(arity = "1..*", paramLabel = "FILE", description = "Files to count.")
  private List<String> files = new ArrayList<>();

  /**
   * Creates the command.
   *
   * @param service the stats use case
   * @param out program output
   * @param err diagnostics
   */
  public Application(StatsService service, PrintWriter out, PrintWriter err) {
    this.service = service;
    this.out = out;
    this.err = err;
  }

  /**
   * Parses arguments and runs the command.
   *
   * @param args the command-line arguments
   * @return the process exit code
   */
  public int run(String... args) {
    // picocli returns 2 (usage) for invalid arguments and the call() result otherwise.
    return new CommandLine(this).setOut(out).setErr(err).execute(args);
  }

  @Override
  public Integer call() {
    try {
      for (String file : files) {
        TextStats stats = service.summarize(file);
        out.printf("%d %d %d %s%n", stats.lines(), stats.words(), stats.characters(), file);
      }
      out.flush();
      return ExitCode.OK;
    } catch (AppException e) {
      err.printf("word-stats: %s%n", e.getMessage());
      err.flush();
      return ExitCode.FAILURE;
    }
  }

  /** Reads the version from the JAR manifest. */
  static final class Version implements CommandLine.IVersionProvider {
    @Override
    public String[] getVersion() {
      String version = Application.class.getPackage().getImplementationVersion();
      return new String[] {Objects.requireNonNullElse(version, "unknown")};
    }
  }
}
```

## ExitCode.java

`src/main/java/com/example/wordstats/cli/ExitCode.java`

```java
package com.example.wordstats.cli;

/** Process exit codes shared by every command. */
public final class ExitCode {
  /** The command succeeded. */
  public static final int OK = 0;

  /** An expected failure, reported on stderr. */
  public static final int FAILURE = 1;

  /** The command line was invalid. */
  public static final int USAGE = 2;

  /** Not instantiable: static members only. */
  private ExitCode() {}
}
```

## AppException.java

`src/main/java/com/example/wordstats/shared/AppException.java`

```java
package com.example.wordstats.shared;

import java.io.Serial;

/** Base class of every expected failure; the CLI reports these without a stack trace. */
public abstract class AppException extends Exception {
  @Serial private static final long serialVersionUID = 1L;

  /**
   * Creates an exception with a message and its cause.
   *
   * @param message what failed, for the user
   * @param cause the underlying failure
   */
  protected AppException(String message, Throwable cause) {
    super(message, cause);
  }
}
```

## StatsFeature.java

`src/main/java/com/example/wordstats/stats/StatsFeature.java`

```java
package com.example.wordstats.stats;

import com.example.wordstats.stats.adapters.FileTextSource;
import com.example.wordstats.stats.core.SummarizeText;

/** Factory for the stats feature: the composition root's only way in. */
public final class StatsFeature {
  /** Not instantiable: static members only. */
  private StatsFeature() {}

  /**
   * Builds the service over files on disk.
   *
   * @return a service that reads UTF-8 files
   */
  public static StatsService forFiles() {
    return withSource(new FileTextSource());
  }

  /**
   * Builds the service over any text source.
   *
   * @param source where texts come from
   * @return the service
   */
  public static StatsService withSource(TextSource source) {
    return new SummarizeText(source);
  }
}
```

## StatsService.java

`src/main/java/com/example/wordstats/stats/StatsService.java`

```java
package com.example.wordstats.stats;

/** Use case: summarise the text at a location. */
public interface StatsService {
  /**
   * Counts lines, words, and characters.
   *
   * @param location where the text lives
   * @return the counts
   * @throws TextUnavailableException when the text cannot be read
   */
  TextStats summarize(String location) throws TextUnavailableException;
}
```

## TextSource.java

`src/main/java/com/example/wordstats/stats/TextSource.java`

```java
package com.example.wordstats.stats;

/** Port: reads the text named by a location. */
public interface TextSource {
  /**
   * Reads the whole text.
   *
   * @param location where the text lives, such as a file path
   * @return the text
   * @throws TextUnavailableException when the text cannot be read
   */
  String read(String location) throws TextUnavailableException;
}
```

## TextStats.java

`src/main/java/com/example/wordstats/stats/TextStats.java`

```java
package com.example.wordstats.stats;

/**
 * Counts for one text.
 *
 * @param lines number of lines
 * @param words number of words
 * @param characters number of characters
 */
public record TextStats(int lines, int words, int characters) {
  /** Rejects negative counts, so holding a value means it is valid. */
  public TextStats {
    if (lines < 0 || words < 0 || characters < 0) {
      throw new IllegalArgumentException("counts must not be negative");
    }
  }
}
```

## TextUnavailableException.java

`src/main/java/com/example/wordstats/stats/TextUnavailableException.java`

```java
package com.example.wordstats.stats;

import com.example.wordstats.shared.AppException;
import java.io.Serial;

/** A text could not be read from its location. */
public final class TextUnavailableException extends AppException {
  @Serial private static final long serialVersionUID = 1L;

  /**
   * Creates the exception for one location.
   *
   * @param location the location that failed
   * @param cause the underlying failure
   */
  public TextUnavailableException(String location, Throwable cause) {
    super("cannot read " + location, cause);
  }
}
```

## FileTextSource.java

`src/main/java/com/example/wordstats/stats/adapters/FileTextSource.java`

```java
package com.example.wordstats.stats.adapters;

import com.example.wordstats.stats.TextSource;
import com.example.wordstats.stats.TextUnavailableException;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.InvalidPathException;
import java.nio.file.Path;

/** Reads UTF-8 text files; translates I/O failures into the feature's error. */
public final class FileTextSource implements TextSource {
  /** Creates a source that reads files relative to the working directory. */
  public FileTextSource() {}

  @Override
  public String read(String location) throws TextUnavailableException {
    try {
      return Files.readString(Path.of(location), StandardCharsets.UTF_8);
    } catch (IOException | InvalidPathException e) {
      throw new TextUnavailableException(location, e);
    }
  }
}
```

## SummarizeText.java

`src/main/java/com/example/wordstats/stats/core/SummarizeText.java`

```java
package com.example.wordstats.stats.core;

import com.example.wordstats.stats.StatsService;
import com.example.wordstats.stats.TextSource;
import com.example.wordstats.stats.TextStats;
import com.example.wordstats.stats.TextUnavailableException;

/** Reads a text through the port and counts it. */
public final class SummarizeText implements StatsService {
  private final TextSource source;
  private final WordCounter counter = new WordCounter();

  /**
   * Creates the use case.
   *
   * @param source where texts come from
   */
  public SummarizeText(TextSource source) {
    this.source = source;
  }

  @Override
  public TextStats summarize(String location) throws TextUnavailableException {
    return counter.count(source.read(location));
  }
}
```

## WordCounter.java

`src/main/java/com/example/wordstats/stats/core/WordCounter.java`

```java
package com.example.wordstats.stats.core;

import com.example.wordstats.stats.TextStats;
import java.util.regex.Pattern;

/** Pure counting rules: no I/O, no clock, no globals. */
final class WordCounter {
  private static final Pattern WHITESPACE = Pattern.compile("\\s+");

  /**
   * Counts a text.
   *
   * @param text the text to count
   * @return its counts
   */
  TextStats count(String text) {
    if (text.isEmpty()) {
      return new TextStats(0, 0, 0);
    }
    String trimmed = text.strip();
    int words = trimmed.isEmpty() ? 0 : WHITESPACE.split(trimmed).length;
    int lines = (int) text.lines().count();
    return new TextStats(lines, words, text.codePointCount(0, text.length()));
  }
}
```

## package-info.java

`src/main/java/com/example/wordstats/stats/core/package-info.java`

```java
/** Stats domain and use cases; free of I/O. */
@NullMarked
package com.example.wordstats.stats.core;

import org.jspecify.annotations.NullMarked;
```

Every package, main, test, and test fixtures, has one like it.

## ArchitectureTest.java

`src/test/java/com/example/wordstats/ArchitectureTest.java`

```java
package com.example.wordstats;

import static com.tngtech.archunit.base.DescribedPredicate.or;
import static com.tngtech.archunit.core.domain.JavaClass.Predicates.resideInAPackage;
import static com.tngtech.archunit.core.domain.JavaClass.Predicates.resideOutsideOfPackage;
import static com.tngtech.archunit.lang.syntax.ArchRuleDefinition.classes;
import static com.tngtech.archunit.lang.syntax.ArchRuleDefinition.noClasses;
import static com.tngtech.archunit.library.dependencies.SlicesRuleDefinition.slices;
import static org.assertj.core.api.Assertions.assertThat;

import com.tngtech.archunit.core.domain.Dependency;
import com.tngtech.archunit.core.domain.JavaClass;
import com.tngtech.archunit.core.domain.JavaClasses;
import com.tngtech.archunit.core.importer.ImportOption;
import com.tngtech.archunit.junit.AnalyzeClasses;
import com.tngtech.archunit.junit.ArchTest;
import com.tngtech.archunit.lang.ArchCondition;
import com.tngtech.archunit.lang.ArchRule;
import com.tngtech.archunit.lang.ConditionEvents;
import com.tngtech.archunit.lang.SimpleConditionEvent;
import java.util.List;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

/**
 * Feature boundaries for any number of features, enforced by a tool instead of review. Rules for
 * packages that appear only at later stages allow an empty selection, so a flat project passes.
 */
@AnalyzeClasses(
    packages = ArchitectureTest.ROOT,
    importOptions = ImportOption.DoNotIncludeTests.class)
class ArchitectureTest {
  /** The application's root package. */
  static final String ROOT = "com.example.wordstats";

  /** Fewer classes than this means the scan missed the code base; raise it as the code grows. */
  private static final int MINIMUM_CLASSES = 3;

  /** JDK and annotation packages core code may use: no file, network, or SQL access. */
  private static final List<String> PURE_PACKAGES =
      List.of(
          "java.lang",
          "java.math",
          "java.text",
          "java.time",
          "java.util",
          "org.jspecify.annotations");

  private static final Pattern INTERNAL =
      Pattern.compile(Pattern.quote(ROOT) + "\\.([a-z0-9]+)\\.(core|adapters)(\\..*)?");

  @ArchTest
  final ArchRule featuresHaveNoCycles =
      slices().matching(ROOT + ".(*)..").should().beFreeOfCycles().allowEmptyShould(true);

  @ArchTest
  final ArchRule featureInternalsStayInsideTheirFeature =
      classes().should(onlyBeUsedFromTheirOwnFeature()).allowEmptyShould(true);

  @ArchTest
  final ArchRule coreUsesOnlyItsFeatureSharedAndPureJdk =
      classes()
          .that()
          .resideInAPackage(ROOT + ".*.core..")
          .should(dependOnlyOnTheirFeatureSharedAndPureJdk())
          .allowEmptyShould(true);

  @ArchTest
  final ArchRule sharedImportsNoFeature =
      classes()
          .that()
          .resideInAPackage(ROOT + ".shared..")
          .should()
          .onlyDependOnClassesThat(
              or(resideInAPackage(ROOT + ".shared.."), resideOutsideOfPackage(ROOT + "..")))
          .allowEmptyShould(true);

  @ArchTest
  final ArchRule nothingDependsOnTheCompositionRoot =
      noClasses().should().dependOnClassesThat().haveFullyQualifiedName(ROOT + ".Main");

  @ArchTest
  void scanFoundTheCodeBase(JavaClasses classes) {
    assertThat(classes.size()).isGreaterThanOrEqualTo(MINIMUM_CLASSES);
  }

  /**
   * A core class may use its own feature, {@code shared}, JSpecify, and JDK packages without I/O.
   *
   * @return the condition
   */
  private static ArchCondition<JavaClass> dependOnlyOnTheirFeatureSharedAndPureJdk() {
    return new ArchCondition<>("depend only on their feature, shared, and pure JDK packages") {
      @Override
      public void check(JavaClass origin, ConditionEvents events) {
        Matcher core = INTERNAL.matcher(origin.getPackageName());
        if (!core.matches()) {
          return;
        }
        String feature = ROOT + "." + core.group(1);
        for (Dependency dependency : origin.getDirectDependenciesFromSelf()) {
          String target = dependency.getTargetClass().getPackageName();
          boolean allowed =
              (isInside(target, feature) && !isInside(target, feature + ".adapters"))
                  || isInside(target, ROOT + ".shared")
                  || PURE_PACKAGES.stream().anyMatch(prefix -> isInside(target, prefix));
          if (!allowed) {
            events.add(SimpleConditionEvent.violated(dependency, dependency.getDescription()));
          }
        }
      }
    };
  }

  /**
   * Tells whether a package is the given package or one of its subpackages.
   *
   * @param name the package to test
   * @param parent the enclosing package
   * @return whether {@code name} is inside {@code parent}
   */
  private static boolean isInside(String name, String parent) {
    return name.equals(parent) || name.startsWith(parent + ".");
  }

  /**
   * A class in a feature's {@code core} or {@code adapters} package may be used only by its own
   * feature, whose root package is the public surface.
   *
   * @return the condition
   */
  private static ArchCondition<JavaClass> onlyBeUsedFromTheirOwnFeature() {
    return new ArchCondition<>("only be used from their own feature") {
      @Override
      public void check(JavaClass target, ConditionEvents events) {
        Matcher internal = INTERNAL.matcher(target.getPackageName());
        if (!internal.matches()) {
          return;
        }
        String feature = ROOT + "." + internal.group(1);
        for (Dependency dependency : target.getDirectDependenciesToSelf()) {
          String origin = dependency.getOriginClass().getPackageName();
          if (!origin.equals(feature) && !origin.startsWith(feature + ".")) {
            events.add(SimpleConditionEvent.violated(dependency, dependency.getDescription()));
          }
        }
      }
    };
  }
}
```

## ApplicationTest.java

`src/test/java/com/example/wordstats/cli/ApplicationTest.java`

```java
package com.example.wordstats.cli;

import static org.assertj.core.api.Assertions.assertThat;

import com.example.wordstats.stats.InMemoryTextSource;
import com.example.wordstats.stats.StatsFeature;
import java.io.PrintWriter;
import java.io.StringWriter;
import org.junit.jupiter.api.Test;

/** The command through its public run method, with captured streams. */
class ApplicationTest {
  private final StringWriter out = new StringWriter();
  private final StringWriter err = new StringWriter();
  private final Application application =
      new Application(
          StatsFeature.withSource(new InMemoryTextSource().with("a.txt", "one two\n")),
          new PrintWriter(out),
          new PrintWriter(err));

  @Test
  void printsCountsForEachFile() {
    assertThat(application.run("a.txt")).isEqualTo(ExitCode.OK);
    assertThat(out).hasToString("1 2 8 a.txt" + System.lineSeparator());
  }

  @Test
  void reportsAnUnreadableFileOnStderr() {
    assertThat(application.run("missing.txt")).isEqualTo(ExitCode.FAILURE);
    assertThat(err.toString()).contains("word-stats: cannot read missing.txt");
    assertThat(out.toString()).isEmpty();
  }

  @Test
  void rejectsAMissingArgumentAsAUsageError() {
    assertThat(application.run()).isEqualTo(ExitCode.USAGE);
    assertThat(err.toString()).contains("Missing required parameter");
  }

  @Test
  void printsTheVersion() {
    assertThat(application.run("--version")).isEqualTo(ExitCode.OK);
    assertThat(out.toString()).isNotBlank();
  }
}
```

## FileTextSourceTest.java

`src/test/java/com/example/wordstats/stats/adapters/FileTextSourceTest.java`

```java
package com.example.wordstats.stats.adapters;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import com.example.wordstats.stats.TextUnavailableException;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

/** The file adapter against a real temporary directory. */
class FileTextSourceTest {
  @TempDir Path directory;

  @Test
  void readsUtf8Text() throws IOException, TextUnavailableException {
    Path file = Files.writeString(directory.resolve("a.txt"), "héllo", StandardCharsets.UTF_8);
    assertThat(new FileTextSource().read(file.toString())).isEqualTo("héllo");
  }

  @Test
  void translatesAMissingFileIntoTheFeatureError() {
    String missing = directory.resolve("missing.txt").toString();
    assertThatThrownBy(() -> new FileTextSource().read(missing))
        .isInstanceOf(TextUnavailableException.class)
        .hasCauseInstanceOf(IOException.class);
  }
}
```

## SummarizeTextTest.java

`src/test/java/com/example/wordstats/stats/core/SummarizeTextTest.java`

```java
package com.example.wordstats.stats.core;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import com.example.wordstats.stats.InMemoryTextSource;
import com.example.wordstats.stats.StatsFeature;
import com.example.wordstats.stats.TextStats;
import com.example.wordstats.stats.TextUnavailableException;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;

/** The summarise use case against the in-memory fake. */
class SummarizeTextTest {
  private final InMemoryTextSource source = new InMemoryTextSource().with("a.txt", "hello world");

  @Test
  void summarizesTheTextAtALocation() throws TextUnavailableException {
    assertThat(StatsFeature.withSource(source).summarize("a.txt"))
        .isEqualTo(new TextStats(1, 2, 11));
  }

  @Test
  void reportsAMissingText() {
    assertThatThrownBy(() -> new SummarizeText(source).summarize("missing.txt"))
        .isInstanceOf(TextUnavailableException.class)
        .hasMessage("cannot read missing.txt");
  }

  @ParameterizedTest
  @CsvSource({"-1, 0, 0", "0, -1, 0", "0, 0, -1"})
  void rejectsNegativeCounts(int lines, int words, int characters) {
    assertThatThrownBy(() -> new TextStats(lines, words, characters))
        .isInstanceOf(IllegalArgumentException.class);
  }
}
```

## WordCounterTest.java

`src/test/java/com/example/wordstats/stats/core/WordCounterTest.java`

```java
package com.example.wordstats.stats.core;

import static org.assertj.core.api.Assertions.assertThat;

import com.example.wordstats.stats.TextStats;
import net.jqwik.api.ForAll;
import net.jqwik.api.Property;
import org.junit.jupiter.api.Test;

/** Behaviour of the pure counting rules. */
class WordCounterTest {
  private final WordCounter counter = new WordCounter();

  @Test
  void emptyTextHasNoLinesWordsOrCharacters() {
    assertThat(counter.count("")).isEqualTo(new TextStats(0, 0, 0));
  }

  @Test
  void countsWordsAcrossLinesAndRepeatedWhitespace() {
    assertThat(counter.count("one  two\nthree\n")).isEqualTo(new TextStats(2, 3, 15));
  }

  @Test
  void whitespaceOnlyTextHasNoWords() {
    assertThat(counter.count(" \n\t").words()).isZero();
  }

  @Test
  void countsCodePointsNotUtf16Units() {
    assertThat(counter.count("😀").characters()).isEqualTo(1);
  }

  @Property
  void wordsNeverExceedCharacters(@ForAll String text) {
    TextStats stats = counter.count(text);
    assertThat(stats.words()).isLessThanOrEqualTo(stats.characters());
  }
}
```

## InMemoryTextSource.java

`src/testFixtures/java/com/example/wordstats/stats/InMemoryTextSource.java`

```java
package com.example.wordstats.stats;

import java.util.HashMap;
import java.util.Map;

/** In-memory fake of {@link TextSource}: honours the same contract and errors. */
public final class InMemoryTextSource implements TextSource {
  /** Creates an empty source. */
  public InMemoryTextSource() {}

  private final Map<String, String> texts = new HashMap<>();

  /**
   * Stores a text at a location.
   *
   * @param location the location
   * @param text the text
   * @return this fake, for chaining
   */
  public InMemoryTextSource with(String location, String text) {
    texts.put(location, text);
    return this;
  }

  @Override
  public String read(String location) throws TextUnavailableException {
    String text = texts.get(location);
    if (text == null) {
      throw new TextUnavailableException(location, new IllegalStateException("no such text"));
    }
    return text;
  }
}
```
