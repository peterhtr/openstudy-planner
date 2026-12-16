"""Local JSON storage for study tasks (standard library only).

The data file is stored outside the Git repository by default. A file that
cannot be read is never overwritten: loading fails with a clear message and
the file stays exactly as it was. Writes are atomic, so a crash or a full disk
cannot leave a half-written file behind.

File format (version 1)::

    {
      "version": 1,
      "next_id": 3,
      "tasks": [
        {"id": 1, "title": "...", "next_step": "...", "state": "paused", "pause_minutes": 5}
      ]
    }
"""

import json
import os
import tempfile
from pathlib import Path
from typing import Any, List, Mapping, Optional

from .study_sessions import (
    MAX_STEP_LENGTH,
    MAX_TITLE_LENGTH,
    StudyPlanner,
    Task,
    TaskState,
    ValidationError,
    clean_text,
    validate_break_minutes,
)

# Bump this number if the file layout ever changes, so old files can be recognised.
FORMAT_VERSION = 1
DATA_FILE_NAME = "study_tasks.json"


class StorageError(Exception):
    """Raised when the data file cannot be read or written."""


def default_data_path(environ: Optional[Mapping[str, str]] = None) -> Path:
    """Where the data file lives unless the student chooses another place.

    Order: OPENSTUDY_DATA_FILE, then $XDG_DATA_HOME/openstudy, then
    ~/.local/share/openstudy. None of these is inside the repository, so
    personal study data can never be committed by accident.

    ``environ`` can be passed in by tests; by default the real environment is used.
    """
    env = os.environ if environ is None else environ
    explicit = env.get("OPENSTUDY_DATA_FILE")
    if explicit:
        return Path(explicit).expanduser()
    base = env.get("XDG_DATA_HOME")
    root = Path(base).expanduser() if base else Path.home() / ".local" / "share"
    return root / "openstudy" / DATA_FILE_NAME


# --- Decoding (file contents -> objects) ------------------------------------
# Data read from disk is treated as untrusted: it may have been edited by hand
# or damaged. Every field is checked before a Task object is built from it.


def _task_from_dict(data: object) -> Task:
    """Validate one stored task and turn it into a ``Task``."""
    if not isinstance(data, dict):
        raise ValidationError("each task must be an object")
    task_id = data.get("id")
    # bool is excluded because True would otherwise pass as the integer 1.
    if isinstance(task_id, bool) or not isinstance(task_id, int) or task_id < 1:
        raise ValidationError("task id must be a positive whole number")
    try:
        state = TaskState(data.get("state"))
    except ValueError:
        raise ValidationError(f"task {task_id} has an unknown state") from None
    # The same text rules used when a task is created are applied again here.
    title = clean_text("title", data.get("title"), MAX_TITLE_LENGTH, required=True)
    step = clean_text("next step", data.get("next_step", ""), MAX_STEP_LENGTH, required=False)
    minutes = validate_break_minutes(data.get("pause_minutes"))
    # A break length only makes sense while paused; anything else means corrupt data.
    if minutes is not None and state is not TaskState.PAUSED:
        raise ValidationError(f"task {task_id} has a break length but is not paused")
    return Task(id=task_id, title=title, next_step=step, state=state, pause_minutes=minutes)


def _decode(data: object) -> StudyPlanner:
    """Validate the whole parsed JSON document and build a ``StudyPlanner``."""
    if not isinstance(data, dict):
        raise ValidationError("the file must contain a JSON object")
    if data.get("version") != FORMAT_VERSION:
        raise ValidationError(f"unsupported data version {data.get('version')!r}")
    raw_tasks = data.get("tasks")
    if not isinstance(raw_tasks, list):
        raise ValidationError("'tasks' must be a list")
    next_id = data.get("next_id", 1)
    if isinstance(next_id, bool) or not isinstance(next_id, int) or next_id < 1:
        raise ValidationError("'next_id' must be a positive whole number")
    return StudyPlanner([_task_from_dict(t) for t in raw_tasks], next_id=next_id)


# --- Encoding (objects -> file contents) ------------------------------------


def _encode(planner: StudyPlanner) -> str:
    """Turn a planner into the JSON text that is written to disk."""
    tasks: List[dict[str, Any]] = [
        {
            "id": t.id,
            "title": t.title,
            "next_step": t.next_step,
            "state": t.state.value,  # the text value ("paused"), not the enum object
            "pause_minutes": t.pause_minutes,
        }
        for t in planner.list_tasks()
    ]
    payload = {"version": FORMAT_VERSION, "next_id": planner.next_id, "tasks": tasks}
    # ensure_ascii=False keeps accents readable ("equações") in the file;
    # indent=2 makes the file easy to inspect by hand.
    return json.dumps(payload, indent=2, ensure_ascii=False) + "\n"


class JsonStore:
    """Reads and writes one JSON data file."""

    def __init__(self, path: "os.PathLike[str] | str") -> None:
        self.path = Path(path)

    def load(self) -> StudyPlanner:
        """Load tasks. A missing file means an empty planner (first use)."""
        if not self.path.exists():
            return StudyPlanner()
        try:
            text = self.path.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError) as error:
            raise StorageError(
                f"Could not read {self.path}: {error}. The file was left unchanged."
            ) from None
        try:
            return _decode(json.loads(text))
        except json.JSONDecodeError as error:
            # Reading never modifies the file, so the student can still fix it by hand.
            raise StorageError(
                f"{self.path} is not valid JSON ({error.msg}, line {error.lineno}). "
                "The file was left unchanged; fix or move it and try again."
            ) from None
        except ValidationError as error:
            raise StorageError(
                f"{self.path} has invalid data: {error}. "
                "The file was left unchanged; fix or move it and try again."
            ) from None

    def save(self, planner: StudyPlanner) -> None:
        """Write atomically: a temporary file is replaced over the old one.

        Steps: write everything to a temporary file in the SAME folder, flush it
        to disk, then rename it over the real file. A rename is atomic, so the
        real file is always either the complete old version or the complete new one.
        """
        text = _encode(planner)
        tmp_name = None
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            # The temporary file must live in the same folder: renaming across
            # different drives is not atomic. mkstemp creates it with owner-only
            # permissions, which is a sensible default for personal study data.
            fd, tmp_name = tempfile.mkstemp(
                dir=str(self.path.parent), prefix=self.path.name + ".", suffix=".tmp"
            )
            with os.fdopen(fd, "w", encoding="utf-8") as handle:
                handle.write(text)
                handle.flush()
                os.fsync(handle.fileno())  # ask the OS to really write it to disk
            os.replace(tmp_name, self.path)  # the atomic swap
            tmp_name = None  # replaced successfully: nothing left to clean up
        except OSError as error:
            raise StorageError(
                f"Could not save to {self.path}: {error}. The previous file was kept."
            ) from None
        finally:
            # If anything failed before the swap, remove the temporary file so no
            # clutter is left next to the student's data.
            if tmp_name is not None and os.path.exists(tmp_name):
                os.unlink(tmp_name)
