# Intent

Teach any agent to produce single-file, self-contained, interactive HTML reports
that communicate a topic (design changes, scope, plans, research, decisions,
incidents, status) faster than prose.

## Goals

1. Answer first: headline, key facts, and the decision needed on the first screen.
2. Explorable, not readable: a signature interactive (what-if model, 3D system, live demo, linked views) plus d3 charts and widgets; prose is captions.
3. Progressive disclosure: summary visible, depth behind tabs/accordions/panels.
4. Zero network dependencies: d3, three.js and lil-gui are vendored and inlined by build_report.py, so reports share via email, chat, or disk.
5. Agent-agnostic: plain Markdown, relative paths, stdlib-only Python linter.
6. Real content only: no placeholders or invented metrics.
7. Standard Light / Auto / Dark theme switch on every report; Auto (follow OS) is the default.

## Requirements

- One self-contained `.html` file that works offline: libraries vendored and inlined, no CDNs, `fetch`, or web fonts.
- Truly interactive, like a small site: a signature interactive, at least three interactive visuals, at least one what-if control, and linked views where data overlaps.
- Answer first; visible prose stays short (captions, labels, tooltips).
- Light / Auto / Dark theme switch on every report, Auto by default, persisted; charts re-colour on change.
- Degrades without WebGL or JavaScript; works from 360px to desktop; respects reduced motion.
- Estimates and schematic layouts are labelled; no invented data.
- Build and lint scripts are stdlib-only Python.

## Log

- 2026-11-08: [agent] Created skill: SKILL.md, references (recipes, components,
  design system, checklist), base template, check_report.py linter, sample report.
- 2026-11-08: [agent] v2 per user: reports must be truly interactive sites. Vendored d3 7.9.2,
  three r187 (+OrbitControls, IIFE bundle), lil-gui 0.21; added build_report.py, R runtime in
  template, interactive-patterns/d3-recipes/three-recipes references, richness checks in the linter,
  and a new sample (3D pipeline, live chunking demo, linked what-if).
- 2026-11-08: [agent] Standard Light/Auto/Dark switch (Auto default, pre-paint, persisted, R.theme API); linter enforces it.
- 2026-11-22: [agent] Migrated to the `skill-development` standard: shorter description, reference index with read-when triggers, script commands resolved from `<skill-dir>`, README, and a Requirements section reconstructed from the goals and log.
- 2026-12-22: [agent] Reviewed for the owner's request to refine every skill. Resolved a conflict between "at least one what-if control" and "no invented data": without numbers to model, the control acts on the real content. Aligned the checklist with `SKILL.md` (prose length, script paths), and added handling of sensitive source details and an honest report when no browser is available.
- 2026-12-25: [operator] Cut token waste without losing quality. [agent] Reading and rewriting the 32 KB template was most of the skill's cost. The shared styles and helpers moved to `assets/base.css` and `assets/runtime.js`, which `build_report.py` inlines, so the template is 6 KB and lists what they provide. Sources with the old inline copy still build. A blind comparison ranked the first version's polish lower (touching cards, clipped table columns on phones), so the base styles now space blocks and whatever follows them, let pills and long words wrap on phones, and `SKILL.md` asks for a second look after visual fixes. The next comparison rated incident reports better and retros worse: weak pages hid facts behind clicks, opened in a false state, or repeated one list three ways, so `SKILL.md` now rules those out. The checker fails a page without the helpers and warns when a script uses `R` before they load, and the build never changes text inside scripts, styles, or comments.
