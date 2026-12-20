# DeskChronicle Roadmap

Milestones are ordered by user safety and verifiable engineering value. Features are only marked complete after passing their exit criteria.

## Phase 0 — Repository Foundation (Current)
- [x] Workspace and Git repository audit (`kanjariyaraj/DeskChronicle`)
- [x] Initial landscape research (`EXISTING_TOOLS.md`, `DE_SUPPORT_MATRIX.md`)
- [x] Requirements, threat model, architecture, and ADRs
- [x] Repository hygiene, templates, and CI workflow

**Exit criteria:** Verified baseline, documented architecture, and clear MVP scope.

## Phase 1 — Safe Core, Detection & Snapshot MVP (Current)
- [x] Domain models, error types, and schema versioning
- [x] Path validation, symlink guard, sensitive-path denylist, safe subprocess runner
- [x] Content-addressed SHA-256 object store and versioned snapshot manifests
- [x] OS / DE / session / utility detection & capability reporting
- [x] Generic XDG and GNOME (`dconf`) adapters
- [x] Named snapshot creation, listing, inspection, and diffing
- [x] CLI (`detect`, `capabilities`, `snapshot`, `storage check`) with JSON output

**Exit criteria:** Users can detect capabilities, capture a real snapshot without modifying the active desktop, list/inspect snapshots, and compare two snapshots. Core logic passes automated tests.

## Phase 2 — Safe Restore Transaction Engine (Current / Verification Needed)
- [x] Dry-run restore plan with per-item risk classification
- [x] Pre-restore recovery checkpoint
- [x] Staged writes with atomic file replacement
- [x] Persistent transaction journal
- [x] Post-restore verification and automatic rollback on failure
- [x] CLI recovery path (`restore plan`, `restore apply`, `restore verify`, `recover`)
- [ ] Real disposable VM verification on live GNOME session (Wayland)

**Exit criteria:** Tested failure injection and rollback in synthetic temp homes AND verified in a disposable GNOME VM.

## Phase 3 — Portable Profile Format (`.dstate`) & Privacy Review
- [ ] Versioned `.dstate` archive export/import specification implementation
- [ ] Archive extraction security guard (zip slip, symlink, bomb, size limits)
- [ ] Best-effort secret scanning report before export
- [ ] Compatibility findings comparing source and target environment
- [ ] Optional `gpg`/`age` encryption integration (no custom cryptography)

## Phase 4 — History Timeline & Optional Git Integration
- [ ] Git-backed history for textual configs and manifests (excluding large binaries)
- [ ] Snapshot tags, notes, pinning, and retention policy enforcement
- [ ] Live desktop drift comparison (`status` / `diff --live`)

## Phase 5 — Additional Desktop Adapters
- [ ] KDE Plasma 6 adapter (`kreadconfig6`/`kwriteconfig6` + validated KConfig files)
- [ ] Xfce adapter (`xfconf-query` + validated config files)
- [ ] Cinnamon, MATE, Budgie, Hyprland, Sway, Niri adapters (each with real tests)

## Phase 6 — GTK4 / Libadwaita GUI
- [ ] Native GTK4 + Libadwaita desktop app calling the exact same application use cases as CLI
- [ ] Overview, Timeline/History, Compare, Restore Center, Profiles, Compatibility, Settings
- [ ] Accessibility review (keyboard navigation, ARIA/ATK labels, contrast)

## Phase 7 — Cross-DE Migration, Automation & Community Release
- [ ] Rule-based cross-DE migration with confidence levels and skipped-item explanations
- [ ] Opt-in debounced change monitoring (`GIO`/`GFileMonitor` or polling fallback)
- [ ] Optional Snapper / Timeshift read-only awareness bridge
- [ ] Packaging (Arch PKGBUILD, `.deb`, `.rpm`, Flatpak permission review)
- [ ] Public beta release checklist and owner approval
