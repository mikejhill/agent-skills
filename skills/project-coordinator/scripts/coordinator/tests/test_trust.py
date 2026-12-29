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


def entries(tmp_path):
    return json.loads((tmp_path / "config" / ".claude.json").read_text(encoding="utf-8"))["projects"]


def test_a_worktree_below_a_named_folder_is_trusted_alone(places, tmp_path):
    repo, tree = places
    save(tmp_path, tmp_path / "other")
    assert trust.first(tree, [str(tree.parent)]) == {}
    assert entries(tmp_path)[tree.as_posix()] == {"hasTrustDialogAccepted": True}
    assert trust.missing(repo) == str(repo) and tmp_path.joinpath("other").as_posix() in entries(tmp_path)
    assert [p.name for p in (tmp_path / "config").iterdir()] == [".claude.json"]  # No lock or copy is left.


def test_other_folders_are_never_trusted(places, tmp_path):
    repo, tree = places
    save(tmp_path)
    before = entries(tmp_path)
    for allowed in ([], [str(repo.parent)], [str(tree)], [str(tree.parent) + "-more"]):
        assert "trust_first" in trust.first(tree, allowed)
    assert entries(tmp_path) == before


def test_only_linked_worktrees_below_a_named_folder_are_trusted(places, tmp_path):
    repo, _ = places
    plain = repo.parent / "plain"
    plain.mkdir()
    save(tmp_path)
    for other in (repo, plain):
        assert "trust_first" in trust.first(other, [str(repo.parent)])
    assert not entries(tmp_path)


def test_a_link_out_of_a_named_folder_is_not_trusted(places, tmp_path):
    repo, tree = places
    save(tmp_path)
    try:
        (tree.parent / "link").symlink_to(repo, target_is_directory=True)
    except OSError:
        pytest.skip("Links need a privilege here.")
    assert "trust_first" in trust.first(tree.parent / "link", [str(tree.parent)])


def test_a_locked_configuration_leaves_the_question_to_the_user(places, tmp_path, monkeypatch):
    _, tree = places
    save(tmp_path)
    monkeypatch.setattr(trust.time, "sleep", lambda seconds: None)
    (tmp_path / "config" / ".claude.json.lock").mkdir()
    assert "trust_first" in trust.first(tree, [str(tree.parent)]) and not entries(tmp_path)
    assert (tmp_path / "config" / ".claude.json.lock").is_dir()  # It belongs to someone else.


def test_the_offer_covers_only_the_coordinators_worktrees(places, tmp_path):
    repo, tree = places
    save(tmp_path)
    assert "--trust-folder" in trust.first(tree, root=tree.parent)["trust_first"]
    for workspace, root in ((repo, tree.parent), (repo, repo.parent), (tree, tree)):  # Accepting would not help.
        assert "--trust-folder" not in trust.first(workspace, root=root)["trust_first"]


def test_the_offered_command_keeps_the_path_literal(places, tmp_path):
    repo, _ = places
    save(tmp_path)
    tree = tmp_path / "$team trees" / "one"
    git("-C", repo, "worktree", "add", "-q", "-b", "literal", tree)
    assert f"--trust-folder '{tree.parent}'" in trust.first(tree, root=tree.parent)["trust_first"]


def test_no_offer_for_a_folder_that_would_be_refused(places, tmp_path, monkeypatch):
    _, tree = places
    save(tmp_path)
    monkeypatch.setattr(trust.Path, "home", lambda: tree.parent)
    assert "--trust-folder" not in trust.first(tree, root=tree.parent)["trust_first"]


def test_nothing_is_trusted_for_a_worker_that_changed(places, tmp_path):
    _, tree = places
    save(tmp_path)
    assert "trust_first" in trust.first(tree, [str(tree.parent)], current=lambda: False)
    assert not entries(tmp_path)


def test_a_yes_stays_with_the_folder_it_was_given_for(tmp_path):
    first, other, link = tmp_path / "first", tmp_path / "other", tmp_path / "link"
    first.mkdir()
    other.mkdir()
    try:
        link.symlink_to(first, target_is_directory=True)
    except OSError:
        pytest.skip("Links need a privilege here.")
    saved = {"trust_folders": trust.folders([str(link)])}
    assert trust.named(saved) == [str(first.resolve())]
    first.rmdir()
    first.symlink_to(other, target_is_directory=True)
    assert trust.named(saved) == []


def test_home_and_relative_folders_are_refused(tmp_path):
    for folder in (Path.home(), Path.home().parent, Path.home().anchor, "trees"):
        with pytest.raises(ValueError, match="below the home"):
            trust.folders([str(folder)])
    assert json.loads(trust.folders([str(tmp_path)])) == [str(tmp_path.resolve())]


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
