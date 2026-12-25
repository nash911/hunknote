"""End-to-end tests that compose commits everything that is staged."""

import json
import re
import subprocess
from types import SimpleNamespace

import pytest
from typer.testing import CliRunner

from hunknote.cli import app

LOCK_BASE = "".join(f"line {i}\n" for i in range(200))
LOCK_NEW = LOCK_BASE.replace("line 5\n", "LOCKSECRET\n").replace("line 150\n", "changed\n")


def git(repo, *args, text=True):
    return subprocess.run(
        ["git", *args], cwd=repo, check=True, capture_output=True, text=text
    ).stdout


@pytest.fixture
def repo(tmp_path, monkeypatch):
    """Repository with one staged change of every awkward kind."""
    root = tmp_path / "repo"
    root.mkdir()
    git(root, "init")
    git(root, "config", "user.email", "test@example.com")
    git(root, "config", "user.name", "Test")
    git(root, "config", "core.autocrlf", "false")
    (root / ".gitignore").write_text(".hunknote/\n.tmp/\n")
    base = {
        "app.py": LOCK_BASE.encode(),
        "crlf.txt": LOCK_BASE.replace("\n", "\r\n").encode(),
        "poetry.lock": LOCK_BASE.encode(),
        "gone.py": b"x = 1\n",
        "gone.bin": b"\0\1\2",
        "gone_empty.py": b"",
        "old_name.py": LOCK_BASE.encode(),
        "report.xlsx": b"PK\0\1old",
        "run.sh": b"echo hi\n",
        "latin.txt": b"caf\xe9\n",
        "big.csv": LOCK_BASE.encode() * 400,
    }
    for name, content in base.items():
        (root / name).write_bytes(content)
    git(root, "add", "-A")
    git(root, "commit", "-m", "base")

    edited = LOCK_NEW.replace("LOCKSECRET", "changed 5")
    (root / "app.py").write_text(edited)
    (root / "crlf.txt").write_bytes(edited.replace("\n", "\r\n").encode())
    (root / "poetry.lock").write_text(LOCK_NEW)
    for name in ("gone.py", "gone.bin", "gone_empty.py"):
        (root / name).unlink()
    (root / "old_name.py").rename(root / "new_name.py")
    (root / "report.xlsx").write_bytes(b"PK\0\1new")
    (root / "doc.pdf").write_bytes(b"%PDF-1.4\n\xe2\xe3\xcf\n")  # text, as far as git can tell
    (root / "run.sh").chmod(0o755)
    (root / "latin.txt").write_bytes(b"caf\xe9 cr\xe8me\n")
    (root / "big.csv").write_bytes(edited.encode() * 400)
    (root / "naïve file.txt").write_text("new\n")
    (root / "empty.py").write_text("")
    git(root, "add", "-A")
    monkeypatch.chdir(root)
    return root


def run_compose(mocker, plan_fn, *args):
    """Run compose with a fake LLM; plan_fn turns {path: [hunk IDs]} into commits."""
    prompts = []

    def generate_raw(system_prompt, user_prompt):
        prompts.append(user_prompt)
        hunks = {}
        path = None
        for line in user_prompt.splitlines():
            if line.startswith("File: "):
                path = line[len("File: "):]
            elif match := re.match(r"  Hunk (\S+):", line):
                hunks.setdefault(path, []).append(match.group(1))
        commits = [
            {"id": f"C{i}", "type": "feat", "title": f"Commit {i}", "hunks": ids}
            for i, ids in enumerate(plan_fn(hunks), 1)
        ]
        return SimpleNamespace(
            raw_response=json.dumps({"commits": commits}), model="fake",
            input_tokens=1, output_tokens=1, thinking_tokens=0,
        )

    mocker.patch("hunknote.llm.get_provider",
                 return_value=SimpleNamespace(generate_raw=generate_raw))
    mocker.patch("hunknote.cli.compose.time.sleep")
    result = CliRunner().invoke(app, ["compose", "--commit", "--yes", *args])
    return result, prompts


def one_commit_per_file(hunks):
    return list(hunks.values())


def test_every_staged_file_is_committed_once(repo, mocker):
    staged_tree = git(repo, "write-tree")
    base = git(repo, "rev-parse", "HEAD").strip()
    result, prompts = run_compose(mocker, one_commit_per_file, "--max-commits", "30")

    assert result.exit_code == 0, result.output
    assert git(repo, "rev-parse", "HEAD^{tree}") == staged_tree
    assert git(repo, "status", "--porcelain") == ""
    assert "differ from what you staged" not in result.output
    for name in ("poetry.lock", "report.xlsx", "doc.pdf", "big.csv", "gone.py", "gone.bin"):
        assert len(git(repo, "log", "--format=%h", f"{base}..HEAD", "--", name).split()) == 1

    assert "LOCKSECRET" not in prompts[0]
    assert prompts[0].count("whole file:") == 11


def test_hunks_of_text_files_can_still_be_split(repo, mocker):
    staged_tree = git(repo, "write-tree")

    def split(hunks):
        assert len(hunks["app.py"]) == 2
        assert len(hunks["crlf.txt"]) == 2
        rest = [h for ids in hunks.values() for h in ids[1:]]
        return [[ids[0] for ids in hunks.values()], rest]

    result, _ = run_compose(mocker, split)
    assert result.exit_code == 0, result.output
    assert git(repo, "rev-parse", "HEAD^{tree}") == staged_tree


@pytest.mark.parametrize("max_commits,expected", [("6", 2), ("1", 1)])
def test_files_the_llm_forgets_are_added(repo, mocker, max_commits, expected):
    staged_tree = git(repo, "write-tree")
    result, _ = run_compose(
        mocker, lambda hunks: [hunks["app.py"][:1]], "--max-commits", max_commits
    )
    assert result.exit_code == 0, result.output
    assert "Added staged changes missing from the plan" in result.output
    assert git(repo, "rev-parse", "HEAD^{tree}") == staged_tree
    assert git(repo, "rev-list", "--count", "HEAD").strip() == str(expected + 1)


def test_only_a_lock_file_staged(repo, mocker):
    git(repo, "reset")
    git(repo, "add", "poetry.lock")
    result, _ = run_compose(mocker, one_commit_per_file)
    assert result.exit_code == 0, result.output
    assert git(repo, "show", "--format=", "--name-only").split() == ["poetry.lock"]


def test_failure_restores_the_whole_index(repo, mocker):
    staged_tree = git(repo, "write-tree")
    hook = repo / ".git" / "hooks" / "commit-msg"
    hook.parent.mkdir(exist_ok=True)
    hook.write_text('#!/bin/sh\n! grep -q "Commit 3" "$1"\n')
    hook.chmod(0o755)
    result, _ = run_compose(mocker, one_commit_per_file, "--max-commits", "30")
    assert result.exit_code == 1
    assert git(repo, "write-tree") == staged_tree


@pytest.mark.parametrize("fail", [False, True])
def test_unstaged_changes_are_never_touched_or_committed(repo, mocker, fail):
    # Partly staged: these files have further edits that were not staged
    for name in ("app.py", "poetry.lock", "report.xlsx", "new_name.py"):
        with open(repo / name, "ab") as f:
            f.write(b"UNSTAGED\n")
    (repo / "gone.py").write_text("UNSTAGED\n")  # staged deletion, recreated on disk
    (repo / ".gitignore").write_text(".hunknote/\n.tmp/\n# UNSTAGED\n")  # tracked, not staged
    (repo / "big.csv").unlink()  # staged edit, deleted on disk
    (repo / "untracked.txt").write_text("UNSTAGED\n")
    if fail:
        hook = repo / ".git" / "hooks" / "commit-msg"
        hook.parent.mkdir(exist_ok=True)
        hook.write_text('#!/bin/sh\n! grep -q "Commit 3" "$1"\n')
        hook.chmod(0o755)

    def working_files():
        return {
            str(p.relative_to(repo)): (p.read_bytes(), p.stat().st_mode, p.stat().st_mtime_ns)
            for p in repo.rglob("*")
            if p.is_file() and p.relative_to(repo).parts[0] not in (".git", ".hunknote", ".tmp")
        }

    before = working_files()
    base = git(repo, "rev-parse", "HEAD").strip()
    staged_tree = git(repo, "write-tree")
    unstaged = git(repo, "diff", "--binary")

    result, _ = run_compose(mocker, one_commit_per_file, "--max-commits", "30")

    assert result.exit_code == (1 if fail else 0), result.output
    assert working_files() == before
    assert git(repo, "write-tree") == staged_tree
    assert git(repo, "diff", "--binary") == unstaged
    assert "UNSTAGED" not in git(repo, "log", "-p", "--text", f"{base}..HEAD", text=False).decode(
        "utf-8", "replace")
    assert "untracked.txt" in git(repo, "status", "--porcelain")
    if not fail:
        assert git(repo, "rev-parse", "HEAD^{tree}") == staged_tree
