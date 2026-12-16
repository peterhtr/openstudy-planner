"""Tests for the study-session rules (``openstudy.study_sessions``).

They exercise task creation, the todo -> in_progress -> paused -> done life
cycle, input validation and the messages shown for impossible actions.
"""

import unittest

from openstudy.study_sessions import (
    MAX_BREAK_MINUTES,
    MAX_STEP_LENGTH,
    MAX_TITLE_LENGTH,
    InvalidTransitionError,
    StudyPlanner,
    TaskNotFoundError,
    TaskState,
    ValidationError,
)


class CreateAndListTests(unittest.TestCase):
    """Creating tasks and listing them: ids, text cleaning and validation."""

    def setUp(self):
        """Create a fresh planner (or temporary folder) so tests cannot affect each other."""
        self.planner = StudyPlanner()

    def test_create_task(self):
        """A new task gets id 1, starts as 'todo', keeps its next step and has no break length."""
        task = self.planner.add_task("Practice linear equations", "Solve 2x - 6 = 0")
        self.assertEqual(task.id, 1)
        self.assertEqual(task.state, TaskState.TODO)
        self.assertEqual(task.next_step, "Solve 2x - 6 = 0")
        self.assertIsNone(task.pause_minutes)

    def test_ids_increase_and_list_is_ordered(self):
        """Ids grow by one and the list follows id order, not alphabetical order of the titles."""
        self.planner.add_task("B")
        self.planner.add_task("A")
        self.assertEqual([t.id for t in self.planner.list_tasks()], [1, 2])
        self.assertEqual([t.title for t in self.planner.list_tasks()], ["B", "A"])

    def test_whitespace_is_normalized(self):
        """Extra spaces, tabs and line breaks are collapsed so titles always display cleanly."""
        task = self.planner.add_task("  Review \n  fractions\t")
        self.assertEqual(task.title, "Review fractions")

    def test_empty_next_step_is_allowed(self):
        """The next step is optional: a task can be created without one."""
        self.assertEqual(self.planner.add_task("Task").next_step, "")

    def test_invalid_title(self):
        """Empty, blank, non-text, too long, or control-character titles are rejected (the bell and ESC codes could disturb the terminal output)."""
        for bad in ["", "   ", None, 5, "x" * (MAX_TITLE_LENGTH + 1), "bad\x07title", "esc\x1b[31m"]:
            with self.subTest(title=bad):
                with self.assertRaises(ValidationError):
                    self.planner.add_task(bad)

    def test_invalid_next_step(self):
        """A next step that is too long or not text is rejected."""
        with self.assertRaises(ValidationError):
            self.planner.add_task("Task", "x" * (MAX_STEP_LENGTH + 1))
        with self.assertRaises(ValidationError):
            self.planner.add_task("Task", 42)

    def test_failed_creation_does_not_use_an_id(self):
        """A rejected task must not consume an id, so ids stay consecutive."""
        with self.assertRaises(ValidationError):
            self.planner.add_task("")
        self.assertEqual(self.planner.add_task("Ok").id, 1)

    def test_list_open_hides_done(self):
        """Hiding completed tasks only affects the view; the task is still stored."""
        a = self.planner.add_task("A")
        self.planner.add_task("B")
        self.planner.complete(a.id)
        self.assertEqual([t.title for t in self.planner.list_tasks(include_done=False)], ["B"])
        self.assertEqual(len(self.planner.list_tasks()), 2)

    def test_get_unknown_or_invalid_id(self):
        """A missing id raises 'not found'; an id of the wrong type (text, float, None, bool) raises a validation error instead."""
        with self.assertRaises(TaskNotFoundError):
            self.planner.get_task(99)
        for bad in ["1", 1.0, None, True]:
            with self.subTest(task_id=bad):
                with self.assertRaises(ValidationError):
                    self.planner.get_task(bad)


class SessionFlowTests(unittest.TestCase):
    """The normal study flow: start, pause, resume, complete and edit the next step."""

    def setUp(self):
        """Create a fresh planner (or temporary folder) so tests cannot affect each other."""
        self.planner = StudyPlanner()
        self.task = self.planner.add_task("Practice", "Read the example")

    def test_full_cycle(self):
        """Happy path: start -> pause (saving a step and a break) -> resume (step is still there, break cleared) -> done."""
        t = self.planner.start(self.task.id)
        self.assertEqual(t.state, TaskState.IN_PROGRESS)
        t = self.planner.pause(self.task.id, "Check the result", break_minutes=5)
        self.assertEqual((t.state, t.next_step, t.pause_minutes), (TaskState.PAUSED, "Check the result", 5))
        t = self.planner.resume(self.task.id)
        self.assertEqual(t.state, TaskState.IN_PROGRESS)
        self.assertEqual(t.next_step, "Check the result")
        self.assertIsNone(t.pause_minutes)
        t = self.planner.complete(self.task.id)
        self.assertEqual(t.state, TaskState.DONE)

    def test_pause_without_next_step_keeps_saved_one(self):
        """Pausing without a new step must not erase the step that was already saved."""
        self.planner.start(self.task.id)
        t = self.planner.pause(self.task.id)
        self.assertEqual(t.next_step, "Read the example")
        self.assertIsNone(t.pause_minutes)

    def test_pause_can_clear_next_step(self):
        """Passing an empty string is the explicit way to clear the saved step."""
        self.planner.start(self.task.id)
        self.assertEqual(self.planner.pause(self.task.id, "").next_step, "")

    def test_can_pause_again_after_resume(self):
        """Pausing is never limited: the student can pause as many times as needed, with no penalty."""
        self.planner.start(self.task.id)
        self.planner.pause(self.task.id, "one")
        self.planner.resume(self.task.id)
        self.assertEqual(self.planner.pause(self.task.id, "two").next_step, "two")

    def test_complete_from_any_open_state(self):
        """Stopping is always allowed: a task can be completed from todo, in progress or paused."""
        for prepare in [
            lambda i: None,
            lambda i: self.planner.start(i),
            lambda i: (self.planner.start(i), self.planner.pause(i)),
        ]:
            t = self.planner.add_task("Another")
            prepare(t.id)
            self.assertEqual(self.planner.complete(t.id).state, TaskState.DONE)

    def test_complete_clears_break(self):
        """A finished task no longer shows a break length."""
        self.planner.start(self.task.id)
        self.planner.pause(self.task.id, break_minutes=10)
        self.assertIsNone(self.planner.complete(self.task.id).pause_minutes)

    def test_correct_next_step_in_any_open_state(self):
        """The saved step can be corrected whether the task is todo, in progress or paused."""
        self.assertEqual(self.planner.set_next_step(self.task.id, "New").next_step, "New")
        self.planner.start(self.task.id)
        self.assertEqual(self.planner.set_next_step(self.task.id, "Newer").next_step, "Newer")
        self.planner.pause(self.task.id)
        self.assertEqual(self.planner.set_next_step(self.task.id, "").next_step, "")


class InvalidInputTests(unittest.TestCase):
    """Bad values must be rejected AND must leave the task exactly as it was."""

    def setUp(self):
        """Create a fresh planner (or temporary folder) so tests cannot affect each other."""
        self.planner = StudyPlanner()
        self.task = self.planner.add_task("Practice")
        self.planner.start(self.task.id)

    def test_invalid_break_minutes(self):
        """Break lengths outside 1..240, booleans, text and floats are rejected, and the task stays in progress."""
        for bad in [0, -1, MAX_BREAK_MINUTES + 1, True, "5", 2.5]:
            with self.subTest(minutes=bad):
                with self.assertRaises(ValidationError):
                    self.planner.pause(self.task.id, break_minutes=bad)
        self.assertEqual(self.planner.get_task(self.task.id).state, TaskState.IN_PROGRESS)

    def test_boundary_break_minutes(self):
        """The limits themselves (1 and the maximum) are valid; only values beyond them fail."""
        self.assertEqual(self.planner.pause(self.task.id, break_minutes=1).pause_minutes, 1)
        self.planner.resume(self.task.id)
        self.assertEqual(
            self.planner.pause(self.task.id, break_minutes=MAX_BREAK_MINUTES).pause_minutes,
            MAX_BREAK_MINUTES,
        )

    def test_invalid_next_step_does_not_change_state(self):
        """A bad next step must not pause the task halfway: validation happens before any change."""
        with self.assertRaises(ValidationError):
            self.planner.pause(self.task.id, "x" * (MAX_STEP_LENGTH + 1))
        self.assertEqual(self.planner.get_task(self.task.id).state, TaskState.IN_PROGRESS)

    def test_unknown_task(self):
        """Every action reports 'not found' for an id that does not exist."""
        for action in (self.planner.start, self.planner.resume, self.planner.complete, self.planner.pause):
            with self.subTest(action=action.__name__):
                with self.assertRaises(TaskNotFoundError):
                    action(404)


class InvalidTransitionTests(unittest.TestCase):
    """Actions that are impossible in a task's current state are refused with a helpful message."""

    def setUp(self):
        """Create a fresh planner (or temporary folder) so tests cannot affect each other."""
        self.planner = StudyPlanner()
        self.todo = self.planner.add_task("todo").id
        self.running = self.planner.add_task("running").id
        self.planner.start(self.running)
        self.paused = self.planner.add_task("paused").id
        self.planner.start(self.paused)
        self.planner.pause(self.paused)
        self.done = self.planner.add_task("done").id
        self.planner.complete(self.done)

    def assert_invalid(self, action, task_id, *args):
        """Check that the action is refused, the task keeps its state, and return the message."""
        before = self.planner.get_task(task_id).state
        with self.assertRaises(InvalidTransitionError) as ctx:
            action(task_id, *args)
        self.assertEqual(self.planner.get_task(task_id).state, before)
        return str(ctx.exception)

    def test_start_only_from_todo(self):
        """Start is refused for tasks that are running, paused or done, and their state is unchanged."""
        for task_id in (self.running, self.paused, self.done):
            self.assert_invalid(self.planner.start, task_id)

    def test_pause_only_from_in_progress(self):
        """Pause is refused unless the task is running."""
        for task_id in (self.todo, self.paused, self.done):
            self.assert_invalid(self.planner.pause, task_id)

    def test_resume_only_from_paused(self):
        """Resume is refused unless the task is paused."""
        for task_id in (self.todo, self.running, self.done):
            self.assert_invalid(self.planner.resume, task_id)

    def test_complete_not_from_done(self):
        """A finished task cannot be completed twice."""
        self.assert_invalid(self.planner.complete, self.done)

    def test_cannot_change_next_step_of_done_task(self):
        """A finished task is read-only."""
        self.assert_invalid(self.planner.set_next_step, self.done, "x")

    def test_messages_are_understandable(self):
        """Refusals tell the student what to do instead (for example 'Use resume'), not just what went wrong."""
        self.assertIn("Use resume", self.assert_invalid(self.planner.start, self.paused))
        self.assertIn("Start it first", self.assert_invalid(self.planner.pause, self.todo))
        self.assertIn("because it is done", self.assert_invalid(self.planner.complete, self.done))


class ConstructionTests(unittest.TestCase):
    """Building a planner from tasks that already exist (for example, loaded from a file)."""

    def test_duplicate_ids_rejected(self):
        """Two tasks with the same id would be ambiguous, so construction fails."""
        from openstudy.study_sessions import Task

        with self.assertRaises(ValidationError):
            StudyPlanner([Task(1, "a"), Task(1, "b")])

    def test_next_id_never_reuses_existing_ids(self):
        """Even if the stored counter is too low, a new task never takes an id already in use."""
        from openstudy.study_sessions import Task

        planner = StudyPlanner([Task(5, "a")], next_id=1)
        self.assertEqual(planner.add_task("b").id, 6)


if __name__ == "__main__":
    unittest.main()
