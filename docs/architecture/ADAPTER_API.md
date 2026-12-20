# Adapter API Specification

Each desktop environment or component family is encapsulated in an adapter subclassing `DesktopAdapter` (`src/deskchronicle/adapters/base.py`).

## Required Metadata

- `adapter_id`: stable lowercase identifier (e.g., `"gnome"`, `"xdg"`).
- `display_name`: human-readable label.
- `desktop_families`: tuple of matched desktop identifiers (e.g., `("gnome",)` or `("*")` for generic).
- `required_binaries`: optional external commands needed for live API access.
- `requires_dbus_session`: whether write/live operations require `DBUS_SESSION_BUS_ADDRESS`.
- `requires_restart_or_logout`: note shown in restore plans when changes need re-login.
- `known_limitations`: explicit tuple of honest caveats (never empty for complex DEs).

## Lifecycle Methods

| Method | Responsibility |
| --- | --- |
| `detect(env)` | Return whether this adapter applies to the detected `EnvironmentInfo`. |
| `capabilities(env)` | Return `AdapterCapabilityReport` with individual `CapabilityStatus` per action. |
| `capture(env, store, policy)` | Read-only capture returning list of `SnapshotComponent` + captured `CapturedItem` entries and skipped reasons. |
| `plan_restore(component, env, store, policy)` | Pure read-only planning returning `RestoreAction` entries, warnings, and skipped reasons. |
| `apply_action(action, env, store)` | Execute one validated action safely (atomic file replace or shell-free DE CLI). |
| `verify_action(action, env, store)` | Verify expected state after apply and return `(ok, message)`. |

## Isolation Rules

1. Core engine and CLI must never hardcode DE-specific `dconf` paths or `.rc` filenames outside adapters.
2. Adapters must never call `subprocess.run(..., shell=True)`. Always use `security.process.SafeRunner`.
3. Adapters must route every file read/write through `security.paths` and `security.policy`.
4. Missing external tools must downgrade capabilities cleanly (`read-only` or `unavailable`), never crash core startup.
