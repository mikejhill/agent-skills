---
name: brand-identity
description: >-
  Project naming and brand assets: name selection and availability checks, SVG
  icon master, light and dark wordmarks, raster and platform icon exports, and
  a theme-aware README header. Use when naming a project or creating,
  regenerating, or reviewing its logo, icons, or brand folder.
---

# Brand Identity

A name that says what the project does, and one editable icon master from which every other asset is generated.

## Name

1. List the project's purpose and its strongest principle in a few words.
2. Generate ten or more candidates: real words, metaphors for the core action, and short compounds. Prefer two syllables, easy to spell after hearing it once.
3. Reject names that are generic, misleading about scope, hard to search, or close to an existing product or trademark in the same space.
4. Check availability for the shortlist: the GitHub repository name, the package registry for the language, and an obvious domain or handle. Search for same-space products with the name.
5. Pick one and record the choice, the criteria, and the rejected finalists in a decision record. Use the name in lowercase for packages and commands, and in title case in prose.

Rename early if needed, with a decision record; renames get expensive after the first release.

## Assets

Keep brand files in `docs/brand/`:

| File | Use |
| --- | --- |
| `icon.svg` | Square master on a transparent background; the source of every other file |
| `wordmark-light.svg`, `wordmark-dark.svg` | Icon plus name, text converted to outlines, for light and dark surfaces |
| `icon-<size>.png` | Transparent exports: 16, 24, 32, 48, 64, 128, 256, 512 |
| `wordmark-light.png`, `wordmark-dark.png` | 2x raster wordmarks for places that reject SVG |
| `<name>.ico` / `<name>.icns` | Platform icons for desktop apps |
| `social-preview.png` | 1280x640 repository social image |
| `README.md` | Name meaning, assets table, design rules, regeneration command |

Copy runtime icons the application loads into its package resources, and list those copies in the brand README.

## Design Rules

- A simple, geometric mark that reads at 16 px and in one color. No text or fine detail in the icon.
- Two or three colors at most, taken from the product's accent. Check contrast on both white and near-black backgrounds.
- Dark variants change only what must change (text and outline color), so both read as the same brand.
- Outline wordmark text, or embed a font with a redistribution license kept beside it.
- Generate every raster from the master with a script or documented command. Never edit exports by hand.

## README Header

Show the wordmark with a theme switch, then the badges and one-line purpose:

```html
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/brand/wordmark-dark.svg">
  <img alt="Example" src="docs/brand/wordmark-light.svg" height="72">
</picture>
```

Uploading the social preview is a repository setting; report it as a manual step when it cannot be set automatically.
