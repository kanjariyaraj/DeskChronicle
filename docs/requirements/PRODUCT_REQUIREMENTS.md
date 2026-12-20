# Product Requirements

## Vision
> "Your Linux desktop. Every change remembered. Every setup recoverable."

DeskChronicle is a local-first Linux desktop state management platform that lets users capture, inspect, compare, selectively restore, and safely migrate desktop customizations.

## Target Users & Core Jobs

1. **New Linux users:** One-click safe backup before experimenting with themes/extensions.
2. **Customization enthusiasts:** Track changes across themes, icons, fonts, panels, and settings.
3. **Power users & developers:** Scriptable CLI, JSON output, readable diffs, precise selective restore.
4. **Recovery users:** Undo a broken theme, update, or tweak using a pre-restore checkpoint or TTY CLI.
5. **Migrators (future):** Export portable, sanitized profiles and preview compatibility on a new machine/DE.

## MVP Functional Requirements (Phase 1–2)

| ID | Requirement | Status |
| --- | --- | --- |
| FR-01 | Detect OS, release, architecture, DE, session type (Wayland/X11), desktop tools, and D-Bus availability. | In progress |
| FR-02 | Report per-adapter capabilities explicitly (`supported`, `experimental`, `partial`, `read-only`, `unsupported`, `unknown`). | In progress |
| FR-03 | Capture named, timestamped snapshots using an allowlist and mandatory sensitive-path denylist. | In progress |
| FR-04 | Store payloads deduplicated by SHA-256 hash in a local content-addressed object store with versioned JSON manifests. | In progress |
| FR-05 | List, inspect, and search snapshots with metadata, labels, notes, and component summaries. | In progress |
| FR-06 | Compare two snapshots (`diff`) showing added, removed, modified, and unchanged components/items, including readable text diffs for config files and `dconf` keys. | In progress |
| FR-07 | Build a dry-run restore plan with per-item actions, risk levels, warnings, and skipped reasons before any write occurs. | In progress |
| FR-08 | Require explicit confirmation before applying a restore plan (`--yes` for non-interactive CLI). | In progress |
| FR-09 | Automatically create a pre-restore recovery checkpoint before applying changes. | In progress |
| FR-10 | Stage changes, record a persistent transaction journal, verify restored state, and roll back automatically on critical failure. | In progress |
| FR-11 | Support selective restore by component ID. | In progress |
| FR-12 | Provide CLI JSON output (`--json`) for automation and GUI integration. | In progress |
| FR-13 | Export/import versioned portable `.dstate` archives with integrity checks and privacy review. | Planned (Phase 3) |
| FR-14 | Native GTK4/Libadwaita GUI using the exact same application use cases. | Planned (Phase 6) |

## Non-Functional Requirements

- **Reliability:** Core + CLI run with Python stdlib only so recovery works even if GUI/venv packages break.
- **Performance:** Low idle footprint (no background daemon required for MVP); SHA-256 deduplication prevents duplicate storage of unchanged assets.
- **Privacy:** Zero telemetry, zero network calls in core operations, deny-by-default exclusions for secret-bearing paths.
- **Portability:** Documented JSON manifests and plain-file object storage readable outside DeskChronicle.
