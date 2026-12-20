# Portable Profile Format (`.dstate`) — Draft Specification

> **Status:** Draft specification (`planned` for Phase 3). Not yet implemented in CLI.

## Goals

- Human-inspectable, versioned, checksummed archive format.
- Readable outside DeskChronicle using standard tools (`tar` / `unzip` + `json`).
- **No embedded executable scripts.** Profiles are strictly declarative data.
- Clear distinction between portable preferences and machine-specific values.

## Proposed Archive Structure

A `.dstate` file is a compressed archive (e.g., deterministic `.tar.gz` or `.zip`) containing:

```text
manifest.json          # Format version, min reader version, provenance, environment, hashes
objects/<sha256>       # Content-addressed payload blobs
compatibility.json     # Hints, required themes/icons/fonts, known limitations
```

## Security Requirements for Phase 3 Importer

- Reject absolute paths, `..` traversal segments, duplicate entry names, hardlinks, symlinks, FIFOs, sockets, and device nodes.
- Enforce maximum single-file size, total uncompressed size, compression ratio limit (decompression bomb protection), and max entry count.
- Verify SHA-256 of every extracted object against `manifest.json` before staging.
- Run best-effort secret scan on export and warn user clearly before writing portable archive.
- Optional encryption via established external tools (`gpg` or `age`)—never custom cryptography.
