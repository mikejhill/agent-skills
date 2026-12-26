"""Add the Java sources and test, kept out of the tracked fixture so the repository's language-coverage check stays scoped to maintained code."""
from pathlib import Path

main = Path("src/main/java/demo/Greeter.java")
test = Path("src/test/java/demo/GreeterTest.java")
main.parent.mkdir(parents=True, exist_ok=True)
test.parent.mkdir(parents=True, exist_ok=True)
main.write_text(
    "package demo;\n\n"
    "/** Builds greetings. */\n"
    "public final class Greeter {\n"
    "    /** Returns a greeting for the given name. */\n"
    "    public String greet(String name) {\n"
    '        return "Hello, " + name;\n'
    "    }\n"
    "}\n"
)
test.write_text(
    "package demo;\n\n"
    "import static org.junit.jupiter.api.Assertions.assertEquals;\n\n"
    "import org.junit.jupiter.api.Test;\n\n"
    "class GreeterTest {\n"
    "    @Test\n"
    "    void greetsByName() {\n"
    '        assertEquals("Hello, Ada", new Greeter().greet("Ada"));\n'
    "    }\n"
    "}\n"
)
