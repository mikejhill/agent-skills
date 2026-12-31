"""Check which folder Claude Code wants trusted before a worker can start in a worktree."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
import json
from pathlib import Path
import subprocess
import sys
from types import SimpleNamespace

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from coordinator import board, records, trust, worktrees

CLAUDE = records.Claude


def git(*args):
    subprocess.run(["git", "-c", "user.name=a", "-c", "user.email=a@example.com", "-c", "protocol.file.allow=always",
                    *map(str, args)], check=True, capture_output=True)


@pytest.fixture
def places(tmp_path, monkeypatch):
    monkeypatch.setenv("CLAUDE_CONFIG_DIR", str(tmp_path / "config"))
    (tmp_path / "config").mkdir()
    repo, tree = tmp_path / "projects" / "repo", tmp_path / "trees" / "web" / "repo" / "one"
    git("init", "-q", repo)
    git("-C", repo, "commit", "-q", "--allow-empty", "-m", "x")
    git("-C", repo, "worktree", "add", "-q", tree)
    return repo.resolve(), tree.resolve()


@pytest.fixture(autouse=True)
def private_home(tmp_path, monkeypatch):
    monkeypatch.setattr(board, "home", lambda: tmp_path / "state")


def worker(workspace, made=None, repository=None, backend="claude", harness=None):
    return {"name": "one", "backend": backend, "harness": harness, "workspace": str(workspace), "made": made, "repository": repository and str(repository)}


def save(tmp_path, *folders, accepted=True):
    projects = {Path(f).as_posix(): {"hasTrustDialogAccepted": accepted} for f in folders}
    (tmp_path / "config" / ".claude.json").write_text(json.dumps({"projects": projects}), encoding="utf-8")


def test_trust_of_the_main_checkout_covers_its_worktrees(places, tmp_path):
    repo, tree = places
    save(tmp_path, repo)
    assert trust.missing(worker(tree)) is None and trust.missing(worker(repo)) is None and trust.first(worker(tree)) == {}


def test_trust_of_a_parent_folder_does_not_reach_a_repository(places, tmp_path):
    repo, tree = places
    save(tmp_path, repo.parent, tree.parent)
    assert trust.missing(worker(tree)) == str(repo) and str(repo) in trust.first(worker(tree))["trust_first"]
    save(tmp_path, repo, accepted=False)
    assert trust.missing(worker(tree)) == str(repo)


def test_trust_outside_a_repository_includes_parent_folders(places, tmp_path):
    plain = tmp_path / "plain" / "sub"
    plain.mkdir(parents=True)
    save(tmp_path)
    assert trust.missing(worker(plain)) == str(plain.resolve())
    save(tmp_path, plain.parent.resolve())
    assert trust.missing(worker(plain)) is None


def test_an_entry_for_one_worktree_counts_only_there(places, tmp_path):
    repo, tree = places
    save(tmp_path, tree)  # Claude Code 2.1.358 starts a worker with such an entry.
    assert trust.missing(worker(tree)) is None and trust.missing(worker(repo)) == str(repo)


def test_the_request_names_a_separate_configuration(places, tmp_path, monkeypatch):
    _, tree = places
    save(tmp_path)
    assert str(tmp_path / "config") in trust.by_hand(CLAUDE, tree)
    monkeypatch.delenv("CLAUDE_CONFIG_DIR")
    assert "CLAUDE_CONFIG_DIR" not in trust.by_hand(CLAUDE, tree)


def test_a_submodule_needs_its_own_trust(places, tmp_path):
    repo, _ = places
    outer = tmp_path / "outer"
    git("init", "-q", outer)
    git("-C", outer, "submodule", "add", "-q", repo, "sub")
    save(tmp_path, outer.resolve())
    assert trust.missing(worker(outer / "sub")) == str((outer / "sub").resolve())


def test_an_uncertain_answer_never_blocks_a_worker(places, tmp_path):
    repo, tree = places
    assert trust.missing(worker(tree)) is None  # No record to read.
    (tmp_path / "config" / ".claude.json").write_text("{", encoding="utf-8")
    assert trust.missing(worker(tree)) is None
    (tmp_path / "config" / ".claude.json").write_text("{}", encoding="utf-8")
    assert trust.missing(worker(tree)) == str(repo)


def entries(tmp_path):
    return json.loads((tmp_path / "config" / ".claude.json").read_text(encoding="utf-8"))["projects"]


def waiting(monkeypatch, sleep):
    """Replace the wait for the lock only: subprocess uses the shared time module too, while it waits for Git."""
    monkeypatch.setattr(records, "time", SimpleNamespace(sleep=sleep))


def home(tmp_path):
    return tmp_path / "trees" / "web"


def test_a_worktree_of_the_coordinator_is_trusted_alone(places, tmp_path):
    repo, tree = places
    save(tmp_path, tmp_path / "other")
    assert trust.first(worker(tree, "worktree", repo), home(tmp_path)) == {}
    assert entries(tmp_path)[tree.as_posix()] == {"hasTrustDialogAccepted": True}
    assert trust.missing(worker(repo)) == str(repo) and tmp_path.joinpath("other").as_posix() in entries(tmp_path)
    assert [p.name for p in (tmp_path / "config").iterdir()] == [".claude.json"]  # No lock or copy is left.


def test_a_new_folder_of_the_coordinator_is_trusted(places, tmp_path):
    save(tmp_path)
    made = worktrees.folder(tmp_path / "trees", "notes", "web")["workspace"]
    assert trust.first(worker(made, "folder"), home(tmp_path)) == {}
    assert list(entries(tmp_path)) == [Path(made).as_posix()]


def test_a_folder_that_already_holds_something_is_not_trusted(places, tmp_path):
    save(tmp_path)
    made = Path(worktrees.folder(tmp_path / "trees", "notes", "web")["workspace"])
    (made / ".claude").mkdir()
    assert "trust_first" in trust.first(worker(made, "folder"), home(tmp_path)) and not entries(tmp_path)


def test_content_added_during_the_wait_for_the_lock_is_not_trusted(places, tmp_path, monkeypatch):
    save(tmp_path)
    made = Path(worktrees.folder(tmp_path / "trees", "notes", "web")["workspace"])
    lock = tmp_path / "config" / ".claude.json.lock"
    lock.mkdir()

    def meanwhile(seconds):
        (made / ".claude").mkdir()
        lock.rmdir()

    waiting(monkeypatch, meanwhile)
    assert "trust_first" in trust.first(worker(made, "folder"), home(tmp_path)) and not entries(tmp_path)


def test_a_workspace_replaced_during_the_wait_is_not_trusted(places, tmp_path, monkeypatch):
    repo, _ = places
    save(tmp_path)
    made = Path(worktrees.folder(tmp_path / "trees", "notes", "web")["workspace"])
    lock = tmp_path / "config" / ".claude.json.lock"
    lock.mkdir()

    def meanwhile(seconds):
        made.rmdir()
        git("-C", repo, "worktree", "add", "-q", "-b", "other", made)
        lock.rmdir()

    waiting(monkeypatch, meanwhile)
    assert "trust_first" in trust.first(worker(made, "folder"), home(tmp_path)) and not entries(tmp_path)


def test_other_folders_are_never_trusted(places, tmp_path):
    repo, tree = places
    clone, other = home(tmp_path) / "repo" / "clone", tmp_path / "other"
    git("clone", "-q", repo, clone)
    git("clone", "-q", repo, other)
    empty = home(tmp_path) / "no-repository" / "mine"
    empty.mkdir(parents=True)
    save(tmp_path)
    place = home(tmp_path)
    for w, below in ((worker(tree), place), (worker(empty), place), (worker(tree, "worktree", repo), None),
                     (worker(tree, "worktree", repo), tmp_path / "trees"), (worker(tree, "worktree", other), place),
                     (worker(tree, "folder"), place), (worker(repo, "worktree", repo), tmp_path),
                     (worker(clone, "worktree", clone), place)):
        assert "trust_first" in trust.first(w, below), w
    assert not entries(tmp_path)


def test_a_link_among_the_workspaces_is_not_trusted(places, tmp_path):
    repo, tree = places
    save(tmp_path)
    try:
        (tree.parent / "link").symlink_to(repo, target_is_directory=True)
    except OSError:
        pytest.skip("Links need a privilege here.")
    assert "trust_first" in trust.first(worker(tree.parent / "link", "worktree", repo), home(tmp_path)) and not entries(tmp_path)


def test_a_yes_covers_the_folder_the_user_was_asked_about(places, tmp_path):
    repo, tree = places
    save(tmp_path)
    with pytest.raises(ValueError, match="Ask the user again"):
        trust.accept(worker(repo), str(tree), trust.seen(CLAUDE, tree, tree), lambda: True)
    assert not entries(tmp_path)
    trust.accept(worker(repo), str(repo), trust.seen(CLAUDE, repo, repo), lambda: True)
    assert list(entries(tmp_path)) == [repo.as_posix()] and trust.missing(worker(repo)) is None


def test_the_home_folder_is_never_trusted_as_a_whole(places, tmp_path, monkeypatch):
    save(tmp_path)
    monkeypatch.setattr(trust.Path, "home", lambda: tmp_path)
    here = tmp_path.resolve()
    with pytest.raises(ValueError, match="holds everything"):
        trust.first(worker(here))
    with pytest.raises(ValueError, match="holds everything"):
        trust.accept(worker(here), str(here), trust.seen(CLAUDE, here, here), lambda: True)
    assert not entries(tmp_path)


@pytest.mark.parametrize("change", ["repository", "hooks"])
def test_a_yes_does_not_grow_with_the_folder(places, tmp_path, change):
    plain = tmp_path / "plain"
    plain.mkdir()
    save(tmp_path)
    mark = trust.seen(CLAUDE, plain, plain)
    if change == "repository":
        git("init", "-q", plain)
    else:
        (plain / ".mcp.json").write_text("{}", encoding="utf-8")
    with pytest.raises(ValueError, match="Ask the user again"):
        trust.accept(worker(plain), str(plain.resolve()), mark, lambda: True)
    assert not entries(tmp_path)


def test_an_unreadable_record_is_not_reported_as_trust(places, tmp_path):
    repo, _ = places
    (tmp_path / "config" / ".claude.json").write_text("{", encoding="utf-8")
    with pytest.raises(ValueError, match="cannot be read"):
        trust.accept(worker(repo), str(repo), "mark", lambda: True)


def test_a_worker_that_changed_is_not_blamed_on_the_record(places, tmp_path):
    repo, _ = places
    save(tmp_path)
    with pytest.raises(ValueError, match="Read status again"):
        trust.accept(worker(repo), str(repo), trust.seen(CLAUDE, repo, repo), lambda: False)
    assert not entries(tmp_path)


def test_a_yes_that_cannot_be_saved_names_the_way_by_hand(places, tmp_path, monkeypatch):
    repo, _ = places
    save(tmp_path)
    waiting(monkeypatch, lambda seconds: None)
    (tmp_path / "config" / ".claude.json.lock").mkdir()
    with pytest.raises(ValueError, match="run claude in"):
        trust.accept(worker(repo), str(repo), trust.seen(CLAUDE, repo, repo), lambda: True)


def test_a_folder_that_took_the_path_needs_its_own_yes(places, tmp_path):
    repo, _ = places
    save(tmp_path)
    seen = trust.seen(CLAUDE, repo, repo)
    repo.rename(tmp_path / "moved")
    repo.mkdir()
    git("init", "-q", repo)
    with pytest.raises(ValueError, match="Ask the user again"):
        trust.accept(worker(repo), str(repo), seen, lambda: True)
    assert not entries(tmp_path)


def test_one_yes_serves_two_waiting_workers(places, tmp_path):
    repo, tree = places
    save(tmp_path)
    for workspace in (repo, tree):
        trust.accept(worker(workspace), str(repo), trust.seen(CLAUDE, workspace, repo), lambda: True)
    assert list(entries(tmp_path)) == [repo.as_posix()]


def test_a_yes_that_another_command_saved_first_counts(places, tmp_path, monkeypatch):
    repo, _ = places
    save(tmp_path)
    lock = tmp_path / "config" / ".claude.json.lock"
    lock.mkdir()

    def meanwhile(seconds):
        save(tmp_path, repo)
        lock.rmdir()

    waiting(monkeypatch, meanwhile)
    trust.accept(worker(repo), str(repo), trust.seen(CLAUDE, repo, repo), lambda: True)
    assert trust.missing(worker(repo)) is None


def test_a_yes_saved_before_the_first_check_counts(places, tmp_path, monkeypatch):
    repo, _ = places
    save(tmp_path)
    mark, look = trust.seen(CLAUDE, repo, repo), trust.look

    def late(workspace):
        found = look(workspace)
        save(tmp_path, repo)
        return found

    monkeypatch.setattr(trust, "look", late)
    trust.accept(worker(repo), str(repo), mark, lambda: True)


def test_a_file_the_question_missed_needs_a_new_question(places, tmp_path, monkeypatch):
    repo, _ = places
    save(tmp_path)
    listed = trust.active

    def late(*args):
        found = listed(*args)
        (repo / ".mcp.json").write_text("{}", encoding="utf-8")
        return found

    monkeypatch.setattr(trust, "active", late)
    asked = trust.first(worker(repo))["trust_first"]
    monkeypatch.setattr(trust, "active", listed)
    assert ".mcp.json" not in asked and trust.seen(CLAUDE, repo, repo) not in asked


def test_the_question_says_what_a_yes_covers(places, tmp_path):
    repo, tree = places
    save(tmp_path)
    inner = tree / "src"
    inner.mkdir()
    assert "these files" not in trust.first(worker(inner))["trust_first"]
    (tree / ".mcp.json").write_text("{}", encoding="utf-8")
    asked = trust.first(worker(inner))["trust_first"]
    assert str(tree / ".mcp.json") in asked and "all its worktrees" in asked
    plain = tmp_path / "O'Brien $x"
    plain.mkdir()
    asked = trust.first(worker(plain))["trust_first"]
    assert "covers that folder and its subfolders" in asked and "quoted for your shell" in asked


def test_an_entry_that_differs_in_case_is_another_folder(places, tmp_path, monkeypatch):
    repo, _ = places
    other = tmp_path / "OTHER"
    other.mkdir()
    save(tmp_path, other, accepted=False)
    monkeypatch.setattr(records, "same", lambda path: "folded")
    CLAUDE.save(repo)
    assert entries(tmp_path)[repo.as_posix()]["hasTrustDialogAccepted"] and not entries(tmp_path)[other.as_posix()]["hasTrustDialogAccepted"]


def test_a_locked_configuration_leaves_the_question_to_the_user(places, tmp_path, monkeypatch):
    repo, tree = places
    save(tmp_path)
    waiting(monkeypatch, lambda seconds: None)
    (tmp_path / "config" / ".claude.json.lock").mkdir()
    assert "trust_first" in trust.first(worker(tree, "worktree", repo), home(tmp_path)) and not entries(tmp_path)
    assert (tmp_path / "config" / ".claude.json.lock").is_dir()  # It belongs to someone else.


def test_nothing_is_trusted_for_a_worker_that_changed(places, tmp_path):
    repo, tree = places
    save(tmp_path)
    assert "trust_first" in trust.first(worker(tree, "worktree", repo), home(tmp_path), current=lambda: False)
    assert not entries(tmp_path)


def test_a_relative_configuration_folder_is_uncertain(places, tmp_path, monkeypatch):
    save(tmp_path)
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("CLAUDE_CONFIG_DIR", "config")
    assert trust.missing(worker(places[1])) is None


def test_a_stalled_git_never_blocks_a_worker(places, tmp_path, monkeypatch):
    def stall(*args):
        raise subprocess.TimeoutExpired("git", 120)

    save(tmp_path)
    monkeypatch.setattr(trust.worktrees, "git", stall)
    assert trust.missing(worker(places[1])) is None


def test_unusual_layouts_match_the_folder_claude_code_names(places, tmp_path):
    """The expected folders are those that the prompt of Claude Code 2.1.358 showed for each layout."""
    repo, _ = places
    save(tmp_path)
    for name, bare in (("two", tmp_path / "bare.git"), ("three", tmp_path / "hub" / ".git")):
        branch = tmp_path / "trees" / name
        git("clone", "-q", "--bare", repo, bare)
        git("-C", bare, "worktree", "add", "-q", "-b", name, branch)
        assert trust.missing(worker(branch)) == str((bare.parent if bare.name == ".git" else bare).resolve())
        folder = trust.missing(worker(branch))
        trust.accept(worker(branch), folder, trust.seen(CLAUDE, branch, folder), lambda: True)
        assert trust.missing(worker(branch)) is None
    apart, data = tmp_path / "apart", tmp_path / "data" / ".git"
    data.parent.mkdir()
    git("init", "-q", f"--separate-git-dir={data}", apart)
    git("-C", apart, "commit", "-q", "--allow-empty", "-m", "x")
    git("-C", apart, "worktree", "add", "-q", tmp_path / "trees" / "four")
    assert trust.missing(worker(apart)) == str(apart.resolve())
    assert trust.missing(worker(tmp_path / "trees" / "four")) == str(data.parent.resolve())


@pytest.fixture
def codex(tmp_path, monkeypatch):
    """Stands in for Codex's App Server, which owns config.toml. Behaves as Codex 0.180 did."""
    state = {"projects": {}, "version": "v1", "file": tmp_path / "config.toml", "breaks": False, "error": records.Refused}

    @contextmanager
    def session():
        def ask(method, params):
            if method == "config/read":
                if state["file"].is_file() and "BROKEN" in state["file"].read_text(encoding="utf-8"):
                    raise state["error"]("Codex cannot read its file")
                name = {"type": "user", "profile": None, "file": str(state["file"])}
                layers = [{"name": name, "version": state["version"]}]
                return {"config": {"projects": dict(state["projects"])}, "layers": layers}
            if params["expectedVersion"] != state["version"]:
                raise records.Changed("The version changed")
            key = json.loads(params["keyPath"].removeprefix("projects.").removesuffix(".trust_level"))
            if state["breaks"]:
                state["file"].write_text("BROKEN", encoding="utf-8")
            state["projects"][key] = {"trust_level": params["value"]}
            return {"status": "ok"}
        yield ask

    monkeypatch.setattr(records.Codex, "session", session)
    return state


def test_codex_trust_covers_worktrees_but_no_subfolder(places, tmp_path, codex):
    repo, tree = places
    plain = tmp_path / "plain" / "sub"
    plain.mkdir(parents=True)
    for folder in (repo.parent, plain.parent):
        codex["projects"][str(folder.resolve())] = {"trust_level": "trusted"}
    asked = {folder: trust.missing(worker(folder, backend="codex")) for folder in (repo, tree, plain, plain.parent)}
    assert asked == {repo: str(repo), tree: str(repo), plain: str(plain.resolve()), plain.parent: None}
    codex["projects"][str(repo)] = {"trust_level": "trusted"}
    assert trust.missing(worker(tree, backend="managed", harness="codex")) is None


def test_a_bare_repository_means_nothing_to_codex(places, tmp_path, codex):
    repo, _ = places
    git("clone", "-q", "--bare", repo, tmp_path / "bare.git")
    git("-C", tmp_path / "bare.git", "worktree", "add", "-q", "-b", "other", tmp_path / "bare-tree")
    lacking = worker(tmp_path / "bare-tree", backend="codex")
    assert trust.missing(lacking) == str((tmp_path / "bare-tree").resolve())
    assert "covers that worktree" in trust.first(lacking)["trust_first"]


def test_a_folder_marked_as_untrusted_in_codex_stays_so(places, tmp_path, codex):
    repo, tree = places
    codex["projects"][str(repo)] = {"trust_level": "untrusted"}
    assert trust.first(worker(tree, "worktree", repo, backend="codex"), home(tmp_path)) == {}
    assert codex["projects"] == {str(repo): {"trust_level": "untrusted"}}


def test_a_made_worktree_is_trusted_alone_in_codex(places, tmp_path, codex):
    repo, tree = places
    assert trust.first(worker(tree, "worktree", repo, backend="managed"), home(tmp_path)) == {}
    assert [trust.same(path) for path in codex["projects"]] == [trust.same(tree)]
    assert trust.missing(worker(repo, backend="codex")) == str(repo)


def test_a_change_of_the_codex_file_meanwhile_is_not_overwritten(places, codex, monkeypatch):
    waits = []

    def change():
        codex["version"] = f"v{len(waits)}x"
        return True

    waiting(monkeypatch, waits.append)
    with pytest.raises(ValueError, match="version changed"):
        records.Codex.save(places[0], change)
    assert not codex["projects"] and len(waits) == 2
    codex["version"] = "v1"
    answers = iter((change, lambda: True))  # A change that happens once is only a reason to try again.
    assert records.Codex.save(places[0], lambda: next(answers)()) and codex["projects"]


@pytest.fixture
def copilot(tmp_path, monkeypatch):
    monkeypatch.setenv("COPILOT_HOME", str(tmp_path / "copilot"))
    path = tmp_path / "copilot" / "config.json"
    path.parent.mkdir()
    path.write_text('// This file is managed automatically.\n{"trustedFolders": ["/old"], "other": 1}\n', encoding="utf-8")
    return path


def test_copilot_trust_goes_by_path_and_covers_everything_below(places, copilot):
    repo, tree = places
    records.Copilot.save(repo.parent)
    assert trust.missing(worker(repo, backend="copilot")) is None
    assert trust.missing(worker(tree, backend="copilot")) == str(tree)
    head, text = copilot.read_text(encoding="utf-8").split("\n", 1)
    assert head == "// This file is managed automatically."
    assert json.loads(text) == {"trustedFolders": ["/old", str(repo.parent)], "other": 1}
    assert [p.name for p in copilot.parent.iterdir()] == ["config.json"]


def test_a_made_worktree_is_trusted_in_copilot(places, tmp_path, copilot):
    repo, tree = places
    assert trust.first(worker(tree, "worktree", repo, backend="copilot"), home(tmp_path)) == {}
    assert trust.missing(worker(tree, backend="copilot")) is None and trust.missing(worker(repo, backend="copilot"))


def test_a_change_of_the_copilot_file_meanwhile_is_kept(places, copilot):
    changes = iter(['{"theirs": 1}'])

    def change():
        for text in changes:
            copilot.write_text(text, encoding="utf-8")
        return True

    assert records.Copilot.save(places[0], change)
    assert json.loads(copilot.read_text(encoding="utf-8")) == {"theirs": 1, "trustedFolders": [str(places[0])]}


def test_commands_at_the_same_time_all_save_their_yes(tmp_path, copilot):
    folders = [tmp_path / f"folder{i}" for i in range(8)]
    for folder in folders:
        folder.mkdir()
    with ThreadPoolExecutor(8) as pool:
        assert all(pool.map(records.Copilot.save, folders))
    config = json.loads(copilot.read_text(encoding="utf-8").split("\n", 1)[1])
    assert set(config["trustedFolders"]) == {"/old", *map(str, folders)}


def test_a_yes_does_not_change_a_later_untrusted_mark(places, codex):
    repo, _ = places
    lacking, folder = worker(repo, backend="codex"), str(repo)
    mark = trust.seen(records.Codex, repo, repo)
    codex["projects"][records.Codex.key(folder)] = {"trust_level": "untrusted"}
    with pytest.raises(ValueError, match="marked .* as untrusted"):
        trust.accept(lacking, folder, mark, lambda: True)
    assert codex["projects"][records.Codex.key(folder)] == {"trust_level": "untrusted"}


def test_a_codex_file_that_codex_would_break_is_left_alone(places, codex, tmp_path):
    codex["file"].write_text("# Mine\nprojects = { }\n", encoding="utf-8")
    with pytest.raises(ValueError, match="on one line"):
        records.Codex.save(places[0])
    assert codex["file"].read_text(encoding="utf-8") == "# Mine\nprojects = { }\n"


def test_a_broken_codex_file_is_put_back(places, codex):
    codex["file"].write_text("# Mine\n", encoding="utf-8")
    codex["breaks"] = True
    with pytest.raises(ValueError, match="cannot read"):
        records.Codex.save(places[0])
    assert codex["file"].read_text(encoding="utf-8") == "# Mine\n"


def test_a_codex_file_is_left_alone_when_codex_gave_no_answer(places, codex):
    codex["file"].write_text("# Mine\n", encoding="utf-8")
    codex.update(breaks=True, error=ValueError)  # The new text may be fine and hold what others saved since.
    with pytest.raises(ValueError, match="cannot read"):
        records.Codex.save(places[0])
    assert codex["file"].read_text(encoding="utf-8") == "BROKEN"


def test_a_retry_keeps_an_untrusted_mark_that_came_meanwhile(places, codex, monkeypatch):
    waiting(monkeypatch, lambda _: None)
    key = records.Codex.key(places[0])

    def change():
        codex["version"], codex["projects"][key] = "v2", {"trust_level": "untrusted"}
        return True

    assert not records.Codex.save(places[1], change)  # The mark on the main checkout covers this worktree too.
    assert codex["projects"] == {key: {"trust_level": "untrusted"}}


@pytest.mark.parametrize("backend", ["codex", "copilot"])
def test_other_clis_start_when_their_record_cannot_be_read(places, tmp_path, monkeypatch, backend):
    monkeypatch.setenv("COPILOT_HOME", str(tmp_path / "none"))
    monkeypatch.setattr(records, "binary", lambda name: str(tmp_path / "none"))
    lacking = worker(places[0], backend=backend)
    assert trust.first(lacking) == {}
    with pytest.raises(ValueError, match="--declined"):
        trust.accept(lacking, str(places[0]), "mark", lambda: True)


def test_the_home_folder_brings_up_no_question_where_none_is_needed(places, tmp_path, copilot, monkeypatch):
    monkeypatch.setattr(trust.Path, "home", lambda: tmp_path)
    assert trust.first(worker(tmp_path.resolve(), backend="copilot")) == {}
