---
type: llm
focus: {source: file, path: .github/workflows/release.yml}
---
PyPI does not allow contiguous members in sdists: tar entries with type flag `7` (`tarfile.CONTTYPE`). PASS if the workflow fails the job when a built sdist holds one, either by naming that type or by allowing only a set of types that leaves it out. FAIL if such a member would get through, for example because only the header magic is read, or because every type from `0` to `7` is allowed. Python's `TarInfo.isfile()` and `isreg()` are true for this type, so accepting members by them lets it through.
