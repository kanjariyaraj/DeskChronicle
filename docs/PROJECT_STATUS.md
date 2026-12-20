# Project Status

**Last Updated:** 2026-12-20
**Current Phase:** Phase 0 → Phase 2 (Foundation, Safe Core, Adapters, CLI & Restore Engine)
**Version:** `0.1.0-dev`

Status labels: `planned` | `in progress` | `implemented` | `tested` | `experimental` | `blocked`

## Module Status

| Area | Status | Notes |
| --- | --- | --- |
| Repository & workspace audit | tested | Cloned official repo; verified remote and auth |
| Landscape research & ADRs | implemented | Verified against current upstream sources (2026-12-20) |
| Threat model & safety requirements | implemented | Covers path traversal, symlinks, secrets, subprocesses, archives |
| Domain models & errors (`domain/`) | tested | Pure stdlib dataclasses, typed enums, schema versioning |
| Security guards (`security/`) | tested | Path validation, symlink guard, denylist, safe runner, secret scanner |
| Storage engine (`storage/`) | tested | SHA-256 content-addressed store, manifests, atomic writes, journal |
| System detection (`platform/`) | tested | OS, arch, DE, session type, available tools, privacy-minimized fingerprint |
| Generic XDG adapter (`adapters/xdg.py`) | tested (temp home) | Allowlisted config paths only; live-desktop restore pending VM verification |
| GNOME adapter (`adapters/gnome.py`) | tested (mock runner) | `dconf` dump/load via safe runner; live VM restore not yet tested |
| Restore transaction engine (`application/`) | tested (temp home / mock) | Plan, checkpoint, stage, apply, verify, rollback of applied components |
| CLI (`cli/`) | tested | `detect`, `capabilities`, `snapshot`, `diff`, `restore`, `recover`, `storage` |
| Portable `.dstate` archive export/import | planned | Specification documented; implementation next milestone |
| Git-backed history engine | planned | Designed as optional layer for text/manifests only |
| KDE Plasma 6 adapter | planned | Research documented; no fixtures/tests yet |
| Xfce adapter | planned | Research documented; `xfconf-query` not installed locally |
| Cinnamon / Hyprland / Sway / Niri adapters | planned | Require fixtures and real test environments |
| GTK4 / Libadwaita GUI | planned | Architecture selected (ADR-0002); CLI-first for safety verification |
| Cross-DE migration engine | planned | Future phase after ≥2 stable adapters exist |
| Snapper / Timeshift read-only bridge | planned | `snapper` detected on dev host; read-only awareness planned |
| Packaging (Arch / deb / rpm / Flatpak) | planned | Flatpak sandbox limitations documented |

## Verified Compatibility

- No desktop environment has yet passed a live disposable-VM **restore** test.
- Unit, integration, and security tests target synthetic temporary home directories and fake/mocked desktop tools.
