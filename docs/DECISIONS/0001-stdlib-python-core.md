# ADR-0001: Zero-Dependency Python Standard Library Core

- **Status:** Accepted
- **Date:** 2026-12-20

## Context
DeskChronicle must be reliable during desktop recovery—including from a minimal TTY when user virtual environments or desktop packages might be broken. On the development machine, Python 3.14.10 is installed, while `pytest`, `ruff`, and `mypy` are not globally installed.

## Decision
Implement the core domain, security guards, storage engine, adapters, restore transaction engine, and CLI using **only the Python 3.11+ standard library**. Declare optional dev tools (`pytest`, `ruff`, `mypy`) and optional GUI dependencies (`PyGObject`) as extras in `pyproject.toml`. Use stdlib `unittest` for the primary offline test suite.

## Alternatives Considered
- **Pydantic / Click / Rich as hard core dependencies:** Convenient, but breaks zero-setup TTY recovery and adds upgrade/packaging friction.
- **Rust / Go binary:** Great single-binary deployment, but slower iteration for GTK4/Libadwaita integration and GNOME/Python ecosystem contributions.

## Consequences
- Zero-install execution via `PYTHONPATH=src python3 -m deskchronicle ...`.
- Ultra-fast offline tests with zero external dependencies.
- Slightly more boilerplate for typed dataclasses and CLI `argparse`, kept clean and minimal.
