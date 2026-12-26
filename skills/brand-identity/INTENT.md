# Intent

Give every project a marketable name that states its intent and a small, consistent brand asset set that works on light and dark surfaces.

## Goals

1. Names are effective, marketable, and accurate to the project's intent.
2. Brand assets exist from one editable master, in light and dark variants, and are regenerable.
3. Projects stay presentable: the README and repository show the brand.

## Requirements

- "Branding: Select an effective name. Generate effective branding surrounding this."
- "Establish an effective name which is both marketable and accurately reflects the intent. Design branding around this."
- "Branding: Name choice, branding assets (including light/dark support), keeping projects marketable, etc."
- Layout matches the owner's recent projects: `docs/brand/README.md` with an assets table, `icon.svg` master, light and dark wordmarks, raster exports.

## Log

- 2026-11-28: Created from the owner's project prompts and the brand folders in recent projects.
- 2026-12-22: [agent] Reviewed for the owner's request to refine every skill. Added exact name checks and a ban on calling a name available without one, made platform exports conditional on the project using them, added favicons and the missing 1024 px icon size, explained why live text fails in README images, covered registry pages that break relative image paths, and added a render-and-look check. Added the first eval cases.
- 2026-12-25: [agent] The description no longer says "renaming a project". Codex loaded the skill in 1 of 3 runs of `rename-package`, which only replaces a package name in code.
