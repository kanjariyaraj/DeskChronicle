# Test Strategy

## Principles

1. **Never test destructive restore logic on a real `$HOME`.** Every test uses `tempfile.TemporaryDirectory()` and mocked external command runners.
2. **Offline-first execution.** Core test suite uses Python stdlib `unittest` (`PYTHONPATH=src python3 -m unittest discover -s tests -v`) so it runs cleanly without external packages or network access.
3. **Security & failure injection are first-class.** Every safety guard must have negative tests proving unsafe inputs are rejected.

## Test Layers

| Layer | Directory | Focus |
| --- | --- | --- |
| Unit tests | `tests/unit/` | Models, SHA-256 object store, manifests, atomic writes, diff logic, detection parsing |
| Security tests | `tests/security/` | Path traversal, symlink escapes, special files, denylist exclusions, secret scanner, subprocess safety |
| Adapter tests | `tests/adapters/` | Generic XDG capture/restore, GNOME `dconf` adapter with fake runner & missing D-Bus fallback |
| Integration tests | `tests/integration/` | Full end-to-end: detect → capture → modify → snapshot → diff → restore plan → apply → verify → injected failure → rollback → CLI JSON output |

## Future Verification Gate (Before Promoting to `supported`)

- Execute real capture, diff, restore, and rollback inside a **disposable VM** (e.g., fresh CachyOS/Fedora/Ubuntu GNOME Wayland VM) and record exact results in `docs/testing/COMPATIBILITY_TESTING.md`.
