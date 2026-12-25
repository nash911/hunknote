"""Tests for scripts/release.py. Git, GitHub, PyPI and poetry are all simulated."""

import importlib.util
import json
from pathlib import Path

import pytest

SCRIPT = Path(__file__).parent.parent / "scripts" / "release.py"
PYPROJECT = 'name = "hunknote"\nversion = "{}"\nrequires-python = ">=3.11"\n'


class World:
    """The state that the script reads and changes, and a log of what it changed."""

    def __init__(self, root, site):
        self.root, self.site = root, site
        self.log = []
        self.head = {"root": "c0", "site": "s0"}
        self.remote = {"root": "c0", "site": "s0"}
        self.committed = "1.9.0"
        self.dirty = {"root": [], "site": []}
        self.branch = "main"
        self.behind = False
        self.untracked = ""
        self.local_tag = self.remote_tag = None
        self.pypi = ["1.8.0", "1.9.0"]
        self.tests = self.build = "success"
        self.push_error = None

    def where(self, cwd):
        return "site" if cwd == self.site else "root"

    def changed(self, where):
        changed = list(self.dirty[where])
        if where == "root":
            text = (self.root / "pyproject.toml").read_text()
            if text != PYPROJECT.format(self.committed):
                changed.append("pyproject.toml")
        elif (self.site / "content/FEATURES.md").read_text() != self.site_docs:
            changed.append("content/FEATURES.md")
        return changed

    def run(self, *cmd, cwd=None, env=None, check=True, show=False):
        cmd = [str(c) for c in cmd]
        line, where = " ".join(cmd), self.where(cwd)
        if cmd[1:] == ["--version"] or line.startswith("poetry check"):
            return ""
        if line == "git rev-parse --abbrev-ref HEAD":
            return self.branch
        if line == "git rev-parse HEAD":
            return self.head[where]
        if line.startswith("git rev-parse v"):
            return self.local_tag
        if line.startswith("git ls-remote"):
            if "tags" in line:
                return f"obj\t{cmd[3]}\n{self.remote_tag}\t{cmd[4]}" if self.remote_tag else ""
            return f"{self.remote[where]}\t{cmd[3]}"
        if line.startswith("git diff HEAD"):
            return "\n".join(self.changed(where))
        if line.startswith("git log"):
            return "" if self.head[where] == self.remote[where] else "abc some commit"
        if line == "git show HEAD:pyproject.toml":
            return PYPROJECT.format(self.committed).rstrip("\n")
        if line.startswith("git show v"):
            return "new docs"
        if line.startswith("git ls-files"):
            return self.untracked
        if line.startswith("gh run list"):
            result = self.tests if "tests.yml" in line else self.build
            return json.dumps([{
                "databaseId": 7, "status": "completed", "conclusion": result, "url": "URL",
            }])

        # Everything below changes something
        self.log.append(line if where == "root" else f"site: {line}")
        if line.startswith("poetry run pytest"):
            return ""
        if line.startswith("git commit"):
            if where == "root":
                assert self.changed("root") == ["pyproject.toml"]
                self.committed = self.version()
            else:
                self.site_docs = (self.site / "content/FEATURES.md").read_text()
            self.head[where] = "c1" if where == "root" else "s1"
            return ""
        if line.startswith("git tag"):
            self.local_tag = cmd[-1]
            return ""
        if line.startswith("git push"):
            if self.push_error and self.push_error in line:
                raise self.error("push failed")
            if "tags" in line:
                self.remote_tag = self.local_tag
            else:
                self.remote[where] = self.head[where]
            return ""
        if line.startswith("gh run rerun"):
            self.build = "success"
            return ""
        raise AssertionError(f"Unexpected command: {line}")

    def succeeds(self, *cmd, cwd=None):
        line = " ".join(cmd)
        if "--verify" in line:
            return self.local_tag is not None
        if "--is-ancestor" in line:
            return not self.behind
        assert line == "gh auth status"
        return True

    def version(self):
        return (self.root / "pyproject.toml").read_text().split('version = "')[1].split('"')[0]


@pytest.fixture
def script(tmp_path, monkeypatch):
    spec = importlib.util.spec_from_file_location("release_script", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    root, site = tmp_path / "hunknote", tmp_path / "hunknote.com"
    root.mkdir()
    (site / "content").mkdir(parents=True)
    (root / "pyproject.toml").write_text(PYPROJECT.format("1.9.0"))
    (root / ".env").write_text("OTHER=1\nPyPI_TOKEN='pypi-secret'\n")
    (site / "content/FEATURES.md").write_text("old docs\n")

    world = World(root, site)
    world.site_docs, world.error = "old docs\n", module.ReleaseError
    module.world, module.answers = world, []

    def publish(version):
        world.log.append(f"publish {version}")
        world.pypi.append(version)

    def answer(question):
        assert module.answers, f"Unexpected question: {question}"
        return module.answers.pop(0)

    monkeypatch.setattr(module, "ROOT", root)
    monkeypatch.setattr(module, "SITE", site)
    monkeypatch.setattr(module, "run", world.run)
    monkeypatch.setattr(module, "succeeds", world.succeeds)
    monkeypatch.setattr(module, "pypi_files", lambda version=None: (
        world.pypi if version is None
        else ["a.whl", "a.tar.gz"] if version in world.pypi else []
    ))
    monkeypatch.setattr(module, "publish_to_pypi", publish)
    monkeypatch.setattr(module, "check_github_release", lambda v: world.log.append(f"check {v}"))
    monkeypatch.setattr(module.time, "sleep", lambda seconds: None)
    monkeypatch.setattr("builtins.input", answer)
    return module


VERSION_COMMIT = "git commit -m chore(release): Bump version to 1.9.1 -- pyproject.toml"
TAG = "git tag -a v1.9.1 -m Hunknote v1.9.1 c1"
PUSH_TAG = "git push origin refs/tags/v1.9.1"
SITE_STEPS = [
    "site: git commit -m docs: Update docs for v1.9.1 -- content/FEATURES.md",
    "site: git push origin main",
]
ALL_STEPS = [
    "poetry run pytest -q", VERSION_COMMIT, "git push origin main", TAG, PUSH_TAG,
    "check 1.9.1", "publish 1.9.1", *SITE_STEPS,
]


@pytest.mark.parametrize("already_bumped", [False, True])
def test_full_release(script, already_bumped):
    if already_bumped:
        (script.ROOT / "pyproject.toml").write_text(PYPROJECT.format("1.9.1"))
    script.answers = ["1.9.1"]
    script.release(None if already_bumped else "1.9.1")
    assert script.world.log == ALL_STEPS
    assert script.world.version() == "1.9.1"
    assert (script.SITE / "content/FEATURES.md").read_text() == "new docs\n"


def test_running_again_changes_nothing(script):
    script.answers = ["1.9.1"]
    script.release("1.9.1")
    script.world.log.clear()
    script.answers = ["1.9.1"]
    script.release("1.9.1")
    assert script.world.log == ["check 1.9.1"]


def test_dry_run_changes_nothing(script):
    script.release("1.9.1", dry_run=True)
    assert script.world.log == []
    assert script.world.version() == "1.9.0"


def test_wrong_confirmation_changes_nothing(script):
    script.answers = ["yes"]
    with pytest.raises(script.ReleaseError, match="Cancelled"):
        script.release("1.9.1")
    assert script.world.log == []
    assert script.world.version() == "1.9.0"


def test_failed_tests_on_github_stop_before_the_tag(script):
    script.world.tests = "failure"
    script.answers = ["1.9.1"]
    with pytest.raises(script.ReleaseError, match="nothing was released"):
        script.release("1.9.1")
    assert script.world.remote_tag is None
    assert "publish 1.9.1" not in script.world.log


def test_failed_build_is_retried_on_the_next_run(script):
    script.world.build = "failure"
    script.answers = ["1.9.1", "no"]
    with pytest.raises(script.ReleaseError, match="Cancelled"):
        script.release("1.9.1")
    assert "publish 1.9.1" not in script.world.log
    script.world.log.clear()
    script.answers = ["1.9.1", "yes"]
    script.release("1.9.1")
    assert script.world.log == [
        "gh run rerun 7 -R nash911/hunknote --failed", "check 1.9.1", "publish 1.9.1", *SITE_STEPS,
    ]


def test_failed_tag_push_goes_on_with_the_same_tag(script):
    script.world.push_error = "tags"
    script.answers = ["1.9.1"]
    with pytest.raises(script.ReleaseError, match="push failed"):
        script.release("1.9.1")
    script.world.push_error = None
    script.world.log.clear()
    script.answers = ["1.9.1"]
    script.release("1.9.1")
    assert script.world.log == [
        "poetry run pytest -q", PUSH_TAG, "check 1.9.1", "publish 1.9.1", *SITE_STEPS,
    ]


@pytest.mark.parametrize("version, change, message", [
    ("1.9.0", {}, "not newer"),
    ("1.10", {}, "not a version"),
    ("1.9.1", {"branch": "feature"}, "Switch to main"),
    ("1.9.1", {"behind": True}, "git pull"),
    ("1.9.1", {"untracked": "hunknote/new.py"}, "not in git yet"),
    ("1.9.1", {"dirty": {"root": ["README.md"], "site": []}}, "README.md"),
    ("1.9.1", {"local_tag": "other"}, "another commit"),
])
def test_not_ready(script, version, change, message):
    vars(script.world).update(change)
    with pytest.raises(script.ReleaseError, match=message):
        script.release(version)
    assert script.world.log == []


def test_other_pyproject_changes_are_refused(script):
    path = script.ROOT / "pyproject.toml"
    path.write_text(path.read_text() + "extra = 1\n")
    with pytest.raises(script.ReleaseError, match="more changes than the version"):
        script.release("1.9.1")


def test_other_website_changes_are_left_alone(script, capsys):
    script.world.dirty["site"] = ["app/page.tsx"]
    script.answers = ["1.9.1"]
    with pytest.raises(script.ReleaseError, match="everything else is done.*app/page.tsx"):
        script.release("1.9.1")
    assert "BLOCKED" in capsys.readouterr().out
    assert script.world.log == ALL_STEPS[:-2]


def test_token_is_read_but_never_shown(script, capsys):
    assert script.pypi_token() == "pypi-secret"
    script.answers = ["1.9.1"]
    script.release("1.9.1")
    assert "pypi-secret" not in capsys.readouterr().out
    (script.ROOT / ".env").unlink()
    assert script.pypi_token() is None
