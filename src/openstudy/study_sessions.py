"""Study-session rules: tasks, voluntary pauses and resuming.

This module contains only business rules. It does not read or write files and
it does not print anything. Storage lives in ``storage.py`` and the terminal
interface lives in ``cli.py``. Keeping the rules separate means a future web
API or app can reuse them without any change.

Design choices that support flexible studying:
  * The student decides when to pause. Nothing is timed and nothing resumes
    automatically.
  * Pausing and resuming have no penalty and are never counted against anyone.
  * The "next step" can be saved when pausing and corrected at any time.
  * No diagnosis or other personal information is stored.

Task life cycle (arrows are the allowed actions)::

    todo --start--> in_progress --pause--> paused
                         ^                    |
                         +-------resume-------+

    complete is allowed from todo, in_progress and paused, and leads to done.
"""

import enum
import unicodedata
from dataclasses import dataclass
from typing import Dict, Iterable, List, Optional

# Limits keep the data small and the terminal output readable.
MAX_TITLE_LENGTH = 120
MAX_STEP_LENGTH = 300
MAX_BREAK_MINUTES = 240


# --- Errors -----------------------------------------------------------------
# All errors below inherit from StudyError, which inherits from ValueError. The
# terminal interface catches StudyError and shows its message to the student, so
# every message must be short and understandable on its own.


class StudyError(ValueError):
    """Base class for errors that are safe to show to the student."""


class ValidationError(StudyError):
    """Raised when an input value is not acceptable."""


class TaskNotFoundError(StudyError):
    """Raised when a task id does not exist."""


class InvalidTransitionError(StudyError):
    """Raised when an action is not possible in the task's current state."""


# --- Data model -------------------------------------------------------------


class TaskState(str, enum.Enum):
    """The states a task can be in.

    Inheriting from ``str`` makes each member compare equal to its text value
    ("paused"), which keeps the JSON representation simple.
    """

    TODO = "todo"
    IN_PROGRESS = "in_progress"
    PAUSED = "paused"
    DONE = "done"

    @property
    def label(self) -> str:
        """Human-friendly name used in messages ("in progress" instead of "in_progress")."""
        return {"todo": "to do", "in_progress": "in progress"}.get(self.value, self.value)


@dataclass
class Task:
    """One study task.

    Only the fields below are stored. There is deliberately no timestamp, score
    or personal data: the tool has no clock-based features and no penalties.
    """

    id: int
    title: str
    next_step: str = ""
    state: TaskState = TaskState.TODO
    # Length of the optional break, only while the task is paused.
    pause_minutes: Optional[int] = None


# --- Validation helpers -----------------------------------------------------


def clean_text(name: str, value: object, max_length: int, required: bool) -> str:
    """Normalize whitespace and reject control characters and long text.

    ``name`` is only used to build clear error messages ("title cannot be empty").
    """
    if not isinstance(value, str):
        raise ValidationError(f"{name} must be text")
    # split() with no argument splits on any run of whitespace (spaces, tabs,
    # newlines), so joining with one space collapses and trims it in one step.
    text = " ".join(value.split())
    if required and not text:
        raise ValidationError(f"{name} cannot be empty")
    if len(text) > max_length:
        raise ValidationError(f"{name} is too long (maximum {max_length} characters)")
    # Unicode category "C..." means control, format or unassigned characters. They
    # are rejected so text cannot carry terminal escape codes (for example the ESC
    # character that starts colour sequences) or a bell sound into the output.
    if any(unicodedata.category(ch).startswith("C") for ch in text):
        raise ValidationError(f"{name} contains characters that cannot be used")
    return text


def validate_break_minutes(value: object) -> Optional[int]:
    """Return the break length, or None when no length was given.

    The length is only a note for the student. It is never used to start a
    timer or to remind anyone.
    """
    if value is None:
        return None
    # bool is a subclass of int in Python, so it must be excluded by hand.
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValidationError("break length must be a whole number of minutes")
    if not 1 <= value <= MAX_BREAK_MINUTES:
        raise ValidationError(f"break length must be between 1 and {MAX_BREAK_MINUTES} minutes")
    return value


def validate_task_id(value: object) -> int:
    """Return ``value`` if it is a whole number, otherwise raise ``ValidationError``."""
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValidationError("task id must be a whole number")
    return value


# Short advice added to "cannot do that" messages, keyed by (action, current state).
# Pairs that need no advice are simply absent; the lookup below falls back to "".
_HINTS = {
    ("start", TaskState.IN_PROGRESS): "It is already in progress.",
    ("start", TaskState.PAUSED): "Use resume to continue it.",
    ("pause", TaskState.TODO): "Start it first.",
    ("pause", TaskState.PAUSED): "It is already paused.",
    ("resume", TaskState.TODO): "Use start to begin it.",
    ("resume", TaskState.IN_PROGRESS): "It is already in progress.",
}


# --- Business rules ---------------------------------------------------------


class StudyPlanner:
    """In-memory collection of tasks and the allowed state changes.

    Every public method either completes fully or raises an error WITHOUT
    changing anything. Inputs are validated before any task is modified.
    """

    def __init__(self, tasks: Optional[Iterable[Task]] = None, next_id: int = 1) -> None:
        """Create a planner, optionally from tasks that were loaded from storage."""
        self._tasks: Dict[int, Task] = {}
        for task in tasks or []:
            if task.id in self._tasks:
                raise ValidationError(f"duplicate task id {task.id}")
            self._tasks[task.id] = task
        # Never hand out an id that is already in use, even if the stored
        # "next_id" value is wrong or missing.
        highest = max(self._tasks, default=0)
        self._next_id = max(next_id, highest + 1)

    @property
    def next_id(self) -> int:
        """The id the next created task will receive (saved by the storage layer)."""
        return self._next_id

    def list_tasks(self, include_done: bool = True) -> List[Task]:
        """Return tasks ordered by id, optionally hiding completed ones."""
        tasks = sorted(self._tasks.values(), key=lambda t: t.id)
        if include_done:
            return tasks
        return [t for t in tasks if t.state is not TaskState.DONE]

    def get_task(self, task_id: int) -> Task:
        """Return the task with this id or raise ``TaskNotFoundError``."""
        task_id = validate_task_id(task_id)
        try:
            return self._tasks[task_id]
        except KeyError:
            # ``from None`` drops the KeyError chain: the student only needs our message.
            raise TaskNotFoundError(f"There is no task with id {task_id}") from None

    def add_task(self, title: str, next_step: str = "") -> Task:
        """Create a task in the ``todo`` state."""
        # Validate first; the id counter only moves forward after success, so a
        # rejected title does not waste an id.
        title = clean_text("title", title, MAX_TITLE_LENGTH, required=True)
        next_step = clean_text("next step", next_step, MAX_STEP_LENGTH, required=False)
        task = Task(id=self._next_id, title=title, next_step=next_step)
        self._tasks[task.id] = task
        self._next_id += 1
        return task

    def _require(self, task_id: int, action: str, allowed: Iterable[TaskState]) -> Task:
        """Fetch a task and make sure ``action`` is allowed in its current state."""
        task = self.get_task(task_id)
        if task.state not in set(allowed):
            hint = _HINTS.get((action, task.state), "")
            message = f"Cannot {action} task {task.id} because it is {task.state.label}."
            raise InvalidTransitionError(f"{message} {hint}".strip())
        return task

    def start(self, task_id: int) -> Task:
        """todo -> in_progress."""
        task = self._require(task_id, "start", [TaskState.TODO])
        task.state = TaskState.IN_PROGRESS
        return task

    def pause(
        self,
        task_id: int,
        next_step: Optional[str] = None,
        break_minutes: Optional[int] = None,
    ) -> Task:
        """Pause a task. The next step and break length are both optional.

        When no next step is given, the one already saved is kept. Passing an
        empty string clears it on purpose.
        """
        # Validate every input BEFORE checking the state or changing anything, so a
        # bad value can never leave the task half-updated.
        step = None
        if next_step is not None:
            step = clean_text("next step", next_step, MAX_STEP_LENGTH, required=False)
        minutes = validate_break_minutes(break_minutes)
        task = self._require(task_id, "pause", [TaskState.IN_PROGRESS])
        if step is not None:
            task.next_step = step
        task.pause_minutes = minutes
        task.state = TaskState.PAUSED
        return task

    def resume(self, task_id: int) -> Task:
        """paused -> in_progress. The saved next step stays so it can be shown."""
        task = self._require(task_id, "resume", [TaskState.PAUSED])
        task.state = TaskState.IN_PROGRESS
        # The break is over, so its length is no longer meaningful.
        task.pause_minutes = None
        return task

    def complete(self, task_id: int) -> Task:
        """Finish a task from any open state. Stopping is always allowed, with no penalty."""
        task = self._require(
            task_id, "complete", [TaskState.TODO, TaskState.IN_PROGRESS, TaskState.PAUSED]
        )
        task.state = TaskState.DONE
        task.pause_minutes = None
        return task

    def set_next_step(self, task_id: int, next_step: str) -> Task:
        """Correct the saved next step of an open task (empty text clears it)."""
        step = clean_text("next step", next_step, MAX_STEP_LENGTH, required=False)
        task = self._require(
            task_id,
            "change the next step of",
            [TaskState.TODO, TaskState.IN_PROGRESS, TaskState.PAUSED],
        )
        task.next_step = step
        return task
