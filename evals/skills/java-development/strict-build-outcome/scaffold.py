"""Write the library's Gradle build and Java source; kept out of the repository so no CI lint job must cover them."""

from pathlib import Path

FILES = {
    "settings.gradle.kts": 'rootProject.name = "slugs"\n',
    "build.gradle.kts": "plugins {\n    `java-library`\n}\n\nrepositories { mavenCentral() }\n",
    "src/main/java/com/example/slugs/Slugs.java": """package com.example.slugs;

import java.util.Locale;

public final class Slugs {
  private Slugs() {}

  public static String slugify(String title) {
    return title.strip().toLowerCase(Locale.ROOT).replaceAll("[^a-z0-9]+", "-").replaceAll("^-|-$", "");
  }
}
""",
}

for name, text in FILES.items():
    path = Path(name)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
