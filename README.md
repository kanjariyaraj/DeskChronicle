<div align="center">

# DeskChronicle

### Your Linux desktop. Every change remembered. Every setup recoverable.

[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![Python 3.11+](https://img.shields.io/badge/Python-3.11%2B-3776AB.svg?logo=python&logoColor=white)](pyproject.toml)
[![Core Dependencies: Zero](https://img.shields.io/badge/Core%20Dependencies-Zero%20(stdlib)-2ea44f.svg)](docs/DECISIONS/0001-stdlib-python-core.md)
[![Status: Pre-Alpha](https://img.shields.io/badge/Status-Pre--Alpha%20(0.1.0--dev)-orange.svg)](docs/PROJECT_STATUS.md)
[![CI](https://github.com/kanjariyaraj/DeskChronicle/actions/workflows/ci.yml/badge.svg)](https://github.com/kanjariyaraj/DeskChronicle/actions/workflows/ci.yml)

Local-first Linux desktop state management with content-addressed snapshots, readable diffs, preview-first selective restores, pre-restore recovery checkpoints, and honest desktop capability reporting.

[The Problem](#the-problem) · [The Solution](#the-solution) · [How It Works](#how-it-works) · [How to Use](#how-to-use) · [Safety & Privacy](#safety--privacy-by-design) · [Support Matrix](#supported-environments-honest-matrix) · [Documentation](#documentation)

</div>

> **Early Development Notice (`0.1.0-dev`):** Core engine, detection, snapshots, diffs, transactional restores, portable `.dstate` profiles, optional local Git history, retention pruning, live drift checks, KDE/Xfce/WM adapters, GTK4/Libadwaita GUI shell, cross-DE migration previews, and read-only Snapper/Timeshift awareness are implemented (`25/25` automated tests passing). **Live disposable-VM restore verification and visual GUI testing are still pending.** Do not rely on DeskChronicle as your only backup for irreplaceable configurations yet.

---

## The Problem

Customizing a Linux desktop is fun — until something breaks. Today, ordinary users and power users run into the same painful gaps:

1. **One bad tweak or update breaks your setup.** Changing a theme, font, GTK setting, or `dconf` key can leave your desktop inconsistent, with no easy "what changed since yesterday?" view.
2. **All-or-nothing restores are risky.** Restoring a full archive can silently overwrite newer unrelated files, leave stale keys behind, or fail halfway through without a way back.
3. **Config data is mixed with sensitive secrets.** `~/.config` and `~/.local/share` sit right next to browser cookies, keyrings, tokens, and SSH/GPG keys — copying everything blindly risks leaking private data.
4. **Tools don't tell you what won't restore.** Commands like `dconf load` are additive, skip schema checks, and fail without D-Bus. Most backup utilities hide these caveats behind a single "Restore" button.
5. **System snapshots don't solve user-level customization history.** Tools like Timeshift protect the OS (intentionally excluding personal user setups), while dotfile managers assume every user wants Git templates and symlinks.
6. **Recovery breaks when your GUI breaks.** If a desktop session fails to load, a recovery tool that depends on heavy GUI or virtual-environment packages may not even launch.

---

## The Solution

**DeskChronicle** treats your desktop preferences like versioned, reviewable, recoverable state — without forcing you into accounts, clouds, root daemons, or complex dotfile workflows.

| Problem | DeskChronicle's Solution |
| --- | --- |
| "I forgot what I changed." | **Named snapshots & unified diffs** (`snapshot` + `diff`) show added, removed, and modified files and `dconf` keys. |
| "Restore might overwrite something important." | **Preview-first `restore plan`** lists every action, risk level (`low`/`medium`/`high`/`blocked`), and caveat before touching a single file. |
| "I only want one setting back." | **Selective component restore** (`--component`) restores just what you choose (e.g., `xdg:desktop-appearance` without touching `gnome:interface`). |
| "What if a restore fails halfway?" | **Pre-restore checkpoint + atomic writes + journal + automatic rollback** records every operation and reverts applied components on failure. |
| "Backup tools might grab my passwords or SSH keys." | **Allowlist + mandatory denylist + best-effort secret scanner** excludes sensitive paths by default and warns before sharing. |
| "Will this actually work on my desktop?" | **Honest per-adapter capability reporting** (`capabilities`) tells you explicitly what is `experimental`, `partial`, `read-only`, or `unsupported` (including missing D-Bus or binaries). |
| "What if my GUI or venv is broken?" | **Zero-dependency Python stdlib core & CLI** runs directly from source even from a minimal TTY. |

---

## How DeskChronicle Compares

DeskChronicle is designed to **complement**, not replace, existing Linux tools:

| Tool | Best At | Where DeskChronicle Differs |
| --- | --- | --- |
| **[SaveDesktop](https://github.com/vikdevelop/SaveDesktop)** | Broad 12+ DE archive backups, Flatpak app data, cloud sync | Focuses on **readable diffs, selective transactional restores, rollback checkpoints, and explicit risk/compatibility reports** |
| **[chezmoi](https://github.com/twpayne/chezmoi)** | Cross-platform dotfile templates, Git workflows, secret vaults | Focuses on **DE-aware adapters (`dconf`, future KConfig/`xfconf`)**, no template learning curve, and automated pre-restore checkpoints |
| **[Timeshift](https://github.com/linuxmint/timeshift) / [Snapper](https://github.com/openSUSE/snapper)** | Full OS / filesystem rollback (`rsync`, Btrfs, LVM) | Focuses on **user-level desktop customization state, diffs, and portable profiles** (future read-only integration planned) |
| **[Nix Home Manager](https://nix-community.github.io/home-manager/)** | Reproducible declarative user environments on Nix | Works on **ordinary imperative Linux distros** with zero Nix requirement |

See [docs/research/EXISTING_TOOLS.md](docs/research/EXISTING_TOOLS.md) for the full competitive analysis and upstream references.

---

## How It Works

### Architecture

Both the CLI (available now) and the planned GTK4/Libadwaita GUI call the exact same `DeskChronicleService` application layer — keeping all safety, validation, and rollback logic in one place.

```mermaid
flowchart TB
    CLI["CLI (deskchronicle)"] --> SVC["Application Layer (DeskChronicleService & Diff)"]
    GUI["Future GTK4 / Libadwaita GUI"] -.planned.-> SVC
    SVC --> AD["Adapters (Generic XDG, GNOME dconf, future KDE/Xfce)"]
    SVC --> ST["Local Store (SHA-256 Objects, Manifests, Plans, Journals)"]
    SVC --> PL["Platform Detector (OS, DE, Session, D-Bus, Tools)"]
    AD --> SEC["Security Guards (Paths, Symlinks, Denylist, Secret Scan, SafeRunner)"]
    ST --> DOM["Domain Models & Errors (Pure Python stdlib)"]
```

### Safe Restore Transaction Pipeline

Every restore follows a strict, journaled state machine. Nothing on your live desktop is modified during `restore plan`.

```mermaid
stateDiagram-v2
    [*] --> planned: restore plan
    planned --> checkpointing: restore apply (confirmed)
    checkpointing --> applying: pre_restore_checkpoint saved
    checkpointing --> failed: checkpoint failed (nothing changed)
    applying --> verifying: atomic write / dconf load
    verifying --> verified: SHA-256 / readback OK
    applying --> rolling_back: apply error
    verifying --> rolling_back: verify error
    rolling_back --> rolled_back: applied components reverted
    rolling_back --> rollback_failed: manual recover instructions saved
    verified --> [*]
    rolled_back --> [*]
```

Read [docs/architecture/RESTORE_TRANSACTION_DESIGN.md](docs/architecture/RESTORE_TRANSACTION_DESIGN.md) for full details.

---

## How to Use

### Requirements

- Linux (any modern distribution)
- **Python 3.11+** (core and CLI require **zero** third-party packages)
- Optional tools: `dconf` / `gnome-shell` (for GNOME adapter)

### 1. Clone the Repository

```bash
git clone https://github.com/kanjariyaraj/DeskChronicle.git
cd DeskChronicle
```

You can run DeskChronicle directly from source with zero installation:

```bash
PYTHONPATH=src python3 -m deskchronicle --help
```

> **Tip:** Add `--store /path/to/store` to use a custom snapshot directory (default: `$XDG_DATA_HOME/deskchronicle`, usually `~/.local/share/deskchronicle`).
> Add `--json` to **any** command for machine-readable JSON output.

---

### 2. Detect Your System & Check Capabilities (Read-Only)

```bash
# Detect OS, architecture, DE, Wayland/X11 session, D-Bus, and available tools
PYTHONPATH=src python3 -m deskchronicle detect

# Show exact per-adapter capabilities and honest limitations
PYTHONPATH=src python3 -m deskchronicle capabilities
```

Example output (real output from a sandboxed CachyOS GNOME Wayland session without D-Bus):

```text
OS:       CachyOS (cachyos rolling) [x86_64]
Desktop:  GNOME (family: gnome, version: GNOME Shell 51.2)
Session:  wayland | D-Bus session: no
Tools:    dconf, flatpak, git, gnome-shell, gpg, gsettings, kreadconfig6, kwriteconfig6, snapper
```

Notice how when `DBUS_SESSION_BUS_ADDRESS` is absent, DeskChronicle automatically downgrades `gnome` apply/verify/rollback to `unsupported` instead of failing mid-restore.

---

### 3. Create, List, and Inspect Snapshots

```bash
# Capture a named baseline snapshot
PYTHONPATH=src python3 -m deskchronicle snapshot create \
  --name "baseline" \
  --note "Clean setup before testing new GTK theme" \
  --tag stable

# Capture only specific component(s)
PYTHONPATH=src python3 -m deskchronicle snapshot create \
  --name "gtk-only" \
  --component xdg:desktop-appearance

# List all snapshots (newest first)
PYTHONPATH=src python3 -m deskchronicle snapshot list

# Inspect captured items, hashes, sizes, and skipped paths
PYTHONPATH=src python3 -m deskchronicle snapshot show <snapshot_id>
```

---

### 4. Compare Two Snapshots (Diff)

```bash
# Show added/removed/modified components with unified text diffs
PYTHONPATH=src python3 -m deskchronicle diff <old_snapshot_id> <new_snapshot_id>

# Summary only (omit inline text diffs)
PYTHONPATH=src python3 -m deskchronicle diff <old_snapshot_id> <new_snapshot_id> --no-text

# JSON output for scripting or future UI
PYTHONPATH=src python3 -m deskchronicle --json diff <old_snapshot_id> <new_snapshot_id>
```

---

### 5. Preview and Apply a Safe Restore

```bash
# Step 1: Build a dry-run restore plan (makes ZERO changes to your desktop)
PYTHONPATH=src python3 -m deskchronicle restore plan <snapshot_id>

# Optional: restore only one component
PYTHONPATH=src python3 -m deskchronicle restore plan <snapshot_id> \
  --component xdg:desktop-appearance

# Step 2: Review every action, risk level, and warning, then apply
PYTHONPATH=src python3 -m deskchronicle restore apply <plan_id>
```

- Interactive mode asks for explicit confirmation (`[y/N]`).
- For automation/scripts, pass `--yes` after inspecting the plan.
- Before writing anything, DeskChronicle automatically saves a `pre_restore_checkpoint` snapshot.

---

### 6. Verify or Undo a Restore (Recovery)

```bash
# Re-verify current live files / dconf readability against a transaction
PYTHONPATH=src python3 -m deskchronicle restore verify <transaction_id>

# Undo a restore using the checkpoint saved in its transaction journal
PYTHONPATH=src python3 -m deskchronicle recover <transaction_id>
```

---

### 7. Verify Local Store Integrity & Retention Pruning

```bash
# Re-hash every stored content object and check all snapshot manifests
PYTHONPATH=src python3 -m deskchronicle storage check

# Preview retention pruning (dry-run by default; keeps pinned snapshots)
PYTHONPATH=src python3 -m deskchronicle storage prune --keep-last 10 --keep-tag pinned

# Apply pruning after reviewing the dry-run report
PYTHONPATH=src python3 -m deskchronicle storage prune --keep-last 10 --keep-tag pinned --apply
```

### 8. Portable Profiles (`.dstate`), Drift, Git History & Migration Preview

```bash
# Export, inspect, and safely import a script-free .dstate profile
PYTHONPATH=src python3 -m deskchronicle profile export <snapshot_id> --output my-setup.dstate --license MIT
PYTHONPATH=src python3 -m deskchronicle profile inspect my-setup.dstate
PYTHONPATH=src python3 -m deskchronicle profile import my-setup.dstate

# Read-only live desktop drift check against a saved snapshot
PYTHONPATH=src python3 -m deskchronicle drift <snapshot_id>

# Optional local-only Git mirror of manifest + text configs (no binaries, no push)
PYTHONPATH=src python3 -m deskchronicle history sync-git <snapshot_id> --repo ~/deskchronicle-history

# Read-only cross-DE migration preview with confidence ratings
PYTHONPATH=src python3 -m deskchronicle migrate preview <snapshot_id> --target kde

# Read-only host Snapper / Timeshift awareness
PYTHONPATH=src python3 -m deskchronicle system-snapshots

# Optional GTK4 + Libadwaita GUI (requires PyGObject, GTK4, libadwaita)
PYTHONPATH=src python3 -m deskchronicle.gui.app
```

For Phase 2 live GNOME Wayland VM verification, run [`scripts/verify_gnome_vm.sh`](scripts/verify_gnome_vm.sh) **only inside a disposable VM or isolated test user**:

```bash
./scripts/verify_gnome_vm.sh --i-am-in-a-disposable-vm
```

---

### Local Store Layout

Your backups stay 100% local and human-inspectable — even without DeskChronicle installed:

```text
~/.local/share/deskchronicle/
├── objects/
│   └── <sha256[0:2]>/<sha256>   # Deduplicated content-addressed blobs
├── snapshots/
│   └── <snapshot_id>/
│       └── manifest.json        # Versioned JSON snapshot manifest
├── plans/
│   └── <plan_id>.json           # Persisted dry-run restore plans
└── transactions/
    └── <transaction_id>.json    # Persistent restore/rollback journal
```

---

## Safety & Privacy by Design

- **No root daemon:** Runs strictly as the logged-in user; never calls `sudo`.
- **No shell execution:** External tools (`dconf`, `gnome-shell`) are invoked via `shell=False` argument lists with timeouts and output caps.
- **No path escapes:** Rejects `..` traversal, absolute overrides, null bytes, backslashes, FIFOs/sockets/devices, and symlinks pointing outside `$HOME`.
- **No unsafe permissions:** Strips setuid/setgid/sticky bits (`mode & 0o0777`) on restore; never runs `chown`.
- **Deny-by-default sensitive paths:** Always excludes `.ssh`, `.gnupg`, `.pki`, `.password-store`, keyrings, `kwalletd`, browser profiles/cookies, shell histories, cloud credentials (`.aws`, `.azure`, `.kube`, `.docker/config.json`, `.config/gh/hosts.yml`, `.config/rclone`), `.env`, `*.pem`, `*.key`, and SSH key filenames.
- **Best-effort secret scanning:** Flags suspicious patterns (private key headers, GitHub/AWS tokens, secret assignments) without ever exposing the matched secret value. Always review exports manually.
- **Local-first & zero telemetry:** No accounts, no cloud uploads, no analytics, no network calls in core operations.

See [docs/architecture/THREAT_MODEL.md](docs/architecture/THREAT_MODEL.md) and [SECURITY.md](SECURITY.md) for the full threat model and vulnerability reporting instructions.

---

## Supported Environments (Honest Matrix)

Status labels follow strict verification rules — an adapter is only promoted to `supported` after a real restore + rollback test inside a disposable VM matching that DE.

| Environment | Detection | Capture | Diff | Restore Plan | Restore Apply | Verify & Rollback | Status / Tested On |
| --- | --- | --- | --- | --- | --- | --- | --- |
| **GNOME (`dconf`)** | Experimental | Experimental | Experimental | Experimental | Experimental | Experimental | CachyOS x86_64, GNOME Shell 51.2, Wayland (mocked runner tests; **live VM restore pending**) |
| **Generic XDG** (allowlisted files) | Experimental | Experimental | Experimental | Experimental | Experimental | Experimental | CachyOS x86_64 (temp-home automated tests) |
| **KDE Plasma 6** (KConfig `.rc`) | Experimental | Experimental | Experimental | Experimental | Experimental | Experimental | Temp-home automated tests (live-session warning active; **live VM pending**) |
| **Xfce** (`xfconf` XML) | Experimental | Experimental | Experimental | Experimental | Experimental | Experimental | Temp-home automated tests (**live VM pending**) |
| **Hyprland / Sway / Niri / i3 / Cinnamon** | Experimental | Experimental | Experimental | Experimental | Experimental | Experimental | Allowlisted config files; Hyprland temp-home tested (**live VM pending**) |

See [docs/research/DE_SUPPORT_MATRIX.md](docs/research/DE_SUPPORT_MATRIX.md) and [docs/testing/COMPATIBILITY_TESTING.md](docs/testing/COMPATIBILITY_TESTING.md).

---

## Running Tests

Core tests use Python's stdlib `unittest` and run completely offline against temporary directories and fake command runners — **never** against your real `$HOME`:

```bash
PYTHONPATH=src python3 -m unittest discover -s tests -v
```

Latest verified run: **25 tests passed in `0.093s`** (unit, security, `.dstate` archive security, adapter, Phase 4–7 features, and end-to-end integration including failure injection and automatic rollback).

Optional dev tooling (`pytest`, `ruff`, `mypy`) is configured in [pyproject.toml](pyproject.toml).

---

## Project Structure

```text
DeskChronicle/
├── src/deskchronicle/
│   ├── domain/          # Typed dataclasses, enums, errors, schema version
│   ├── security/        # Path guards, symlink protection, denylist, secret scan, SafeRunner
│   ├── platform/        # Read-only OS, DE, session, D-Bus, and utility detection
│   ├── storage/         # SHA-256 object store, manifests, plans, journals, atomic writes
│   ├── adapters/        # DesktopAdapter contract, GenericXdgAdapter, GnomeAdapter
│   ├── application/     # Snapshot diffing and DeskChronicleService transaction engine
│   └── cli/             # Zero-dependency argparse CLI with human & --json output
├── tests/
│   ├── unit/            # CAS store, integrity, environment detection
│   ├── security/        # Traversal, symlink escapes, FIFOs, denylist, secrets, runner
│   ├── adapters/        # Generic XDG and GNOME (mocked dconf + missing D-Bus + cross-DE)
│   └── integration/     # Capture -> diff -> restore -> verify -> rollback -> CLI JSON
├── docs/                # Audit, research, requirements, architecture, ADRs, testing, guides
├── .github/             # Issue/PR templates and CI workflow
└── pyproject.toml       # Package metadata, optional extras, lint/type config
```

---

## Roadmap Snapshot

- [x] **Phase 0:** Repository audit, research matrix, ADRs, threat model, CI & templates
- [x] **Phase 1:** Zero-dependency core, detection, capabilities, CAS snapshots, diff, CLI
- [x] **Phase 2 (automated + script):** Dry-run restore plans, checkpoints, atomic writes, journal, verify, automatic rollback & VM test script
- [ ] **Phase 2 (live VM run):** Execute `scripts/verify_gnome_vm.sh` inside a disposable GNOME Wayland VM
- [x] **Phase 3:** Portable `.dstate` profile export/inspect/import with archive security guards
- [x] **Phase 4:** Optional local Git history mirror (text/manifests only), retention prune (dry-run default), live drift checks
- [x] **Phase 5 (experimental):** KDE Plasma 6, Xfce, Hyprland, Sway, Niri, i3, and Cinnamon adapters (temp-home tests)
- [x] **Phase 6 (shell):** Native GTK4 + Libadwaita GUI shell using shared `DeskChronicleService` (visual testing pending)
- [x] **Phase 7 (core/templates):** Cross-DE migration previews, Snapper/Timeshift read-only awareness, Arch `PKGBUILD` & `.desktop` templates

Full details: [ROADMAP.md](ROADMAP.md) · [docs/PROJECT_STATUS.md](docs/PROJECT_STATUS.md)

---

## Documentation

| Topic | Documents |
| --- | --- |
| Status & Planning | [PROJECT_STATUS.md](docs/PROJECT_STATUS.md) · [REPOSITORY_AUDIT.md](docs/REPOSITORY_AUDIT.md) · [ROADMAP.md](ROADMAP.md) · [CHANGELOG.md](CHANGELOG.md) |
| Research | [EXISTING_TOOLS.md](docs/research/EXISTING_TOOLS.md) · [DE_SUPPORT_MATRIX.md](docs/research/DE_SUPPORT_MATRIX.md) · [TECHNICAL_CONSTRAINTS.md](docs/research/TECHNICAL_CONSTRAINTS.md) |
| Requirements | [PRODUCT_REQUIREMENTS.md](docs/requirements/PRODUCT_REQUIREMENTS.md) · [SAFETY_REQUIREMENTS.md](docs/requirements/SAFETY_REQUIREMENTS.md) · [PRIVACY_REQUIREMENTS.md](docs/requirements/PRIVACY_REQUIREMENTS.md) |
| Architecture & ADRs | [SYSTEM_ARCHITECTURE.md](docs/architecture/SYSTEM_ARCHITECTURE.md) · [RESTORE_TRANSACTION_DESIGN.md](docs/architecture/RESTORE_TRANSACTION_DESIGN.md) · [ADAPTER_API.md](docs/architecture/ADAPTER_API.md) · [PROFILE_FORMAT.md](docs/architecture/PROFILE_FORMAT.md) · [ADRs](docs/DECISIONS/) |
| Security | [THREAT_MODEL.md](docs/architecture/THREAT_MODEL.md) · [SECURITY.md](SECURITY.md) |
| Guides & Testing | [USER_GUIDE.md](docs/user/USER_GUIDE.md) · [RESTORE_AND_RECOVERY.md](docs/user/RESTORE_AND_RECOVERY.md) · [DEVELOPMENT_SETUP.md](docs/developer/DEVELOPMENT_SETUP.md) · [TEST_STRATEGY.md](docs/testing/TEST_STRATEGY.md) · [COMPATIBILITY_TESTING.md](docs/testing/COMPATIBILITY_TESTING.md) |

---

## Contributing & License

Contributions, bug reports, security reviews, and new desktop adapters are welcome! Read [CONTRIBUTING.md](CONTRIBUTING.md), [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md), and [SUPPORT.md](SUPPORT.md) to get started.

Licensed under the **MIT License** — see [LICENSE](LICENSE).
