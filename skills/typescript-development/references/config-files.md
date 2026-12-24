# Configuration Files

Every configuration file of a FullProject, complete. The CLI and library [templates](templates.md) pass `pnpm check` with exactly these files. Services and browser apps change only what [service.md](service.md) and [browser.md](browser.md) show.

Shown versions were verified together on 2026-12-24. `pnpm add -D -E` writes the current ones.

## package.json

```json
{
  "name": "word-stats",
  "version": "0.1.0",
  "description": "Count lines and words in text files.",
  "type": "module",
  "packageManager": "pnpm@12.30.1",
  "devEngines": {
    "packageManager": {
      "name": "pnpm",
      "version": "12.30.1",
      "onFail": "download"
    }
  },
  "engines": {
    "node": ">=24"
  },
  "files": [
    "dist"
  ],
  "bin": {
    "word-stats": "./dist/main.js"
  },
  "types": "./dist/index.d.ts",
  "exports": {
    ".": {
      "types": "./dist/index.d.ts",
      "import": "./dist/index.js"
    }
  },
  "scripts": {
    "dev": "node --watch src/main.ts",
    "clean": "node -e \"require('node:fs').rmSync('dist', { recursive: true, force: true })\"",
    "build": "pnpm run clean && tsc -p tsconfig.build.json",
    "check": "pnpm run format:check && pnpm run lint && pnpm run typecheck && pnpm run boundaries && pnpm run unused && pnpm run test && pnpm run build",
    "fix": "pnpm run lint:fix && pnpm run format",
    "verify": "pnpm run check && pnpm run test:e2e && pnpm run package:check",
    "format": "prettier --write .",
    "format:check": "prettier --check .",
    "lint": "eslint --max-warnings 0 .",
    "lint:fix": "eslint --fix .",
    "typecheck": "tsc",
    "boundaries": "depcruise src",
    "unused": "knip",
    "test": "vitest run --project unit --coverage",
    "test:e2e": "pnpm run build && vitest run --project e2e",
    "test:performance": "vitest bench --run --project \"performance*\"",
    "test:mutation": "stryker run",
    "package:check": "pnpm run build && pnpm pack --out reports/package.tgz && publint --strict reports/package.tgz && attw reports/package.tgz --profile esm-only"
  },
  "devDependencies": {
    "@arethetypeswrong/cli": "0.18.6",
    "@eslint-community/eslint-plugin-eslint-comments": "4.8.1",
    "@eslint/js": "10.0.1",
    "@stryker-mutator/core": "10.2.0",
    "@stryker-mutator/vitest-runner": "10.2.0",
    "@types/node": "24.19.5",
    "@vitest/coverage-v8": "5.1.2",
    "@vitest/eslint-plugin": "1.6.28",
    "dependency-cruiser": "18.9.1",
    "eslint": "10.17.0",
    "eslint-plugin-import-x": "4.20.4",
    "eslint-plugin-jsdoc": "65.9.2",
    "eslint-plugin-unicorn": "81.0.2",
    "fast-check": "5.0.1",
    "knip": "6.57.0",
    "prettier": "3.10.3",
    "publint": "0.3.25",
    "typescript": "6.0.3",
    "typescript-eslint": "8.76.0",
    "vitest": "5.1.2"
  }
}
```

- This package is a library with a CLI. A CLI alone drops `exports`, `types`, and `src/index.ts`, including from `knip.json`, and the `attw` step of `package:check`. A library alone drops `bin`, `dev`, `test:e2e`, and `src/main.ts`, and sets `"verify": "pnpm run check && pnpm run package:check"`.
- Services and apps: [service.md](service.md#packagejson-changes), [browser.md](browser.md#configuration-changes). Scripts without `src/`: [modes.md](modes.md#script).
- `engines` is the real supported range; widen it only with tests on each promised major.

## tsconfig.json

```json
{
  "compilerOptions": {
    "target": "ES2024",
    "lib": ["ES2024"],
    "module": "NodeNext",
    "moduleResolution": "NodeNext",
    "rewriteRelativeImportExtensions": true,
    "types": ["node"],
    "allowJs": true,
    "checkJs": true,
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
  },
  "include": [
    "src",
    "tests",
    "scripts",
    "*.config.ts",
    "*.config.mjs",
    ".dependency-cruiser.mjs"
  ]
}
```

- `strict` does not enable every useful check; keep every option above.
- `erasableSyntaxOnly` forbids enums, namespaces, and constructor parameter properties, so Node runs the source directly (`node src/main.ts`), with no development runner.
- `rewriteRelativeImportExtensions` lets source import `./models.ts` and emits `./models.js`.
- `allowJs` and `checkJs` type-check the `.mjs` tool configuration too.
- `skipLibCheck` skips third-party `.d.ts` files only.
- Never downgrade an option to make a check pass. A described `// @ts-expect-error <reason>` on one line is the only accepted suppression.

## tsconfig.build.json

```json
{
  "extends": "./tsconfig.json",
  "compilerOptions": {
    "noEmit": false,
    "rootDir": "src",
    "outDir": "dist",
    "declaration": true,
    "declarationMap": true,
    "sourceMap": true
  },
  "include": ["src"]
}
```

## eslint.config.mjs

```javascript
/** @file ESLint configuration: strict typed rules for every source, test, script, and config file. */

import js from "@eslint/js";
import comments from "@eslint-community/eslint-plugin-eslint-comments/configs";
import vitest from "@vitest/eslint-plugin";
import { defineConfig } from "eslint/config";
import { importX } from "eslint-plugin-import-x";
import jsdoc from "eslint-plugin-jsdoc";
import unicorn from "eslint-plugin-unicorn";
import tseslint from "typescript-eslint";

const EXPORT = ":matches(Program, Program > ExportNamedDeclaration)";

const CLASS_FIRST = [
  {
    selector: `${EXPORT} > FunctionDeclaration, Program > ExportDefaultDeclaration > FunctionDeclaration`,
    message: "Put behavior in a class method, not a top-level function.",
  },
  {
    selector: `${EXPORT} > VariableDeclaration > VariableDeclarator > :matches(ArrowFunctionExpression, FunctionExpression)`,
    message: "Put behavior in a class method, not a top-level function.",
  },
  {
    selector: `${EXPORT} > VariableDeclaration[kind!="const"]`,
    message: "Module state is not allowed; keep state in a class instance.",
  },
  {
    selector:
      ":matches(MethodDefinition[kind!='constructor'], PropertyDefinition)[accessibility='private']",
    message: "Use a #private member instead of the private keyword.",
  },
];

const CONTROL_FLOW =
  "Program > :matches(IfStatement, ForStatement, ForOfStatement, ForInStatement, WhileStatement, DoWhileStatement, SwitchStatement, TryStatement, BlockStatement)";

const IMPORT_TIME_CALL = {
  selector: `${EXPORT} > VariableDeclaration :matches(AwaitExpression, ImportExpression, CallExpression[callee.object.name!="Object"], NewExpression[callee.name!=/^(Map|Set)$/])`,
  message:
    "Module constants hold plain data; compute values in a class, started from the entry file.",
};

const NO_IMPORT_TIME_WORK = [
  IMPORT_TIME_CALL,
  {
    selector: `${CONTROL_FLOW}, Program > ExpressionStatement`,
    message: "Modules only declare; start work from the entry file's class.",
  },
];

const ONE_START_STATEMENT = [
  IMPORT_TIME_CALL,
  {
    selector: `${CONTROL_FLOW}, Program > ExpressionStatement ~ ExpressionStatement`,
    message:
      "An entry file ends with one statement that starts its class; move other logic into the class.",
  },
];

export default defineConfig(
  { ignores: ["**/dist/", "**/coverage/", "**/reports/", "**/.stryker-tmp/"] },
  {
    files: ["**/*.{ts,mts,cts,tsx,mjs}"],
    extends: [
      js.configs.recommended,
      tseslint.configs.strictTypeChecked,
      tseslint.configs.stylisticTypeChecked,
      comments.recommended,
    ],
    plugins: { "import-x": importX, jsdoc, unicorn },
    languageOptions: {
      parserOptions: {
        projectService: true,
        tsconfigRootDir: import.meta.dirname,
      },
    },
    linterOptions: { reportUnusedDisableDirectives: "error" },
    settings: { jsdoc: { mode: "typescript" } },
    rules: {
      // Class-first design
      "no-restricted-syntax": ["error", ...CLASS_FIRST, ...NO_IMPORT_TIME_WORK],
      "@typescript-eslint/no-extraneous-class": [
        "error",
        { allowStaticOnly: true },
      ],
      "@typescript-eslint/class-methods-use-this": [
        "error",
        {
          ignoreClassesThatImplementAnInterface: true,
          ignoreOverrideMethods: true,
        },
      ],
      "@typescript-eslint/explicit-member-accessibility": [
        "error",
        { accessibility: "no-public" },
      ],
      "@typescript-eslint/prefer-readonly": "error",

      // Correctness and API contracts
      eqeqeq: "error",
      complexity: ["error", 10],
      "max-depth": ["error", 3],
      "@typescript-eslint/max-params": ["error", { max: 4 }],
      "no-param-reassign": "error",
      "@typescript-eslint/no-shadow": "error",
      "@typescript-eslint/explicit-function-return-type": [
        "error",
        { allowExpressions: true, allowTypedFunctionExpressions: true },
      ],
      "@typescript-eslint/explicit-module-boundary-types": "error",
      "@typescript-eslint/strict-boolean-expressions": "error",
      "@typescript-eslint/switch-exhaustiveness-check": "error",
      "@typescript-eslint/no-unsafe-type-assertion": "error",
      "@typescript-eslint/naming-convention": [
        "error",
        {
          selector: "default",
          format: ["camelCase"],
          leadingUnderscore: "forbid",
        },
        {
          selector: "variable",
          modifiers: ["const"],
          format: ["camelCase", "UPPER_CASE", "PascalCase"],
        },
        {
          selector: "parameter",
          format: ["camelCase"],
          leadingUnderscore: "allow",
        },
        {
          selector: "objectLiteralProperty",
          format: ["camelCase", "UPPER_CASE"],
        },
        { selector: "typeLike", format: ["PascalCase"] },
        {
          selector: "interface",
          format: ["PascalCase"],
          custom: { regex: "^I[A-Z]", match: false },
        },
        { selector: "import", format: ["camelCase", "PascalCase"] },
        {
          selector: ["objectLiteralProperty", "typeProperty"],
          modifiers: ["requiresQuotes"],
          format: null,
        },
      ],

      // Error handling
      "@typescript-eslint/return-await": ["error", "in-try-catch"],
      "@typescript-eslint/promise-function-async": [
        "error",
        { checkMethodDeclarations: false },
      ],
      "unicorn/catch-error-name": "error",
      "unicorn/error-message": "error",
      "unicorn/no-process-exit": "error",
      "unicorn/prefer-type-error": "error",

      // Output and environment
      "no-console": "error",
      "no-restricted-properties": [
        "error",
        {
          object: "process",
          property: "env",
          message: "Read the environment in src/main.ts and inject settings.",
        },
      ],
      "no-restricted-imports": [
        "error",
        {
          paths: [
            {
              name: "node:child_process",
              importNames: ["exec", "execSync"],
              message: "Use execFile or spawn with an argument array.",
            },
          ],
        },
      ],

      // Imports and files
      "@typescript-eslint/consistent-type-imports": "error",
      "@typescript-eslint/consistent-type-exports": "error",
      "import-x/first": "error",
      "import-x/newline-after-import": "error",
      "import-x/no-default-export": "error",
      "import-x/no-duplicates": "error",
      "import-x/no-mutable-exports": "error",
      "import-x/order": [
        "error",
        {
          groups: ["builtin", "external", ["parent", "sibling", "index"]],
          "newlines-between": "always",
          alphabetize: { order: "asc", caseInsensitive: true },
        },
      ],
      "unicorn/filename-case": ["error", { case: "kebabCase" }],
      "unicorn/prefer-node-protocol": "error",

      // Documentation and suppressions
      "@eslint-community/eslint-comments/require-description": "error",
      "jsdoc/require-file-overview": "error",
      "jsdoc/require-jsdoc": [
        "error",
        {
          publicOnly: false,
          checkConstructors: false,
          require: {
            ClassDeclaration: true,
            FunctionDeclaration: true,
            MethodDefinition: true,
          },
          contexts: [
            "TSInterfaceDeclaration",
            "TSTypeAliasDeclaration",
            "TSMethodSignature",
          ],
        },
      ],
      "jsdoc/require-description": "error",
      "jsdoc/informative-docs": "error",
      "jsdoc/check-param-names": "error",
      "jsdoc/check-tag-names": "error",
      "jsdoc/no-types": "error",
      "jsdoc/empty-tags": "error",
      "jsdoc/no-blank-block-descriptions": "error",
    },
  },
  {
    // Entry files: one statement starts one class
    files: ["**/src/main.ts", "**/scripts/**/*.{ts,mts}"],
    rules: {
      "no-restricted-syntax": ["error", ...CLASS_FIRST, ...ONE_START_STATEMENT],
      "no-restricted-properties": "off",
    },
  },
  {
    // Tools load these files through their default export
    files: ["**/*.config.{ts,mjs}", "**/.dependency-cruiser.mjs"],
    rules: {
      "import-x/no-default-export": "off",
      "@typescript-eslint/naming-convention": "off",
    },
  },
  {
    // Suites register at the top level
    files: ["**/tests/**/*.{ts,tsx}"],
    rules: { "no-restricted-syntax": ["error", ...CLASS_FIRST] },
  },
  {
    files: ["**/tests/**/*.{test,bench}.{ts,tsx}"],
    extends: [vitest.configs.recommended],
    rules: {
      "vitest/consistent-test-it": ["error", { fn: "it" }],
      "vitest/no-conditional-in-test": "error",
      "vitest/no-disabled-tests": "error",
      "vitest/no-focused-tests": "error",
      "vitest/prefer-strict-equal": "error",
      "vitest/require-top-level-describe": "error",
    },
  },
);
```

| Rule group | Enforces |
| --- | --- |
| `CLASS_FIRST` | No top-level functions, function-valued constants, or module-level `let`; `#private` over `private` |
| `NO_IMPORT_TIME_WORK`, `ONE_START_STATEMENT` | Modules only declare; module constants hold plain data, with no calls; an entry file has one start statement. Static field initializers also run at import and are not checked: keep them to constants and schemas |
| `class-methods-use-this` | A method that ignores its instance is `static`, unless its class implements an interface |
| `strictTypeChecked`, `no-unsafe-type-assertion`, `strict-boolean-expressions` | No `any` flows, floating promises, unchecked casts, or truthiness checks on nullable strings and numbers |
| `complexity`, `max-depth`, `max-params` | Small methods; an options object beyond 4 parameters |
| Error handling | Causes preserved, only `Error` objects thrown, promises awaited inside `try`, no `process.exit` |
| Output and environment | No `console`; `process.env` only in entry files; no shell strings |
| `import-x/*`, `unicorn/filename-case` | Import order, named exports only, `node:` prefix, kebab-case files |
| `jsdoc/*` | A purpose comment per file; an informative comment on every class, method, interface, and type alias |
| `eslint-comments`, `reportUnusedDisableDirectives` | Every suppression names one rule and a reason, and is still needed |
| `vitest/*` | No focused, skipped, or conditional tests; strict equality |

The rules cover source, tests, scripts, and configuration files; do not add ignores for hand-written code. Turn off a rule that genuinely does not fit for that rule only, with a comment giving the reason. Per line, use `// eslint-disable-next-line <rule> -- <reason>`. typescript-eslint can change the strict sets in minor releases, so read its release notes when upgrading.

## vitest.config.ts

```typescript
/** @file Vitest configuration: suites, isolation, and the coverage floor. */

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
          include: ["tests/**/*.test.ts"],
          exclude: ["tests/{e2e,integration,performance}/**"],
        },
      },
      {
        extends: true,
        test: { name: "e2e", include: ["tests/e2e/**/*.test.ts"] },
      },
      {
        extends: true,
        test: {
          name: "performance",
          benchmark: { include: ["tests/performance/**/*.bench.ts"] },
        },
      },
    ],
    coverage: {
      provider: "v8",
      include: ["src/**/*.ts"],
      exclude: ["src/main.ts"],
      reporter: ["text", "lcov"],
      thresholds: { lines: 90, branches: 90, functions: 90, statements: 90 },
    },
  },
});
```

`src/main.ts` is the only coverage exclusion: it only wires objects, and the end-to-end suite runs it. Add an `integration` project, like `e2e`, when tests need containers.

## tests/setup.ts

Every target needs it: `vitest.config.ts` loads it to restore real timers, which no Vitest option does.

```typescript
/** @file Per-test cleanup that Vitest options do not cover. */

import { afterEach, vi } from "vitest";

afterEach(() => {
  vi.useRealTimers();
});
```

## .dependency-cruiser.mjs

```javascript
/** @file Architecture rules: features are independent slices, and each feature's core depends on nothing outside it. */

/** @type {import("dependency-cruiser").IConfiguration} */
export default {
  forbidden: [
    {
      name: "no-circular",
      severity: "error",
      from: {},
      to: { circular: true },
    },
    {
      name: "core-is-independent",
      comment:
        "A feature's core (domain and use cases) imports only its own core and shared code.",
      severity: "error",
      from: { path: "^src/([^/]+)/core/" },
      to: { path: "^src/", pathNot: "^src/$1/core/|^src/shared/" },
    },
    {
      name: "core-has-no-io",
      comment:
        "A feature's core uses only Node built-ins without I/O; everything else goes through a port.",
      severity: "error",
      from: { path: "^src/([^/]+)/core/" },
      to: {
        dependencyTypes: ["core"],
        pathNot: "^(node:)?(assert|buffer|events|path|url|util)(/|$)",
      },
    },
    {
      name: "features-through-public-surface",
      comment:
        "Code in one folder imports another feature only through that feature's index.ts, never its internals.",
      severity: "error",
      from: { path: "^src/([^/]+)/" },
      to: {
        path: "^src/[^/]+/.+",
        pathNot: "^src/$1/|^src/shared/|^src/[^/]+/index\\.ts$",
      },
    },
    {
      name: "entry-points-through-public-surface",
      comment:
        "main.ts and index.ts import features only through their index.ts; delivery shells and shared/ are open to them.",
      severity: "error",
      from: { path: "^src/[^/]+\\.ts$" },
      to: {
        path: "^src/[^/]+/.+",
        pathNot: "^src/(cli|api|worker|ui|shared)/|^src/[^/]+/index\\.ts$",
      },
    },
    {
      name: "adapters-are-isolated",
      comment:
        "An adapter never imports another adapter or the delivery shell.",
      severity: "error",
      from: { path: "^src/([^/]+)/adapters/([^/]+)" },
      to: {
        path: "^src/[^/]+/adapters/|^src/(cli|api|worker|ui)/",
        pathNot: "^src/$1/adapters/$2(/|$)",
      },
    },
    {
      name: "shared-is-a-leaf",
      comment:
        "Shared code imports no feature, delivery, or composition-root code.",
      severity: "error",
      from: { path: "^src/shared/" },
      to: { path: "^src/", pathNot: "^src/shared/" },
    },
    {
      name: "no-dev-deps-in-src",
      severity: "error",
      from: { path: "^src/" },
      to: { dependencyTypes: ["npm-dev"], dependencyTypesNot: ["type-only"] },
    },
    {
      name: "no-undeclared-deps",
      severity: "error",
      from: {},
      to: {
        dependencyTypes: [
          "unknown",
          "undetermined",
          "npm-no-pkg",
          "npm-unknown",
        ],
      },
    },
  ],
  options: {
    doNotFollow: { path: "node_modules" },
    tsPreCompilationDeps: true,
    tsConfig: { fileName: "tsconfig.json" },
    enhancedResolveOptions: {
      exportsFields: ["exports"],
      conditionNames: ["import", "require", "node", "default"],
    },
  },
};
```

The rules match any number of features, so a new feature folder needs no change. `cli/`, `api/`, `worker/`, and `ui/` are the delivery shells; add yours to both patterns if it has another name. For the flat stage, replace the feature rules with one that keeps the domain files from importing the adapter and shell files.

## knip.json

Reports unused files, exports, and dependencies. Entry points it can derive from `package.json` scripts and `bin` are not listed.

```json
{
  "$schema": "./node_modules/knip/schema.json",
  "entry": ["src/index.ts", "scripts/*.ts"],
  "project": ["src/**/*.ts", "tests/**/*.ts", "scripts/**/*.ts"]
}
```

## stryker.config.json

```json
{
  "$schema": "./node_modules/@stryker-mutator/core/schema/stryker-schema.json",
  "plugins": ["@stryker-mutator/vitest-runner"],
  "testRunner": "vitest",
  "mutate": ["src/**/*.{ts,tsx}", "!src/main.ts", "!src/index.ts"],
  "reporters": ["clear-text", "html", "json"],
  "thresholds": {
    "high": 90,
    "low": 80,
    "break": null
  },
  "incremental": true
}
```

`plugins` must name the runner: pnpm's strict `node_modules` hides it from Stryker's plugin discovery.

## .prettierignore

```text
dist/
coverage/
pnpm-lock.yaml
```

Use Prettier's defaults, and add no `.prettierrc`. Prettier also skips everything in `.gitignore`.

## .gitattributes

Keeps LF endings on Windows, where `prettier --check` otherwise fails on a CRLF checkout.

```text
* text=auto eol=lf
```

## .editorconfig

```text
root = true

[*]
charset = utf-8
end_of_line = lf
indent_size = 2
indent_style = space
insert_final_newline = true
trim_trailing_whitespace = true
```

## .gitignore

The patterns these tools need. Follow any standards the user has for the structure of `.gitignore` files.

```text
node_modules/
dist/
coverage/
reports/
.stryker-tmp/
*.tsbuildinfo
.env
.env.*
!.env.example
```

## pnpm-workspace.yaml

Needed only for several packages ([profiles.md](profiles.md#workspaces)) or when a dependency has a build script. pnpm does not run those by default and pnpm 12 fails the install until each is reviewed: `false` when the package works without it, `true` only for a justified native build.

```yaml
allowBuilds:
  <package>: false
```
