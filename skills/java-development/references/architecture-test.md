# Architecture test

The ArchUnit test that enforces the package rules. Copy it and replace `com.example.wordstats`; it needs no change when features are added.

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
