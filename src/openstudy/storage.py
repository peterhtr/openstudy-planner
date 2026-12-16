"""Local JSON storage for study tasks (standard library only).

The data file is stored outside the Git repository by default. A file that
cannot be read is never overwritten: loading fails with a clear message and
the file stays exactly as it was.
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

FORMAT_VERSION = 1
DATA_FILE_NAME = "study_tasks.json"


class StorageError(Exception):
    """Raised when the data file cannot be read or written."""


def default_data_path(environ: Optional[Mapping[str, str]] = None) -> Path:
    """Where the data file lives unless the student chooses another place.

    Order: OPENSTUDY_DATA_FILE, then $XDG_DATA_HOME/openstudy, then
    ~/.local/share/openstudy.
    """
    env = os.environ if environ is None else environ
    explicit = env.get("OPENSTUDY_DATA_FILE")
    if explicit:
        return Path(explicit).expanduser()
    base = env.get("XDG_DATA_HOME")
    root = Path(base).expanduser() if base else Path.home() / ".local" / "share"
    return root / "openstudy" / DATA_FILE_NAME


def _task_from_dict(data: object) -> Task:
    if not isinstance(data, dict):
        raise ValidationError("each task must be an object")
    task_id = data.get("id")
    if isinstance(task_id, bool) or not isinstance(task_id, int) or task_id < 1:
        raise ValidationError("task id must be a positive whole number")
    try:
        state = TaskState(data.get("state"))
    except ValueError:
        raise ValidationError(f"task {task_id} has an unknown state") from None
    title = clean_text("title", data.get("title"), MAX_TITLE_LENGTH, required=True)
    step = clean_text("next step", data.get("next_step", ""), MAX_STEP_LENGTH, required=False)
    minutes = validate_break_minutes(data.get("pause_minutes"))
    if minutes is not None and state is not TaskState.PAUSED:
        raise ValidationError(f"task {task_id} has a break length but is not paused")
    return Task(id=task_id, title=title, next_step=step, state=state, pause_minutes=minutes)


def _decode(data: object) -> StudyPlanner:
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


def _encode(planner: StudyPlanner) -> str:
    tasks: List[dict[str, Any]] = [
        {
            "id": t.id,
            "title": t.title,
            "next_step": t.next_step,
            "state": t.state.value,
            "pause_minutes": t.pause_minutes,
        }
        for t in planner.list_tasks()
    ]
    payload = {"version": FORMAT_VERSION, "next_id": planner.next_id, "tasks": tasks}
    return json.dumps(payload, indent=2, ensure_ascii=False) + "\n"


class JsonStore:
    def __init__(self, path: "os.PathLike[str] | str") -> None:
        self.path = Path(path)

    def load(self) -> StudyPlanner:
        """Load tasks. A missing file means an empty planner."""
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
        """Write atomically: a temporary file is replaced over the old one."""
        text = _encode(planner)
        tmp_name = None
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            fd, tmp_name = tempfile.mkstemp(
                dir=str(self.path.parent), prefix=self.path.name + ".", suffix=".tmp"
            )
            with os.fdopen(fd, "w", encoding="utf-8") as handle:
                handle.write(text)
                handle.flush()
                os.fsync(handle.fileno())
            os.replace(tmp_name, self.path)
            tmp_name = None
        except OSError as error:
            raise StorageError(
                f"Could not save to {self.path}: {error}. The previous file was kept."
            ) from None
        finally:
            if tmp_name is not None and os.path.exists(tmp_name):
                os.unlink(tmp_name)
