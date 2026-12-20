# DeskChronicle

> **Your Linux desktop. Every change remembered. Every setup recoverable.**

[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)

DeskChronicle is an open-source, local-first Linux desktop state management platform. It helps users capture, inspect, compare, selectively restore, and safely migrate desktop environment configurations with explicit capability reporting and recoverable transactions.

> **Status:** Early alpha / foundation milestone (`0.1.0-dev`). Core engine, read-only detection, snapshot capture, comparison, and preview-first restore transaction engine are being built in verified milestones. Do not use on irreplaceable configurations without separate backups.

## What DeskChronicle Aims to Solve

Existing tools excel at specific layers of Linux backup and configuration:
- **SaveDesktop** provides broad cross-DE archive backup, restore, and cloud sync.
- **chezmoi** excels at template-driven dotfile management with Git and secrets managers.
- **Timeshift** and **Snapper** protect the operating system with rsync/Btrfs/LVM snapshots.
- **Nix Home Manager** delivers declarative user environments.

DeskChronicle focuses on the gap between archive backups and raw dotfiles:
1. **Readable desktop timeline & semantic diffs** — inspect what actually changed between states.
2. **Preview-first, selective restore transactions** — dry-run plans, pre-restore recovery checkpoints, atomic staging, verification, and rollback.
3. **Honest capability reporting** — per-adapter capabilities (`supported`, `partial`, `read-only`, `experimental`, `unsupported`, `unknown`) instead of blanket claims.
4. **Portable, versioned profiles** — inspectable, checksummed archives without embedded executable scripts.
5. **Privacy & least privilege by default** — runs as the logged-in user, excludes sensitive paths by default, and never uploads data automatically.

See [docs/research/EXISTING_TOOLS.md](docs/research/EXISTING_TOOLS.md) for the full landscape analysis.

## Current Milestone Scope

| Capability | Status |
| --- | --- |
| OS, DE, session, and tool detection | Tested (CLI + unit tests) |
| Read-only capability scan | Tested (CLI + adapter tests) |
| Safe content-addressed snapshot capture | Tested (temp homes + mocks) |
| Snapshot listing, inspection, and diffing | Tested (integration tests) |
| GNOME (`dconf`) & Generic XDG adapters | Experimental (mocked/temp tests; live VM restore pending) |
| Restore plan, checkpoint, apply, verify, rollback | Tested (failure injection + rollback; live VM pending) |
| Portable `.dstate` profile export/import | Planned (Milestone 3) |
| KDE Plasma, Xfce, Cinnamon adapters | Planned (Milestone 4) |
| GTK4 / Libadwaita GUI | Planned (Milestone 5) |
| Cross-DE migration engine | Planned (Milestone 6) |

Check [docs/PROJECT_STATUS.md](docs/PROJECT_STATUS.md) for the exact verified status of each module.

## Supported Environments (Honest Matrix)

| Environment | Detection | Capture | Diff | Restore Preview | Restore Apply | Verification | Tested On |
| --- | --- | --- | --- | --- | --- | --- | --- |
| GNOME (Wayland) | Targeted | Targeted (`dconf`) | Targeted | Targeted | Pending VM test | Pending VM test | CachyOS / GNOME Shell 51.2 |
| Generic XDG | Targeted | Targeted (allowlisted) | Targeted | Targeted | Pending | Pending | CachyOS / x86_64 |
| KDE Plasma | Planned | Planned | Planned | Planned | Planned | Planned | Not yet tested |
| Xfce | Planned | Planned | Planned | Planned | Planned | Planned | Not yet tested |
| Cinnamon / others | Planned | Planned | Planned | Planned | Planned | Planned | Not yet tested |

See [docs/research/DE_SUPPORT_MATRIX.md](docs/research/DE_SUPPORT_MATRIX.md) for details.

## Safety Commitments

- **No root daemon.** Runs strictly as the logged-in user.
- **No arbitrary script execution.** Imported profiles are data only.
- **No blind overwrites.** Restore operations create a preview plan and a pre-restore recovery checkpoint first.
- **Sensitive data excluded by default.** SSH/GPG keys, password stores, browser cookies/sessions, wallets, and known credential paths are denied by default.
- **Local-first.** Core operations require no account, cloud service, or network access.

Read [docs/architecture/THREAT_MODEL.md](docs/architecture/THREAT_MODEL.md) and [SECURITY.md](SECURITY.md) for details.

## Quick Start (Development)

Requires Python 3.11+ (core and CLI use only the Python standard library).

```bash
git clone https://github.com/kanjariyaraj/DeskChronicle.git
cd DeskChronicle

# Run from source without installing system packages
PYTHONPATH=src python3 -m deskchronicle detect
PYTHONPATH=src python3 -m deskchronicle capabilities
PYTHONPATH=src python3 -m deskchronicle snapshot create --name "baseline"
PYTHONPATH=src python3 -m deskchronicle snapshot list

# Run tests (stdlib unittest, works offline)
PYTHONPATH=src python3 -m unittest discover -s tests -v
```

See [docs/developer/DEVELOPMENT_SETUP.md](docs/developer/DEVELOPMENT_SETUP.md) for full instructions.

## Documentation

- [Project Status](docs/PROJECT_STATUS.md)
- [Repository Audit](docs/REPOSITORY_AUDIT.md)
- [Roadmap](ROADMAP.md)
- [Existing Tools Research](docs/research/EXISTING_TOOLS.md)
- [DE Support Matrix](docs/research/DE_SUPPORT_MATRIX.md)
- [Product Requirements](docs/requirements/PRODUCT_REQUIREMENTS.md)
- [Safety Requirements](docs/requirements/SAFETY_REQUIREMENTS.md)
- [System Architecture](docs/architecture/SYSTEM_ARCHITECTURE.md)
- [Restore Transaction Design](docs/architecture/RESTORE_TRANSACTION_DESIGN.md)
- [Adapter API](docs/architecture/ADAPTER_API.md)
- [Profile Format](docs/architecture/PROFILE_FORMAT.md)
- [Threat Model](docs/architecture/THREAT_MODEL.md)
- [Architecture Decision Records](docs/DECISIONS/)
- [Test Strategy](docs/testing/TEST_STRATEGY.md)

## Contributing

Contributions are welcome! Please read [CONTRIBUTING.md](CONTRIBUTING.md) and [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md) before opening a pull request.

## License

MIT License — see [LICENSE](LICENSE).
