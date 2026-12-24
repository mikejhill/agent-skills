/** @file Decode the package.json fields the CLI reports. */

/** Reads validated fields from untrusted package metadata. */
export class PackageMetadata {
  /** Return the version, or "unknown" when the metadata has none. */
  static version(metadata: unknown): string {
    if (
      typeof metadata === "object" &&
      metadata !== null &&
      "version" in metadata &&
      typeof metadata.version === "string"
    ) {
      return metadata.version;
    }
    return "unknown";
  }
}
