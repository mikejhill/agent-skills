/** @file Vite configuration for the browser bundle. */

import { defineConfig } from "vite";

export default defineConfig({
  build: { sourcemap: true, target: "baseline-widely-available" },
});
