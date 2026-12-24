# Browser Apps

Single-page apps and browser widgets. Start from the [configuration files](config-files.md), then apply this page. Every file here passes `pnpm verify` in a framework-free app.

## Toolset

| Need | Tool |
| --- | --- |
| Bundle and development server | Vite, or the framework's own tooling built on it |
| Type checking | `tsc -b`; Vite does not check types |
| Component tests | Vitest `ui` project with jsdom |
| End to end | Playwright against the built app |
| UX and accessibility | `@axe-core/playwright` with WCAG 2.2 AA tags, in light and dark themes; `toHaveScreenshot` for layouts worth protecting |

```bash
pnpm add -D -E vite jsdom @playwright/test @axe-core/playwright eslint-plugin-playwright
pnpm exec playwright install chromium
```

## Structure

- Features stay the top-level folders. State and rules live in plain classes in `src/<feature>/` with no DOM access; `src/ui/` holds the views, or `src/<feature>/ui/` once a feature has several.
- `src/main.ts` builds the object graph and mounts the app.
- API clients and storage are adapters behind ports, decoded with Zod.

## Framework Components

React, Vue, and Svelte components follow the framework: React needs function components and hooks. That is the only place functions replace classes. Keep components thin and put state transitions, rules, and I/O in injected classes. Relax the rules only for component files, and add the framework's ESLint plugin (here `pnpm add -D -E eslint-plugin-react-hooks`, plus `"jsx": "react-jsx"` in `tsconfig.app.json`):

```javascript
{
  // React requires function components and hooks
  files: ["src/**/ui/**/*.tsx"],
  extends: [reactHooks.configs.flat.recommended],
  rules: {
    "no-restricted-syntax": ["error", ...NO_IMPORT_TIME_WORK],
    "unicorn/filename-case": [
      "error",
      { case: "pascalCase", checkDirectories: false },
    ],
    "@typescript-eslint/naming-convention": "off",
  },
},
```

## Configuration Changes

- `package.json`: drop `bin`, `exports`, `types`, `files`, `clean`, `test:performance`, and `package:check`, and set `"private": true`. Scripts that differ:

```json
{
  "dev": "vite",
  "build": "vite build",
  "preview": "vite preview",
  "typecheck": "tsc -b",
  "test": "vitest run --coverage",
  "test:e2e": "pnpm run build && playwright test",
  "verify": "pnpm run check && pnpm run test:e2e"
}
```

- `.dependency-cruiser.mjs`: `tsConfig: { fileName: "tsconfig.app.json" }`.
- `eslint.config.mjs`: import `eslint-plugin-playwright` as `playwright`, and add `{ files: ["**/tests/e2e/**/*.spec.ts"], extends: [playwright.configs["flat/recommended"]] }`.
- No `knip.json` and no `tsconfig.build.json`. `tsconfig.json` is replaced by the four files below, so browser code cannot use Node types and the reverse.

## tsconfig.json

```json
{
  "files": [],
  "references": [
    {
      "path": "./tsconfig.app.json"
    },
    {
      "path": "./tsconfig.node.json"
    }
  ]
}
```

## tsconfig.base.json

```json
{
  "compilerOptions": {
    "strict": true,
    "noUncheckedIndexedAccess": true,
    "exactOptionalPropertyTypes": true,
    "noImplicitOverride": true,
    "noImplicitReturns": true,
    "noFallthroughCasesInSwitch": true,
    "noPropertyAccessFromIndexSignature": true,
    "noUnusedLocals": true,
    "noUnusedParameters": true,
    "allowUnreachableCode": false,
    "allowUnusedLabels": false,
    "noUncheckedSideEffectImports": true,
    "erasableSyntaxOnly": true,
    "verbatimModuleSyntax": true,
    "isolatedModules": true,
    "forceConsistentCasingInFileNames": true,
    "skipLibCheck": true,
    "noEmit": true
  }
}
```

## tsconfig.app.json

```json
{
  "extends": "./tsconfig.base.json",
  "compilerOptions": {
    "target": "ES2024",
    "lib": ["ES2024", "DOM", "DOM.Iterable"],
    "module": "ESNext",
    "moduleResolution": "Bundler",
    "allowImportingTsExtensions": true,
    "types": ["vite/client"],
    "tsBuildInfoFile": "node_modules/.cache/tsconfig.app.tsbuildinfo"
  },
  "include": ["src", "tests/ui", "tests/word-count", "tests/setup.ts"]
}
```

List each feature's test folder in `include`.

## tsconfig.node.json

```json
{
  "extends": "./tsconfig.base.json",
  "compilerOptions": {
    "target": "ES2024",
    "lib": ["ES2024"],
    "module": "NodeNext",
    "moduleResolution": "NodeNext",
    "allowImportingTsExtensions": true,
    "allowJs": true,
    "checkJs": true,
    "types": ["node"],
    "tsBuildInfoFile": "node_modules/.cache/tsconfig.node.tsbuildinfo"
  },
  "include": [
    "*.config.ts",
    "*.config.mjs",
    ".dependency-cruiser.mjs",
    "tests/e2e",
    "scripts"
  ]
}
```

## vite.config.ts

```typescript
/** @file Vite configuration for the browser bundle. */

import { defineConfig } from "vite";

export default defineConfig({
  build: { sourcemap: true, target: "baseline-widely-available" },
});
```

## vitest.config.ts

```typescript
/** @file Vitest configuration: isolation and the coverage floor. */

import { defineConfig } from "vitest/config";

export default defineConfig({
  test: {
    setupFiles: ["tests/setup.ts"],
    restoreMocks: true,
    unstubEnvs: true,
    unstubGlobals: true,
    sequence: { shuffle: true },
    projects: [
      {
        extends: true,
        test: {
          name: "unit",
          include: ["tests/**/*.test.{ts,tsx}"],
          exclude: ["tests/ui/**"],
        },
      },
      {
        extends: true,
        test: {
          name: "ui",
          include: ["tests/ui/**/*.test.{ts,tsx}"],
          environment: "jsdom",
        },
      },
    ],
    coverage: {
      provider: "v8",
      include: ["src/**/*.{ts,tsx}"],
      exclude: ["src/main.ts"],
      reporter: ["text", "lcov"],
      thresholds: { lines: 90, branches: 90, functions: 90, statements: 90 },
    },
  },
});
```

## playwright.config.ts

```typescript
/** @file Playwright configuration: end-to-end and UX tests of the built app. */

import { defineConfig, devices } from "@playwright/test";

export default defineConfig({
  testDir: "tests/e2e",
  testMatch: "**/*.spec.ts",
  forbidOnly: true,
  fullyParallel: true,
  reporter: [
    ["list"],
    ["html", { open: "never", outputFolder: "reports/e2e" }],
  ],
  outputDir: "reports/e2e-artifacts",
  use: { baseURL: "http://127.0.0.1:4173", trace: "retain-on-failure" },
  projects: [
    {
      name: "chromium-light",
      use: { ...devices["Desktop Chrome"], colorScheme: "light" },
    },
    {
      name: "chromium-dark",
      use: { ...devices["Desktop Chrome"], colorScheme: "dark" },
    },
  ],
  webServer: {
    command: "pnpm run preview --host 127.0.0.1 --port 4173 --strictPort",
    url: "http://127.0.0.1:4173",
  },
});
```

Add Firefox and WebKit projects when the app supports them.

## index.html

```html
<!doctype html>
<html lang="en">
  <head>
    <meta charset="utf-8" />
    <meta name="viewport" content="width=device-width, initial-scale=1" />
    <meta name="color-scheme" content="light dark" />
    <title>Word Counter</title>
    <script type="module" src="/src/main.ts"></script>
  </head>
  <body>
    <main id="app"></main>
  </body>
</html>
```

## src/main.ts

```typescript
/** @file Composition root: build the app and mount it on the page. */

import { WordCounterView } from "./ui/word-counter-view.ts";
import { WordCounter } from "./word-count/index.ts";

/** Builds the object graph and mounts the view. */
class Main {
  /** Start the app; a missing mount point is a programming error. */
  static run(page: Document): void {
    const container = page.querySelector("#app");
    if (container === null) {
      throw new Error("Page has no #app element");
    }
    new WordCounterView(new WordCounter()).mount(container);
  }
}

Main.run(document);
```

## src/word-count/word-counter.ts

```typescript
/** @file Count words in free text. */

/** Keeps the current text and its word count. */
export class WordCounter {
  #text = "";

  /** Replace the text to count. */
  update(text: string): void {
    this.#text = text;
  }

  /** Number of whitespace-separated words in the current text. */
  get count(): number {
    return this.#text.split(/\s+/u).filter((word) => word !== "").length;
  }
}
```

## src/word-count/index.ts

```typescript
/** @file Public surface of the word-count feature. */

export { WordCounter } from "./word-counter.ts";
```

## src/ui/word-counter-view.ts

```typescript
/** @file View that connects the word counter to the page. */

import type { WordCounter } from "../word-count/index.ts";

/** Renders the input and live count into a container. */
export class WordCounterView {
  readonly #counter: WordCounter;
  readonly #input = document.createElement("textarea");
  readonly #output = document.createElement("output");

  constructor(counter: WordCounter) {
    this.#counter = counter;
  }

  /** Attach the view to a container and start listening. */
  mount(container: Element): void {
    const heading = document.createElement("h1");
    heading.textContent = "Word Counter";
    const label = document.createElement("label");
    label.textContent = "Text";
    this.#input.id = "text";
    label.htmlFor = this.#input.id;
    this.#input.addEventListener("input", () => {
      this.#counter.update(this.#input.value);
      this.#render();
    });

    container.replaceChildren(heading, label, this.#input, this.#output);
    this.#render();
  }

  /** Show the current count. */
  #render(): void {
    this.#output.textContent = `Words: ${String(this.#counter.count)}`;
  }
}
```

## tests/word-count/word-counter.test.ts

```typescript
/** @file Tests for WordCounter. */

import { describe, expect, it } from "vitest";

import { WordCounter } from "../../src/word-count/index.ts";

describe("WordCounter.count", () => {
  it.each([
    { text: "", count: 0 },
    { text: "one", count: 1 },
    { text: " one\n two ", count: 2 },
  ])("is $count for $text", ({ text, count }) => {
    const counter = new WordCounter();

    counter.update(text);

    expect(counter.count, "word count").toBe(count);
  });
});
```

## tests/ui/word-counter-view.test.ts

```typescript
/** @file Tests for WordCounterView in a simulated DOM. */

import { describe, expect, it } from "vitest";

import { WordCounterView } from "../../src/ui/word-counter-view.ts";
import { WordCounter } from "../../src/word-count/index.ts";

/** A mounted view that is driven the way a user would. */
class ViewHarness {
  readonly #container = document.createElement("div");

  constructor() {
    new WordCounterView(new WordCounter()).mount(this.#container);
  }

  /** Text of the live count. */
  get count(): string | null | undefined {
    return this.#container.querySelector("output")?.textContent;
  }

  /** Replace the input's text as typing does. */
  type(text: string): void {
    const input = this.#container.querySelector("textarea");
    if (input === null) {
      throw new Error("View has no text input");
    }
    input.value = text;
    input.dispatchEvent(new Event("input"));
  }
}

describe("WordCounterView", () => {
  it("updates the count while the user types", () => {
    const view = new ViewHarness();

    view.type("a b");

    expect(view.count, "count").toBe("Words: 2");
  });
});
```

## tests/e2e/word-counter.spec.ts

```typescript
/** @file End-to-end and accessibility tests of the built app in each theme. */

import { AxeBuilder } from "@axe-core/playwright";
import { expect, test } from "@playwright/test";

test.describe("Word Counter", () => {
  test("counts words as the user types", async ({ page }) => {
    await page.goto("/");

    await page.getByLabel("Text").fill("one two three");

    await expect(page.getByText("Words: 3")).toBeVisible();
  });

  test("has no WCAG A or AA violations", async ({ page }) => {
    await page.goto("/");

    const results = await new AxeBuilder({ page })
      .withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"])
      .analyze();

    expect(results.violations, "axe violations").toStrictEqual([]);
  });
});
```
