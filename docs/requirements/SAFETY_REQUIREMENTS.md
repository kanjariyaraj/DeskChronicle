# Safety Requirements

Safety is a release blocker. No restore feature ships without satisfying these requirements.

## Mandatory Restore Pipeline

1. Validate snapshot/profile manifest schema and object SHA-256 integrity.
2. Detect current environment, active session type, and available utilities.
3. Build an explicit `RestorePlan` listing every create, replace, `dconf` load, skip, and warning.
4. Classify risk (`low`, `medium`, `high`, `blocked`) with plain-language reasons.
5. Reject path traversal, absolute escapes, special files (FIFOs/sockets/devices), and symlinks escaping approved roots.
6. Require explicit user confirmation for any write operation.
7. Create a fresh pre-restore recovery checkpoint covering all affected supported components.
8. Stage files to a temporary directory before replacing live targets.
9. Record every step in a persistent transaction journal (`.json`) written atomically.
10. Apply settings via supported desktop APIs where possible (`dconf load` for GNOME).
11. Verify applied state (file hashes / readback checks) and report precise status (`planned`, `staged`, `applied`, `verified`, `skipped`, `failed`, `rolled_back`).
12. If a critical step fails, automatically roll back from the pre-restore checkpoint and report exact rollback status.

## Prohibited Behaviors

- Never run the application as root or use broad `sudo`.
- Never execute shell strings (`shell=True`).
- Never execute scripts embedded in imported profiles.
- Never recursively overwrite `$HOME` or blindly delete unknown user files.
- Never silently reset unknown `dconf` keys or ignore missing dependencies.
- Never silently install packages, themes, or extensions.
- Never capture or export SSH/GPG keys, password stores, browser cookies/sessions, wallets, or `.env` secrets by default.
