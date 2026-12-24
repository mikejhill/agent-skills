/** @file Per-test cleanup that Vitest options do not cover. */

import { afterEach, vi } from "vitest";

afterEach(() => {
  vi.useRealTimers();
});
