## Summary

What does this PR change and why?

## Safety & Compatibility Impact

- [ ] Does this touch file capture/restore or external command execution? If yes, explain path validation, symlink handling, and rollback behavior.
- [ ] Sensitive paths excluded by default?
- [ ] Any desktop compatibility claim updated honestly in `docs/research/DE_SUPPORT_MATRIX.md`?

## Testing

- Commands executed and results:
  - `PYTHONPATH=src python3 -m unittest discover -s tests -v`
  - `git diff --check`

## Known Limitations

- List any untested environments or follow-ups.
