# Threat Model

**Last Reviewed:** 2026-12-20

DeskChronicle reads and selectively restores user configuration files inside `$HOME`. Bugs or malicious inputs could destroy user settings, leak secrets, or execute arbitrary code.

## Assets to Protect

1. User's live desktop configuration and personal files under `$HOME`.
2. User secrets (SSH/GPG keys, password stores, keyrings, browser cookies/sessions, cloud tokens, `.env` files).
3. Snapshot store integrity (preventing silent corruption or tampering).
4. Execution integrity (preventing command injection or untrusted script execution).

## Threats & Mitigations

| Threat | Risk | Mitigation (Implemented / Planned) |
| --- | --- | --- |
| **Path traversal (`../../etc/passwd`)** | Critical | `security/paths.py` rejects `..`, null bytes, and resolves paths strictly inside approved capture/restore roots. |
| **Symlink escape attack** | Critical | Reject symlinks pointing outside approved roots during capture and refuse to follow symlink targets when replacing live files. |
| **Special file capture/restore (FIFO/device/socket)** | High | Only regular files (`stat.S_ISREG`) are captured or written. |
| **Accidental secret capture** | High | Conservative allowlist + mandatory denylist (`security/policy.py`) blocking SSH, GPG, keyrings, browsers, cloud creds, histories, `.env`, private keys. Best-effort secret-content scanner warns on suspect patterns. |
| **Command injection via filenames/labels** | Critical | `security/process.py` enforces `shell=False`, argument lists, timeouts, output caps, and minimal safe env. |
| **Partial/corrupted restore leaving broken desktop** | High | Pre-restore recovery checkpoint, atomic same-dir temp replace, SHA-256 verification, persistent transaction journal, automatic rollback. |
| **Setuid / dangerous permissions** | High | Strip setuid/setgid bits (`mode & 0o0777`) on restore; never `chown` or run as root. |
| **Tampered/corrupted object in store** | High | Verify SHA-256 hash on every read before staging or applying. |
| **Malicious archive / zip slip / bomb** | Critical | Planned in Phase 3 `.dstate` importer (entry caps, ratio limits, no links/special files, traversal checks). |
| **Live-session overwrite (e.g., KDE Plasma)** | Medium | Planned in Phase 5 adapter; warn when active DE session caches config in memory. |
| **Concurrent file modification during capture** | Low–Med | Capture hashes the bytes actually read into CAS so manifest hash always matches stored blob. |
| **Log secret leakage** | Medium | Never log file contents or raw `dconf` dump payloads. |
