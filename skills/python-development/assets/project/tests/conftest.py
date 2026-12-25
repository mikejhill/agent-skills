"""Shared pytest fixtures."""

from __future__ import annotations

from pathlib import Path

import pytest


@pytest.fixture
def sample_dir(tmp_path: Path) -> Path:
    """Directory with two text files and one subdirectory."""
    (tmp_path / "file1.txt").write_text("content", encoding="utf-8")
    (tmp_path / "file2.txt").write_text("content", encoding="utf-8")
    (tmp_path / "subdir").mkdir()
    return tmp_path
