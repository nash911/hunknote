"""Backward compatibility shim for hunknote.cache.

This module re-exports all symbols from the new hunknote.cache package
to maintain backward compatibility with existing imports.

The cache module has been refactored into a package with the following structure:
- hunknote/cache/models.py: CacheMetadata, ComposeCacheMetadata
- hunknote/cache/paths.py: get_cache_dir, get_message_file, get_hash_file, etc.
- hunknote/cache/utils.py: compute_context_hash, extract_staged_files, get_diff_preview
- hunknote/cache/message.py: save_cache, load_cached_message, load_cache_metadata, etc.
- hunknote/cache/compose.py: save_compose_cache, load_compose_plan, load_compose_metadata, etc.
"""

# Re-export everything from the new package
from hunknote.cache import (
    # Models
    CacheMetadata,
    ComposeCacheMetadata,
    # Path utilities
    get_cache_dir,
    get_compose_hash_file,
    get_compose_hunk_ids_file,
    get_compose_metadata_file,
    get_compose_plan_file,
    get_hash_file,
    get_message_file,
    get_metadata_file,
    get_raw_json_file,
    # General utilities
    compute_context_hash,
    extract_staged_files,
    get_diff_preview,
    # Message cache operations
    invalidate_cache,
    is_cache_valid,
    load_cache_metadata,
    load_cached_message,
    load_raw_json_response,
    save_cache,
    update_message_cache,
    update_metadata_overrides,
    update_staged_hash,
    # Compose cache operations
    invalidate_compose_cache,
    is_compose_cache_valid,
    load_compose_hunk_ids,
    load_compose_metadata,
    load_compose_plan,
    save_compose_cache,
    save_compose_hunk_ids,
)

__all__ = [
    # Models
    "CacheMetadata",
    "ComposeCacheMetadata",
    # Path utilities
    "get_cache_dir",
    "get_compose_hash_file",
    "get_compose_hunk_ids_file",
    "get_compose_metadata_file",
    "get_compose_plan_file",
    "get_hash_file",
    "get_message_file",
    "get_metadata_file",
    "get_raw_json_file",
    # General utilities
    "compute_context_hash",
    "extract_staged_files",
    "get_diff_preview",
    # Message cache operations
    "invalidate_cache",
    "is_cache_valid",
    "load_cache_metadata",
    "load_cached_message",
    "load_raw_json_response",
    "save_cache",
    "update_message_cache",
    "update_metadata_overrides",
    "update_staged_hash",
    # Compose cache operations
    "invalidate_compose_cache",
    "is_compose_cache_valid",
    "load_compose_hunk_ids",
    "load_compose_metadata",
    "load_compose_plan",
    "save_compose_cache",
    "save_compose_hunk_ids",
]
