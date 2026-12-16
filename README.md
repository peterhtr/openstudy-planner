# OpenStudy Planner

**High School Learning & Study Management**  
*Learn. Practice. Progress.*

OpenStudy Planner is an open-source project for high school mathematics, study planning, and progress tracking. It is free to use locally. Its goal is to help students keep going after an interruption: the student decides when to pause, saves the next step, and later picks the work up again without rebuilding the whole sequence. Students can choose the pace that works for them without providing a diagnosis.

## Current status

The repository contains a project scaffold, a small Python module for linear equations, and a local study-session core that runs in the terminal. A web application, lessons and exercises, a progress dashboard, and review scheduling are planned and are not yet implemented.

### Available now

- **Linear equations:** solve `a*x + b = 0` for integer coefficients using exact fractions, with clear handling of invalid input and of equations with no solution or infinitely many solutions.
- **Study sessions (terminal):**
  - Create and list study tasks.
  - Start a task, pause it whenever you choose, and resume it.
  - Save a next step when pausing and correct it at any time.
  - Optionally record the length of a break.
  - Complete a task.
  - Tasks are saved in a local JSON file and are still there after the program restarts.
- **Tests:** unit tests for both modules, using only the Python standard library.

### Accessibility choices in the current terminal tool

- Short, plain messages and predictable commands.
- Works without any timer. The optional break length is only a note; nothing is counted down or enforced.
- No sounds, colors, animations, notifications or automatic resuming.
- Pausing and resuming carry no penalty and are not scored.
- No diagnosis or other personal information is collected. A task only has a title, a next step, a state and an optional break length.

These choices have not yet been evaluated with students or with assistive technology such as screen readers. The planned web interface will need that evaluation, and the terminal tool may also have barriers. The project is a study support. It does not provide diagnosis, assessment or treatment.

## Requirements

Python 3 (developed with Python 3.13; the tests also pass on Python 3.14.4) and Git. No third-party packages are needed. Commands below are for Linux or macOS and are run from the repository root.

## Try it in 2 minutes

You only need Python 3 and Git. Nothing is installed, and the demo uses a temporary file, so none of your own data is touched.

```bash
git clone https://github.com/peterhtr/openstudy-planner.git
cd openstudy-planner

# 1. Run the automated tests (expected: "Ran 76 tests" and "OK")
PYTHONPATH=src python3 -m unittest discover -s tests

# 2. Solve equations exactly (a*x + b = 0)
PYTHONPATH=src python3 -m openstudy.linear_equations 2 -6   # x = 3
PYTHONPATH=src python3 -m openstudy.linear_equations 2 3    # x = -3/2 (an exact fraction)
PYTHONPATH=src python3 -m openstudy.linear_equations 0 5    # explained error: no solution

# 3. Pause and resume a study task, using a temporary data file
export PYTHONPATH=src
F=/tmp/openstudy-demo.json
python3 -m openstudy --data-file $F add "Practice linear equations" --next-step "Solve 2x - 6 = 0"
python3 -m openstudy --data-file $F start 1
python3 -m openstudy --data-file $F pause 1 --next-step "Check the result by substitution" --break-minutes 5
python3 -m openstudy --data-file $F resume 1     # the saved next step comes back
python3 -m openstudy --data-file $F done 1
python3 -m openstudy --data-file $F pause 1      # refused with a clear message
rm -f $F
```

What to look for:

- Each command is a separate program run, yet the task and its saved next step are still there. They persist in the JSON file.
- Nothing is timed, nothing makes a sound and nothing resumes by itself. The break length is only a note.
- Mistakes (an impossible action, a missing task, an empty title) give a short `Error:` message and a non-zero exit code, never a Python traceback.

## Run the study-session tool

```bash
PYTHONPATH=src python3 -m openstudy add "Practice linear equations" --next-step "Solve 2x - 6 = 0"
PYTHONPATH=src python3 -m openstudy start 1
PYTHONPATH=src python3 -m openstudy pause 1 --next-step "Check the result by substitution" --break-minutes 5
```

Close the terminal, come back later, and continue where you left off:

```bash
PYTHONPATH=src python3 -m openstudy list
PYTHONPATH=src python3 -m openstudy resume 1
PYTHONPATH=src python3 -m openstudy done 1
```

Example output of `list` and `resume` after the pause above:

```text
1. [paused] Practice linear equations
   Next step: Check the result by substitution
   Break: about 5 minutes (optional, no timer is running)

Resuming task 1: Practice linear equations
Saved next step: Check the result by substitution
Go at your own pace. Use done 1 when you finish, or pause 1.
```

| Command | What it does |
| --- | --- |
| `add TITLE [--next-step TEXT]` | Create a task |
| `list [--open]` | List tasks (`--open` hides completed ones) |
| `show ID` | Show one task |
| `start ID` | Start a task |
| `pause ID [--next-step TEXT] [--break-minutes N]` | Pause; the next step and break length are optional |
| `resume ID` | Continue and see the saved next step |
| `done ID` | Mark the task as completed |
| `next-step ID TEXT` | Change the saved next step (use `""` to clear it) |

Run `PYTHONPATH=src python3 -m openstudy --help` for details. Exit codes: `0` success, `1` the request could not be completed (for example, an invalid state change), `2` invalid usage.

### Where data is stored

By default tasks are saved in `~/.local/share/openstudy/study_tasks.json`, outside this repository. Use `--data-file FILE` (before the command) or the `OPENSTUDY_DATA_FILE` environment variable to choose another file. Delete the file to remove all saved data. If the file cannot be read, the program reports the problem and leaves the file unchanged.

## Run the linear equations module

```bash
PYTHONPATH=src python3 -m openstudy.linear_equations 2 -6
PYTHONPATH=src python3 -m openstudy.linear_equations 2 3
```

The solutions are `x = 3` and `x = -3/2`. Exit codes are 0 for success, 1 when there is no unique solution, and 2 for invalid arguments.

## Run the tests

```bash
PYTHONPATH=src python3 -m unittest discover -s tests -v
```

The tests use temporary files and do not touch your saved tasks.

## Known limitations

- Single user, single process, local files only. There is no locking for several programs writing at the same time.
- Task titles cannot be edited and tasks cannot be deleted yet. Delete the data file to start over.
- No lessons, exercises or progress history yet.
- The usefulness of the pause-and-resume idea is a hypothesis that still needs testing with learners.

## Product direction

The planned experience combines short mathematics lessons, practice with deterministic feedback, a study plan, and local progress history. Optional accessibility settings will let learners choose breaks, reduce interruptions, and save a next step when they pause. Involving minors will require planning consent, privacy and supervision first.

## Planned development

1. Add original linear-equation lessons and exercises with answer feedback.
2. Add progress history and optional review scheduling.
3. Evaluate a web interface and API as described in the [project blueprint](docs/PROJECT_BLUEPRINT.md), with accessibility testing.
4. Collect feedback from volunteer learners before adding features.

See the [roadmap](docs/ROADMAP.md) and [development guide](docs/DEVELOPMENT.md) for the current repository plan. Open `OpenStudy.code-workspace` in VS Code to use the workspace configuration.

## Project ownership and license

OpenStudy Planner is an independent open-source project maintained by Pedro Rego. It is distributed under the [MIT License](LICENSE).
