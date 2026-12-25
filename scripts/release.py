#!/usr/bin/env python3
"""Release hunknote everywhere: GitHub, Homebrew, PyPI and the docs on hunknote.com.

Usage (from anywhere):
    python3 scripts/release.py 1.9.2             # release 1.9.2
    python3 scripts/release.py                   # release the version in pyproject.toml
    python3 scripts/release.py 1.9.2 --dry-run   # only check and show the plan

What it does, in order:
    1. Checks that everything is ready, shows the plan and asks you to confirm
    2. Runs the tests, commits the new version and pushes main
    3. Waits for the tests on GitHub
    4. Pushes the tag, which builds the binaries, the GitHub release and the Homebrew formula
    5. Checks the published files
    6. Uploads to PyPI, after asking again, because that can never be undone
    7. Updates the docs on hunknote.com

If it stops halfway, fix the problem and run the same command again. Steps that are
already done are skipped.

Needs git, gh (signed in) and poetry. The PyPI token is read from PyPI_TOKEN in .env,
or else from poetry's own settings. The website is expected in ../hunknote.com; set
HUNKNOTE_SITE to use another folder.
"""

import argparse
import base64
import hashlib
import json
import os
import platform
import re
import subprocess
import sys
import tarfile
import tempfile
import time
import urllib.error
import urllib.request
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SITE = Path(os.environ.get("HUNKNOTE_SITE", ROOT.parent / "hunknote.com"))
REPO = "nash911/hunknote"
TAP = "nash911/homebrew-tap"
BINARIES = ("hunknote_darwin_arm64.tar.gz", "hunknote_linux_amd64.tar.gz")
SITE_DOCS = "content/FEATURES.md"
POLL_SECONDS = 15
TESTS_TIMEOUT = 20 * 60
BUILD_TIMEOUT = 90 * 60  # GitHub can take a long time to find a free Mac


class ReleaseError(Exception):
    """Something needs attention before the release can go on."""


def step(text):
    print(f"\n==> {text}", flush=True)


def info(text):
    print(f"    {text}", flush=True)


def run(*cmd, cwd=None, env=None, check=True, show=False):
    """Run a command and return its output. With show, print the output live instead."""
    result = subprocess.run(
        [str(part) for part in cmd], cwd=cwd or ROOT, text=True,
        env={**os.environ, **env} if env else None,
        stdout=None if show else subprocess.PIPE, stderr=None if show else subprocess.PIPE,
    )
    if check and result.returncode != 0:
        details = "" if show else f"\n{(result.stderr or result.stdout).strip()}"
        raise ReleaseError(f"This command failed: {' '.join(map(str, cmd))}{details}")
    return "" if show else result.stdout.rstrip("\n")


def succeeds(*cmd, cwd=None):
    return subprocess.run(
        [str(part) for part in cmd], cwd=cwd or ROOT, capture_output=True
    ).returncode == 0


def confirm(question, expected):
    if input(f"\n{question}\nType {expected} to go on: ").strip() != expected:
        raise ReleaseError("Cancelled.")


def parse_version(text):
    if not re.fullmatch(r"\d+\.\d+\.\d+", text):
        raise ReleaseError(f"'{text}' is not a version like 1.9.2.")
    return tuple(int(part) for part in text.split("."))


# --- Reading the current state ---------------------------------------------------------


def get_version(pyproject):
    match = re.search(r'^version = "([^"]+)"$', pyproject, re.M)
    if not match:
        raise ReleaseError("No version line found in pyproject.toml.")
    return match.group(1)


def with_version(pyproject, version):
    return re.sub(r'^version = "[^"]+"$', f'version = "{version}"', pyproject, count=1, flags=re.M)


def remote_ref(ref, cwd=None):
    """Commit that a branch or tag points to on GitHub, or None if it does not exist."""
    lines = run("git", "ls-remote", "origin", ref, ref + "^{}", cwd=cwd).splitlines()
    # For an annotated tag, the ^{} line has the commit
    return lines[-1].split()[0] if lines else None


def changed_files(cwd=None):
    """Tracked files with changes, staged or not."""
    return run("git", "diff", "HEAD", "--name-only", cwd=cwd).splitlines()


def check_branch(cwd=None):
    """Require an up-to-date main. Returns the titles of commits that are not pushed yet."""
    where = cwd or ROOT
    branch = run("git", "rev-parse", "--abbrev-ref", "HEAD", cwd=cwd)
    if branch != "main":
        raise ReleaseError(f"{where} is on '{branch}'. Switch to main first.")
    remote = remote_ref("refs/heads/main", cwd=cwd)
    if not remote or not succeeds("git", "merge-base", "--is-ancestor", remote, "HEAD", cwd=cwd):
        raise ReleaseError(f"GitHub has commits that {where} doesn't. Run 'git pull' there first.")
    return run("git", "log", "--format=%h %s", f"{remote}..HEAD", cwd=cwd).splitlines()


def pypi_files(version=None):
    """Files on PyPI for a version, or all released versions if no version is given."""
    url = f"https://pypi.org/pypi/hunknote/{version + '/' if version else ''}json"
    request = urllib.request.Request(url, headers={"Cache-Control": "no-cache"})
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            data = json.load(response)
    except urllib.error.HTTPError as e:
        if e.code == 404:
            return []
        raise ReleaseError(f"PyPI answered with an error: {e}")
    except urllib.error.URLError as e:
        raise ReleaseError(f"PyPI can't be reached: {e.reason}")
    return [f["filename"] for f in data["urls"]] if version else list(data["releases"])


def on_pypi(version):
    files = pypi_files(version)
    return any(f.endswith(".whl") for f in files) and any(f.endswith(".tar.gz") for f in files)


def pypi_token():
    """PyPI token from .env, or None. Never print this."""
    env_file = ROOT / ".env"
    if env_file.exists():
        for line in env_file.read_text().splitlines():
            match = re.match(r"\s*(?:export\s+)?PYPI_TOKEN\s*=\s*(.*)", line, re.I)
            if match and match.group(1).strip():
                return match.group(1).strip().strip("'\"")
    return None


def site_problem():
    """Reason why the website docs can't be updated, or None."""
    if not (SITE / SITE_DOCS).exists():
        return f"{SITE / SITE_DOCS} was not found"
    others = [f for f in changed_files(cwd=SITE) if f != SITE_DOCS]
    if others:
        return f"{SITE} has other uncommitted changes: {', '.join(others)}"
    try:
        unpushed = check_branch(cwd=SITE)
    except ReleaseError as e:
        return str(e)
    # Ours is fine: a docs commit whose push failed
    if [c for c in unpushed if "docs: Update docs for v" not in c]:
        return f"{SITE} has commits that are not pushed yet"
    return None


# --- Steps -----------------------------------------------------------------------------


def check_new_release(version):
    """Checks for a version that has no tag on GitHub yet. Returns the unpushed commits."""
    unpushed = check_branch()
    committed = run("git", "show", "HEAD:pyproject.toml") + "\n"
    others = [f for f in changed_files() if f != "pyproject.toml"]
    if others:
        raise ReleaseError("Commit or undo these changes first:\n  " + "\n  ".join(others))
    if with_version((ROOT / "pyproject.toml").read_text(), version) != with_version(committed, version):
        raise ReleaseError("pyproject.toml has more changes than the version. Commit them first.")
    new_files = run("git", "ls-files", "--others", "--exclude-standard", "hunknote", "tests")
    if new_files:
        raise ReleaseError(f"These new files are not in git yet. Add or remove them:\n{new_files}")
    released = [parse_version(v) for v in pypi_files() if re.fullmatch(r"\d+\.\d+\.\d+", v)]
    if released and parse_version(version) <= max(released):
        newest = ".".join(map(str, max(released)))
        raise ReleaseError(f"{version} is not newer than {newest}, the newest version on PyPI.")
    if succeeds("git", "rev-parse", "-q", "--verify", f"refs/tags/v{version}"):
        if (get_version(committed) != version
                or run("git", "rev-parse", f"v{version}^{{commit}}") != run("git", "rev-parse", "HEAD")):
            raise ReleaseError(
                f"The tag v{version} exists on this computer, but on another commit.\n"
                f"If it is a leftover, delete it with: git tag -d v{version}"
            )
    return unpushed


def commit_version(version):
    path = ROOT / "pyproject.toml"
    path.write_text(with_version(path.read_text(), version))
    step("Running the tests")
    run("poetry", "check", "--lock")
    run("poetry", "run", "pytest", "-q", show=True)
    if changed_files():
        step(f"Committing version {version}")
        run("git", "commit", "-m", f"chore(release): Bump version to {version}", "--", "pyproject.toml")
    head = run("git", "rev-parse", "HEAD")
    if remote_ref("refs/heads/main") != head:
        step("Pushing main")
        run("git", "push", "origin", "main")
    return head


def find_run(workflow, commit, branch):
    """Newest push run of a workflow for a commit, or None."""
    runs = json.loads(run(
        "gh", "run", "list", "-R", REPO, "--workflow", workflow, "--commit", commit,
        "--branch", branch, "--event", "push", "--limit", "1",
        "--json", "databaseId,status,conclusion,url",
    ) or "[]")
    return runs[0] if runs else None


def wait_for_run(workflow, commit, branch, timeout):
    """Wait until a workflow run is finished and return it."""
    deadline = time.monotonic() + timeout
    status, failures = None, 0
    while time.monotonic() < deadline:
        try:
            found, failures = find_run(workflow, commit, branch), 0
        except ReleaseError:  # A short network problem should not end a long wait
            failures += 1
            if failures == 5:
                raise
            found = None
        if found and found["status"] != status:
            status = found["status"]
            info(f"{status}: {found['url']}")
        if status == "completed" and found:
            return found
        time.sleep(POLL_SECONDS)
    raise ReleaseError(
        f"Still not finished after {timeout // 60} minutes. Run this command again later to go on."
    )


def wait_for_tests(commit):
    step("Waiting for the tests on GitHub")
    result = wait_for_run("tests.yml", commit, "main", TESTS_TIMEOUT)
    if result["conclusion"] != "success":
        raise ReleaseError(f"The tests did not pass on GitHub, so nothing was released:\n{result['url']}")


def push_tag(version, commit):
    step(f"Pushing the tag v{version}")
    if not succeeds("git", "rev-parse", "-q", "--verify", f"refs/tags/v{version}"):
        run("git", "tag", "-a", f"v{version}", "-m", f"Hunknote v{version}", commit)
    run("git", "push", "origin", f"refs/tags/v{version}")


def wait_for_build(version, commit):
    step("Waiting for the binaries, the GitHub release and Homebrew (Mac builds can be queued for long)")
    result = find_run("build-release.yml", commit, f"v{version}")
    if result and result["status"] == "completed" and result["conclusion"] != "success":
        info(f"The last build did not succeed: {result['url']}")
        confirm("Run the failed parts of that build again?", "yes")
        run("gh", "run", "rerun", result["databaseId"], "-R", REPO, "--failed")
        time.sleep(POLL_SECONDS)
    result = wait_for_run("build-release.yml", commit, f"v{version}", BUILD_TIMEOUT)
    if result["conclusion"] != "success":
        raise ReleaseError(
            f"The build did not succeed: {result['url']}\n"
            "If it was a temporary problem, run this command again to retry it.\n"
            "If the code has to change, fix it and release the next version number instead."
        )


def check_github_release(version):
    step("Checking the GitHub release and the Homebrew formula")
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp)
        run("gh", "release", "download", f"v{version}", "-R", REPO, "-D", folder)
        listed = {}
        for line in (folder / "checksums.txt").read_text().splitlines():
            checksum, name = line.split()
            listed[name.lstrip("*")] = checksum
        content = json.loads(run("gh", "api", f"repos/{TAP}/contents/Formula/hunknote.rb"))["content"]
        formula = base64.b64decode(content).decode()
        if f'version "{version}"' not in formula:
            raise ReleaseError(f"The Homebrew formula is not at {version}: https://github.com/{TAP}")
        for name in BINARIES:
            checksum = hashlib.sha256((folder / name).read_bytes()).hexdigest()
            if listed.get(name) != checksum:
                raise ReleaseError(f"{name} doesn't match checksums.txt.")
            if checksum not in formula:
                raise ReleaseError(f"{name} doesn't match the Homebrew formula.")
        info("Both downloads match their checksums and the Homebrew formula")
        if (platform.system(), platform.machine()) == ("Linux", "x86_64"):
            with tarfile.open(folder / BINARIES[1]) as archive:
                (folder / "hunknote").write_bytes(archive.extractfile("hunknote").read())
            (folder / "hunknote").chmod(0o755)
            check_reported_version(run(folder / "hunknote", "--version", cwd=folder), version)
            info(f"The Linux binary starts and reports {version}")


def check_reported_version(output, version):
    if output.split()[-1:] != [version]:
        raise ReleaseError(f"Expected version {version}, but it reports: {output}")


def build_package(version, folder):
    """Build the PyPI package from exactly what was tagged, and check that it starts."""
    source = folder / "source"
    source.mkdir()
    run("git", "archive", "-o", folder / "source.tar", f"v{version}")
    with tarfile.open(folder / "source.tar") as archive:
        archive.extractall(source)
    run("poetry", "build", cwd=source, env={"POETRY_VIRTUALENVS_CREATE": "false"})
    names = sorted(f.name for f in (source / "dist").iterdir())
    wheel = f"hunknote-{version}-py3-none-any.whl"
    if names != [wheel, f"hunknote-{version}.tar.gz"]:
        raise ReleaseError(f"The build made unexpected files: {', '.join(names)}")
    unpacked = folder / "wheel"
    with zipfile.ZipFile(source / "dist" / wheel) as archive:
        archive.extractall(unpacked)
    python = run("poetry", "run", "python", "-c", "import sys; print(sys.executable)")
    program = (
        "import sys, hunknote; assert hunknote.__file__.startswith(sys.argv.pop(1)), hunknote.__file__; "
        "from hunknote.cli import app; app()"
    )
    output = run(python, "-c", program, unpacked, "--version",
                 cwd=folder, env={"PYTHONPATH": str(unpacked)})
    check_reported_version(output, version)
    return source


def publish_to_pypi(version):
    step("Building the PyPI package")
    with tempfile.TemporaryDirectory() as tmp:
        source = build_package(version, Path(tmp).resolve())
        info(f"The package starts and reports {version}")
        confirm(f"Upload {version} to PyPI? This can never be undone or replaced.", "upload")
        token = pypi_token()
        run("poetry", "publish", "--skip-existing", "--no-interaction", cwd=source,
            env={"POETRY_PYPI_TOKEN_PYPI": token} if token else None)
    info("Uploaded. Waiting for PyPI to show it")
    for _ in range(20):
        if on_pypi(version):
            return
        time.sleep(POLL_SECONDS)
    raise ReleaseError("PyPI doesn't show the new version yet. Run this command again in a few minutes.")


def update_site(version):
    step("Updating the docs on hunknote.com")
    problem = site_problem()
    if problem:
        raise ReleaseError(f"The website docs were not updated, everything else is done: {problem}")
    (SITE / SITE_DOCS).write_text(run("git", "show", f"v{version}:docs/FEATURES.md") + "\n")
    if changed_files(cwd=SITE):
        run("git", "commit", "-m", f"docs: Update docs for v{version}", "--", SITE_DOCS, cwd=SITE)
    if remote_ref("refs/heads/main", cwd=SITE) == run("git", "rev-parse", "HEAD", cwd=SITE):
        info("Already up to date")
        return
    run("git", "push", "origin", "main", cwd=SITE)
    info("Pushed. Vercel publishes it in a minute or two")


def release(version, dry_run=False):
    step("Checking that everything is ready")
    version = version or get_version((ROOT / "pyproject.toml").read_text())
    parse_version(version)
    for tool in ("git", "gh", "poetry"):
        try:
            run(tool, "--version")
        except FileNotFoundError:
            raise ReleaseError(f"{tool} is not installed.")
    if not succeeds("gh", "auth", "status"):
        raise ReleaseError("gh is not signed in. Run: gh auth login")

    commit = remote_ref(f"refs/tags/v{version}")
    tagged, published = bool(commit), on_pypi(version)
    if tagged and not succeeds("git", "rev-parse", "-q", "--verify", f"refs/tags/v{version}"):
        raise ReleaseError(f"The tag v{version} is on GitHub but not here. Run: git fetch --tags")
    unpushed = [] if tagged else check_new_release(version)
    problem = site_problem()

    done, todo = "already done", "to do"
    print(f"\nRelease of hunknote {version}")
    info(f"Commit, tag, GitHub release and Homebrew: {'tag ' + done if tagged else todo}")
    info(f"PyPI: {done if published else todo}")
    info(f"Website docs: {'BLOCKED, ' + problem if problem else 'checked at the end'}")
    if unpushed:
        info("Commits that will be pushed to main:")
        for title in unpushed:
            info(f"  {title}")
    if not published and not pypi_token():
        info("No PyPI_TOKEN in .env, so poetry's own settings will be used")
    if dry_run:
        print("\nDry run: nothing was changed.")
        return
    confirm("This publishes to users.", version)

    if not tagged:
        commit = commit_version(version)
        wait_for_tests(commit)
        push_tag(version, commit)
    wait_for_build(version, commit)
    check_github_release(version)
    if not published:
        publish_to_pypi(version)
    update_site(version)
    print(f"\nhunknote {version} is released on GitHub, Homebrew and PyPI, and the docs are updated.")
    print(f"Release notes can be added at https://github.com/{REPO}/releases/edit/v{version}")


def main():
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("version", nargs="?", help="for example 1.9.2 (default: the one in pyproject.toml)")
    parser.add_argument("--dry-run", action="store_true", help="only check and show the plan")
    args = parser.parse_args()
    try:
        release(args.version and args.version.lstrip("v"), args.dry_run)
    except ReleaseError as e:
        print(f"\nStopped: {e}", file=sys.stderr)
        return 1
    except (KeyboardInterrupt, EOFError):
        print("\nStopped. Run the same command again to go on.", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
