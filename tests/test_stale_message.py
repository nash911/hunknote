"""End-to-end tests that 'hunknote commit' only uses a message written for what is staged.

They run real git in a throwaway repository. Only the LLM is faked.
"""

import json
import subprocess

import pytest
from typer.testing import CliRunner

from hunknote import global_config
from hunknote.cache import get_message_file, get_metadata_file
from hunknote.cli import app
from hunknote.cli.utils import find_editor
from hunknote.git import get_staged_diff, get_staged_hash
from hunknote.llm.base import LLMResult, parse_json_response, validate_commit_json

CHANGED = "Your staged changes have changed since this message was written."


def git(repo, *args):
    return subprocess.run(
        ["git", *args], cwd=repo, check=True, capture_output=True, text=True
    ).stdout.strip()


@pytest.fixture
def repo(tmp_path, monkeypatch):
    """Repository with committed files a.py, b.py, poetry.lock and data.bin."""
    root = tmp_path / "my repo"
    root.mkdir()
    git(root, "init")
    git(root, "config", "user.email", "test@example.com")
    git(root, "config", "user.name", "Test")
    (root / ".gitignore").write_text(".hunknote/\n")
    for name in ("a.py", "b.py", "poetry.lock"):
        (root / name).write_text("old\n")
    (root / "data.bin").write_bytes(b"\0old")
    git(root, "add", "-A")
    git(root, "commit", "-m", "base")
    monkeypatch.chdir(root)
    return root


@pytest.fixture
def llm(repo, mocker):
    """Fake LLM whose title names the staged files. Returns the list of prompts."""
    calls = []

    def generate(bundle, style="default"):
        calls.append(bundle)
        files = git(repo, "diff", "--staged", "--name-only").split("\n")
        raw = json.dumps({"title": "Change " + " and ".join(files), "body_bullets": ["Update"]})
        return LLMResult(
            commit_json=validate_commit_json(parse_json_response(raw), raw),
            model="fake", input_tokens=1, output_tokens=1, raw_response=raw,
        )

    mocker.patch("hunknote.cli.main.generate_commit_json", side_effect=generate)
    return calls


def stage(repo, name, content="new\n"):
    (repo / name).write_text(content)
    git(repo, "add", name)


def run(*args, exit_code=0, **kwargs):
    result = CliRunner().invoke(app, list(args), **kwargs)
    assert result.exit_code == exit_code, result.output
    return result.output


def head(repo):
    """Title of the last commit and the files in it."""
    files = git(repo, "show", "--format=", "--name-only", "HEAD").split("\n")
    return git(repo, "log", "-1", "--format=%s"), files


def assert_refused(repo, *args, text=CHANGED):
    staged = git(repo, "diff", "--staged")
    output = run("commit", *args, exit_code=1)
    assert text in output
    assert "Nothing was committed" in output
    assert head(repo)[0] == "base"
    assert git(repo, "diff", "--staged") == staged


@pytest.mark.parametrize("args, kwargs", [(["--yes"], {}), ([], {"input": "y\n"})])
def test_unchanged(repo, llm, args, kwargs):
    stage(repo, "a.py")
    run()
    run()
    run("commit", *args, **kwargs)
    assert head(repo) == ("Change a.py", ["a.py"])
    assert len(llm) == 1


@pytest.mark.parametrize("args", [[], ["--yes"]])
def test_file_staged_after_message(repo, llm, args):
    stage(repo, "a.py")
    run()
    stage(repo, "b.py")
    assert_refused(repo, *args)
    run()
    run("commit", "--yes")
    assert head(repo) == ("Change a.py and b.py", ["a.py", "b.py"])
    assert len(llm) == 2


def test_file_unstaged_after_message(repo, llm):
    stage(repo, "a.py")
    stage(repo, "b.py")
    run()
    git(repo, "reset", "-q", "b.py")
    assert_refused(repo, "--yes")
    run()
    run("commit", "--yes")
    assert head(repo) == ("Change a.py", ["a.py"])
    assert (repo / "b.py").read_text() == "new\n"


def test_same_file_staged_again(repo, llm):
    stage(repo, "a.py")
    run()
    stage(repo, "a.py", "newer\n")
    assert_refused(repo, "--yes")


def test_mode_change(repo, llm):
    stage(repo, "a.py")
    run()
    git(repo, "update-index", "--chmod=+x", "a.py")
    assert_refused(repo, "--yes")


def test_staged_while_prompt_is_open(repo, llm, mocker):
    stage(repo, "a.py")
    run()

    def answer(*args, **kwargs):
        stage(repo, "b.py")
        return "y"

    mocker.patch("hunknote.cli.commit.typer.prompt", side_effect=answer)
    assert CHANGED in run("commit", exit_code=1)
    assert head(repo)[0] == "base"


def test_staged_while_llm_is_running(repo, llm, mocker):
    from hunknote.cli import main

    generate = main.generate_commit_json

    def slow(*args, **kwargs):
        result = generate(*args, **kwargs)
        stage(repo, "b.py")
        return result

    mocker.patch("hunknote.cli.main.generate_commit_json", side_effect=slow)
    stage(repo, "a.py")
    run()
    assert_refused(repo, "--yes")


@pytest.mark.parametrize("case", ["ignored", "binary", "beyond size limit"])
def test_change_the_llm_never_sees(repo, llm, case):
    """The message is reused without a new LLM call, and can then be committed."""
    args = ["--max-diff-chars", "120"] if case == "beyond size limit" else []

    def change(value):
        if case == "ignored":
            stage(repo, "poetry.lock", f"{value}\n")
        elif case == "binary":
            (repo / "data.bin").write_bytes(b"\0" + value.encode())
            git(repo, "add", "data.bin")
        else:
            stage(repo, "b.py", "same\n" * 100 + f"{value}\n")

    stage(repo, "a.py")
    change("one")
    run(*args)
    change("two")
    assert_refused(repo, "--yes")
    run(*args)
    run("commit", "--yes")
    assert head(repo)[0].startswith("Change a.py and ")
    # A binary diff names the new content, so that one is regenerated
    assert len(llm) == (2 if case == "binary" else 1)


def test_unstaged_and_untracked_changes_do_not_matter(repo, llm):
    stage(repo, "a.py")
    run()
    (repo / "a.py").write_text("later\n")
    (repo / "b.py").write_text("later\n")
    (repo / "untracked.py").write_text("later\n")
    run("commit", "--yes")
    assert head(repo) == ("Change a.py", ["a.py"])
    assert git(repo, "show", "HEAD:a.py") == "new"
    assert (repo / "a.py").read_text() == "later\n"
    status = {line.strip() for line in git(repo, "status", "--porcelain").split("\n")}
    assert status == {"M a.py", "M b.py", "?? untracked.py"}


def test_new_branch_does_not_matter(repo, llm):
    stage(repo, "a.py")
    run()
    git(repo, "checkout", "-q", "-b", "other")
    run("commit", "--yes")
    assert head(repo) == ("Change a.py", ["a.py"])


def test_edited_message_is_used(repo, llm):
    stage(repo, "a.py")
    global_config.set_editor_preference("sed -i s/Change/Rewrite/")
    assert find_editor()[0] == "sed"  # Never open a real editor window from a test
    run("-e")
    run("commit", "--yes")
    assert head(repo) == ("Rewrite a.py", ["a.py"])


def test_message_from_older_version(repo, llm):
    """Running hunknote again is enough. It does not cost an LLM call."""
    stage(repo, "a.py")
    run()
    metadata = json.loads(get_metadata_file(repo).read_text())
    del metadata["staged_hash"]
    get_metadata_file(repo).write_text(json.dumps(metadata))
    assert_refused(repo, "--yes", text="saved by an older version")
    run()
    run("commit", "--yes")
    assert head(repo) == ("Change a.py", ["a.py"])
    assert len(llm) == 1


def test_nothing_staged(repo, llm):
    stage(repo, "a.py")
    run()
    git(repo, "reset", "-q")
    assert "Nothing to commit" in run("commit", "--yes", exit_code=1)
    assert head(repo)[0] == "base"


def test_suggested_command_uses_the_old_message(repo, llm):
    """The path is quoted: this repository has a space in its name."""
    stage(repo, "a.py")
    run()
    stage(repo, "b.py")
    command = run("commit", exit_code=1).strip().split("\n")[-1].strip()
    assert command == f"git commit -F '{get_message_file(repo)}'"


def test_first_commit_from_a_subdirectory(tmp_path, llm, monkeypatch):
    root = tmp_path / "fresh"
    (root / "sub").mkdir(parents=True)
    git(root, "init")
    git(root, "config", "diff.relative", "true")
    monkeypatch.chdir(root / "sub")
    assert get_staged_hash() == ""
    stage(root, "a.py")
    first = get_staged_hash()
    stage(root, "b.py")
    second = get_staged_hash()
    assert first and second and first != second


# --- default_ignore in the global config


def test_global_ignore_reaches_the_prompt(repo, llm):
    stage(repo, "a.py", "VISIBLE\n")
    stage(repo, "b.py", "SECRET\n")
    assert "SECRET" in get_staged_diff()
    global_config.set_default_ignore_patterns(["b.py"])
    run()
    assert "VISIBLE" in llm[0]
    assert "SECRET" not in llm[0]
    run("commit", "--yes")
    assert head(repo)[1] == ["a.py", "b.py"]  # Ignored files are still committed


@pytest.mark.parametrize("patterns", [["b.py"], "b.py", None, []])
def test_global_ignore_in_compose(repo, mocker, patterns):
    config = global_config.load_global_config()
    global_config.save_global_config({**config, "default_ignore": patterns})
    collect = mocker.patch("hunknote.cli.compose.collect_staged_changes", return_value=[])
    stage(repo, "a.py")
    run("compose")
    used = collect.call_args.args[1]
    assert ("b.py" in used) == bool(patterns)
    assert "poetry.lock" in used  # The repo's own list still applies
    assert len(used) == len(set(used))


def test_global_ignore_in_ignore_commands(repo):
    global_config.set_default_ignore_patterns(["*.gen", "poetry.lock"])
    output = run("ignore", "list")
    assert "*.gen" in output.split("default_ignore")[1]
    assert "still ignored" in run("ignore", "remove", "poetry.lock")
    assert "still ignored" in run("ignore", "remove", "*.gen", exit_code=1)
    assert "still ignored" not in run("ignore", "remove", "yarn.lock")
    assert "*.gen" not in (repo / ".hunknote" / "config.yaml").read_text()
