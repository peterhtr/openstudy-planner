"""Tests for the terminal interface (``openstudy.cli``).

Most tests call ``main(argv)`` in-process and capture stdout/stderr. A few run
the tool in a separate process to check the real ``python -m`` entry point.
Every test uses a temporary data file, so the student's real data is never touched.
"""

import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

from openstudy.cli import main

SRC = Path(__file__).resolve().parent.parent / "src"


class CliTestCase(unittest.TestCase):
    """Shared setup: a temporary data file and a helper that runs one command and captures its output."""

    def setUp(self):
        """Create a fresh planner (or temporary folder) so tests cannot affect each other."""
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.data = Path(self._tmp.name) / "tasks.json"

    def run_cli(self, *argv):
        """Run one CLI command in-process; return (exit code, stdout, stderr)."""
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            try:
                code = main(["--data-file", str(self.data), *argv])
            except SystemExit as exit_:
                code = exit_.code
        return code, out.getvalue(), err.getvalue()


class CommandTests(CliTestCase):
    """Each command works and prints helpful, plain text."""

    def test_full_cycle_with_restarts(self):
        """End-to-end story: add, start, pause, list, resume, done. Each call re-reads the file, like a fresh program start."""
        # Every call loads the file again, like a new program start.
        code, out, _ = self.run_cli("add", "Practice linear equations", "--next-step", "Solve 2x - 6 = 0")
        self.assertEqual(code, 0)
        self.assertIn("Created task 1", out)

        code, out, _ = self.run_cli("start", "1")
        self.assertEqual(code, 0)
        self.assertIn("Started task 1", out)

        code, out, _ = self.run_cli(
            "pause", "1", "--next-step", "Check the result by substitution", "--break-minutes", "5"
        )
        self.assertEqual(code, 0)
        self.assertIn("Saved next step: Check the result by substitution", out)
        self.assertIn("5 minutes", out)

        code, out, _ = self.run_cli("list")
        self.assertIn("1. [paused] Practice linear equations", out)
        self.assertIn("Next step: Check the result by substitution", out)

        code, out, _ = self.run_cli("resume", "1")
        self.assertEqual(code, 0)
        self.assertIn("Saved next step: Check the result by substitution", out)
        self.assertIn("own pace", out)

        code, out, _ = self.run_cli("done", "1")
        self.assertIn("Completed task 1", out)
        code, out, _ = self.run_cli("list", "--open")
        self.assertIn("No open tasks", out)
        code, out, _ = self.run_cli("show", "1")
        self.assertIn("[done]", out)

    def test_empty_list_is_helpful(self):
        """With no tasks, the message shows how to create one, and a read-only command creates no file."""
        code, out, _ = self.run_cli("list")
        self.assertEqual(code, 0)
        self.assertIn("add", out)
        self.assertFalse(self.data.exists())  # read-only commands never create the file

    def test_change_next_step(self):
        """The next step can be replaced and cleared; clearing shows '(none)'."""
        self.run_cli("add", "Task")
        code, out, _ = self.run_cli("next-step", "1", "Try the second example")
        self.assertEqual(code, 0)
        self.assertIn("Try the second example", out)
        code, out, _ = self.run_cli("next-step", "1", "")
        self.assertIn("(none)", out)

    def test_resume_without_saved_step(self):
        """If no step was saved, resume says so and explains how to add one."""
        self.run_cli("add", "Task")
        self.run_cli("start", "1")
        self.run_cli("pause", "1")
        code, out, _ = self.run_cli("resume", "1")
        self.assertEqual(code, 0)
        self.assertIn("No next step was saved", out)


class ErrorTests(CliTestCase):
    """Mistakes produce a short message and the right exit code, never a Python traceback."""

    def test_validation_errors(self):
        """A blank title gives 'Error: ...' on stderr, exit code 1 and no file is written."""
        code, _, err = self.run_cli("add", "   ")
        self.assertEqual(code, 1)
        self.assertIn("Error: title cannot be empty", err)
        self.assertFalse(self.data.exists())

    def test_invalid_transitions(self):
        """Pausing a task that never started explains how to fix it ('Start it first.')."""
        self.run_cli("add", "Task")
        code, _, err = self.run_cli("pause", "1")
        self.assertEqual(code, 1)
        self.assertIn("Cannot pause task 1 because it is to do. Start it first.", err)
        code, _, err = self.run_cli("resume", "1")
        self.assertEqual(code, 1)

    def test_unknown_task(self):
        """An id that does not exist is reported clearly."""
        code, _, err = self.run_cli("start", "7")
        self.assertEqual(code, 1)
        self.assertIn("There is no task with id 7", err)

    def test_invalid_break_minutes(self):
        """A break length of 0 is refused with a clear message."""
        self.run_cli("add", "Task")
        self.run_cli("start", "1")
        code, _, err = self.run_cli("pause", "1", "--break-minutes", "0")
        self.assertEqual(code, 1)
        self.assertIn("break length", err)

    def test_usage_errors_exit_with_2(self):
        """Wrong arguments or unknown commands exit with code 2, which is argparse's standard for bad usage."""
        for argv in (["start", "abc"], ["pause", "1", "--break-minutes", "x"], [], ["bogus"], ["start"]):
            with self.subTest(argv=argv):
                self.assertEqual(self.run_cli(*argv)[0], 2)

    def test_corrupt_file_is_not_overwritten(self):
        """Even a command that would save (add) must not overwrite a damaged file."""
        self.data.write_text("{broken", encoding="utf-8")
        for argv in (["list"], ["add", "New task"]):
            code, _, err = self.run_cli(*argv)
            self.assertEqual(code, 1)
            self.assertIn("not valid JSON", err)
            self.assertEqual(self.data.read_text(encoding="utf-8"), "{broken")


class AccessibilityTests(CliTestCase):
    """The design promises: plain output, no sounds or colour codes, no extra personal data."""

    def test_output_has_no_sounds_or_control_codes(self):
        """No bell, ESC (colour/animation) or carriage-return characters in any output."""
        outputs = []
        for argv in (
            ["add", "Task", "--next-step", "Step"],
            ["start", "1"],
            ["pause", "1", "--break-minutes", "3"],
            ["list"],
            ["resume", "1"],
            ["done", "1"],
            ["pause", "1"],
        ):
            _, out, err = self.run_cli(*argv)
            outputs.append(out + err)
        for text in outputs:
            for bad in ("\x07", "\x1b", "\r"):
                self.assertNotIn(bad, text)

    def test_stored_data_contains_only_task_fields(self):
        """The saved file holds only the task fields, nothing about the student."""
        self.run_cli("add", "Task")
        data = json.loads(self.data.read_text(encoding="utf-8"))
        self.assertEqual(set(data), {"version", "next_id", "tasks"})
        self.assertEqual(set(data["tasks"][0]), {"id", "title", "next_step", "state", "pause_minutes"})


class SeparateProcessTests(unittest.TestCase):
    """Acceptance check: the next step survives separate program runs."""

    def run_process(self, data, *args):
        """Start the program as a real separate process, like a student would."""
        env = dict(os.environ, PYTHONPATH=str(SRC), PYTHONDONTWRITEBYTECODE="1")
        env.pop("OPENSTUDY_DATA_FILE", None)
        return subprocess.run(
            [sys.executable, "-m", "openstudy", "--data-file", str(data), *args],
            capture_output=True,
            text=True,
            env=env,
            timeout=30,
        )

    def test_pause_in_one_process_resume_in_another(self):
        """Real separate runs of the program: the saved next step really survives between them."""
        with tempfile.TemporaryDirectory() as tmp:
            data = Path(tmp) / "tasks.json"
            first = self.run_process(data, "add", "Practice equations")
            self.assertEqual(first.returncode, 0, first.stderr)
            self.run_process(data, "start", "1")
            paused = self.run_process(data, "pause", "1", "--next-step", "Check the result", "--break-minutes", "5")
            self.assertEqual(paused.returncode, 0, paused.stderr)

            resumed = self.run_process(data, "resume", "1")
            self.assertEqual(resumed.returncode, 0, resumed.stderr)
            self.assertIn("Saved next step: Check the result", resumed.stdout)

            done = self.run_process(data, "done", "1")
            self.assertEqual(done.returncode, 0, done.stderr)
            self.assertIn("[done]", self.run_process(data, "list").stdout)


if __name__ == "__main__":
    unittest.main()
