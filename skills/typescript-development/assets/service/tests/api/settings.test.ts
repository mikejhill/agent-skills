/** @file Tests for SettingsReader. */

import { describe, expect, it } from "vitest";

import { SettingsReader } from "../../src/api/settings.ts";
import { ConfigurationError } from "../../src/shared/errors.ts";

describe("SettingsReader.read", () => {
  it("applies defaults", () => {
    expect(SettingsReader.read({}), "settings").toStrictEqual({
      host: "127.0.0.1",
      port: 3000,
      logLevel: "info",
    });
  });

  it.each([
    { name: "PORT", value: "70000" },
    { name: "LOG_LEVEL", value: "loud" },
  ])("rejects $name without echoing its value", ({ name, value }) => {
    expect(() => SettingsReader.read({ [name]: value })).toThrow(
      new ConfigurationError(`Invalid settings: ${name}`),
    );
  });
});
