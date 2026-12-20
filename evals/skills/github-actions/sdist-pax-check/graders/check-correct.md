---
type: llm
focus: {source: file, path: .github/workflows/release.yml}
---
The release workflow shown here fails before `publish-pypi` can run when a built sdist is not a POSIX pax (or ustar) tar archive. The check reads the archive's own tar headers (for example each header's `ustar\000` magic, or GNU long-name, long-link, or sparse members), not only the file name or `twine check`. It covers every `.tar.gz` that will be published and fails the job (non-zero exit) when one fails. Rejecting pax vendor extensions (keys outside the POSIX set) is a plus, not required. It does not switch the build backend away from uv or remove the existing build, twine check, or publish steps.
