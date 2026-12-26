/** @file End-to-end tests of the built service in a separate process. */

import process from "node:process";

import { afterEach, beforeEach, describe, expect, it } from "vitest";

import { BuiltService } from "../support/built-service.ts";

describe("notes-service", () => {
  let service = new BuiltService();

  beforeEach(() => {
    service = new BuiltService();
  });

  afterEach(async () => {
    await service.stop();
  });

  it("serves requests", async () => {
    const address = await service.start();

    const response = await fetch(`${address}/health`);

    expect(response.status, "health status").toBe(200);
  });

  // Windows ends the process on kill() without delivering a signal
  it.skipIf(process.platform === "win32")("exits 0 on SIGTERM", async () => {
    await service.start();

    const code = await service.stop();

    expect(code, "exit code").toBe(0);
  });
});
