# User Guide (CLI Alpha)

> DeskChronicle is in early alpha (`0.1.0-dev`). Core workflows currently run via the CLI using safe defaults.

## 1. Detect Your Environment & Capabilities

```bash
PYTHONPATH=src python3 -m deskchronicle detect
PYTHONPATH=src python3 -m deskchronicle capabilities
```
Add `--json` to any command for machine-readable output.

## 2. Create a Snapshot

By default, snapshots are stored in `$XDG_DATA_HOME/deskchronicle` (typically `~/.local/share/deskchronicle`). You can override this with `--store <path>`.

```bash
PYTHONPATH=src python3 -m deskchronicle snapshot create --name "before-theme-change" --note "Clean baseline"
PYTHONPATH=src python3 -m deskchronicle snapshot list
PYTHONPATH=src python3 -m deskchronicle snapshot show <snapshot_id>
```

## 3. Compare Two Snapshots

```bash
PYTHONPATH=src python3 -m deskchronicle diff <old_snapshot_id> <new_snapshot_id>
```

## 4. Check Store Integrity

```bash
PYTHONPATH=src python3 -m deskchronicle storage check
```

## 5. Safe Restore & Recovery

See [RESTORE_AND_RECOVERY.md](RESTORE_AND_RECOVERY.md).
