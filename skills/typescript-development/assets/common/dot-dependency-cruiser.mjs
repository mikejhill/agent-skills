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
