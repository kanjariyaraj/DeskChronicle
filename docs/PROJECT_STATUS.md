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
| Portable `.dstate` archive export/import | tested (temp + security tests) | Deterministic `.tar.gz`, link/traversal/script/bomb/hash guards |
| Git-backed history engine | tested (local temp repo) | Text + manifest only; no binaries; never pushes |
| Retention pruning (`storage prune`) | tested (dry-run + apply) | Protects `pinned` tag; deletes orphan blobs only |
| Live desktop drift (`drift`) | tested (temp home) | Ephemeral read-only capture vs saved snapshot |
| KDE Plasma 6 adapter (`adapters/kde.py`) | experimental (temp tests) | Warns about live-session `.rc` overwrite; VM test pending |
| Xfce adapter (`adapters/xfce.py`) | experimental (temp tests) | Allowlisted XML; `xfconf-query` replay planned; VM pending |
| Hyprland/Sway/Niri/i3/Cinnamon adapters | experimental | Allowlisted config files; Hyprland temp-tested; VM pending |
| GTK4 / Libadwaita GUI (`gui/app.py`) | experimental (import check) | Thin client over `DeskChronicleService`; visual session test pending |
| Cross-DE migration preview (`migration.py`) | tested (unit) | Read-only semantic hints with confidence levels |
| Snapper / Timeshift read-only bridge | tested (`system-snapshots`) | Detects `/usr/bin/snapper`; never runs sudo/rollback |
| Packaging (`packaging/`) | template (unbuilt) | Arch `PKGBUILD` and `.desktop` launcher; clean build test pending |
| Disposable GNOME VM script (`scripts/verify_gnome_vm.sh`) | ready (not yet run) | Requires `--i-am-in-a-disposable-vm` inside a real VM |

## Verified Compatibility

- No desktop environment has yet passed a live disposable-VM **restore** test.
- Unit, integration, and security tests target synthetic temporary home directories and fake/mocked desktop tools.
