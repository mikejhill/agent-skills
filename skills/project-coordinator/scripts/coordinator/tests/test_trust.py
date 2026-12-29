"""Check which folder Claude Code wants trusted before a worker can start in a worktree."""
import json
from pathlib import Path
import subprocess
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from coordinator import trust


def git(*args):
    subprocess.run(["git", "-c", "user.name=a", "-c", "user.email=a@example.com", "-c", "protocol.file.allow=always",
                    *map(str, args)], check=True, capture_output=True)


@pytest.fixture
def places(tmp_path, monkeypatch):
    monkeypatch.setenv("CLAUDE_CONFIG_DIR", str(tmp_path / "config"))
    (tmp_path / "config").mkdir()
    repo, tree = tmp_path / "projects" / "repo", tmp_path / "trees" / "one"
    git("init", "-q", repo)
    git("-C", repo, "commit", "-q", "--allow-empty", "-m", "x")
    git("-C", repo, "worktree", "add", "-q", tree)
    return repo.resolve(), tree.resolve()


def save(tmp_path, *folders, accepted=True):
    projects = {Path(f).as_posix(): {"hasTrustDialogAccepted": accepted} for f in folders}
    (tmp_path / "config" / ".claude.json").write_text(json.dumps({"projects": projects}), encoding="utf-8")


def test_trust_of_the_main_checkout_covers_its_worktrees(places, tmp_path):
    repo, tree = places
    save(tmp_path, repo)
    assert trust.missing(tree) is None and trust.missing(repo) is None and trust.first(tree) == {}


def test_trust_of_a_parent_folder_does_not_reach_a_repository(places, tmp_path):
    repo, tree = places
    save(tmp_path, repo.parent, tree.parent)
    assert trust.missing(tree) == str(repo) and str(repo) in trust.first(tree)["trust_first"]
    save(tmp_path, repo, accepted=False)
    assert trust.missing(tree) == str(repo)


def test_trust_outside_a_repository_includes_parent_folders(places, tmp_path):
    plain = tmp_path / "plain" / "sub"
    plain.mkdir(parents=True)
    save(tmp_path)
    assert trust.missing(plain) == str(plain.resolve())
    save(tmp_path, plain.parent.resolve())
    assert trust.missing(plain) is None


def test_an_entry_for_one_worktree_counts_only_there(places, tmp_path):
    repo, tree = places
    save(tmp_path, tree)  # Claude Code 2.1.358 starts a worker with such an entry.
    assert trust.missing(tree) is None and trust.missing(repo) == str(repo)


def test_the_request_names_a_separate_configuration(places, tmp_path, monkeypatch):
    _, tree = places
    save(tmp_path)
    assert str(tmp_path / "config") in trust.first(tree)["trust_first"]
    monkeypatch.delenv("CLAUDE_CONFIG_DIR")
    monkeypatch.setattr(trust, "accepted", set)
    assert "CLAUDE_CONFIG_DIR" not in trust.first(tree)["trust_first"]


def test_a_submodule_needs_its_own_trust(places, tmp_path):
    repo, _ = places
    outer = tmp_path / "outer"
    git("init", "-q", outer)
    git("-C", outer, "submodule", "add", "-q", repo, "sub")
    save(tmp_path, outer.resolve())
    assert trust.missing(outer / "sub") == str((outer / "sub").resolve())


def test_an_uncertain_answer_never_blocks_a_worker(places, tmp_path):
    repo, tree = places
    assert trust.missing(tree) is None  # No record to read.
    (tmp_path / "config" / ".claude.json").write_text("{", encoding="utf-8")
    assert trust.missing(tree) is None
    (tmp_path / "config" / ".claude.json").write_text("{}", encoding="utf-8")
    assert trust.missing(tree) == str(repo)


def test_a_relative_configuration_folder_is_uncertain(places, tmp_path, monkeypatch):
    save(tmp_path)
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("CLAUDE_CONFIG_DIR", "config")
    assert trust.missing(places[1]) is None


def test_a_stalled_git_never_blocks_a_worker(places, tmp_path, monkeypatch):
    def stall(*args):
        raise subprocess.TimeoutExpired("git", 120)

    save(tmp_path)
    monkeypatch.setattr(trust.worktrees, "git", stall)
    assert trust.missing(places[1]) is None


def test_unusual_layouts_match_the_folder_claude_code_names(places, tmp_path):
    """The expected folders are those that the prompt of Claude Code 2.1.358 showed for each layout."""
    repo, _ = places
    save(tmp_path)
    for name, bare in (("two", tmp_path / "bare.git"), ("three", tmp_path / "hub" / ".git")):
        branch = tmp_path / "trees" / name
        git("clone", "-q", "--bare", repo, bare)
        git("-C", bare, "worktree", "add", "-q", "-b", name, branch)
        assert trust.missing(branch) == str((bare.parent if bare.name == ".git" else bare).resolve())
        assert str(branch) in trust.first(branch)["trust_first"]
    apart, data = tmp_path / "apart", tmp_path / "data" / ".git"
    data.parent.mkdir()
    git("init", "-q", f"--separate-git-dir={data}", apart)
    git("-C", apart, "commit", "-q", "--allow-empty", "-m", "x")
    git("-C", apart, "worktree", "add", "-q", tmp_path / "trees" / "four")
    assert trust.missing(apart) == str(apart.resolve())
    assert trust.missing(tmp_path / "trees" / "four") == str(data.parent.resolve())
