#!/usr/bin/env bash
# Phase 2 helper: Live GNOME Wayland disposable-VM restore & rollback verification.
# Refuses to run unless explicitly acknowledged with --i-am-in-a-disposable-vm.
set -euo pipefail

if [[ "${1:-}" != "--i-am-in-a-disposable-vm" ]]; then
  echo "Refusing to modify live desktop settings." >&2
  echo "Run inside a disposable GNOME Wayland VM or isolated test user with:" >&2
  echo "  ./scripts/verify_gnome_vm.sh --i-am-in-a-disposable-vm" >&2
  exit 2
fi

if [[ "${XDG_CURRENT_DESKTOP:-}" != *"GNOME"* ]] || [[ -z "${DBUS_SESSION_BUS_ADDRESS:-}" ]]; then
  echo "Error: Requires an active GNOME session with DBUS_SESSION_BUS_ADDRESS set." >&2
  exit 1
fi

TMP_STORE="$(mktemp -d /tmp/deskchronicle-vm-XXXXXX)"
echo "Using temporary store: $TMP_STORE"

export PYTHONPATH=src
ORIGINAL_SCHEME="$(gsettings get org.gnome.desktop.interface color-scheme)"
echo "Original color-scheme: $ORIGINAL_SCHEME"

echo "1) Detect & capabilities"
python3 -m deskchronicle --store "$TMP_STORE" detect
python3 -m deskchronicle --store "$TMP_STORE" capabilities

echo "2) Create baseline snapshot"
SNAP1_ID="$(python3 -m deskchronicle --store "$TMP_STORE" --json snapshot create --name vm-baseline | python3 -c 'import json,sys; print(json.load(sys.stdin)["snapshot_id"])')"
echo "Baseline snapshot: $SNAP1_ID"

echo "3) Flip benign color-scheme key and capture second snapshot"
if [[ "$ORIGINAL_SCHEME" == "'prefer-dark'" ]]; then
  gsettings set org.gnome.desktop.interface color-scheme 'default'
else
  gsettings set org.gnome.desktop.interface color-scheme 'prefer-dark'
fi
SNAP2_ID="$(python3 -m deskchronicle --store "$TMP_STORE" --json snapshot create --name vm-changed | python3 -c 'import json,sys; print(json.load(sys.stdin)["snapshot_id"])')"

echo "4) Diff baseline -> changed"
python3 -m deskchronicle --store "$TMP_STORE" diff "$SNAP1_ID" "$SNAP2_ID"

echo "5) Plan & apply selective restore of gnome:interface"
PLAN_ID="$(python3 -m deskchronicle --store "$TMP_STORE" --json restore plan "$SNAP1_ID" --component gnome:interface | python3 -c 'import json,sys; print(json.load(sys.stdin)["plan_id"])')"
TX_ID="$(python3 -m deskchronicle --store "$TMP_STORE" --json restore apply "$PLAN_ID" --yes | python3 -c 'import json,sys; print(json.load(sys.stdin)["transaction_id"])')"

RESTORED_SCHEME="$(gsettings get org.gnome.desktop.interface color-scheme)"
echo "Restored color-scheme: $RESTORED_SCHEME (expected: $ORIGINAL_SCHEME)"

echo "6) Verify transaction"
python3 -m deskchronicle --store "$TMP_STORE" restore verify "$TX_ID"

echo "7) Test recover (undo restore -> back to vm-changed)"
python3 -m deskchronicle --store "$TMP_STORE" recover "$TX_ID" --yes
echo "After recover color-scheme: $(gsettings get org.gnome.desktop.interface color-scheme)"

echo "8) Restore original value for cleanliness"
gsettings set org.gnome.desktop.interface color-scheme "${ORIGINAL_SCHEME//\'/}"
echo "Done. Temporary store kept at $TMP_STORE for inspection."
