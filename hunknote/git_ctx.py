"""Backward compatibility shim for hunknote.git_ctx.

This module re-exports all symbols from the new hunknote.git package
to maintain backward compatibility with existing imports.

The git_ctx module has been refactored into a package with the following structure:
- hunknote/git/exceptions.py: GitError, NoStagedChangesError
- hunknote/git/runner.py: _run_git_command, get_repo_root
- hunknote/git/branch.py: get_branch, get_last_commits
- hunknote/git/merge.py: is_merge_in_progress, get_merge_head, get_merge_source_branch,
                         has_unresolved_conflicts, get_conflicted_files, get_merge_state
- hunknote/git/status.py: get_status, get_staged_status, _get_staged_files_list
- hunknote/git/diff.py: get_staged_diff, get_staged_hash, _should_exclude_file, DEFAULT_DIFF_EXCLUDE_PATTERNS
- hunknote/git/context.py: build_context_bundle, _parse_file_changes, _format_merge_state
"""

# Re-export everything from the new package
from hunknote.git import (
    # Exceptions
    GitError,
    NoStagedChangesError,
    # Runner
    _run_git_command,
    get_repo_root,
    # Branch
    get_branch,
    get_last_commits,
    # Merge
    is_merge_in_progress,
    get_merge_head,
    get_merge_source_branch,
    has_unresolved_conflicts,
    get_conflicted_files,
    get_merge_state,
    # Status
    get_status,
    get_staged_status,
    _get_staged_files_list,
    # Diff
    get_staged_diff,
    get_staged_hash,
    _should_exclude_file,
    DEFAULT_DIFF_EXCLUDE_PATTERNS,
    # Context
    build_context_bundle,
    _parse_file_changes,
    _format_merge_state,
)

__all__ = [
    # Exceptions
    "GitError",
    "NoStagedChangesError",
    # Runner
    "_run_git_command",
    "get_repo_root",
    # Branch
    "get_branch",
    "get_last_commits",
    # Merge
    "is_merge_in_progress",
    "get_merge_head",
    "get_merge_source_branch",
    "has_unresolved_conflicts",
    "get_conflicted_files",
    "get_merge_state",
    # Status
    "get_status",
    "get_staged_status",
    "_get_staged_files_list",
    # Diff
    "get_staged_diff",
    "get_staged_hash",
    "_should_exclude_file",
    "DEFAULT_DIFF_EXCLUDE_PATTERNS",
    # Context
    "build_context_bundle",
    "_parse_file_changes",
    "_format_merge_state",
]
