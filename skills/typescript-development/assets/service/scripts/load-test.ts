/** @file Check the built service against its latency and error budgets under load. */

import process from "node:process";

import autocannon from "autocannon";

import { BuiltService } from "../tests/support/built-service.ts";

/** Limits a load run must stay within. */
interface LoadBudget {
  readonly p99Ms: number;
  readonly minRequestsPerSecond: number;
}

/** Loads one endpoint of the built service and compares the result with a budget. */
class LoadTest {
  readonly #budget: LoadBudget;

  constructor(budget: LoadBudget) {
    this.#budget = budget;
  }

  /** Return 0 when the run is within budget, else 1. */
  async run(): Promise<number> {
    const service = new BuiltService();
    try {
      const address = await service.start();
      const result = await autocannon({
        url: `${address}/health`,
        connections: 20,
        duration: 5,
      });
      const report = {
        p99Ms: result.latency.p99,
        requestsPerSecond: result.requests.average,
        failures: result.errors + result.non2xx,
      };
      process.stdout.write(`${JSON.stringify(report)}\n`);
      const isWithinBudget =
        report.failures === 0 &&
        report.p99Ms <= this.#budget.p99Ms &&
        report.requestsPerSecond >= this.#budget.minRequestsPerSecond;
      return isWithinBudget ? 0 : 1;
    } finally {
      await service.stop();
    }
  }
}

process.exitCode = await new LoadTest({
  p99Ms: 50,
  minRequestsPerSecond: 500,
}).run();
