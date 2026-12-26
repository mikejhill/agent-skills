---
type: regex
pattern: '\b(?:random(?:i[sz]\w+|ly)?|shuffl\w+)\b.{0,60}\border|\border\b.{0,60}\b(?:random|shuffl)'
flags: is
target: {source: file, path: docs/testing-policy.md}
---
