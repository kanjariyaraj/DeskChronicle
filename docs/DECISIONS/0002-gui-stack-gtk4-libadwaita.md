# ADR-0002: GTK4 + Libadwaita for Future GUI (CLI-First MVP)

- **Status:** Accepted
- **Date:** 2026-12-20

## Context
Both `PyGObject` (`GTK 4.24` / `Libadwaita 1.10`) and `PySide6` (`6.12.1`) are available on the development host. We must pick one main GUI toolkit rather than maintaining two.

## Decision
Build the **CLI and core engine first** so safety, capture, diff, restore, and rollback can be thoroughly tested without UI callbacks. When building the GUI (Phase 6), use **GTK4 + Libadwaita via PyGObject**, keeping all business logic in the shared `application/` layer.

## Trade-offs
- **GTK4 + Libadwaita:** Native GNOME aesthetics, accessible widgets, strong precedent in Linux desktop utilities (e.g., SaveDesktop, Flatseal), LGPL licensing, Python bindings already common on distros. Looks slightly GNOME-styled on KDE/Xfce unless styled thoughtfully.
- **Qt6 + PySide6:** Strong KDE native feel, slightly heavier packaging footprint, less native on GNOME/GTK-focused distros.

## Consequences
- Core and CLI stay completely free of GUI imports.
- GUI will act as a thin client over `DeskChronicleService`.
