# Restore Transaction Design

## Core Guarantee

A restore must never silently destroy the user's current desktop state. Every restore runs through a recorded state machine:

```text
planned -> checkpointing -> staging -> applying -> verifying -> verified
                                         |             |
                                         +---error-----+--> rolling_back -> rolled_back
                                                                |
                                                                +--> rollback_failed (manual recovery info preserved)
```

## Step-by-Step Pipeline

1. **Plan (`restore plan`):**
   - Load and validate the source snapshot manifest and verify referenced object SHA-256 hashes.
   - Optionally filter to selected component IDs (`--component`).
   - Ask each responsible adapter to produce concrete `RestoreAction` entries (`write_file`, `load_dconf`, `skip`).
   - Validate every target path (no traversal, confined to approved root, reject escaping symlinks, reject special files).
   - Assign risk level (`low`, `medium`, `high`, `blocked`) and attach plain-language warnings (e.g., additive `dconf load` caveat, missing D-Bus bus).
   - Persist `RestorePlan` to `plans/<plan_id>.json` without modifying any live user file.

2. **Confirm (`restore apply <plan_id>`):**
   - Refuse to proceed unless `--yes` is passed or the user explicitly confirms interactively.
   - Re-verify the plan is not blocked and all referenced objects still match their SHA-256 hashes.

3. **Pre-Restore Checkpoint:**
   - Capture a fresh snapshot (`kind="pre_restore_checkpoint"`) of all components affected by the plan.
   - Record `checkpoint_snapshot_id` in the `RestoreTransaction` journal **before** mutating any live target.
   - If checkpoint creation fails, abort immediately without modifying the live desktop.

4. **Stage & Apply:**
   - For file writes: read object bytes from CAS, verify hash, write to a temporary file inside the target parent directory (same filesystem for atomic `os.replace()`), preserve safe file permissions (never setuid/setgid, never `chown`), fsync, then atomically replace target.
   - For `dconf` loads: verify active `DBUS_SESSION_BUS_ADDRESS`, invoke `dconf load <subpath>` via shell-free subprocess with stdin payload and timeout.
   - Update and atomically persist the transaction journal after each operation.

5. **Verify:**
   - Re-hash written files and verify they match expected SHA-256 digests.
   - For `dconf`, run a readback check (`dconf dump <subpath>`) and verify no errors occurred; report honestly that `dconf` is additive so extra target keys may still exist.

6. **Automatic Rollback on Failure:**
   - If a critical `apply` or `verify` step fails, restore the affected items from `checkpoint_snapshot_id` (reverse order of applied operations), verify rollback status, and persist the final journal state (`rolled_back` or `rollback_failed` with explicit CLI recovery instructions).

## Manual Recovery Path

```bash
PYTHONPATH=src python3 -m deskchronicle recover <transaction_id> --store <store_path>
```
This reads the journal, identifies the saved `checkpoint_snapshot_id`, previews the rollback plan, and restores safely using the same verification pipeline.
