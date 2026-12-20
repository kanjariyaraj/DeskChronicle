# Restore and Recovery Guide

## Preview Before Restoring

Generating a restore plan never modifies your desktop:

```bash
PYTHONPATH=src python3 -m deskchronicle restore plan <snapshot_id>
```

To restore only one component (e.g., `xdg:user-dirs` or `gnome:dconf`):

```bash
PYTHONPATH=src python3 -m deskchronicle restore plan <snapshot_id> --component <component_id>
```

Review every planned action, warning, skipped item, and risk level before proceeding.

## Apply a Planned Restore

```bash
PYTHONPATH=src python3 -m deskchronicle restore apply <plan_id>
```

You will be asked to confirm unless you pass `--yes` (intended for scripting/automation). DeskChronicle automatically creates a `pre_restore_checkpoint` snapshot before applying changes.

## Verify or Undo a Restore

```bash
PYTHONPATH=src python3 -m deskchronicle restore verify <transaction_id>
PYTHONPATH=src python3 -m deskchronicle recover <transaction_id>
```

## Known Caveats

- **`dconf` restores are additive:** `dconf load` updates/adds keys from the backup but does not automatically delete newer keys absent from the snapshot.
- **Headless TTY:** `dconf` writes require `DBUS_SESSION_BUS_ADDRESS`. File-based XDG restores work even without a graphical session.
