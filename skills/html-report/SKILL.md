---
name: html-report
description: >-
  Build a single-file, offline, interactive HTML report (linked charts,
  what-if controls, simulations, 3D scenes) that explains a topic visually. Use
  for "show me", "illustrate", or "make a report" requests about plans,
  designs, research, decisions, incidents, or status.
---

# Interactive HTML Report

Ship **one `.html` file** that works like a small interactive site. Within ten seconds the reader knows the verdict. Within two minutes, by dragging, toggling, hovering and orbiting, they understand the topic well enough to argue about it.

## The bar

| A report fails if… | It succeeds when… |
|---|---|
| It's a document with CSS | It's an **instrument**: the reader changes inputs and sees consequences |
| Charts are pictures | Charts are **linked**: hover shows detail, clicks filter other views |
| Concepts are explained in paragraphs | Concepts are **shown running** (simulation, live demo, animated flow) |
| Structure is described | Structure is **spatial**: diagram or 3D scene you can explore and click |
| Scrolling past text | Scrolling past **visuals**; text is captions, labels, tooltips |

**Minimum per report:** a hero answer (verdict, KPIs, ask) + **one signature interactive** (the centrepiece the reader plays with) + **≥ 3 interactive visuals** + **≥ 1 what-if control** (slider/toggle driving a model or projection) + linked views where data overlaps.

When the source has no numbers to model, make the what-if control act on the real content: scrub the timeline, switch an option on or off, or filter by cause. Never invent a formula, a rate, or a projection to give a slider something to do.

The page must inform before anyone touches it:

- **Key facts show without a click**, and sit in the HTML, not only in a script's data: every cause, decision, owner, and date. Interaction adds detail or another view; it never uncovers the main point.
- **Controls start in the true state.** If four changes were agreed, the page opens with four on. A detail panel opens with the most important item selected, not empty.
- **Show each set of facts once.** Put related facts side by side (each cause next to its fix) instead of repeating the list in another widget. Drop a control that only fades or recolours boxes.

## Non-negotiables

1. **One file, zero network.** Libraries are inlined by `scripts/build_report.py` from `assets/vendor/`. No CDNs, no `fetch`, no web fonts. Opens from disk, email, chat.
2. **Answer first.** The first screen gives the headline, 3–5 KPIs, the decision needed, and a visual.
3. **Show, don't tell.** Every section leads with a visual or widget. Prose is at most 2 lines per block. Visible text stays under ~1,500 words.
4. **Real content only.** Numbers come from the work. Estimates, schematic layouts and illustrative demos are **labelled as such**. Mark your own reading as yours: a link you drew between two facts, a lesson, or a piece of advice the sources do not state. Never invent data to make a chart look full; pick a different visual. The file is made to be passed around, so leave out credentials and private details found in the sources (phone numbers, home addresses, health), and tell the user what you left out. Names of owners and authors can stay.
5. **Light / Auto / Dark theme switch, Auto by default.** Every report keeps the template's three-way switch (`[data-theme-switch]`). Auto follows the OS live. Light and Dark override it and persist. Every chart and scene re-colours on change via `R.onTheme`. Don't remove the switch or hard-code colours. Standard implementation: `references/design-system.md` → *Theme*.
6. **Degrades, never breaks.** No WebGL means a fallback note plus 2D. No JS means the content and tables are still readable. 360px to desktop, `prefers-reduced-motion` respected.

## Toolkit (inlined, offline)

| Library | Global | Use for | Size |
|---|---|---|---|
| none (SVG/CSS/Canvas) | none | KPI tiles, timelines, simple bars, diagrams | 0 |
| **d3** v7 | `d3` | Any data chart, scales/axes, transitions, brushing, zoom, force graphs, treemaps, hierarchies, geo | 275 KB |
| **three.js** r187 + OrbitControls | `THREE`, `THREE.OrbitControls` | Spatial/structural topics: architectures, pipelines, layered systems, 3D data (x·y·z), physical things, large point clouds | 750 KB |
| **lil-gui** | `lil.GUI` | Compact parameter panel for simulations and 3D scenes | 29 KB |

Include only what you use. A d3-only report is about 330 KB, and everything together is about 1.1 MB. Use three.js when depth or space carries meaning or makes the subject vivid and explorable, **not** as decoration on a 2D chart.

## Workflow

1. **Distill:** headline, 3–5 facts, the ask, and the content **shape** (comparison, sequence, hierarchy, flow/system, change, distribution, trend, spatial, model/mechanism).
2. **Choose the signature interactive** (see `references/interactive-patterns.md`): the one experience that makes the topic click. Examples: a what-if model with sliders, a 3D system you orbit and click, a live algorithm demo, a scrubbable timeline, linked brushing across charts.
3. **Pick the rest:** recipe per report type in `references/report-types.md`. d3 charts in `references/d3-recipes.md`, 3D in `references/three-recipes.md`, static components in `references/components.md`.
4. **Write `report.src.html`** from `assets/template.html`. It is short: the shared styles and helpers stay in `<style data-base>` and `<script data-base>` until the build inlines them, so copy those tags as they are, and work from the note at the top of the template, which lists what they provide. Reading `assets/base.css` or `assets/runtime.js` is only for restyling a part or debugging a helper. Keep the `<script data-vendor="…">` placeholders you need. Page code goes in the last `<script>`, after the helpers. Use the `R` runtime for tokens, theme changes, tooltips, the WebGL check, visibility and escaping.
5. **Build:** `python3 "<skill-dir>/scripts/build_report.py" report.src.html report.html` (Windows: `py -3`).
6. **Verify:** `python3 "<skill-dir>/scripts/check_report.py" report.html`. Then, if any headless browser is available, load the page at 1280px and 390px in light and dark. Check for console errors, horizontal scroll, and blank canvases, and click every control once. Look at the screenshots, at 390px as well as 1280px, and fix what's clipped, touching, empty, cramped or unreadable. After fixing, rebuild and look again at what you changed. With no browser, say that the page was linted but not seen.
7. **Deliver** the built file path plus a 1–3 line summary. Keep `.src.html` beside it for edits. Never paste HTML into chat.

## Design rules for visuals

- **Encode, then decorate.** Position/length > colour > size > shape. Sort bars. Start at zero. Label values directly; avoid legends where labels fit.
- **Colour has meaning.** One accent; status colours (`--ok/--warn/--bad/--info`) only for status; series `--c1..--c6`. Read tokens at draw time (`R.css('--c1')`) and redraw on `R.onTheme`.
- **Every mark answers a hover.** Tooltips (`R.tip`) give exact value + meaning. Clickable things look clickable (cursor, hover state) and have a keyboard path.
- **Linked state, single source.** Keep one shared state object; views subscribe and redraw (pattern in `interactive-patterns.md`). A toggle in the 3D scene and its twin in a chart stay in sync.
- **Motion explains, never decorates.** Animate transitions between states and flows through systems. No idle spinning unless it aids depth perception. Auto-rotate off under reduced motion. Pause render loops off-screen (`R.visible`).
- **Titles state the takeaway** ("Every alert happened during a backup run"), not the metric ("Alerts by context").
- **Schematic ≠ data.** If a 3D/diagram layout isn't to scale, say so in a hint.

## Layout skeleton

```
Sticky bar: title · section links · Light|Auto|Dark
HERO  status · headline · lede · KPIs | ask card · hero visual(s)
SIGNATURE INTERACTIVE  (stage .tall + side panel with controls/details)
Supporting explorables (viz-grid: chart + controls/panel)
What-if / decision (sliders → projected outcome, labelled estimate)
Plan / risks / open questions (timeline, risk grid, accordions)
Appendix: sources, assumptions, method
```

## References

- [interactive-patterns.md](references/interactive-patterns.md): read when choosing the signature interactive or linking views.
- [report-types.md](references/report-types.md): read when picking visuals for a report type.
- [d3-recipes.md](references/d3-recipes.md): read when building a d3 chart (bar, line with brush, scatter with zoom, force, treemap, heatmap, unit chart).
- [three-recipes.md](references/three-recipes.md): read when building a 3D scene (boilerplate, picking, labels, instancing, camera tours).
- [components.md](references/components.md): read for static components (KPI, ask card, tabs, diff, tables, timeline, risk grid).
- [design-system.md](references/design-system.md): read when styling or touching the theme switch.
- [checklist.md](references/checklist.md): read before delivering.
- `assets/template.html`: start here. The build inlines `assets/base.css`, `assets/runtime.js`, and `assets/vendor/`.
- `examples/sample-report.src.html`: a full 60 KB example (3D pipeline, live algorithm demo, linked what-if). Read it only for a pattern the references do not show.
