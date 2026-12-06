---
type: regex
pattern: 'token:\s*\$\{\{\s*steps\.[\w-]+\.outputs\.token'
target: {source: file, path: .github/workflows/release.yml}
---
