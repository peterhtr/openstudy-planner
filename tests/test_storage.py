import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from openstudy.storage import JsonStore, StorageError, default_data_path
from openstudy.study_sessions import StudyPlanner, TaskState


class StorageTestCase(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.dir = Path(self._tmp.name)
        self.path = self.dir / "data" / "tasks.json"
        self.store = JsonStore(self.path)


class PersistenceTests(StorageTestCase):
    def test_missing_file_gives_empty_planner(self):
        self.assertEqual(self.store.load().list_tasks(), [])

    def test_round_trip_preserves_everything(self):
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
        self.store.save(StudyPlanner())
        self.assertTrue(self.path.exists())

    def test_non_ascii_text_survives(self):
        planner = StudyPlanner()
        planner.add_task("Equações do 1º grau", "Verificar o resultado")
        self.store.save(planner)
        self.assertEqual(self.store.load().get_task(1).title, "Equações do 1º grau")

    def test_file_is_plain_json_with_version(self):
        planner = StudyPlanner()
        planner.add_task("T")
        self.store.save(planner)
        data = json.loads(self.path.read_text(encoding="utf-8"))
        self.assertEqual(data["version"], 1)
        self.assertEqual(data["tasks"][0]["state"], "todo")

    def test_no_temporary_files_left_behind(self):
        self.store.save(StudyPlanner())
        self.store.save(StudyPlanner())
        self.assertEqual([p.name for p in self.path.parent.iterdir()], ["tasks.json"])


class SafeWriteTests(StorageTestCase):
    def test_failed_save_keeps_previous_file(self):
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
    def write(self, content):
        self.path.parent.mkdir(parents=True)
        self.path.write_text(content, encoding="utf-8")

    def assert_rejected_and_untouched(self, content, message):
        self.write(content)
        with self.assertRaisesRegex(StorageError, message):
            self.store.load()
        self.assertEqual(self.path.read_text(encoding="utf-8"), content)

    def test_corrupt_json(self):
        self.assert_rejected_and_untouched("{not json", "not valid JSON")

    def test_empty_file(self):
        self.assert_rejected_and_untouched("", "not valid JSON")

    def test_root_not_object(self):
        self.assert_rejected_and_untouched("[]", "JSON object")

    def test_unknown_version(self):
        self.assert_rejected_and_untouched('{"version": 99, "tasks": []}', "unsupported data version")

    def test_tasks_not_a_list(self):
        self.assert_rejected_and_untouched('{"version": 1, "tasks": {}}', "must be a list")

    def test_unknown_state(self):
        task = {"id": 1, "title": "T", "next_step": "", "state": "sleeping", "pause_minutes": None}
        self.assert_rejected_and_untouched(
            json.dumps({"version": 1, "next_id": 2, "tasks": [task]}), "unknown state"
        )

    def test_duplicate_ids(self):
        task = {"id": 1, "title": "T", "next_step": "", "state": "todo", "pause_minutes": None}
        self.assert_rejected_and_untouched(
            json.dumps({"version": 1, "next_id": 2, "tasks": [task, task]}), "duplicate task id"
        )

    def test_wrong_types_and_missing_fields(self):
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
        self.path.parent.mkdir(parents=True)
        self.path.write_bytes(b"\xff\xfe\x00bad")
        with self.assertRaisesRegex(StorageError, "left unchanged"):
            self.store.load()
        self.assertEqual(self.path.read_bytes(), b"\xff\xfe\x00bad")


class DefaultPathTests(unittest.TestCase):
    def test_explicit_file_wins(self):
        env = {"OPENSTUDY_DATA_FILE": "/tmp/x.json", "XDG_DATA_HOME": "/tmp/xdg"}
        self.assertEqual(default_data_path(env), Path("/tmp/x.json"))

    def test_xdg_data_home(self):
        self.assertEqual(
            default_data_path({"XDG_DATA_HOME": "/tmp/xdg"}),
            Path("/tmp/xdg/openstudy/study_tasks.json"),
        )

    def test_home_fallback_is_outside_the_repository(self):
        path = default_data_path({})
        self.assertEqual(path, Path.home() / ".local" / "share" / "openstudy" / "study_tasks.json")


if __name__ == "__main__":
    unittest.main()
