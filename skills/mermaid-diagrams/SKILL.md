---
name: mermaid-diagrams
description: >-
  Mermaid diagrams that render correctly in Markdown and on GitHub: type
  choice, syntax that breaks silently, rendering checks, and PNG, SVG, or PDF
  export. Use when adding, fixing, or exporting a flowchart, sequence, state,
  ER, or other diagram in a Markdown file.
---

# Mermaid diagrams

Write focused diagrams that render the first time. Mermaid drops or rewrites some input without an error, so check what the diagram says, not only that it renders.

## Pick the type

| Concept | Type |
| --- | --- |
| Process, decision tree, pipeline | `flowchart` (`LR` for flows, `TD` for hierarchies) |
| API calls, request and response, handshakes | `sequenceDiagram` |
| Class or interface relationships | `classDiagram` |
| State machine, lifecycle | `stateDiagram-v2` |
| Database schema | `erDiagram` |
| Schedule | `gantt` |
| Proportions | `pie` |
| Topic hierarchy | `mindmap` |
| Chronology, releases | `timeline` |
| Branch strategy | `gitGraph` |
| Priority or risk matrix | `quadrantChart` |
| Requirements traceability | `requirementDiagram` |
| Task board | `kanban` |
| User journey | `journey` |
| Flow quantities, numeric charts, blocks, cloud topology, packets | `sankey-beta`, `xychart-beta`, `block-beta`, `architecture-beta`, `packet-beta` |

Keep the `-beta` suffix: Mermaid 11.4 rejects the short names, 12.4 accepts both, and `architecture` never works without it. GitHub can lag the latest release, so prefer the types above the last row there unless the user has seen the beta type render.

## Rules

- One concept and about 15 nodes at most per diagram. Split bigger systems.
- Descriptive labels (`Auth Service`, not `A`). IDs are ASCII letters, digits, and underscores.
- Put a one-line text description beside each diagram, so it is useful to readers who cannot see it.
- Quote every label that holds anything beyond letters, digits, and spaces: `A["Retry (3x)"]`, `-->|"calls (sync)"|`.
- One statement per line. Comments start with `%%` on their own line.
- Nest subgraphs at most two levels, and give each an ID and a title: `subgraph build ["Build Pipeline"]`.
- In files GitHub renders, leave out `%%{init:}%%`, `themeVariables`, and `style` colors. GitHub switches the theme with the reader's light or dark mode, and fixed colors break one of them.

## Syntax that breaks

Some of these fail to parse. The ones marked *silent* render a wrong diagram with no error, so read the result, not only the exit code.

| Diagram | Breaks | Write |
| --- | --- | --- |
| Flowchart | A node ID `end` | `finish`, or `End` |
| Flowchart | `A---oB`, `dev---ops`: the `o` becomes a circle edge and leaves the name (*silent*). `x` makes a cross | A space after the edge: `dev --- ops` |
| Flowchart | `(`, `[`, `{`, or a leading `/` in an unquoted label | `A["/api/users (v2)"]` |
| Flowchart | A quote inside a label (*silent*: dropped) | `#quot;` |
| Flowchart | A label starting with `1.` or `-` shows "Unsupported markdown: list" on Mermaid 11 (*silent*) | `Step 1: Build` |
| Flowchart | `\n` in a label (*silent*) | `<br/>` |
| Flowchart | A trailing comment: `A --> B %% note` | The comment on its own line |
| Sequence | `;` in a message ends the statement | `#59;` |
| Sequence | `#` in a message cuts off the rest: `issue #42` (*silent*) | `#35;42` |
| Sequence | A participant named `end` | `participant finish as End` |
| State | Spaces in a state name make separate states (*silent*); hyphens fail | `state "In Progress" as in_progress` |
| ER | A relationship without a label, or an unquoted label with spaces | `A \|\|--o{ B : "belongs to"` |
| Class | `List<T>` (*silent*: the type is dropped) | `List~T~` |
| Pie, quadrant, requirement | Unquoted labels, or IDs with punctuation | `"Task A (x)": [0.8, 0.9]`, `id: "REQ-1"` |

## Check the result

Render every new or changed diagram with the export script before you call it done. A parse error exits non-zero. Then look at the image for wrong or missing labels. If it cannot run (no Node.js, no network for the first download), check the source against the table above and say that the diagram was not rendered. The script and the [Live Editor](https://mermaid.live/) use a newer Mermaid than GitHub may, so passing there is not proof for a beta type.

## Export to images

```bash
node "<skill-dir>/scripts/mermaid-export.mjs" input.mmd output.png
node "<skill-dir>/scripts/mermaid-export.mjs" input.mmd output.svg --theme dark --background transparent
node "<skill-dir>/scripts/mermaid-export.mjs" README.md out-dir/ --format png   # every mermaid block
```

It runs a global `mmdc` if present, otherwise mermaid-cli through `npx`, which downloads the CLI and a headless Chromium to the user's cache on first use. To use a browser that is already installed, pass `--puppeteer <file>` with `{"executablePath": "<browser>"}`. Do not turn off Chromium's own sandbox to get past a start failure, except for trusted diagrams in a disposable container. Set the theme with `--theme`, not an init directive. `--help` lists all options.

## References

- [diagram-types.md](references/diagram-types.md): read when writing a type you have not used in this task, or for flowchart shapes, edges, and layout direction. One checked example per type.
- Official docs: [syntax reference](https://mermaid.js.org/intro/syntax-reference.html), [mermaid-cli](https://github.com/mermaid-js/mermaid-cli).
