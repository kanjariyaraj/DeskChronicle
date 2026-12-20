# Changelog

All notable changes to DeskChronicle will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html) once tagged releases begin.

## [Unreleased]

### Added
- Repository foundation documentation: audit, project status, roadmap, research matrix, requirements, architecture, ADRs, threat model, test strategy, and contributor docs.
- Core Python package (`src/deskchronicle`) using standard library only for portability and TTY recovery.
- Security layer: path traversal checks, symlink escape protection, allowlist/denylist policy enforcement, safe subprocess wrapper, and best-effort secret pattern scanner.
- Storage layer: content-addressed SHA-256 object store, versioned JSON snapshot manifests, atomic file replacement helpers, and SQLite-free rebuildable filesystem index (plus optional Git-ready metadata layout design).
- Adapter framework and initial adapters:
  - System/environment detector (OS, release, arch, DE, session, available utilities).
  - Generic XDG adapter (strictly allowlisted, read/capture/diff/plan/apply/verify/rollback).
  - GNOME adapter (`dconf` dump/load via safe subprocess, session-bus check, read-only fallback).
- Restore transaction engine: dry-run restore plan, risk classification, pre-restore recovery checkpoint, temporary staging, operation journal, apply, post-restore verification, and automatic rollback on critical failure.
- CLI (`deskchronicle`) supporting `detect`, `capabilities`, `snapshot`, `diff`, `restore`, `recover`, and `storage check` with human-readable and `--json` output modes.
- Unit, adapter, integration, and security test suite runnable offline with `python3 -m unittest`.
- GitHub community templates and CI workflow.
- Phase 3: Portable `.dstate` profile export, inspect, and import (`deskchronicle profile`) with strict archive security guards (no links, no scripts, no traversal, duplicate/size/ratio limits, SHA-256 verification).
- Phase 4: Optional local-only Git text/manifest history mirror (`history sync-git`), dry-run-first retention pruning (`storage prune`), and read-only live drift detection (`drift`).
- Phase 5: Experimental KDE Plasma 6 (with active-session overwrite warning), Xfce (`xfconf` XML), Hyprland, Sway, Niri, i3, and Cinnamon adapters.
- Phase 6: Optional GTK4 + Libadwaita GUI thin client (`deskchronicle-gui` / `deskchronicle.gui.app`) wired to `DeskChronicleService`.
- Phase 7: Rule-based cross-DE migration preview (`migrate preview`), read-only Snapper/Timeshift awareness (`system-snapshots`), Arch `PKGBUILD` & `.desktop` packaging templates, and Phase 2 disposable GNOME VM verification script (`scripts/verify_gnome_vm.sh`).
