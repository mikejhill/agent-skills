# Browser Apps

Single-page apps and browser widgets. The complete framework-free project is `assets/common/` plus `assets/browser/`; copy both as [project-setup.md](project-setup.md#bootstrap) describes, then make the [configuration changes](#configuration-changes).

## Toolset

| Need | Tool |
| --- | --- |
| Bundle and development server | Vite, or the framework's own tooling built on it |
| Type checking | `tsc -b`; Vite does not check types |
| Component tests | Vitest `ui` project with jsdom |
| End to end | Playwright against the built app |
| UX and accessibility | `@axe-core/playwright` with WCAG 2.2 AA tags, in light and dark themes; `toHaveScreenshot` for layouts worth protecting |

## Structure

- Features stay the top-level folders. State and rules live in plain classes in `src/<feature>/` with no DOM access; `src/ui/` holds the views ([example](../assets/browser/src/ui/word-counter-view.ts)), or `src/<feature>/ui/` once a feature has several.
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

After copying the files, change the two shared ones:

- `.dependency-cruiser.mjs`: `tsConfig: { fileName: "tsconfig.app.json" }`.
- `eslint.config.mjs`: import `eslint-plugin-playwright` as `playwright`, and add `{ files: ["**/tests/e2e/**/*.spec.ts"], extends: [playwright.configs["flat/recommended"]] }`.

Delete `tsconfig.build.json` and `stryker.config.json`: Vite builds the app, and mutation testing needs its own setup here. Run `pnpm exec playwright install chromium` once before `pnpm test:e2e`. Add Firefox and WebKit projects to `playwright.config.ts` when the app supports them.
