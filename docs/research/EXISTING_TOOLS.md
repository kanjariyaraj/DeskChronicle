# Existing Tools & Landscape Analysis

**Access Date:** 2026-12-20

This document compares existing Linux backup, dotfile, snapshot, and desktop configuration tools so DeskChronicle interoperates with them rather than duplicating their work.

## Competitive & Integration Matrix

| Project / Tool | Upstream URL | Status | License | Scope / Environments | Strengths | Not Aimed At | Integration / Learning | Differentiation Opportunity |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| **SaveDesktop** | https://github.com/vikdevelop/SaveDesktop | Active | GPL-3.0-or-later | GNOME, KDE Plasma, Cinnamon, Budgie, Pantheon, COSMIC, Deepin, MATE, Xfce, Niri, LXQt, Hyprland | Broad DE coverage, Flatpak app+data backup, cloud sync, password-protected archives, GTK4/Libadwaita UI | Git-like timeline, semantic diffs, selective restore transactions with automatic rollback, cross-DE mapping | Learn from packaging/UX and Flathub permission lessons; never copy GPL-3 code into MIT repo | Explainable timeline/diffs, preview-first transactional restore, selective rollback, compatibility intelligence, cross-DE mapping |
| **chezmoi** | https://github.com/twpayne/chezmoi | Active | MIT | Linux, macOS, Windows (CLI) | Go templates, secrets vault integrations (`age`/`gpg`/1Password/etc.), `diff`, `--dry-run`, bootstrapping | GUI desktop state, DE-aware APIs (`dconf`/KConfig/`xfconf`), non-technical users, binary theme assets | Adopt the `diff` + `--dry-run` safety culture; consider optional export bridge later | Desktop-aware adapters, visual/semantic diffing, pre-restore checkpoints & recovery |
| **Nix Home Manager** | https://github.com/nix-community/home-manager | Active | MIT | NixOS, Linux, macOS | Declarative reproducible user environments, strong XDG support | Imperative desktop backup/recovery for non-Nix users | Learn from declarative XDG structuring; optional future export target | Zero Nix requirement; works for ordinary imperative desktops |
| **Timeshift** | https://github.com/linuxmint/timeshift | Active | GPL-3.0 | Linux (rsync / Btrfs) | Simple OS system rollback | Personal/desktop user customization state (excludes `/home` by default) | Future read-only awareness bridge ("create system snapshot first?") | Complementary user-level desktop state protection |
| **Snapper** | https://github.com/openSUSE/snapper | Active | GPL-2.0-or-later | Linux (Btrfs / LVM thin / ext4) | Subvolume snapshots, timeline cleanup, package-manager hooks | Portable profiles, selective setting diffs, cross-DE migration | Future optional read-only check (detected on dev host) | Portable, DE-aware, selective per-component restore |
| **Konsave** | https://github.com/Prayag2/konsave | Community / Plasma-focused | GPL-3.0 | KDE Plasma (mostly config files) | Simple save/apply/export `.knsv` profiles | Multi-DE support, transaction rollback, live-session Plasma safety | Learn from profile layout; note Plasma 6 caveat & live-session overwrite risk | Safe transaction checks, TTY guidance for Plasma, honest compatibility |
| **dconf / GSettings** | https://wiki.gnome.org/Projects/dconf | Core GNOME | LGPL-2.1+ | GNOME / GTK ecosystem | Fast binary database + schema-aware high-level CLI | Cross-DE backup, non-dconf files, delete-aware restore | Core backend for GNOME adapter | Handle additive `dconf load` caveat, missing schemas, and session-bus checks |
| **KDE KConfig** | https://api.kde.org/kconfig-index.html | Core KDE | LGPL-2.0+ | KDE Plasma 5/6 | Plain-text `.rc` files, `kreadconfig6`/`kwriteconfig6` | Full snapshot history or live atomic reload | Backend for future Plasma 6 adapter | Warn about live-session memory overwrite; TTY restore flow |
| **xfconf** | https://docs.xfce.org/xfce/xfconf/start | Core Xfce | GPL-2.0 / LGPL | Xfce | Channel/property XML daemon + `xfconf-query` | Cross-DE or file assets | Backend for future Xfce adapter | Combine channel export with allowlisted files |

## Key Findings That Shaped DeskChronicle

1. **Broad DE coverage alone is not unique.** SaveDesktop already covers 12+ desktop environments and window managers. DeskChronicle must differentiate through **safety, explainability, history/diffs, selective rollback, compatibility intelligence, and portable script-free profiles**.
2. **`dconf load` is additive only and skips schema validation.** Restoring a `dconf` dump without understanding this leaves stale keys behind or risks writing malformed values. Our GNOME adapter must document this clearly and pair dumps with pre-restore checkpoints.
3. **KDE Plasma caches config in memory during a live session.** Overwriting `.rc` files while Plasma is running can be reverted on logout. A future Plasma adapter must detect active sessions and recommend TTY/offline restore where required.
4. **Flatpak sandboxing conflicts with arbitrary host config access.** Requesting `--filesystem=home` defeats the sandbox. Native packages (Arch, `.deb`, `.rpm`) are cleaner for a local recovery tool; any future Flatpak packaging must explicitly document required permissions and trade-offs.
5. **License boundary:** Because DeskChronicle uses the MIT License (already initialized on GitHub), we must never copy code from GPL-licensed tools (`SaveDesktop`, `Timeshift`, `Snapper`, `Konsave`). We only invoke documented CLI interfaces as optional external tools.

## References

- SaveDesktop: https://github.com/vikdevelop/SaveDesktop — https://vikdevelop.github.io/SaveDesktop/
- chezmoi: https://www.chezmoi.io/ — https://github.com/twpayne/chezmoi
- Nix Home Manager: https://nix-community.github.io/home-manager/ — https://github.com/nix-community/home-manager
- Timeshift: https://github.com/linuxmint/timeshift
- Snapper: https://snapper.io/manpages/snapper.html — https://github.com/openSUSE/snapper
- XDG Base Directory Specification: https://specifications.freedesktop.org/basedir/
- dconf / GSettings: https://wiki.gnome.org/Projects/dconf — https://wiki.archlinux.org/title/Dconf
- KDE KConfig: https://api.kde.org/kconfig-index.html — https://develop.kde.org/docs/plasma/widget/configuration/
- Flatpak Sandbox Permissions: https://docs.flatpak.org/en/latest/sandbox-permissions.html
- PyGObject / GTK Python: https://pygobject.gnome.org/
