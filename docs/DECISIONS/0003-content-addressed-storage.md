# ADR-0003: Content-Addressed Store + Versioned JSON Manifests (Optional Git Layer)

- **Status:** Accepted
- **Date:** 2026-12-20

## Context
Desktop state combines small textual configs (`dconf` INI dumps, `.conf`, `.ini`, JSON, TOML) with potentially large binary assets (wallpapers, icons, fonts). Putting large binaries directly in Git bloats repository history.

## Decision
Store snapshot payloads in a **SHA-256 content-addressed object store** (`objects/<prefix>/<sha256>`) referenced by **versioned JSON manifests** (`snapshots/<id>/manifest.json`). Keep transaction journals in `transactions/<id>.json`. Design manifests as clean, sorted JSON so a later phase can mirror textual configs and manifests into an optional Git repository without storing large binaries in Git.

## Consequences
- Automatic deduplication of unchanged files and `dconf` dumps.
- Trivial integrity verification (re-hash every object against manifest).
- Human-inspectable even without DeskChronicle installed.
- Rebuildable state with no opaque binary index database required in MVP.
