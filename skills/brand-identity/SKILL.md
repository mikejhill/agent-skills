---
name: brand-identity
description: >-
  Project names and logos: choose a name and check that it is free, then make an
  SVG icon, light and dark wordmarks, app icons, and a README header that
  follows the reader's theme. Use when a project needs a name or a better
  one, or when creating, changing, or reviewing its logo, icon, favicon, or
  banner. Not for applying an already chosen name in code.
---

# Brand identity

A name that says what the project does, and one editable icon from which every other asset is generated.

## Name

1. Write the purpose and the strongest principle in a few words. Read the README and code for them before asking.
2. Generate ten or more candidates: real words, metaphors for the core action, short compounds. Prefer two syllables that a listener can spell.
3. Reject names that are generic, mislead about scope, are hard to search, or are close to a product in the same space.
4. Check each finalist, and show the results:

   | Where | Check |
   | --- | --- |
   | The registry the project publishes to (crates.io, NuGet, Maven Central, ...) | An exact lookup of the name there. PyPI and npm are the examples below |
   | PyPI | `https://pypi.org/pypi/<name>/json`: 404 means nothing is published under it. PyPI treats `-`, `_`, `.`, and case as the same, and can still refuse a name that is too similar to another |
   | npm | `https://registry.npmjs.org/<name>`: 404 means nothing is published under it. A scoped name (`@owner/name`) avoids most clashes |
   | GitHub | The owner's repositories, and a repository search for the name |
   | Web | A search for the name plus the product category |

   Never call a name available without a check you ran. Say which checks could not run. A free name is not trademark clearance.
5. Recommend one, with two runners-up and why they lost. The user picks. Record the choice where the project keeps its decisions.

Use one written form in prose and the lowercase form for packages and commands. Before renaming a published project, list what breaks: package installs, import paths, links, and configuration folders.

## Assets

Keep brand files in `docs/brand/`, unless the project already has a place. Make the first group for every project, and the rest only when the project uses them.

| File | Use |
| --- | --- |
| `icon.svg` | Square, transparent master. The source of every other file |
| `wordmark-light.svg`, `wordmark-dark.svg` | Icon plus name. `-light` goes on light backgrounds, `-dark` on dark ones |
| `icon-<size>.png` | Transparent exports. 512 for general use, plus the sizes a target needs |
| `README.md` | What the name means, the assets table, colors, and the regeneration command |
| `<name>.ico` | Windows apps: 16, 24, 32, 48, and 256 px in one file |
| `<name>.icns` | macOS apps: 16 to 1024 px |
| `favicon.svg`, `favicon.ico`, `apple-touch-icon.png` | Websites. The touch icon is 180 px with an opaque background |
| `wordmark-light.png`, `wordmark-dark.png` | 2x copies for places that reject SVG |
| `social-preview.png` | 1280x640 px and under 1 MB, for the GitHub repository |

Copy icons the application loads into its package resources, and list those copies in the brand README.

## Design rules

- A simple geometric mark that reads at 16 px and in one color. No text, hairlines, or fine detail in the icon.
- At most three colors, taken from the product's accent if it has one.
- The dark variant changes only what must change, usually the text color. Both must read as one brand.
- No live `<text>` in a wordmark: README images cannot load fonts, so each reader sees a different fallback. Convert text to paths with Inkscape (`--export-text-to-path`) or fontTools, from a font whose license allows it. Without those tools, draw simple geometric letters as paths.
- No external references in an SVG. Set a `viewBox`, and add a `<title>`.
- Generate every raster from the master with a script or documented command. Never edit an export.

## README header

```html
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/brand/wordmark-dark.svg">
  <img alt="Example" src="docs/brand/wordmark-light.svg" height="72">
</picture>
```

Package pages do not have the repository's files, so relative paths break there. If PyPI or another registry shows the same README, use absolute `https://raw.githubusercontent.com/...` URLs.

## Check

Render the icon at 16, 32, and 512 px, and each wordmark on a white and a near-black background, and look at the images. Fix anything that blurs, clips, or disappears. If nothing here can render SVG, say that the assets were not seen.

Then tell the user what is left for them: GitHub's social preview has to be uploaded in the repository settings.
