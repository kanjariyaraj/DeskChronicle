# Security Policy

DeskChronicle handles sensitive user desktop configuration. Security and user data safety are release-blocking concerns.

## Supported Versions

DeskChronicle is currently in early development (`0.1.0-dev`). Security fixes target the `main` branch only.

## Reporting a Vulnerability

Please **do not** open a public GitHub issue for security vulnerabilities (such as path traversal, symlink escapes, command injection, archive exploits, or accidental secret capture).

Instead:
1. Use GitHub's **Private Vulnerability Reporting** on `https://github.com/kanjariyaraj/DeskChronicle/security/advisories/new` (if enabled by the repository owner).
2. Include a clear description, affected component/version, reproduction steps, and potential impact.

> **Maintainer note:** Confirm that Private Vulnerability Reporting is enabled on GitHub and optionally add a dedicated security contact email here before a public beta release.

## Security Commitments

- Least privilege: DeskChronicle runs as the logged-in user; no root daemon is used.
- Safe path handling: all capture, export, and restore operations reject path traversal and symlinks escaping approved roots.
- Safe subprocess execution: external tools (`dconf`, `gsettings`, `git`, etc.) are invoked without a shell, using argument arrays and timeouts.
- Deny-by-default sensitive paths: SSH/GPG keys, password stores, browser cookies/sessions, wallets, and credential files are excluded by default.
- Untrusted profiles: imported profiles are treated as untrusted data; embedded executable scripts are not supported or executed.
- Best-effort secret scanning: warning users about potential secrets before export is planned, but automated scanning is never a guarantee—always review exports manually.
