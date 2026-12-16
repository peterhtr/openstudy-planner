# OpenStudy Planner

**High School Learning & Study Management** — *Learn. Practice. Progress.*

An open-source high school study planner project focused on interactive mathematics, study planning, and progress tracking.

## Current status

**Version 0.1.0 — project scaffold with a first module.** The repository contains the project structure, documentation, license, editor configuration and one small Python module. There is no web application yet.

### Implemented

- `openstudy.linear_equations`: solves `a*x + b = 0` for integer coefficients `a` and `b`, returning an exact `fractions.Fraction`.
  - Handles `a = 0` (no solution, or infinitely many solutions) with a clear error.
  - Rejects non-integer input (including booleans).
  - Can be run from the terminal.
- Unit tests using the standard library `unittest`.

### Planned (not implemented)

- Dashboard with simple progress indicators.
- Mathematics lessons and multiple-choice exercises with rule-based answer checking.
- Study planner (create, edit, complete and delete tasks).
- Local progress tracking.
- Web frontend and backend API.

See [docs/PROJECT_BLUEPRINT.md](docs/PROJECT_BLUEPRINT.md) and [docs/ROADMAP.md](docs/ROADMAP.md).

## Requirements

Python 3 (tested with Python 3.13). No third-party packages are required.

## Usage

Run from the repository root.

```bash
PYTHONPATH=src python3 -m openstudy.linear_equations 2 -6
# 2x - 6 = 0  ->  x = 3

PYTHONPATH=src python3 -m openstudy.linear_equations 2 3
# 2x + 3 = 0  ->  x = -3/2
```

Exit codes: `0` success, `1` no unique solution (`a = 0`), `2` invalid arguments.

Use it from Python:

```python
from openstudy.linear_equations import solve_linear

solve_linear(2, 3)  # Fraction(-3, 2)
```

## Running the tests

```bash
PYTHONPATH=src python3 -m unittest discover -s tests -v
```

## Development

See [docs/DEVELOPMENT.md](docs/DEVELOPMENT.md). Open the project in VS Code with `OpenStudy.code-workspace`.

## Project Ownership

OpenStudy Planner is an independent open-source project maintained
by Pedro Rego.

The project is licensed under the MIT License.

## License

[MIT](LICENSE)
