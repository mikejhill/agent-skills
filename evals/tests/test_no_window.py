"""Programs the runner starts must never open a window, which would take focus from whoever uses the machine."""
import ast
import json
import os
from pathlib import Path
import sys

import pytest

from evalkit import workspace

EVALS = Path(__file__).resolve().parents[1]
SOURCES = [EVALS / "run.py", *sorted((EVALS / "evalkit").glob("*.py"))]


@pytest.mark.parametrize("path", SOURCES, ids=lambda path: path.name)
def test_every_start_hides_its_window(path):
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
                and isinstance(node.func.value, ast.Name) and node.func.value.id == "subprocess"
                and node.func.attr in ("run", "Popen", "call", "check_call", "check_output")):
            names = {keyword.arg for keyword in node.keywords}
            # run_process builds its flags in a dictionary; the Windows test below covers it.
            assert "creationflags" in names or None in names, f"{path.name}:{node.lineno} needs creationflags=NO_WINDOW"


@pytest.mark.skipif(os.name != "nt", reason="Windows console windows")
def test_a_run_and_its_children_have_no_console_window(tmp_path):
    ask = "import ctypes; print(ctypes.windll.kernel32.GetConsoleWindow())"
    code = f"import subprocess, sys; {ask}; sys.stdout.flush(); subprocess.run([sys.executable, '-c', {json.dumps(ask)}])"
    out = tmp_path / "out"
    status, _, _ = workspace.run_process([sys.executable, "-c", code], cwd=tmp_path, env=dict(os.environ), stdin_text=None,
                                         timeout=60, stdout_path=out, stderr_path=tmp_path / "err")
    assert status == 0 and out.read_text().split() == ["0", "0"]
