"""Tests for assets/check.py with stand-ins for the tools."""
import importlib.util
import subprocess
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
    monkeypatch.setattr(module, "REPOSITORY", tmp_path)
    monkeypatch.setattr(module, "PLUGINS", tmp_path.parent / f"{tmp_path.name}-plugins")
    monkeypatch.setattr(module, "real_git", module.git, raising=False)
    monkeypatch.setattr(module, "tool", lambda name: name)
    monkeypatch.setattr(module, "terraform", lambda: "terraform")
    module.calls, module.tracked = [], set()

    def run(*command, cwd=None, capture=False, env=None):
        module.calls.append(SimpleNamespace(command=command, cwd=Path(cwd or module.ROOT), env=env))
        if "init" in command:
            (Path(cwd) / ".terraform.lock.hcl").write_text("from init")
        elif {"validate", "test"} & set(command) and not (Path(cwd) / ".terraform.lock.hcl").exists():
            return SimpleNamespace(returncode=1, stdout="Error: Missing required provider")
        return SimpleNamespace(returncode=0, stdout="Success! 2 passed, 0 failed.")

    monkeypatch.setattr(module, "run", run)
    monkeypatch.setattr(module, "git", lambda *args: SimpleNamespace(returncode=int(args[-1] not in module.tracked)))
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


def test_validate_initializes_without_backend_or_lock(check, tmp_path):
    write(tmp_path, "modules/a/main.tf")
    assert check.check_validate()
    init = check.calls[0]
    assert "-backend=false" in init.command and "-lockfile=readonly" not in init.command
    assert not Path(init.env["TF_DATA_DIR"]).is_relative_to(tmp_path)


def test_validate_reads_a_committed_lock_file_only(check, tmp_path):
    write(tmp_path, "live/main.tf")
    write(tmp_path, "live/.terraform.lock.hcl", "kept")
    check.tracked.add("live/.terraform.lock.hcl")
    assert check.check_validate()
    assert "-lockfile=readonly" in check.calls[0].command


def test_lock_is_required_only_with_a_backend(check, tmp_path):
    write(tmp_path, "modules/a/main.tf", "# backend \"s3\" {}\n")
    assert check.check_lock() is None
    write(tmp_path, "live/main.tf", "terraform {\n  backend \"s3\" {}\n}\n")
    assert not check.check_lock()
    check.tracked.add("live/.terraform.lock.hcl")
    assert not check.check_lock(), "tracked, but deleted from disk"
    write(tmp_path, "live/.terraform.lock.hcl")
    assert check.check_lock()


@pytest.mark.parametrize("text", ["terraform {\n  cloud {\n", "terraform { backend s3 {} }", '{"terraform": {"backend": {"s3": {}}}}'])
def test_every_backend_form_needs_a_lock(check, tmp_path, text):
    write(tmp_path, "live/main.tf.json" if text.startswith("{") else "live/main.tf", text)
    assert check.check_lock() is False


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
    assert check.check_validate() is False, "the example does not call the module"
    check.calls.clear()
    write(tmp_path, "modules/a/examples/complete/main.tf", 'module "a" {\n  source = "../../"\n}\n')
    write(tmp_path, "modules/a/main.tf", 'configuration_aliases = [aws.peer]\nsource = "./modules/inner"\n')
    write(tmp_path, "modules/a/modules/inner/main.tf", "configuration_aliases = [aws.peer]\n")
    assert check.check_validate()
    assert {call.cwd.name for call in check.calls} == {"complete"}


def test_zero_tests_run_is_a_failure(check, tmp_path, monkeypatch):
    write(tmp_path, "modules/a/tests/unit.tftest.hcl")
    monkeypatch.setattr(check, "run", lambda *a, **k: SimpleNamespace(returncode=0, stdout="Success! 0 passed, 0 failed."))
    assert not check.check_test()


@pytest.fixture
def repository(check, tmp_path, monkeypatch):
    """A real Git repository, for main()."""
    subprocess.run(["git", "init", "-q", tmp_path], check=True)
    monkeypatch.setattr(check, "git", check.real_git)
    return tmp_path


def test_a_missing_tool_is_not_a_pass(check, repository, monkeypatch, capsys):
    def missing(name):
        if name == "trivy":
            raise check.CannotRun(f"{name} is not installed")
        return name

    monkeypatch.setattr(check, "tool", missing)
    assert check.main(["fmt", "trivy"]) == 2
    out = capsys.readouterr().out
    assert "fmt       passed" in out and "NOT RUN: trivy is not installed" in out


def test_a_finding_outranks_a_missing_tool(check, repository, monkeypatch):
    monkeypatch.setitem(check.CHECKS, "fmt", lambda: False)
    assert check.main(["fmt", "tflint"]) == 1  # .tflint.hcl is missing


def test_nothing_needs_state_or_credentials(check, repository, tmp_path):
    write(tmp_path, ".tflint.hcl")
    write(tmp_path, "live/main.tf", "terraform {\n  backend \"s3\" {}\n}\n")
    write(tmp_path, "live/tests/unit.tftest.hcl")
    check.main([])
    for call in check.calls:
        assert not {"plan", "apply", "refresh", "state", "output"} & set(call.command)
        assert "init" not in call.command or "-backend=false" in call.command


def test_checks_see_edits_but_not_state_or_ignored_files(check, repository, monkeypatch):
    write(repository, ".gitignore", "ignored/\n")
    write(repository, "ignored/main.tf")
    write(repository, "live/new.tf", "edited")
    write(repository, "live/terraform.tfstate", "broken")
    write(repository, "live/.terraform/marker")
    before = {p: p.read_bytes() for p in repository.rglob("*") if p.is_file()}
    seen = []

    def look():
        seen.extend(p.relative_to(check.ROOT).as_posix() for p in check.ROOT.rglob("*") if p.is_file())
        write(check.ROOT, "live/new.tf", "changed by a tool")
        return True

    monkeypatch.setitem(check.CHECKS, "fmt", look)
    assert check.main(["fmt"]) == 0
    assert sorted(seen) == [".gitignore", "live/new.tf"]
    assert before == {p: p.read_bytes() for p in repository.rglob("*") if p.is_file()}


def test_a_deleted_lock_file_fails_after_validate_made_a_new_one(check, repository):
    write(repository, "live/main.tf", 'terraform {\n  backend "s3" {}\n}\n')
    lock = write(repository, "live/.terraform.lock.hcl")
    subprocess.run(["git", "-C", repository, "add", "."], check=True)
    assert check.main(["validate", "lock"]) == 0
    lock.unlink()
    assert check.main(["validate", "lock"]) == 1


def test_outside_git_nothing_runs(check, tmp_path, monkeypatch):
    monkeypatch.setattr(check, "git", check.real_git)
    monkeypatch.setenv("GIT_CEILING_DIRECTORIES", str(tmp_path.parent))
    assert check.main(["fmt"]) == 2


def test_unit_tests_get_no_cloud_account(check, tmp_path):
    check.ENVIRONMENT["AWS_PROFILE"] = "work"
    write(tmp_path, "modules/a/tests/unit.tftest.hcl")
    check.check_test()
    env = check.calls[-1].env
    assert "AWS_PROFILE" not in env and env["AWS_CONFIG_FILE"] == check.os.devnull


def test_shell_arguments_are_dropped(monkeypatch):
    monkeypatch.setenv("TF_CLI_ARGS_test", "-filter=tests/integration.tftest.hcl")
    spec = importlib.util.spec_from_file_location("tf_check_env", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    assert "TF_CLI_ARGS_test" not in module.ENVIRONMENT


def test_the_chosen_binary_must_exist(monkeypatch, tmp_path):
    spec = importlib.util.spec_from_file_location("tf_check_binary", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    monkeypatch.setattr(module, "ROOT", tmp_path)
    monkeypatch.setattr(module.shutil, "which", lambda name: name if name == "terraform" else None)
    monkeypatch.setenv("TF_BINARY", "tofu")
    with pytest.raises(module.CannotRun):
        module.terraform()
    monkeypatch.delenv("TF_BINARY")
    assert Path(module.terraform()).is_absolute()
    write(tmp_path, "modules/a/main.tofu")
    with pytest.raises(module.CannotRun):
        module.terraform()
