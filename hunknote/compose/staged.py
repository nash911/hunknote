"""Collect the staged changes for compose.

Every staged file ends up in the hunk inventory, so nothing the user staged can
be left out of the commits. Ordinary text edits are split into hunks. Files that
cannot or should not be split (lock files, binaries, documents, very large files,
deletions, renames, mode changes) get a single whole-file entry, which can only
be assigned to one commit and is committed straight from the staged version.

Contains:
- collect_staged_changes: Build FileDiffs for everything in the index
"""

import hashlib
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

from hunknote.compose.models import FileDiff, HunkRef
from hunknote.compose.parser import parse_unified_diff
from hunknote.git.diff import _should_exclude_file
from hunknote.git.exceptions import GitError

# Files above this size are committed whole
LARGE_FILE_BYTES = 500_000

# Always committed whole, whatever the repo's ignore list says
WHOLE_FILE_PATTERNS = [
    # Lock files
    "*.lock",
    "*.lockb",
    "package-lock.json",
    "npm-shrinkwrap.json",
    "pnpm-lock.yaml",
    "go.sum",
    # Documents (git can mistake some of these, such as PDFs, for text)
    "*.pdf",
    "*.doc",
    "*.docx",
    "*.xls",
    "*.xlsx",
    "*.xlsm",
    "*.ppt",
    "*.pptx",
    "*.odt",
    "*.ods",
    "*.odp",
]

_GITLINK_MODE = "160000"
_NO_MODE = "000000"
_DIFF_FLAGS = [
    "--cached", "-M", "--no-rename-empty", "--ignore-submodules=none", "--no-ext-diff",
]


@dataclass
class _StagedEntry:
    """One staged file, as reported by 'git diff --raw'."""

    old_mode: str
    new_mode: str
    old_sha: str
    new_sha: str
    status: str  # A, D, M, R or T
    path: str
    old_path: Optional[str] = None  # For renames


def _git(repo_root: Path, *args: str, stdin: Optional[bytes] = None) -> str:
    """Run git and decode its output without altering line endings or bytes."""
    result = subprocess.run(
        ["git", *args], capture_output=True, cwd=repo_root, input=stdin
    )
    if result.returncode != 0:
        raise GitError(
            f"git {args[0]} failed: {result.stderr.decode('utf-8', 'replace')}"
        )
    return result.stdout.decode("utf-8", "surrogateescape")


def _read_entries(repo_root: Path) -> list[_StagedEntry]:
    """List every staged file, including deletions and both sides of renames."""
    raw = _git(repo_root, "diff", *_DIFF_FLAGS, "--raw", "-z", "--no-abbrev")
    fields = iter(raw.split("\0"))
    entries = []
    for info in fields:
        if not info:
            continue
        old_mode, new_mode, old_sha, new_sha, status = info.lstrip(":").split(" ")
        path = next(fields)
        old_path = None
        if status[0] in "RC":
            old_path, path = path, next(fields)
        entries.append(
            _StagedEntry(old_mode, new_mode, old_sha, new_sha, status[0], path, old_path)
        )
    return entries


def _blob_sizes(repo_root: Path, entries: list[_StagedEntry]) -> dict[str, int]:
    """Return the size in bytes of every blob the entries refer to."""
    shas = {
        sha
        for entry in entries
        for mode, sha in ((entry.old_mode, entry.old_sha), (entry.new_mode, entry.new_sha))
        if mode not in (_NO_MODE, _GITLINK_MODE)
    }
    if not shas:
        return {}
    output = _git(
        repo_root, "cat-file", "--batch-check",
        stdin="".join(f"{sha}\n" for sha in sorted(shas)).encode(),
    )
    sizes = {}
    for line in output.splitlines():
        parts = line.split()
        if len(parts) == 3:
            sizes[parts[0]] = int(parts[2])
    return sizes


def _has_undecodable_text(file_diff: FileDiff) -> bool:
    """Check for bytes that are not valid UTF-8."""
    return any(
        "\udc80" <= char <= "\udcff"
        for hunk in file_diff.hunks
        for line in hunk.lines
        if not line.isascii()
        for char in line
    )


def _describe(entry: _StagedEntry, note: str, size: int) -> str:
    """Build the header line that stands in for the '@@' line of a hunk."""
    action = {"A": "new file", "D": "deleted"}.get(entry.status, "modified")
    if entry.old_path:
        action = f"renamed from {entry.old_path}"
    elif entry.status != "A" and entry.status != "D" and entry.old_mode != entry.new_mode:
        action = f"modified, mode {entry.old_mode} -> {entry.new_mode}"
    details = [action] + ([note] if note else []) + [f"{size:,} bytes"]
    return f"@@ whole file: {', '.join(details)} @@"


def _whole_file_diff(
    entry: _StagedEntry, parsed: Optional[FileDiff], note: str, size: int
) -> FileDiff:
    """Build a FileDiff whose only hunk is the complete staged change.

    Args:
        entry: The staged file.
        parsed: The parsed text diff to show, or None to keep the content out.
        note: Why the content is not shown, if it is not.
        size: Size of the file in bytes.

    Returns:
        FileDiff with exactly one whole-file hunk.
    """
    header = _describe(entry, note, size)
    index_entries = []
    removed_path = entry.old_path if entry.status == "R" else None
    if entry.status == "D":
        removed_path = entry.path
    if removed_path:
        index_entries.append(("0", "0" * len(entry.new_sha), removed_path))
    if entry.status != "D":
        index_entries.append((entry.new_mode, entry.new_sha, entry.path))

    content = [line for hunk in parsed.hunks for line in hunk.lines] if parsed else []
    hunk = HunkRef(
        id="",
        file_path=entry.path,
        header=header,
        old_start=0,
        old_len=0,
        new_start=0,
        new_len=0,
        lines=[header, *content],
        index_entries=index_entries,
    )
    return FileDiff(
        file_path=entry.path,
        diff_header_lines=[],
        hunks=[hunk],
        is_binary=note == "binary",
        is_new_file=entry.status == "A",
        is_deleted_file=entry.status == "D",
        is_renamed=entry.old_path is not None,
        old_path=entry.old_path,
        content_hidden=bool(note),
    )


def collect_staged_changes(
    repo_root: Path, ignore_patterns: list[str]
) -> list[FileDiff]:
    """Build FileDiffs covering everything that is staged.

    Files matching the ignore patterns are included as whole-file entries, but
    their content is left out so that it is not sent to the LLM.

    Args:
        repo_root: The root directory of the git repository.
        ignore_patterns: Patterns of files whose content must not be analyzed.

    Returns:
        List of FileDiff objects, each with at least one hunk.

    Raises:
        GitError: If a git command fails.
    """
    entries = _read_entries(repo_root)
    if not entries:
        return []

    sizes = _blob_sizes(repo_root, entries)
    diff_text = _git(
        repo_root, "-c", "core.quotePath=false", "diff", *_DIFF_FLAGS, "--patch",
        "--no-textconv", "--no-color", "--src-prefix=a/", "--dst-prefix=b/",
    )
    parsed_files, _ = parse_unified_diff(diff_text)
    parsed_by_path = {parsed.file_path: parsed for parsed in parsed_files}

    file_diffs = []
    for entry in entries:
        parsed = parsed_by_path.get(entry.path)
        size = max(sizes.get(entry.old_sha, 0), sizes.get(entry.new_sha, 0))
        paths = [path for path in (entry.path, entry.old_path) if path]

        note = ""
        if parsed and parsed.is_binary:
            note = "binary"
        elif any(_should_exclude_file(path, WHOLE_FILE_PATTERNS) for path in paths):
            note = "lock file or document"
        elif any(_should_exclude_file(path, ignore_patterns) for path in paths):
            note = "content not shown"
        elif size > LARGE_FILE_BYTES:
            note = "large file"
        elif parsed and _has_undecodable_text(parsed):
            note = "not UTF-8 text"

        splittable = (
            not note
            and parsed is not None
            and bool(parsed.hunks)
            and (entry.status == "A" or
                 (entry.status == "M" and entry.old_mode == entry.new_mode))
            and entry.new_mode != _GITLINK_MODE
        )
        if splittable:
            file_diffs.append(parsed)
        else:
            file_diffs.append(
                _whole_file_diff(entry, None if note else parsed, note, size)
            )

    # Number the hunks in order, now that the final set is known
    number = 0
    for file_diff in file_diffs:
        for hunk in file_diff.hunks:
            number += 1
            identity = "".join(hunk.lines) + repr(hunk.index_entries or "")
            digest = hashlib.md5(
                identity.encode("utf-8", "surrogateescape"), usedforsecurity=False
            ).hexdigest()[:6]
            hunk.id = f"H{number}_{digest}"

    return file_diffs
