# Desktop Environment Support Matrix

Capability states:
- `supported` — implemented, automated tests pass, **and** verified on a real matching desktop/VM.
- `experimental` — implemented with automated tests on temp homes/mocks; real live-desktop restore not yet verified.
- `partial` — subset of capabilities implemented or read-only.
- `planned` — researched/designed only; not implemented.
- `unsupported` — explicitly not supported.

## Current Matrix (2026-12-20)

| Environment | Detection | Inventory | Capture | Diff | Restore Plan | Restore Apply | Verify | Rollback | Tested Environment |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| **GNOME** (`dconf`) | experimental | experimental | experimental | experimental | experimental | experimental | experimental | experimental | CachyOS x86_64, GNOME Shell 51.2, Wayland (capture/mock tests; live VM restore pending) |
| **Generic XDG** (allowlisted files) | experimental | experimental | experimental | experimental | experimental | experimental | experimental | experimental | CachyOS x86_64 (temp-home automated tests) |
| **KDE Plasma 6** | planned (`kreadconfig6` detected) | planned | planned | planned | planned | planned | planned | planned | Not tested |
| **Xfce** | planned | planned | planned | planned | planned | planned | planned | planned | Not tested |
| **Cinnamon / MATE / Budgie** | planned | planned | planned | planned | planned | planned | planned | planned | Not tested |
| **COSMIC / LXQt / Deepin / Pantheon** | planned | planned | planned | planned | planned | planned | planned | planned | Not tested |
| **Hyprland / Sway / i3 / Niri** | planned | planned | planned | planned | planned | planned | planned | planned | Not tested |

## Promotion Rule

No adapter may move from `experimental` to `supported` until:
1. All advertised capabilities pass unit and adapter tests using versioned fixtures.
2. Restore and rollback are executed successfully inside a disposable VM or isolated test user matching the declared DE version and session type.
3. Exact distro, version, DE version, session type, architecture, and test date are recorded here.
