# System Architecture

DeskChronicle follows a clean layered architecture where both the CLI (implemented now) and the future GTK4/Libadwaita GUI call the same application service.

```text
Presentation Layer:   cli/main.py   |   (future) gui/
                            \             /
Application Layer:    application/service.py  (DeskChronicleService)
                      application/diff.py     (Snapshot comparison)
                      application/restore.py  (Restore transaction engine)
                            |
        +-------------------+-------------------+
        |                   |                   |
Adapter Layer:        Storage Layer:      Platform Layer:
adapters/base.py      storage/store.py    platform/detect.py
adapters/xdg.py       (CAS + manifests    (OS, DE, session,
adapters/gnome.py      + plans + journal   tool probing)
(future) kde, xfce     + atomic I/O)
        |                   |                   |
        +-------------------+-------------------+
                            |
Security & Domain:    security/paths.py   (traversal, symlink, special files)
                      security/policy.py  (sensitive-path denylist, secret scan)
                      security/process.py (shell-free subprocess wrapper)
                      domain/models.py    (typed dataclasses, enums, errors)
```

## Layer Responsibilities

- **domain/**: Pure immutable/typed models, enums, schema version constants, and explicit exception hierarchy. No filesystem or subprocess side effects.
- **security/**: Reusable guards for path normalization, root confinement, symlink rejection, denylist matching, secret-pattern detection, and shell-free subprocess execution with timeouts and output caps.
- **platform/**: Read-only environment detection (OS, release, arch, DE, session type, D-Bus presence, installed utilities).
- **storage/**: Local repository layout under `$XDG_DATA_HOME/deskchronicle` (or user-provided `--store`), SHA-256 content-addressed objects, versioned JSON manifests, restore plans, transaction journals, and atomic write helpers.
- **adapters/**: Isolated DE/component plugins declaring explicit capabilities. All DE-specific paths and commands stay inside adapters.
- **application/**: Orchestrates detection, snapshot capture, diffing, restore planning, checkpointing, transactional apply, verification, and rollback.
- **cli/**: Thin `argparse` frontend with human-readable and `--json` output modes and strict confirmation gates.

## Local Store Layout

```text
<store_root>/
  objects/
    <sha256[0:2]>/<sha256>     # Deduplicated immutable payload blobs
  snapshots/
    <snapshot_id>/
      manifest.json            # Versioned snapshot manifest
  plans/
    <plan_id>.json             # Persisted dry-run RestorePlan
  transactions/
    <tx_id>.json               # Persistent RestoreTransaction journal
  staging/                     # Temporary staging directory during apply
```
