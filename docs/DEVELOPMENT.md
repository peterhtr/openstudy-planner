# Development

Status: project scaffold. There is no application code, no dependencies to install and nothing to run yet.

## Open the project

```bash
cd path/to/openstudy-planner
code OpenStudy.code-workspace
```

## VS Code configuration

- `.vscode/settings.json`: portable editor settings (UTF-8, LF, 2-space indentation, 4 for Python).
- `.vscode/extensions.json`: recommended extensions (Python, Pylance, Ruff, ESLint, Prettier, EditorConfig).
- `.editorconfig`: shared formatting rules.

Debug and task configurations will be added together with the application code.

## Git workflow

```bash
git status            # check the state
git pull              # update the local base (once a remote exists)
# make changes
git diff              # review
git add <files>
git commit -m "type: short description"
git push
```

Never commit `.env` files, credentials, tokens or local databases (covered by `.gitignore`).

Setup, run and test instructions will be added when the application code is added.
