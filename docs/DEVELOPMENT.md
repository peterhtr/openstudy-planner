# Development

Status: a small Python project with two parts, both using only the standard library:

- `src/openstudy/linear_equations.py`: exact solver for `a*x + b = 0`.
- `src/openstudy/study_sessions.py`, `storage.py`, `cli.py`: study tasks with voluntary pauses, local JSON storage and a terminal interface.

There is no web application and no third-party dependency yet.

## Open the project

```bash
cd path/to/openstudy-planner
code OpenStudy.code-workspace
```

## Run and test

```bash
PYTHONPATH=src python3 -m openstudy --help
PYTHONPATH=src python3 -m openstudy.linear_equations 2 -6
PYTHONPATH=src python3 -m unittest discover -s tests -v
```

`PYTHONPATH=src` makes the `openstudy` package importable without installing it.

## Code layout

| File | Responsibility |
| --- | --- |
| `study_sessions.py` | Business rules and allowed state changes. No file access, no printing. |
| `storage.py` | Reading and writing the JSON file safely. |
| `cli.py` | Commands and messages for the terminal. |
| `linear_equations.py` | Independent equation solver. |

Keep these responsibilities separate so a future API or web interface can reuse the rules.

## Trying the tool without touching your own data

```bash
PYTHONPATH=src python3 -m openstudy --data-file /tmp/demo.json add "Demo task"
```

Use fictional data only in examples and tests. Never store real student information.

## VS Code configuration

- `.vscode/settings.json`: portable editor settings (UTF-8, LF, 2-space indentation, 4 for Python).
- `.vscode/extensions.json`: recommended extensions (Python, Pylance, Ruff, ESLint, Prettier, EditorConfig).
- `.editorconfig`: shared formatting rules.

Debug and task configurations will be added together with the web application.

## Git workflow

```bash
git status            # check the state
git switch -c my-branch
# make changes
PYTHONPATH=src python3 -m unittest discover -s tests   # run the tests
git diff              # review
git add <files>
git commit -m "type: short description"
git push
```

Never commit `.env` files, credentials, tokens or local databases (covered by `.gitignore`).
