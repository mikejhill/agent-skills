/** @file Performance budgets for StatsService. */

import { describe, expect, it } from "vitest";

import { StatsService, type TextSource } from "../../src/stats/index.ts";

/** Serves one large text from memory, so only the use case is measured. */
class LargeTextSource implements TextSource {
  readonly #text = "lorem ipsum dolor\n".repeat(10_000);

  /** Return the same text for every name. */
  read(): Promise<string> {
    return Promise.resolve(this.#text);
  }
}

describe("StatsService.measure", () => {
  it("handles 10,000 lines within the budget", async ({ bench }) => {
    const service = new StatsService(new LargeTextSource());

    const result = await bench("measure 10,000 lines", async () => {
      await service.measure("input");
    }).run();

    expect(result.latency.p99, "p99 latency in ms").toBeLessThan(50);
  });
});
