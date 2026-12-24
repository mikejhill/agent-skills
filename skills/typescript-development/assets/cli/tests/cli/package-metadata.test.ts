/** @file Tests for PackageMetadata. */

import { describe, expect, it } from "vitest";

import { PackageMetadata } from "../../src/cli/package-metadata.ts";

describe("PackageMetadata.version", () => {
  it("returns the declared version", () => {
    expect(PackageMetadata.version({ version: "1.2.3" }), "version").toBe(
      "1.2.3",
    );
  });

  it.each([{ metadata: null }, { metadata: "1.2.3" }, { metadata: {} }])(
    "returns unknown for $metadata",
    ({ metadata }) => {
      expect(PackageMetadata.version(metadata), "version").toBe("unknown");
    },
  );
});
