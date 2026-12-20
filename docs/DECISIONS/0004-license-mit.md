# ADR-0004: Preserve MIT License

- **Status:** Accepted (Matches Existing GitHub Repository)
- **Date:** 2026-12-20

## Context
The official repository `https://github.com/kanjariyaraj/DeskChronicle` was initialized with the **MIT License** (`Copyright (c) 2026 Kanzariya Raj`).

## Decision
Preserve the MIT License. Do not change license terms without explicit approval from the repository owner. Ensure no GPL/copyleft source code is copied into DeskChronicle; interoperate with GPL tools (`SaveDesktop`, `Timeshift`, `Snapper`, etc.) only through documented external CLI interfaces if integrated.

## Trade-offs
- **MIT:** Permissive, maximizes reuse and contributor simplicity, compatible with commercial and open-source forks.
- **GPL-3.0-or-later:** Stronger copyleft protection against closed-source forks. Owner may revisit before v1.0 if desired (with contributor agreement).
