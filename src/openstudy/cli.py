"""Terminal interface for study sessions.

Messages are short plain text: no colors, sounds, animations or timers.
Exit codes: 0 success, 1 the request could not be completed, 2 invalid usage.

How a command runs:
  1. argparse reads the command line (invalid usage ends the program with code 2).
  2. The saved tasks are loaded from the JSON file.
  3. A handler function applies the command using the rules in ``study_sessions``.
  4. If something changed, the file is saved BEFORE any success message is printed.
"""

import argparse
import sys
from pathlib import Path
from typing import List, Optional, Tuple

from .storage import JsonStore, StorageError, default_data_path
from .study_sessions import StudyError, StudyPlanner, Task

# Shown in help text and example messages so students can copy the commands.
PROG = "python3 -m openstudy"


def _describe(task: Task) -> str:
    """Format one task over one to three plain lines.

    A numbered list with the state in square brackets reads well in a screen
    reader and does not rely on colour or column alignment.
    """
    line = f"{task.id}. [{task.state.label}] {task.title}"
    if task.next_step:
        line += f"\n   Next step: {task.next_step}"
    if task.pause_minutes:
        line += f"\n   Break: about {task.pause_minutes} minutes (optional, no timer is running)"
    return line


# --- Command handlers -------------------------------------------------------
# Every handler receives the loaded planner and the parsed arguments and returns
# a pair: (message to print, whether the planner changed and must be saved).
# Handlers never print or save themselves, which keeps them easy to test.


def _add(planner: StudyPlanner, args: argparse.Namespace) -> Tuple[str, bool]:
    task = planner.add_task(args.title, args.next_step)
    return f"Created task {task.id}: {task.title}", True


def _list(planner: StudyPlanner, args: argparse.Namespace) -> Tuple[str, bool]:
    tasks = planner.list_tasks(include_done=not args.open)
    # Distinguish "nothing at all yet" from "everything is finished".
    if not tasks and args.open and planner.list_tasks():
        return "No open tasks. Every task is done.", False
    if not tasks:
        return "No tasks yet. Create one with: " + PROG + ' add "Your task"', False
    return "\n".join(_describe(t) for t in tasks), False


def _show(planner: StudyPlanner, args: argparse.Namespace) -> Tuple[str, bool]:
    return _describe(planner.get_task(args.id)), False


def _start(planner: StudyPlanner, args: argparse.Namespace) -> Tuple[str, bool]:
    task = planner.start(args.id)
    lines = [f"Started task {task.id}: {task.title}"]
    if task.next_step:
        lines.append(f"Next step: {task.next_step}")
    lines.append(f"You can pause at any time with: pause {task.id}")
    return "\n".join(lines), True


def _pause(planner: StudyPlanner, args: argparse.Namespace) -> Tuple[str, bool]:
    task = planner.pause(args.id, args.next_step, args.break_minutes)
    lines = [f"Paused task {task.id}: {task.title}"]
    lines.append(
        f"Saved next step: {task.next_step}" if task.next_step else "No next step saved."
    )
    if task.pause_minutes:
        lines.append(f"Break: about {task.pause_minutes} minutes (optional, no timer is running).")
    # Reassure the student: no deadline, no pressure to come back at a set time.
    lines.append(f"Come back whenever you are ready with: resume {task.id}")
    return "\n".join(lines), True


def _resume(planner: StudyPlanner, args: argparse.Namespace) -> Tuple[str, bool]:
    task = planner.resume(args.id)
    lines = [f"Resuming task {task.id}: {task.title}"]
    # Showing the saved step is the main purpose of pausing: no need to remember it.
    if task.next_step:
        lines.append(f"Saved next step: {task.next_step}")
    else:
        lines.append(f'No next step was saved. You can add one with: next-step {task.id} "..."')
    lines.append(f"Go at your own pace. Use done {task.id} when you finish, or pause {task.id}.")
    return "\n".join(lines), True


def _done(planner: StudyPlanner, args: argparse.Namespace) -> Tuple[str, bool]:
    task = planner.complete(args.id)
    return f"Completed task {task.id}: {task.title}", True


def _next_step(planner: StudyPlanner, args: argparse.Namespace) -> Tuple[str, bool]:
    task = planner.set_next_step(args.id, args.text)
    saved = task.next_step or "(none)"
    return f"Next step for task {task.id}: {saved}", True


# Maps each command name to the function that handles it.
_HANDLERS = {
    "add": _add,
    "list": _list,
    "show": _show,
    "start": _start,
    "pause": _pause,
    "resume": _resume,
    "done": _done,
    "next-step": _next_step,
}


def build_parser() -> argparse.ArgumentParser:
    """Describe every command, its arguments and its help text."""
    parser = argparse.ArgumentParser(
        prog=PROG,
        description="Plan study tasks, pause when you need to, and pick up where you left off.",
    )
    parser.add_argument(
        "--data-file",
        type=Path,
        help="JSON file used to save tasks (default: OPENSTUDY_DATA_FILE or a local data folder)",
    )
    # required=True makes "no command" a usage error (exit code 2) with a help hint.
    sub = parser.add_subparsers(dest="command", required=True, metavar="command")

    p = sub.add_parser("add", help="create a study task")
    p.add_argument("title", help="what you want to study")
    p.add_argument("--next-step", default="", help="optional first step")

    p = sub.add_parser("list", help="list tasks")
    p.add_argument("--open", action="store_true", help="hide completed tasks")

    p = sub.add_parser("show", help="show one task")
    p.add_argument("id", type=int)

    p = sub.add_parser("start", help="start a task")
    p.add_argument("id", type=int)

    p = sub.add_parser("pause", help="pause a task whenever you choose")
    p.add_argument("id", type=int)
    p.add_argument("--next-step", help="save what to do next (optional)")
    p.add_argument("--break-minutes", type=int, help="length of the break (optional)")

    p = sub.add_parser("resume", help="continue a paused task and see the saved next step")
    p.add_argument("id", type=int)

    p = sub.add_parser("done", help="mark a task as completed")
    p.add_argument("id", type=int)

    p = sub.add_parser("next-step", help="change the saved next step")
    p.add_argument("id", type=int)
    p.add_argument("text", help="the next step (use an empty string to clear it)")
    return parser


def main(argv: Optional[List[str]] = None) -> int:
    """Run one command and return the process exit code.

    ``argv`` can be passed in by tests; when it is ``None`` argparse reads the
    real command line.
    """
    args = build_parser().parse_args(argv)  # exits with status 2 on invalid usage
    store = JsonStore(args.data_file or default_data_path())
    try:
        planner = store.load()
        message, changed = _HANDLERS[args.command](planner, args)
        if changed:
            store.save(planner)  # save first, so success is only reported when it is true
    except (StudyError, StorageError) as error:
        # Expected problems (bad input, wrong state, unreadable file) get a short
        # message on stderr instead of a Python traceback.
        print(f"Error: {error}", file=sys.stderr)
        return 1
    print(message)
    return 0


if __name__ == "__main__":
    sys.exit(main())
