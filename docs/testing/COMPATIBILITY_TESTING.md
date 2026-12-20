# Compatibility Testing Log

Record **only actually executed** live-environment tests here.

| Date | Distro & Version | DE & Version | Session | Arch | Scope Tested | Result | Notes |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 2026-12-20 | CachyOS (rolling) | GNOME Shell 51.2 | Wayland | x86_64 | Automated test suite (19 tests: temp homes + mocked `dconf`) | PASS (19/19 in 0.056s) | Live desktop restore NOT executed on host machine by safety policy |
| 2026-12-20 | CachyOS (rolling) | GNOME Shell 51.2 | Wayland | x86_64 | Read-only `detect` & `capabilities` CLI (sandboxed, no D-Bus bus) | PASS | Accurately reported `D-Bus session: no` and downgraded `gnome` apply to `unsupported` |

## Disposable VM Checklist (Pending)

- [ ] Snapshot fresh GNOME Wayland test user
- [ ] Modify benign theme/interface `dconf` key & XDG config file
- [ ] Capture second snapshot and inspect `diff`
- [ ] Generate `restore plan` and verify risk/warnings
- [ ] Apply restore and verify both target state and `pre_restore_checkpoint`
- [ ] Trigger `recover` to undo the restore and verify rollback
