# Development Setup

## Requirements

- Linux environment (any modern distro)
- Python 3.11 or newer
- Git
- Optional external tools for live desktop probing/testing: `dconf`, `gsettings`

## Run From Source (Zero External Dependencies)

```bash
git clone https://github.com/kanjariyaraj/DeskChronicle.git
cd DeskChronicle

PYTHONPATH=src python3 -m deskchronicle detect
PYTHONPATH=src python3 -m deskchronicle capabilities
PYTHONPATH=src python3 -m deskchronicle --help
```

## Run Tests

```bash
PYTHONPATH=src python3 -m unittest discover -s tests -v
```

## Optional Dev Tooling (Virtual Environment)

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
pytest
ruff check src tests
mypy src
```

## Safety Reminder

When experimenting manually with snapshot capture or restore on your own machine, pass an explicit `--store /tmp/deskchronicle-test` and never test experimental restore writes against critical personal settings.
