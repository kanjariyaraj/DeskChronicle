<div align="center">

# DeskChronicle

### Your Linux desktop. Every change remembered. Every setup recoverable.

**Local-first desktop state management, versioned snapshots, semantic diffs, safe transactional restores, portable profiles, and cross-desktop migration previews.**

[![License: MIT](https://img.shields.io/badge/License-MIT-2563eb.svg?style=flat-square)](LICENSE)
[![Python 3.11+](https://img.shields.io/badge/Python-3.11%2B-3776AB.svg?style=flat-square&logo=python&logoColor=white)](pyproject.toml)
[![Core Deps: Zero](https://img.shields.io/badge/Core%20Deps-Zero%20(stdlib)-16a34a.svg?style=flat-square)](docs/DECISIONS/0001-stdlib-python-core.md)
[![Tests: 25 Passing](https://img.shields.io/badge/Tests-25%20Passing-16a34a.svg?style=flat-square)](docs/testing/COMPATIBILITY_TESTING.md)
[![Status: Pre-Alpha](https://img.shields.io/badge/Status-0.1.0--dev%20(Pre--Alpha)-d97706.svg?style=flat-square)](docs/PROJECT_STATUS.md)
[![CI](https://github.com/kanjariyaraj/DeskChronicle/actions/workflows/ci.yml/badge.svg?style=flat-square)](https://github.com/kanjariyaraj/DeskChronicle/actions/workflows/ci.yml)

<p>
  <a href="#the-problem">The Problem</a> •
  <a href="#the-solution">The Solution</a> •
  <a href="#feature-highlights">Features</a> •
  <a href="#how-it-works">Architecture</a> •
  <a href="#how-to-use">How to Use</a> •
  <a href="#supported-environments">Support Matrix</a> •
  <a href="#safety--privacy">Safety</a> •
  <a href="#documentation">Docs</a>
</p>

</div>

---

> **Honest Pre-Alpha Notice (`0.1.0-dev`):** Every core engine, adapter, `.dstate` archive guard, Git history mirror, retention pruner, drift detector, migration previewer, and GTK4/Libadwaita GUI shell is implemented and backed by **`25/25` automated unit, security, adapter, and failure-injection tests**. Live disposable-VM restore testing, visual GUI testing, and clean-chroot package builds are still pending — do not rely on DeskChronicle as your only backup for irreplaceable setups yet.

---

## The Problem

Customizing a Linux desktop is one of Linux's biggest strengths — until a tweak, theme, or update breaks your session:

| Pain Point | What Usually Goes Wrong |
| --- | --- |
| **No change history** | You tweak GTK settings, fonts, or `dconf` keys and forget what changed since last week. |
| **All-or-nothing restores** | Full-archive restores overwrite unrelated newer files, leave stale keys behind, or fail halfway with no undo. |
| **Secrets mixed with configs** | `~/.config` and `~/.local/share` sit next to browser cookies, keyrings, tokens, and SSH/GPG keys. |
| **Hidden caveats** | `dconf load` is additive and skips schema checks; KDE Plasma overwrites `.rc` edits from memory on logout. |
| **Wrong tool layer** | OS snapshot tools (Timeshift/Snapper) intentionally skip user setups; dotfile managers assume Git/templates. |
| **Fragile recovery** | When your GUI or Python virtualenv breaks, heavy desktop utilities can fail to launch at all. |

---

## The Solution

**DeskChronicle** treats Linux desktop customization as **versioned, inspectable, recoverable state** — local-first, least-privilege, and honest about every limitation.

- **Capture safely** — allowlisted configs & scoped desktop APIs stored in a deduplicated **SHA-256 content-addressed store**.
- **Understand every change** — snapshot-to-snapshot `diff` and read-only live desktop `drift` checks with unified diffs.
- **Restore without fear** — dry-run `restore plan` → explicit confirmation → automatic `pre_restore_checkpoint` → atomic same-filesystem writes → persistent journal → SHA-256 verification → **automatic rollback** of applied components on failure.
- **Share without scripts** — deterministic, checksummed **`.dstate`** archives with strict extraction guards (no symlinks, no hardlinks, no traversal, no embedded executable scripts, bomb/ratio limits).
- **Recover even from a TTY** — core and CLI use **zero third-party Python dependencies** (`stdlib` only).

---

## Feature Highlights

| Phase | Feature | CLI / Entrypoint | Status |
| --- | --- | --- | --- |
| **1** | OS, DE, session, D-Bus & tool detection | `deskchronicle detect` | Tested |
| **1** | Honest per-adapter capability reporting | `deskchronicle capabilities` | Tested |
| **1** | Deduplicated SHA-256 snapshots + tags + notes | `snapshot create / list / show` | Tested |
| **1** | Unified text & component snapshot diffs | `diff <old> <new>` | Tested |
| **2** | Dry-run restore plan, risk ratings, checkpoints, journal, verify & rollback | `restore plan / apply / verify`, `recover` | Tested *(VM script ready)* |
| **3** | Script-free portable `.dstate` profile export, inspect & import | `profile export / inspect / import` | Tested *(security suite)* |
| **4** | Optional local-only Git mirror (text + manifest only, no binaries/push) | `history sync-git` | Tested |
| **4** | Dry-run-first retention pruning (protects `pinned` tag & orphan check) | `storage check / prune` | Tested |
| **4** | Read-only live desktop drift comparison | `drift <snapshot_id>` | Tested |
| **5** | 9 desktop/WM adapters (XDG, GNOME, KDE 6, Xfce, Hyprland, Sway, Niri, i3, Cinnamon) | Auto-selected by DE | Experimental |
| **6** | Optional native GTK4 + Libadwaita GUI shell | `deskchronicle-gui` | Experimental *(shell)* |
| **7** | Cross-DE semantic migration preview with confidence levels | `migrate preview` | Tested *(read-only)* |
| **7** | Read-only Snapper / Timeshift host awareness | `system-snapshots` | Tested *(no sudo)* |
| **7** | Arch/CachyOS `PKGBUILD` & `.desktop` launcher templates | `packaging/` | Template *(unbuilt)* |

---

## How DeskChronicle Compares

DeskChronicle **complements** existing tools rather than trying to replace them:

| Tool | Primary Strength | How DeskChronicle Differs |
| --- | --- | --- |
| **[SaveDesktop](https://github.com/vikdevelop/SaveDesktop)** | Broad 12+ DE archive backups, Flatpak app data, cloud sync | Adds **readable diffs, drift checks, selective transactional restores, rollback checkpoints, and script-free `.dstate` profiles** |
| **[chezmoi](https://github.com/twpayne/chezmoi)** | Template-driven cross-platform dotfiles & secret vaults | Adds **DE-aware adapters (`dconf`, KConfig, `xfconf` XML), zero template setup, and automatic pre-restore recovery points** |
| **[Timeshift](https://github.com/linuxmint/timeshift) / [Snapper](https://github.com/openSUSE/snapper)** | Full OS / filesystem rollback (`rsync`, Btrfs, LVM) | Focuses on **user-level desktop state, semantic diffs, and portable profiles** (plus read-only host detection) |
| **[Nix Home Manager](https://nix-community.github.io/home-manager/)** | Declarative reproducible user environments on Nix | Works on **ordinary imperative Linux distros** with zero Nix requirement |

See [docs/research/EXISTING_TOOLS.md](docs/research/EXISTING_TOOLS.md) for verified upstream details and licensing notes.

---

## How It Works

### Layered Architecture

The CLI and optional GTK4/Libadwaita GUI both call the exact same `DeskChronicleService`, keeping all validation, policy checks, and rollback logic in one place.

```mermaid
flowchart TB
    subgraph UI["Presentation Layer"]
        CLI["CLI (deskchronicle)<br/>Zero dependencies"]
        GUI["Optional GTK4 / Libadwaita GUI<br/>(deskchronicle-gui)"]
    end

    SVC["Application Layer<br/>DeskChronicleService · Diff · Drift · Retention · Migration"]

    subgraph CORE["Adapters, Storage & Platform"]
        AD["9 Adapters<br/>XDG · GNOME · KDE 6 · Xfce<br/>Hyprland · Sway · Niri · i3 · Cinnamon"]
        ST["Storage Layer<br/>SHA-256 CAS · JSON Manifests<br/>.dstate Archives · Local Git Mirror"]
        PL["Platform Layer<br/>OS/DE/Session/D-Bus Detect<br/>Snapper & Timeshift Read-Only"]
    end

    SEC["Security & Domain Layer<br/>Traversal & Symlink Guards · Sensitive Denylist · Secret Scanner · SafeRunner (shell=False)"]

    CLI --> SVC
    GUI -.optional thin client.-> SVC
    SVC --> AD
    SVC --> ST
    SVC --> PL
    AD --> SEC
    ST --> SEC
```

### Safe Restore Transaction State Machine

Nothing on your live desktop is touched during `restore plan`. Every write is preceded by a recovery checkpoint and journaled to disk.

```mermaid
stateDiagram-v2
    [*] --> planned: restore plan (read-only)
    planned --> checkpointing: restore apply (confirmed)
    checkpointing --> applying: pre_restore_checkpoint saved
    checkpointing --> failed: checkpoint failed (no writes made)
    applying --> verifying: atomic replace / dconf load
    verifying --> verified: SHA-256 / readback OK
    applying --> rolling_back: apply error
    verifying --> rolling_back: verify error
    rolling_back --> rolled_back: applied components reverted
    rolling_back --> rollback_failed: manual recover instructions saved
    verified --> [*]
    rolled_back --> [*]
```

---

## How to Use

### Setup (Zero Installation Required)

Requires **Linux** and **Python 3.11+**. Core and CLI need **no** `pip install` or root privileges.

```bash
git clone https://github.com/kanjariyaraj/DeskChronicle.git
cd DeskChronicle
PYTHONPATH=src python3 -m deskchronicle --help
```

> **Global flags on every command:**
> - `--store /path/to/store` — use a custom local store (default: `$XDG_DATA_HOME/deskchronicle`)
> - `--json` — emit clean machine-readable JSON output

### Quick Command Reference

| Goal | Command |
| --- | --- |
| Detect OS, DE, session, D-Bus & tools | `PYTHONPATH=src python3 -m deskchronicle detect` |
| Check honest per-adapter capabilities | `PYTHONPATH=src python3 -m deskchronicle capabilities` |
| Create a named snapshot | `PYTHONPATH=src python3 -m deskchronicle snapshot create --name "baseline" --tag pinned` |
| Capture a single component | `PYTHONPATH=src python3 -m deskchronicle snapshot create --name "gtk" --component xdg:desktop-appearance` |
| List / inspect snapshots | `PYTHONPATH=src python3 -m deskchronicle snapshot list` / `snapshot show <id>` |
| Compare two snapshots | `PYTHONPATH=src python3 -m deskchronicle diff <old_id> <new_id>` |
| Check live desktop drift vs snapshot | `PYTHONPATH=src python3 -m deskchronicle drift <snapshot_id>` |
| Preview a restore (read-only) | `PYTHONPATH=src python3 -m deskchronicle restore plan <snapshot_id> [--component <cid>]` |
| Apply a reviewed restore plan | `PYTHONPATH=src python3 -m deskchronicle restore apply <plan_id>` |
| Verify or undo a restore | `PYTHONPATH=src python3 -m deskchronicle restore verify <tx_id>` / `recover <tx_id>` |
| Export / inspect / import `.dstate` | `profile export <id> --output out.dstate` / `profile inspect out.dstate` / `profile import out.dstate` |
| Mirror text + manifest to local Git | `PYTHONPATH=src python3 -m deskchronicle history sync-git <id> --repo ~/dc-history` |
| Check store integrity | `PYTHONPATH=src python3 -m deskchronicle storage check` |
| Preview / apply retention pruning | `PYTHONPATH=src python3 -m deskchronicle storage prune --keep-last 10 [--apply]` |
| Preview cross-DE migration hints | `PYTHONPATH=src python3 -m deskchronicle migrate preview <id> --target kde` |
| Check Snapper / Timeshift status | `PYTHONPATH=src python3 -m deskchronicle system-snapshots` |
| Launch optional GTK4/Libadwaita GUI | `PYTHONPATH=src python3 -m deskchronicle.gui.app` *(requires PyGObject + GTK4 + libadwaita)* |

<details>
<summary><strong>Example workflow: Snapshot → Tweak → Drift → Safe Restore → Undo</strong></summary>

```bash
# 1. Inspect environment & capabilities (read-only)
PYTHONPATH=src python3 -m deskchronicle detect
PYTHONPATH=src python3 -m deskchronicle capabilities

# 2. Save a pinned baseline snapshot
PYTHONPATH=src python3 -m deskchronicle snapshot create \
  --name "baseline" \
  --note "Before testing new theme and fonts" \
  --tag pinned

# 3. Later, see what drifted on your live desktop
PYTHONPATH=src python3 -m deskchronicle drift <baseline_id>

# 4. Preview restoring only appearance settings (zero writes!)
PYTHONPATH=src python3 -m deskchronicle restore plan <baseline_id> \
  --component xdg:desktop-appearance

# 5. Apply after review (creates automatic pre_restore_checkpoint first)
PYTHONPATH=src python3 -m deskchronicle restore apply <plan_id>

# 6. Verify or undo using the saved checkpoint
PYTHONPATH=src python3 -m deskchronicle restore verify <transaction_id>
PYTHONPATH=src python3 -m deskchronicle recover <transaction_id>
```

</details>

<details>
<summary><strong>Example workflow: Portable <code>.dstate</code> profile sharing & verification</strong></summary>

```bash
# Export a deterministic, checksummed, script-free profile archive
PYTHONPATH=src python3 -m deskchronicle profile export <snapshot_id> \
  --output my-desktop.dstate \
  --license MIT \
  --note "Clean minimal setup"

# Inspect compatibility hints & verify SHA-256 hashes (no import yet)
PYTHONPATH=src python3 -m deskchronicle profile inspect my-desktop.dstate

# Import into local store only (does NOT modify your live desktop)
PYTHONPATH=src python3 -m deskchronicle profile import my-desktop.dstate

# Preview before applying anything
PYTHONPATH=src python3 -m deskchronicle restore plan <imported_snapshot_id>
```

</details>

<details>
<summary><strong>Local store layout (human-readable even without DeskChronicle)</strong></summary>

```text
~/.local/share/deskchronicle/
├── objects/
│   └── <sha256[0:2]>/<sha256>   # Deduplicated content-addressed payload blobs
├── snapshots/
│   └── <snapshot_id>/
│       └── manifest.json        # Versioned JSON manifest + environment metadata
├── plans/
│   └── <plan_id>.json           # Persisted dry-run restore plan
└── transactions/
    └── <transaction_id>.json    # Persistent restore/rollback journal
```

</details>

<details>
<summary><strong>Phase 2: Disposable GNOME Wayland VM verification script</strong></summary>

Only run inside a **disposable GNOME Wayland VM or isolated test user** (never your daily desktop):

```bash
./scripts/verify_gnome_vm.sh --i-am-in-a-disposable-vm
```

It uses an isolated `/tmp` store, tests `detect` → `snapshot` → `diff` → `restore plan/apply/verify` → `recover` on the benign `color-scheme` key, and restores your original setting at the end.

</details>

---

## Supported Environments

DeskChronicle only promotes an adapter to **`supported`** after a real restore + rollback test inside a disposable VM matching that desktop environment.

| Environment | Adapter ID | Method | Status | Notes / Tested On |
| --- | --- | --- | --- | --- |
| **Generic XDG** | `xdg` | Allowlisted files | Experimental | Temp-home tested on CachyOS x86_64 |
| **GNOME** | `gnome` | Scoped `dconf` dump/load | Experimental | Mocked runner tested; CachyOS / GNOME Shell 51.2 / Wayland (**live VM pending**) |
| **KDE Plasma 6** | `kde` | Allowlisted KConfig `.rc` | Experimental | Live-session cache warning + `HIGH` risk flag (**live VM pending**) |
| **Xfce** | `xfce` | Allowlisted `xfconf` XML | Experimental | Warns about `xfconfd` cache; `xfconf-query` planned (**live VM pending**) |
| **Hyprland** | `hyprland` | Allowlisted `.conf` | Experimental | Temp-home tested; excludes autostart scripts (**live VM pending**) |
| **Sway** | `sway` | `.config/sway/config` | Experimental | Config file only (**live VM pending**) |
| **Niri** | `niri` | `.config/niri/config.kdl` | Experimental | Config file only (**live VM pending**) |
| **i3** | `i3` | `.config/i3/config` | Experimental | Config file only (**live VM pending**) |
| **Cinnamon** | `cinnamon` | GTK appearance files | Experimental | Cinnamon `dconf` subtree planned (**live VM pending**) |

See [docs/research/DE_SUPPORT_MATRIX.md](docs/research/DE_SUPPORT_MATRIX.md) and [docs/testing/COMPATIBILITY_TESTING.md](docs/testing/COMPATIBILITY_TESTING.md).

---

## Safety & Privacy

| Guarantee | How It Is Enforced |
| --- | --- |
| **Least privilege** | Runs strictly as the logged-in user; no root daemon, never calls `sudo`. |
| **Shell-free commands** | External tools use `shell=False` argument lists, timeouts, and output caps (`SafeRunner`). |
| **Path & symlink safety** | Rejects `..`, absolute overrides, backslashes, null bytes, FIFOs/devices/sockets, and symlinks escaping `$HOME`. |
| **Safe permissions** | Strips setuid/setgid/sticky bits (`mode & 0o0777`) on restore; never runs `chown`. |
| **Sensitive paths denied** | Excludes `.ssh`, `.gnupg`, `.pki`, `.password-store`, keyrings, `kwalletd`, browsers, shell histories, `.aws`, `.azure`, `.kube`, `.docker/config.json`, `.config/gh/hosts.yml`, `.config/rclone`, `.env`, `*.pem`, `*.key`, SSH key filenames. |
| **Secret scanning** | Best-effort scanner flags private key headers, GitHub/AWS tokens, and secret assignments without printing matched values. Always review exports manually. |
| **Safe `.dstate` archives** | Rejects symlinks, hardlinks, scripts, unexpected paths, duplicate entries, oversized payloads, and decompression-bomb compression ratios; verifies every SHA-256 hash. |
| **Local-first & private** | Zero accounts, zero cloud uploads, zero analytics, zero network calls in core operations. |

Read [docs/architecture/THREAT_MODEL.md](docs/architecture/THREAT_MODEL.md) and [SECURITY.md](SECURITY.md) for details and vulnerability reporting.

---

## Testing

All tests run completely offline inside isolated temporary directories — **never** against your real `$HOME`:

```bash
PYTHONPATH=src python3 -m unittest discover -s tests -v
```

Latest verified result: **`25/25` tests passing in `0.093s`** covering storage integrity, environment detection, path/symlink/FIFO/secret/subprocess guards, `.dstate` archive security, all core adapters, Git mirror, retention pruning, live drift, migration previews, failure-injection rollback, and CLI JSON output.

---

## Project Structure

```text
DeskChronicle/
├── src/deskchronicle/
│   ├── domain/          # Typed dataclasses, enums, errors, schema version
│   ├── security/        # Path guards, symlink protection, denylist, secret scanner, SafeRunner
│   ├── platform/        # Read-only OS/DE/session detection & Snapper/Timeshift awareness
│   ├── storage/         # SHA-256 CAS store, manifests, journals, optional local Git mirror
│   ├── profiles/        # Deterministic, script-free .dstate export/inspect/import + guards
│   ├── adapters/        # DesktopAdapter contract + 9 desktop/WM adapters
│   ├── application/     # DeskChronicleService, diff, drift, retention prune, migration preview
│   ├── cli/             # Zero-dependency argparse CLI (human + --json modes)
│   └── gui/             # Optional GTK4 + Libadwaita thin client
├── tests/               # unit/ · security/ · adapters/ · integration/
├── scripts/             # verify_gnome_vm.sh (Phase 2 disposable VM helper)
├── packaging/           # Arch/CachyOS PKGBUILD & .desktop templates (unbuilt)
├── docs/                # Audit, research, requirements, architecture, ADRs, testing, guides
├── .github/             # Issue/PR templates and CI workflow
└── pyproject.toml       # Metadata, entrypoints, optional dev/gui extras, ruff/mypy config
```

---

## Documentation

| Category | Links |
| --- | --- |
| **Status & History** | [PROJECT_STATUS.md](docs/PROJECT_STATUS.md) · [REPOSITORY_AUDIT.md](docs/REPOSITORY_AUDIT.md) · [ROADMAP.md](ROADMAP.md) · [CHANGELOG.md](CHANGELOG.md) |
| **Research** | [EXISTING_TOOLS.md](docs/research/EXISTING_TOOLS.md) · [DE_SUPPORT_MATRIX.md](docs/research/DE_SUPPORT_MATRIX.md) · [TECHNICAL_CONSTRAINTS.md](docs/research/TECHNICAL_CONSTRAINTS.md) |
| **Requirements** | [PRODUCT_REQUIREMENTS.md](docs/requirements/PRODUCT_REQUIREMENTS.md) · [SAFETY_REQUIREMENTS.md](docs/requirements/SAFETY_REQUIREMENTS.md) · [PRIVACY_REQUIREMENTS.md](docs/requirements/PRIVACY_REQUIREMENTS.md) |
| **Architecture & ADRs** | [SYSTEM_ARCHITECTURE.md](docs/architecture/SYSTEM_ARCHITECTURE.md) · [RESTORE_TRANSACTION_DESIGN.md](docs/architecture/RESTORE_TRANSACTION_DESIGN.md) · [ADAPTER_API.md](docs/architecture/ADAPTER_API.md) · [PROFILE_FORMAT.md](docs/architecture/PROFILE_FORMAT.md) · [ADRs](docs/DECISIONS/) |
| **Security** | [THREAT_MODEL.md](docs/architecture/THREAT_MODEL.md) · [SECURITY.md](SECURITY.md) |
| **Guides & Testing** | [USER_GUIDE.md](docs/user/USER_GUIDE.md) · [RESTORE_AND_RECOVERY.md](docs/user/RESTORE_AND_RECOVERY.md) · [DEVELOPMENT_SETUP.md](docs/developer/DEVELOPMENT_SETUP.md) · [TEST_STRATEGY.md](docs/testing/TEST_STRATEGY.md) · [COMPATIBILITY_TESTING.md](docs/testing/COMPATIBILITY_TESTING.md) |

---

## Roadmap — What's Next

- [ ] Execute `scripts/verify_gnome_vm.sh --i-am-in-a-disposable-vm` on a real GNOME Wayland VM
- [ ] Visual & accessibility testing of the GTK4/Libadwaita GUI (`deskchronicle-gui`)
- [ ] Clean-chroot build verification for `packaging/PKGBUILD` + evaluate `.deb`/`.rpm`
- [ ] Live VM testing for KDE Plasma 6, Xfce, Hyprland, Sway, Niri, i3, and Cinnamon
- [ ] Optional `gpg`/`age` encryption wrapper for `.dstate` profiles (no custom crypto)

---

## Contributing & License

Pull requests, bug reports, security reviews, and live VM compatibility reports are welcome! Read [CONTRIBUTING.md](CONTRIBUTING.md), [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md), and [SUPPORT.md](SUPPORT.md).

<div align="center">

Released under the **[MIT License](LICENSE)** · Copyright © 2026 Kanzariya Raj

</div>
