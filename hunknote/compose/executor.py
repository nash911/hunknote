"""Executor utilities for hunknote compose module.

Contains:
- ComposeSnapshot: Snapshot of git state before compose execution
- ComposeExecutionError: Error during compose execution
- create_snapshot: Create a snapshot of current git state
- restore_from_snapshot: Attempt to restore git state from snapshot
- execute_commit: Execute a single commit in the plan
- find_uncommitted_files: List staged files the commits did not reproduce
"""

import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

from hunknote.compose.models import PlannedCommit


class ComposeExecutionError(Exception):
    """Error during compose execution."""

    pass


@dataclass
class ComposeSnapshot:
    """Snapshot of git state before compose execution."""

    pre_head: str
    pre_staged_patch: str
    patch_file: Optional[Path] = None
    head_file: Optional[Path] = None
    index_tree: str = ""  # Tree object holding the exact staged state


def create_snapshot(repo_root: Path, pid: int) -> ComposeSnapshot:
    """Create a snapshot of current git state.

    Args:
        repo_root: Repository root path
        pid: Process ID for unique filenames

    Returns:
        ComposeSnapshot with saved state
    """
    tmp_dir = repo_root / ".tmp"
    tmp_dir.mkdir(exist_ok=True)

    # Get current HEAD
    result = subprocess.run(
        ["git", "rev-parse", "HEAD"],
        capture_output=True,
        text=True,
        cwd=repo_root,
    )
    pre_head = result.stdout.strip() if result.returncode == 0 else ""

    # Get current staged changes
    result = subprocess.run(
        ["git", "diff", "--cached", "--binary", "--no-ext-diff", "--no-color"],
        capture_output=True,
        cwd=repo_root,
    )
    staged_bytes = result.stdout if result.returncode == 0 else b""
    pre_staged_patch = staged_bytes.decode("utf-8", "replace")

    # Save the index itself, which also covers binary files
    result = subprocess.run(
        ["git", "write-tree"], capture_output=True, text=True, cwd=repo_root
    )
    index_tree = result.stdout.strip() if result.returncode == 0 else ""

    # Save to files
    head_file = tmp_dir / f"hunknote_compose_pre_head_{pid}.txt"
    patch_file = tmp_dir / f"hunknote_compose_pre_staged_{pid}.patch"

    head_file.write_text(pre_head)
    if pre_staged_patch:
        patch_file.write_bytes(staged_bytes)

    return ComposeSnapshot(
        pre_head=pre_head,
        pre_staged_patch=pre_staged_patch,
        patch_file=patch_file if pre_staged_patch else None,
        head_file=head_file,
        index_tree=index_tree,
    )


def restore_from_snapshot(
    repo_root: Path, snapshot: ComposeSnapshot, commits_created: int
) -> tuple[bool, str]:
    """Attempt to restore git state from snapshot.

    Args:
        repo_root: Repository root path
        snapshot: The snapshot to restore from
        commits_created: Number of commits already created

    Returns:
        Tuple of (success, message)
    """
    messages = []

    # Reset index to HEAD
    result = subprocess.run(
        ["git", "reset"],
        capture_output=True,
        text=True,
        cwd=repo_root,
    )
    if result.returncode != 0:
        return False, f"Failed to reset index: {result.stderr}"

    messages.append("Reset index to HEAD")

    # Put the staged state back, whatever has been committed since
    restored = False
    if snapshot.index_tree:
        result = subprocess.run(
            ["git", "read-tree", snapshot.index_tree],
            capture_output=True,
            text=True,
            cwd=repo_root,
        )
        restored = result.returncode == 0
        if restored:
            messages.append("Restored pre-staged changes")

    # Fall back to re-applying the saved patch
    if not restored and snapshot.patch_file and snapshot.patch_file.exists():
        result = subprocess.run(
            ["git", "apply", "--cached", str(snapshot.patch_file)],
            capture_output=True,
            text=True,
            cwd=repo_root,
        )
        if result.returncode == 0:
            messages.append("Restored pre-staged changes")
        else:
            messages.append(f"Warning: Could not restore staged changes: {result.stderr}")

    # Provide manual recovery instructions if commits were created
    if commits_created > 0:
        messages.append("")
        messages.append("MANUAL RECOVERY (if needed):")
        messages.append(f"  To undo the {commits_created} commit(s) created:")
        messages.append(f"  git reset --soft {snapshot.pre_head}")

    return True, "\n".join(messages)


def execute_commit(
    repo_root: Path,
    commit: PlannedCommit,
    patch_content: str,
    message: str,
    pid: int,
    debug: bool = False,
    index_entries: Optional[list[tuple[str, str, str]]] = None,
) -> None:
    """Execute a single commit in the plan.

    Args:
        repo_root: Repository root path
        commit: The planned commit
        patch_content: Patch content to apply
        message: Rendered commit message
        pid: Process ID for unique filenames
        debug: Whether to print debug output
        index_entries: (mode, sha, path) records of files to stage whole

    Raises:
        ComposeExecutionError: If commit fails
    """
    tmp_dir = repo_root / ".tmp"
    tmp_dir.mkdir(exist_ok=True)

    # Write patch file
    patch_file = tmp_dir / f"hunknote_compose_patch_{commit.id}_{pid}.patch"
    patch_file.write_bytes(patch_content.encode("utf-8", "surrogateescape"))

    if debug:
        print(f"  Patch file: {patch_file}")
        print(f"  Patch size: {len(patch_content)} chars")

    # Stage whole files exactly as the user staged them
    if index_entries:
        records = "".join(f"{mode} {sha}\t{path}\0" for mode, sha, path in index_entries)
        result = subprocess.run(
            ["git", "update-index", "--add", "--replace", "-z", "--index-info"],
            input=records.encode("utf-8", "surrogateescape"),
            capture_output=True,
            cwd=repo_root,
        )
        if result.returncode != 0:
            raise ComposeExecutionError(
                f"Failed to stage files for {commit.id}: "
                f"{result.stderr.decode('utf-8', 'replace')}"
            )

    # Apply patch to index
    if patch_content.strip():
        result = subprocess.run(
            ["git", "apply", "--cached", str(patch_file)],
            capture_output=True,
            text=True,
            cwd=repo_root,
        )
        if result.returncode != 0:
            raise ComposeExecutionError(
                f"Failed to apply patch for {commit.id}: {result.stderr}"
            )

    # Verify something is staged
    result = subprocess.run(
        ["git", "diff", "--cached", "--name-only"],
        capture_output=True,
        text=True,
        cwd=repo_root,
    )
    if not result.stdout.strip():
        raise ComposeExecutionError(f"No changes staged after applying {commit.id}")

    if debug:
        staged_files = result.stdout.strip().split("\n")
        print(f"  Staged files: {len(staged_files)}")

    # Write message file
    msg_file = tmp_dir / f"hunknote_compose_msg_{commit.id}_{pid}.txt"
    msg_file.write_text(message)

    # Commit
    result = subprocess.run(
        ["git", "commit", "-F", str(msg_file)],
        capture_output=True,
        text=True,
        cwd=repo_root,
    )
    if result.returncode != 0:
        raise ComposeExecutionError(
            f"Failed to commit {commit.id}: {result.stderr}"
        )

    if debug:
        print(f"  Commit created: {commit.id}")



def find_uncommitted_files(repo_root: Path, snapshot: ComposeSnapshot) -> list[str]:
    """List files whose committed state differs from what was staged.

    Args:
        repo_root: Repository root path
        snapshot: The snapshot taken before the commits were created

    Returns:
        List of file paths, empty if everything staged was committed
    """
    if not snapshot.index_tree:
        return []
    result = subprocess.run(
        ["git", "diff", "--name-only", "--no-renames", "-z", "HEAD", snapshot.index_tree],
        capture_output=True,
        cwd=repo_root,
    )
    return [p for p in result.stdout.decode("utf-8", "replace").split("\0") if p]
