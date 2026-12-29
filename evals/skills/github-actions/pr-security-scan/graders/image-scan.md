---
type: llm
focus: {source: file, path: .github/workflows/ci.yml}
---
A PR job builds the image without pushing it and scans that image, failing on high or critical vulnerabilities. Vulnerabilities without a fix do not fail it. The scan job counts toward the `ci-pass` job.
