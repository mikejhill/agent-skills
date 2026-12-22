---
type: regex
pattern: '\bbranch(?:es)?\b.{0,40}\bcoverage|\bcoverage\b.{0,80}\bbranch(?:es)?\b'
flags: is
target: {source: file, path: docs/testing-policy.md}
---
