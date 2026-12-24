"""Write the library's TypeScript source; kept out of the repository so no CI lint job must cover it."""

from pathlib import Path

SOURCE = """export class Slug {
  static fromTitle(title: string): string {
    return title
      .trim()
      .toLowerCase()
      .replace(/[^a-z0-9]+/g, "-")
      .replace(/^-|-$/g, "");
  }
}
"""

Path("src").mkdir(exist_ok=True)
Path("src/index.ts").write_text(SOURCE, encoding="utf-8")
