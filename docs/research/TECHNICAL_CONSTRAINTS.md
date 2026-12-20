# Technical Constraints

Verified technical constraints affecting DeskChronicle's design:

1. **`dconf` requires an active D-Bus session bus** to write changes (`dconf load`, `dconf reset`). Headless TTY recovery without `DBUS_SESSION_BUS_ADDRESS` cannot invoke `dconf load` safely. The adapter must check for `DBUS_SESSION_BUS_ADDRESS` and degrade gracefully to read-only / skipped with a clear explanation.
2. **`dconf dump` only exports non-default values** and **`dconf load` is additive** (it does not delete keys missing from the dump and does not validate against GSettings schemas). Restore plans must note this explicitly.
3. **KDE Plasma caches `.rc` configuration in memory.** Overwriting files during an active session risks silent revert on logout. Future KDE support must warn when `XDG_CURRENT_DESKTOP` indicates an active Plasma session.
4. **Symlinks and dotfiles:** User config trees frequently contain symlinks pointing into Nix stores, dotfile repos, or outside `$HOME`. DeskChronicle refuses to follow symlinks outside approved capture/restore roots.
5. **Sensitive data proximity:** `~/.config/` and `~/.local/share/` mix harmless theme/UI preferences with secrets (browser cookies, keyrings, tokens, SSH/GPG material). A conservative allowlist plus mandatory denylist is safer than recursively backing up all of `~/.config/`.
6. **Binary assets in Git:** Wallpapers, icon themes, and fonts bloat Git history rapidly. Store large blobs in a content-addressed SHA-256 object store rather than directly inside Git.
7. **Flatpak sandbox limitations:** A sandboxed Flatpak cannot safely manage arbitrary host DE settings without broad static overrides (`--filesystem=home` / D-Bus talk holes). Native packaging is the primary target for full local recovery; Flatpak remains an evaluated future option.
8. **Hardware-specific settings:** Monitor layouts, touchpad/input calibration, GPU config, and audio device IDs are machine-specific and must not be blindly restored across machines.
9. **Wayland vs X11 differences:** Window placement, global shortcuts, display configs, and compositor state behave differently across Wayland and X11 and across compositors; never assume cross-session equivalence.
10. **Non-atomic cross-directory restores:** Linux `os.replace()` is atomic only within the same filesystem. Staging must live on the target filesystem (or under the user's state directory on the same mount) when atomic replacement is used, falling back carefully with verification otherwise.
