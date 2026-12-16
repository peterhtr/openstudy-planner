# Changelog

## [Unreleased]

### Added
- `openstudy.study_sessions`: study-task rules with create, list, start, voluntary pause, resume, complete and next-step correction. Invalid state changes are rejected with clear messages. No timers.
- `openstudy.storage`: local JSON storage with validation, atomic writes, and no overwriting of a file that cannot be read. The default data file is outside the repository.
- `openstudy.cli`: terminal interface (`python3 -m openstudy`) with plain, short messages.
- Unit tests for task creation, pause, resume, completion, persistence, invalid input, invalid state changes, the terminal interface and a pause/resume across separate processes. They use temporary files.
- README: educational vision, accessibility choices, usage examples, known limitations.
- `openstudy.linear_equations`: exact solver for `a*x + b = 0` using `fractions.Fraction`, with handling of `a = 0` and invalid input, and a command-line entry point.
- Unit tests (`unittest`) for integer, fractional and negative-coefficient solutions, `a = 0`, invalid input and the command line.

### Changed
- README and `docs/DEVELOPMENT.md` describe the real state of the project and how to run and test it.
- `docs/PROJECT_BLUEPRINT.md` marks which parts are implemented.

## [0.1.0-scaffold]

### Added
- Project scaffold: README, MIT license, .gitignore, .editorconfig, VS Code workspace and settings, initial documentation.
