# Contributing to DeskChronicle

Thank you for considering contributing to DeskChronicle!

## Guiding Principles

1. **Safety before convenience.** Every write or restore path must have validation, preview, recovery checkpointing, and tests against temporary directories.
2. **Honest capability claims.** Never mark a desktop environment or feature `supported` unless it has been tested on a real matching environment.
3. **Minimal core dependencies.** Keep the core engine and CLI runnable using only the Python standard library so recovery works even from a minimal TTY.
4. **Small, focused pull requests.** Prefer cohesive changes with matching tests and documentation updates.

## Development Setup

1. Fork and clone `https://github.com/kanjariyaraj/DeskChronicle.git`.
2. Ensure Python 3.11+ is installed.
3. Run the test suite:
   ```bash
   PYTHONPATH=src python3 -m unittest discover -s tests -v
   ```
4. If you have optional dev tools installed in a virtual environment (`pytest`, `ruff`, `mypy`):
   ```bash
   pip install -e ".[dev]"
   pytest
   ruff check src tests
   mypy src
   ```

## Commit Style

Use [Conventional Commits](https://www.conventionalcommits.org/):
- `feat(scope): short summary`
- `fix(scope): short summary`
- `test(scope): short summary`
- `docs(scope): short summary`
- `refactor(scope): short summary`
- `chore(scope): short summary`

Include a body explaining safety, compatibility, or design trade-offs for significant changes.

## Safety Rules for Contributors

- **Never** run destructive restore tests against a real user home directory. Always use `tempfile.TemporaryDirectory()`.
- **Never** commit personal desktop snapshots, `.dstate` archives, tokens, keys, or private configuration files.
- **Never** invoke shells (`shell=True`) when calling external commands. Pass argument lists and enforce timeouts.
- **Always** validate paths against traversal and symlink escapes.
- **Always** update `docs/PROJECT_STATUS.md` and `CHANGELOG.md` when user-visible behavior changes.

## Pull Request Checklist

- [ ] Changes stay focused and follow existing module boundaries.
- [ ] New logic has unit/integration tests covering failure cases.
- [ ] `git diff --check` passes.
- [ ] Documentation reflects actual implemented behavior (planned features clearly labeled).
- [ ] No sensitive files, caches, or personal data included.

## Suggested Labels (for GitHub triage)

`bug`, `enhancement`, `adapter`, `safety`, `security`, `documentation`, `good first issue`, `help wanted`
