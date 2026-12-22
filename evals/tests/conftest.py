import sys
from pathlib import Path

EVALS = Path(__file__).resolve().parents[1]
if str(EVALS) not in sys.path:
    sys.path.insert(0, str(EVALS))

import os  # noqa: E402

import pytest  # noqa: E402


@pytest.fixture(autouse=True)
def private_work_root(tmp_path_factory, monkeypatch):
    """Every test gets its own scratch root: the runner's startup sweep must never touch the
    developer's real eval folders."""
    root = tmp_path_factory.mktemp("work-root")
    if os.name != "nt":
        root.chmod(0o700)
    monkeypatch.setenv("EVALS_WORK_ROOT", str(root))
    monkeypatch.setattr("evalkit.workspace.MIN_FREE_BYTES", 0)  # fake runs need no disk space
    monkeypatch.setattr("evalkit.workspace.provide_actionlint", lambda: None)  # no downloads in tests
    return root
