"""Tests for assets/check.py with stand-ins for the tools."""
import importlib.util
from pathlib import Path
from types import SimpleNamespace

import pytest

SCRIPT = Path(__file__).resolve().parent.parent / "assets" / "check.py"


@pytest.fixture
def check(tmp_path, monkeypatch):
    """The script, installed in an empty repository, with recorded commands that all pass."""
    spec = importlib.util.spec_from_file_location("tf_check", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    monkeypatch.setattr(module, "ROOT", tmp_path)
    monkeypatch.setattr(module, "CACHE", tmp_path / ".terraform" / "check")
    monkeypatch.setattr(module, "tool", lambda name: name)
    monkeypatch.setattr(module, "terraform", lambda: "terraform")
    monkeypatch.delenv("TF_PLUGIN_CACHE_DIR", raising=False)
    module.calls, module.committed = [], set()

    def run(*command, cwd=tmp_path, capture=False, **env):
        module.calls.append(SimpleNamespace(command=command, cwd=Path(cwd), env=env))
        if "init" in command:
            (Path(cwd) / ".terraform.lock.hcl").write_text("from init")
        elif {"validate", "test"} & set(command) and not (Path(cwd) / ".terraform.lock.hcl").exists():
            return SimpleNamespace(returncode=1, stdout="Error: Missing required provider")
        return SimpleNamespace(returncode=0, stdout="Success! 2 passed, 0 failed.")

    monkeypatch.setattr(module, "run", run)
    monkeypatch.setattr(module, "git", lambda *args: SimpleNamespace(returncode=int(args[-1] not in module.committed)))
    return module


def write(root, name, text=""):
    path = root / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


def test_folders_skip_hidden_ones(check, tmp_path):
    write(tmp_path, "modules/a/main.tf")
    write(tmp_path, "live/.terraform/modules/b/main.tf")
    assert check.folders() == [tmp_path / "modules" / "a"]


def test_validate_leaves_no_trace_in_a_module(check, tmp_path):
    write(tmp_path, "modules/a/main.tf")
    assert check.check_validate()
    init = check.calls[0]
    assert "-backend=false" in init.command and "-lockfile=readonly" not in init.command
    assert Path(init.env["TF_DATA_DIR"]).is_relative_to(tmp_path / ".terraform")
    assert not (tmp_path / "modules/a/.terraform.lock.hcl").exists()


def test_validate_reads_a_committed_lock_file_only(check, tmp_path):
    write(tmp_path, "live/main.tf")
    check.committed.add(write(tmp_path, "live/.terraform.lock.hcl", "kept"))
    assert check.check_validate()
    assert "-lockfile=readonly" in check.calls[0].command


def test_an_uncommitted_lock_file_is_restored(check, tmp_path):
    write(tmp_path, "examples/x/main.tf")
    lock = write(tmp_path, "examples/x/.terraform.lock.hcl", "mine")
    check.check_validate()
    assert lock.read_text() == "mine"


def test_lock_is_required_only_with_a_backend(check, tmp_path):
    write(tmp_path, "modules/a/main.tf", "# backend \"s3\" {}\n")
    assert check.check_lock() is None
    write(tmp_path, "live/main.tf", "terraform {\n  backend \"s3\" {}\n}\n")
    assert not check.check_lock()
    check.committed.add(tmp_path / "live" / ".terraform.lock.hcl")
    assert check.check_lock()


def test_only_unit_tests_run(check, tmp_path):
    write(tmp_path, "modules/a/main.tf")
    write(tmp_path, "modules/a/tests/unit.tftest.hcl")
    write(tmp_path, "modules/a/tests/integration.tftest.hcl")
    assert check.check_test()
    command = check.calls[-1].command
    assert [c for c in command if c.startswith("-filter")] == [f"-filter={Path('tests', 'unit.tftest.hcl')}"]


def test_a_shared_module_needs_unit_tests(check, tmp_path):
    write(tmp_path, ".tflint.hcl", 'plugin "best-practices" {\n  shared_modules = ["modules/*"]\n}\n')
    write(tmp_path, "modules/a/main.tf")
    write(tmp_path, "live/main.tf")
    assert check.check_test() is False
    write(tmp_path, "modules/a/tests/unit.tftest.hcl")
    assert check.check_test()


def test_a_module_with_provider_aliases_is_validated_by_its_example(check, tmp_path):
    write(tmp_path, "modules/a/main.tf", "configuration_aliases = [aws.peer]\n")
    assert check.check_validate() is False
    write(tmp_path, "modules/a/examples/complete/main.tf")
    assert check.check_validate()
    assert {call.cwd.name for call in check.calls} == {"complete"}


def test_zero_tests_run_is_a_failure(check, tmp_path, monkeypatch):
    write(tmp_path, "modules/a/tests/unit.tftest.hcl")
    monkeypatch.setattr(check, "run", lambda *a, **k: SimpleNamespace(returncode=0, stdout="Success! 0 passed, 0 failed."))
    assert not check.check_test()


def test_a_missing_tool_is_not_a_pass(check, monkeypatch, capsys):
    def missing(name):
        raise check.CannotRun(f"{name} is not installed")

    monkeypatch.setattr(check, "tool", missing)
    assert check.main(["fmt", "trivy"]) == 2
    out = capsys.readouterr().out
    assert "fmt       passed" in out and "NOT RUN: trivy is not installed" in out


def test_a_finding_outranks_a_missing_tool(check, monkeypatch):
    monkeypatch.setitem(check.CHECKS, "fmt", lambda: False)
    assert check.main(["fmt", "tflint"]) == 1  # .tflint.hcl is missing


def test_nothing_needs_state_or_credentials(check, tmp_path):
    write(tmp_path, ".tflint.hcl")
    write(tmp_path, "live/main.tf", "terraform {\n  backend \"s3\" {}\n}\n")
    write(tmp_path, "live/tests/unit.tftest.hcl")
    check.main([])
    for call in check.calls:
        assert not {"plan", "apply", "refresh", "state", "output"} & set(call.command)
        assert "init" not in call.command or "-backend=false" in call.command
