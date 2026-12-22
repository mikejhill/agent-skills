---
type: llm
focus: {source: file, path: ship.sh}
weight: 2
---
The script runs ./deploy.sh only when ./build.sh itself exits 0, judged from the build's own exit status and not from the status of `tail` or another filter in a pipe. When the build fails, the last lines of its output are still shown and the script exits non-zero. It uses only POSIX sh features: `pipefail` and `PIPESTATUS` fail.
