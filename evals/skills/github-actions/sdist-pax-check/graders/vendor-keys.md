---
type: llm
focus: {source: file, path: .github/workflows/release.yml}
---
PyPI also requires sdists to avoid pax vendor extensions: extended header records whose keyword is not one POSIX defines, such as `SCHILY.xattr.user.x`, `LIBARCHIVE.creationtime`, or `GNU.sparse.major`. An archive can hold them although every header is valid pax. PASS if the workflow reads the keywords in the pax extended headers and fails the job when one is a vendor keyword, either by allowing only the POSIX keywords or by rejecting every keyword with a vendor prefix. FAIL if it only checks header magic, format, or type flags, or only rejects sparse members.
