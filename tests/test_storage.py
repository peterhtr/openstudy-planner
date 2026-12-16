"""Tests for the JSON storage layer (``openstudy.storage``).

All files are created inside temporary folders. The tests check round trips,
atomic saving, rejection of damaged files (which must stay untouched) and the
location of the default data file.
"""

import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from openstudy.storage import JsonStore, StorageError, default_data_path
from openstudy.study_sessions import StudyPlanner, TaskState


class StorageTestCase(unittest.TestCase):
    """Shared setup: every test gets its own throw-away folder that is deleted afterwards."""

    def setUp(self):
        """Create a fresh planner (or temporary folder) so tests cannot affect each other."""
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.dir = Path(self._tmp.name)
        self.path = self.dir / "data" / "tasks.json"
        self.store = JsonStore(self.path)


class PersistenceTests(StorageTestCase):
    """Saving and loading must give back exactly what was stored."""

    def test_missing_file_gives_empty_planner(self):
        """First use: no file yet simply means no tasks."""
        self.assertEqual(self.store.load().list_tasks(), [])

    def test_round_trip_preserves_everything(self):
        """Tasks in every state survive save + load, including the break length and the id counter."""
        planner = StudyPlanner()
        planner.add_task("Equations", "Solve 2x - 6 = 0")
        paused = planner.add_task("Fractions")
        planner.start(paused.id)
        planner.pause(paused.id, "Add 1/2 and 1/3", break_minutes=7)
        done = planner.add_task("Done one")
        planner.complete(done.id)
        self.store.save(planner)

        loaded = JsonStore(self.path).load()
        self.assertEqual(loaded.list_tasks(), planner.list_tasks())
        self.assertEqual(loaded.get_task(paused.id).state, TaskState.PAUSED)
        self.assertEqual(loaded.get_task(paused.id).pause_minutes, 7)
        self.assertEqual(loaded.add_task("Next").id, 4)

    def test_creates_missing_folders(self):
        """The data folder is created on the first save, so no manual setup is needed."""
        self.store.save(StudyPlanner())
        self.assertTrue(self.path.exists())

    def test_non_ascii_text_survives(self):
        """Accented Portuguese text is stored and read back unchanged."""
        planner = StudyPlanner()
        planner.add_task("Equações do 1º grau", "Verificar o resultado")
        self.store.save(planner)
        self.assertEqual(self.store.load().get_task(1).title, "Equações do 1º grau")

    def test_file_is_plain_json_with_version(self):
        """The file is readable JSON and carries a format version for future changes."""
        planner = StudyPlanner()
        planner.add_task("T")
        self.store.save(planner)
        data = json.loads(self.path.read_text(encoding="utf-8"))
        self.assertEqual(data["version"], 1)
        self.assertEqual(data["tasks"][0]["state"], "todo")

    def test_no_temporary_files_left_behind(self):
        """The temporary file used for atomic writing is always cleaned up."""
        self.store.save(StudyPlanner())
        self.store.save(StudyPlanner())
        self.assertEqual([p.name for p in self.path.parent.iterdir()], ["tasks.json"])


class SafeWriteTests(StorageTestCase):
    """A failed save must never damage the data that was already on disk."""

    def test_failed_save_keeps_previous_file(self):
        """Simulates a disk error at the final rename: the old file is intact and no temporary file remains."""
        planner = StudyPlanner()
        planner.add_task("Original")
        self.store.save(planner)
        before = self.path.read_bytes()
        planner.add_task("Second")
        with mock.patch("openstudy.storage.os.replace", side_effect=OSError("disk full")):
            with self.assertRaisesRegex(StorageError, "previous file was kept"):
                self.store.save(planner)
        self.assertEqual(self.path.read_bytes(), before)
        self.assertEqual([p.name for p in self.path.parent.iterdir()], ["tasks.json"])


class InvalidFileTests(StorageTestCase):
    """Damaged or unexpected files are refused with a clear error AND left byte-for-byte unchanged, so the student can repair them."""

    def write(self, content):
        """Create the data folder and write raw text as the data file."""
        self.path.parent.mkdir(parents=True)
        self.path.write_text(content, encoding="utf-8")

    def assert_rejected_and_untouched(self, content, message):
        """Write ``content`` to disk, expect load() to fail with ``message``, and confirm the file was not modified."""
        self.write(content)
        with self.assertRaisesRegex(StorageError, message):
            self.store.load()
        self.assertEqual(self.path.read_text(encoding="utf-8"), content)

    def test_corrupt_json(self):
        """Text that is not valid JSON is refused and not overwritten."""
        self.assert_rejected_and_untouched("{not json", "not valid JSON")

    def test_empty_file(self):
        """An empty file is treated as damaged, not as 'no tasks', so data is not silently replaced."""
        self.assert_rejected_and_untouched("", "not valid JSON")

    def test_root_not_object(self):
        """Valid JSON of the wrong shape (a list) is refused."""
        self.assert_rejected_and_untouched("[]", "JSON object")

    def test_unknown_version(self):
        """A file from a newer or unknown format version is refused instead of being misread."""
        self.assert_rejected_and_untouched('{"version": 99, "tasks": []}', "unsupported data version")

    def test_tasks_not_a_list(self):
        """The 'tasks' field must be a list."""
        self.assert_rejected_and_untouched('{"version": 1, "tasks": {}}', "must be a list")

    def test_unknown_state(self):
        """A task with a state that does not exist is refused."""
        task = {"id": 1, "title": "T", "next_step": "", "state": "sleeping", "pause_minutes": None}
        self.assert_rejected_and_untouched(
            json.dumps({"version": 1, "next_id": 2, "tasks": [task]}), "unknown state"
        )

    def test_duplicate_ids(self):
        """Two stored tasks with the same id are refused."""
        task = {"id": 1, "title": "T", "next_step": "", "state": "todo", "pause_minutes": None}
        self.assert_rejected_and_untouched(
            json.dumps({"version": 1, "next_id": 2, "tasks": [task, task]}), "duplicate task id"
        )

    def test_wrong_types_and_missing_fields(self):
        """Each kind of malformed task (wrong types, empty title, missing fields, break length on an unpaused task) is rejected."""
        bad_tasks = [
            {"id": "1", "title": "T", "state": "todo"},
            {"id": 1, "title": "", "state": "todo"},
            {"id": 1, "title": 5, "state": "todo"},
            {"id": 1, "state": "todo"},
            {"id": 1, "title": "T"},
            {"id": 1, "title": "T", "state": "todo", "pause_minutes": 5},
            {"id": 1, "title": "T", "state": "paused", "pause_minutes": "5"},
            "not an object",
        ]
        for bad in bad_tasks:
            with self.subTest(task=bad):
                self.path.parent.mkdir(parents=True, exist_ok=True)
                content = json.dumps({"version": 1, "next_id": 2, "tasks": [bad]})
                self.path.write_text(content, encoding="utf-8")
                with self.assertRaises(StorageError):
                    self.store.load()
                self.assertEqual(self.path.read_text(encoding="utf-8"), content)

    def test_not_utf8(self):
        """A file that is not valid UTF-8 text is refused and left untouched."""
        self.path.parent.mkdir(parents=True)
        self.path.write_bytes(b"\xff\xfe\x00bad")
        with self.assertRaisesRegex(StorageError, "left unchanged"):
            self.store.load()
        self.assertEqual(self.path.read_bytes(), b"\xff\xfe\x00bad")


class DefaultPathTests(unittest.TestCase):
    """Where the data file is placed when the student does not choose a location."""

    def test_explicit_file_wins(self):
        """OPENSTUDY_DATA_FILE has the highest priority."""
        env = {"OPENSTUDY_DATA_FILE": "/tmp/x.json", "XDG_DATA_HOME": "/tmp/xdg"}
        self.assertEqual(default_data_path(env), Path("/tmp/x.json"))

    def test_xdg_data_home(self):
        """Without an explicit file, XDG_DATA_HOME is used when set."""
        self.assertEqual(
            default_data_path({"XDG_DATA_HOME": "/tmp/xdg"}),
            Path("/tmp/xdg/openstudy/study_tasks.json"),
        )

    def test_home_fallback_is_outside_the_repository(self):
        """Otherwise the file goes under ~/.local/share, never inside the Git repository, so personal data cannot be committed by accident."""
        path = default_data_path({})
        self.assertEqual(path, Path.home() / ".local" / "share" / "openstudy" / "study_tasks.json")


if __name__ == "__main__":
    unittest.main()
