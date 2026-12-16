# Development

Status: project scaffold with one small Python module (`src/openstudy/linear_equations.py`). There is no web application and no third-party dependency yet.

## Open the project

```bash
cd path/to/openstudy-planner
code OpenStudy.code-workspace
```

## Run and test

```bash
PYTHONPATH=src python3 -m openstudy.linear_equations 2 -6
PYTHONPATH=src python3 -m unittest discover -s tests -v
```

`PYTHONPATH=src` makes the `openstudy` package importable without installing it.

## VS Code configuration

- `.vscode/settings.json`: portable editor settings (UTF-8, LF, 2-space indentation, 4 for Python).
- `.vscode/extensions.json`: recommended extensions (Python, Pylance, Ruff, ESLint, Prettier, EditorConfig).
- `.editorconfig`: shared formatting rules.

Debug and task configurations will be added together with the application code.

## Git workflow

```bash
git status            # check the state
git pull              # update the local base
# make changes
PYTHONPATH=src python3 -m unittest discover -s tests   # run the tests
git diff              # review
git add <files>
git commit -m "type: short description"
git push
```

Never commit `.env` files, credentials, tokens or local databases (covered by `.gitignore`).
