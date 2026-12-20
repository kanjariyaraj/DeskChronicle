"""Native GTK4 + Libadwaita thin client over DeskChronicleService.

All business logic, safety checks, and restore transactions stay in
`deskchronicle.application.service.DeskChronicleService`.
"""

from __future__ import annotations

import sys
import threading
from pathlib import Path
from typing import Any

from deskchronicle.application.service import DeskChronicleService
from deskchronicle.storage.store import LocalStore


def launch_gui(store_path: Path | None = None) -> int:
    """Launch the DeskChronicle GTK4/Libadwaita window (requires PyGObject + GTK4 + libadwaita)."""
    try:
        import gi

        gi.require_version("Gtk", "4.0")
        gi.require_version("Adw", "1")
        from gi.repository import Adw, GLib, Gtk
    except (ImportError, ValueError) as exc:
        print(
            "Error: GTK4 / Libadwaita (PyGObject) is required to run the GUI. "
            f"Details: {exc}",
            file=sys.stderr,
        )
        return 1

    store = LocalStore(store_path) if store_path is not None else LocalStore()
    service = DeskChronicleService(store=store)

    class DeskChronicleWindow(Adw.ApplicationWindow):
        def __init__(self, app: Adw.Application) -> None:
            super().__init__(application=app, title="DeskChronicle")
            self.set_default_size(940, 620)
            self._selected_snapshot_id: str | None = None

            toolbar = Adw.ToolbarView()
            self.set_content(toolbar)

            header = Adw.HeaderBar()
            stack = Adw.ViewStack()
            switcher = Adw.ViewSwitcher()
            switcher.set_stack(stack)
            switcher.set_policy(Adw.ViewSwitcherPolicy.WIDE)
            header.set_title_widget(switcher)

            refresh_btn = Gtk.Button(label="Refresh")
            refresh_btn.connect("clicked", lambda _b: self.refresh_all())
            header.pack_end(refresh_btn)
            toolbar.add_top_bar(header)

            self._toast_overlay = Adw.ToastOverlay()
            self._toast_overlay.set_child(stack)
            toolbar.set_content(self._toast_overlay)

            # Overview page
            overview_page = Adw.PreferencesPage()
            self._env_group = Adw.PreferencesGroup(title="Detected Environment")
            self._action_group = Adw.PreferencesGroup(title="Quick Snapshot")
            self._snap_name_row = Adw.EntryRow(title="Snapshot name")
            self._snap_name_row.set_text("desktop-checkpoint")
            self._action_group.add(self._snap_name_row)

            create_row = Adw.ActionRow(
                title="Create safe snapshot",
                subtitle="Read-only capture into local content-addressed store",
            )
            create_btn = Gtk.Button(label="Capture")
            create_btn.add_css_class("suggested-action")
            create_btn.set_valign(Gtk.Align.CENTER)
            create_btn.connect("clicked", self._on_create_snapshot)
            create_row.add_suffix(create_btn)
            self._action_group.add(create_row)

            overview_page.add(self._env_group)
            overview_page.add(self._action_group)
            stack.add_titled_with_icon(
                overview_page, "overview", "Overview", "computer-symbolic"
            )

            # History page
            history_page = Adw.PreferencesPage()
            self._history_group = Adw.PreferencesGroup(
                title="Snapshots",
                description="Select a snapshot to build a dry-run restore preview.",
            )
            history_page.add(self._history_group)
            stack.add_titled_with_icon(
                history_page, "history", "History", "document-open-recent-symbolic"
            )

            # Capabilities page
            caps_page = Adw.PreferencesPage()
            self._caps_group = Adw.PreferencesGroup(
                title="Adapter Capabilities",
                description="Honest support reporting for the detected environment.",
            )
            caps_page.add(self._caps_group)
            stack.add_titled_with_icon(
                caps_page, "capabilities", "Capabilities", "emblem-system-symbolic"
            )

            # Restore Center page (preview-first!)
            restore_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
            restore_box.set_margin_top(16)
            restore_box.set_margin_bottom(16)
            restore_box.set_margin_start(16)
            restore_box.set_margin_end(16)
            info_label = Gtk.Label(
                label="Restore Preview (no changes are written until you apply a plan)",
                xalign=0,
            )
            info_label.add_css_class("heading")
            restore_box.append(info_label)

            scrolled = Gtk.ScrolledWindow(vexpand=True)
            self._plan_view = Gtk.TextView(editable=False, monospace=True)
            scrolled.set_child(self._plan_view)
            restore_box.append(scrolled)
            stack.add_titled_with_icon(
                restore_box, "restore", "Restore Preview", "view-refresh-symbolic"
            )

            self._stack = stack
            self._env_rows: list[Gtk.Widget] = []
            self._history_rows: list[Gtk.Widget] = []
            self._cap_rows: list[Gtk.Widget] = []
            self.refresh_all()

        def _clear_group(self, group: Any, tracked: list[Gtk.Widget]) -> None:
            for widget in tracked:
                group.remove(widget)
            tracked.clear()

        def _notify(self, message: str) -> None:
            self._toast_overlay.add_toast(Adw.Toast(title=message))

        def refresh_all(self) -> None:
            def worker() -> None:
                env = service.detect()
                caps = service.capabilities()
                snaps = service.list_snapshots()
                GLib.idle_add(self._populate_ui, env, caps, snaps)

            threading.Thread(target=worker, daemon=True).start()

        def _populate_ui(self, env: Any, caps: Any, snaps: Any) -> bool:
            self._clear_group(self._env_group, self._env_rows)
            for title, val in (
                ("OS", f"{env.os_name} ({env.os_version}) [{env.architecture}]"),
                ("Desktop", f"{env.desktop_raw} ({env.desktop_version})"),
                ("Session", f"{env.session_type} | D-Bus: {'yes' if env.dbus_session_available else 'no'}"),
                ("Store", str(service.store.root)),
            ):
                row = Adw.ActionRow(title=title, subtitle=val)
                self._env_group.add(row)
                self._env_rows.append(row)

            self._clear_group(self._history_group, self._history_rows)
            if not snaps:
                empty = Adw.ActionRow(title="No snapshots yet", subtitle="Use Overview -> Capture.")
                self._history_group.add(empty)
                self._history_rows.append(empty)
            for snap in snaps:
                row = Adw.ActionRow(
                    title=snap.name,
                    subtitle=f"{snap.snapshot_id} · {snap.created_at} · {snap.total_items()} items",
                )
                btn = Gtk.Button(label="Preview Restore")
                btn.set_valign(Gtk.Align.CENTER)
                sid = snap.snapshot_id
                btn.connect("clicked", lambda _b, s=sid: self._on_preview_restore(s))
                row.add_suffix(btn)
                self._history_group.add(row)
                self._history_rows.append(row)

            self._clear_group(self._caps_group, self._cap_rows)
            for cap in caps:
                row = Adw.ActionRow(
                    title=f"{cap.display_name} [{'active' if cap.detected else 'inactive'}]",
                    subtitle=(
                        f"capture={cap.capture} plan={cap.restore_plan} "
                        f"apply={cap.restore_apply} rollback={cap.rollback}"
                    ),
                )
                self._caps_group.add(row)
                self._cap_rows.append(row)
            return False

        def _on_create_snapshot(self, _button: Gtk.Button) -> None:
            name = self._snap_name_row.get_text().strip() or "desktop-checkpoint"

            def worker() -> None:
                try:
                    snap = service.create_snapshot(name=name)
                    GLib.idle_add(self._notify, f"Created {snap.snapshot_id}")
                    self.refresh_all()
                except Exception as exc:
                    GLib.idle_add(self._notify, f"Snapshot failed: {exc}")

            threading.Thread(target=worker, daemon=True).start()

        def _on_preview_restore(self, snapshot_id: str) -> None:
            self._selected_snapshot_id = snapshot_id

            def worker() -> None:
                try:
                    plan = service.plan_restore(snapshot_id)
                    lines = [
                        f"Plan: {plan.plan_id}",
                        f"Source: {plan.source_snapshot_id}",
                        f"Blocked: {'yes' if plan.blocked else 'no'}",
                        "",
                        "Actions:",
                    ]
                    for action in plan.actions:
                        lines.append(
                            f"  [{action.kind} | risk={action.risk}] {action.target} — {action.reason}"
                        )
                    if plan.warnings:
                        lines.append("")
                        lines.append("Warnings:")
                        for w in plan.warnings:
                            lines.append(f"  - {w}")
                    lines.append("")
                    lines.append(
                        f"To apply after review: PYTHONPATH=src python3 -m deskchronicle restore apply {plan.plan_id}"
                    )
                    text = "\n".join(lines)
                    GLib.idle_add(self._show_plan_text, text)
                except Exception as exc:
                    GLib.idle_add(self._notify, f"Preview failed: {exc}")

            threading.Thread(target=worker, daemon=True).start()

        def _show_plan_text(self, text: str) -> bool:
            self._plan_view.get_buffer().set_text(text)
            self._stack.set_visible_child_name("restore")
            return False

    class DeskChronicleApp(Adw.Application):
        def __init__(self) -> None:
            super().__init__(application_id="io.github.kanjariyaraj.DeskChronicle")

        def do_activate(self) -> None:
            win = DeskChronicleWindow(self)
            win.present()

    app = DeskChronicleApp()
    return int(app.run([]))


def main() -> int:
    return launch_gui()


if __name__ == "__main__":
    raise SystemExit(main())
