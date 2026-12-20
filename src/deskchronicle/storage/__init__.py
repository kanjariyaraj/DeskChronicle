"""Content-addressed local snapshot storage."""

from deskchronicle.storage.store import LocalStore, default_store_root, sha256_bytes

__all__ = ["LocalStore", "default_store_root", "sha256_bytes"]
