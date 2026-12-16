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
    """Group of tests: create and list."""
    def setUp(self):
        self.planner = StudyPlanner()

    def test_create_task(self):
        """Create task."""
        task = self.planner.add_task("Practice linear equations", "Solve 2x - 6 = 0")
        self.assertEqual(task.id, 1)
        self.assertEqual(task.state, TaskState.TODO)
        self.assertEqual(task.next_step, "Solve 2x - 6 = 0")
        self.assertIsNone(task.pause_minutes)

    def test_ids_increase_and_list_is_ordered(self):
        """Ids increase and list is ordered."""
        self.planner.add_task("B")
        self.planner.add_task("A")
        self.assertEqual([t.id for t in self.planner.list_tasks()], [1, 2])
        self.assertEqual([t.title for t in self.planner.list_tasks()], ["B", "A"])

    def test_whitespace_is_normalized(self):
        """Whitespace is normalized."""
        task = self.planner.add_task("  Review \n  fractions\t")
        self.assertEqual(task.title, "Review fractions")

    def test_empty_next_step_is_allowed(self):
        """Empty next step is allowed."""
        self.assertEqual(self.planner.add_task("Task").next_step, "")

    def test_invalid_title(self):
        """Invalid title."""
        for bad in ["", "   ", None, 5, "x" * (MAX_TITLE_LENGTH + 1), "bad\x07title", "esc\x1b[31m"]:
            with self.subTest(title=bad):
                with self.assertRaises(ValidationError):
                    self.planner.add_task(bad)

    def test_invalid_next_step(self):
        """Invalid next step."""
        with self.assertRaises(ValidationError):
            self.planner.add_task("Task", "x" * (MAX_STEP_LENGTH + 1))
        with self.assertRaises(ValidationError):
            self.planner.add_task("Task", 42)

    def test_failed_creation_does_not_use_an_id(self):
        """Failed creation does not use an id."""
        with self.assertRaises(ValidationError):
            self.planner.add_task("")
        self.assertEqual(self.planner.add_task("Ok").id, 1)

    def test_list_open_hides_done(self):
        """List open hides done."""
        a = self.planner.add_task("A")
        self.planner.add_task("B")
        self.planner.complete(a.id)
        self.assertEqual([t.title for t in self.planner.list_tasks(include_done=False)], ["B"])
        self.assertEqual(len(self.planner.list_tasks()), 2)

    def test_get_unknown_or_invalid_id(self):
        """Get unknown or invalid id."""
        with self.assertRaises(TaskNotFoundError):
            self.planner.get_task(99)
        for bad in ["1", 1.0, None, True]:
            with self.subTest(task_id=bad):
                with self.assertRaises(ValidationError):
                    self.planner.get_task(bad)


class SessionFlowTests(unittest.TestCase):
    """Group of tests: session flow."""
    def setUp(self):
        self.planner = StudyPlanner()
        self.task = self.planner.add_task("Practice", "Read the example")

    def test_full_cycle(self):
        """Full cycle."""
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
        """Pause without next step keeps saved one."""
        self.planner.start(self.task.id)
        t = self.planner.pause(self.task.id)
        self.assertEqual(t.next_step, "Read the example")
        self.assertIsNone(t.pause_minutes)

    def test_pause_can_clear_next_step(self):
        """Pause can clear next step."""
        self.planner.start(self.task.id)
        self.assertEqual(self.planner.pause(self.task.id, "").next_step, "")

    def test_can_pause_again_after_resume(self):
        """Can pause again after resume."""
        self.planner.start(self.task.id)
        self.planner.pause(self.task.id, "one")
        self.planner.resume(self.task.id)
        self.assertEqual(self.planner.pause(self.task.id, "two").next_step, "two")

    def test_complete_from_any_open_state(self):
        """Complete from any open state."""
        for prepare in [
            lambda i: None,
            lambda i: self.planner.start(i),
            lambda i: (self.planner.start(i), self.planner.pause(i)),
        ]:
            t = self.planner.add_task("Another")
            prepare(t.id)
            self.assertEqual(self.planner.complete(t.id).state, TaskState.DONE)

    def test_complete_clears_break(self):
        """Complete clears break."""
        self.planner.start(self.task.id)
        self.planner.pause(self.task.id, break_minutes=10)
        self.assertIsNone(self.planner.complete(self.task.id).pause_minutes)

    def test_correct_next_step_in_any_open_state(self):
        """Correct next step in any open state."""
        self.assertEqual(self.planner.set_next_step(self.task.id, "New").next_step, "New")
        self.planner.start(self.task.id)
        self.assertEqual(self.planner.set_next_step(self.task.id, "Newer").next_step, "Newer")
        self.planner.pause(self.task.id)
        self.assertEqual(self.planner.set_next_step(self.task.id, "").next_step, "")


class InvalidInputTests(unittest.TestCase):
    """Group of tests: invalid input."""
    def setUp(self):
        self.planner = StudyPlanner()
        self.task = self.planner.add_task("Practice")
        self.planner.start(self.task.id)

    def test_invalid_break_minutes(self):
        """Invalid break minutes."""
        for bad in [0, -1, MAX_BREAK_MINUTES + 1, True, "5", 2.5]:
            with self.subTest(minutes=bad):
                with self.assertRaises(ValidationError):
                    self.planner.pause(self.task.id, break_minutes=bad)
        self.assertEqual(self.planner.get_task(self.task.id).state, TaskState.IN_PROGRESS)

    def test_boundary_break_minutes(self):
        """Boundary break minutes."""
        self.assertEqual(self.planner.pause(self.task.id, break_minutes=1).pause_minutes, 1)
        self.planner.resume(self.task.id)
        self.assertEqual(
            self.planner.pause(self.task.id, break_minutes=MAX_BREAK_MINUTES).pause_minutes,
            MAX_BREAK_MINUTES,
        )

    def test_invalid_next_step_does_not_change_state(self):
        """Invalid next step does not change state."""
        with self.assertRaises(ValidationError):
            self.planner.pause(self.task.id, "x" * (MAX_STEP_LENGTH + 1))
        self.assertEqual(self.planner.get_task(self.task.id).state, TaskState.IN_PROGRESS)

    def test_unknown_task(self):
        """Unknown task."""
        for action in (self.planner.start, self.planner.resume, self.planner.complete, self.planner.pause):
            with self.subTest(action=action.__name__):
                with self.assertRaises(TaskNotFoundError):
                    action(404)


class InvalidTransitionTests(unittest.TestCase):
    """Group of tests: invalid transition."""
    def setUp(self):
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
        before = self.planner.get_task(task_id).state
        with self.assertRaises(InvalidTransitionError) as ctx:
            action(task_id, *args)
        self.assertEqual(self.planner.get_task(task_id).state, before)
        return str(ctx.exception)

    def test_start_only_from_todo(self):
        """Start only from todo."""
        for task_id in (self.running, self.paused, self.done):
            self.assert_invalid(self.planner.start, task_id)

    def test_pause_only_from_in_progress(self):
        """Pause only from in progress."""
        for task_id in (self.todo, self.paused, self.done):
            self.assert_invalid(self.planner.pause, task_id)

    def test_resume_only_from_paused(self):
        """Resume only from paused."""
        for task_id in (self.todo, self.running, self.done):
            self.assert_invalid(self.planner.resume, task_id)

    def test_complete_not_from_done(self):
        """Complete not from done."""
        self.assert_invalid(self.planner.complete, self.done)

    def test_cannot_change_next_step_of_done_task(self):
        """Cannot change next step of done task."""
        self.assert_invalid(self.planner.set_next_step, self.done, "x")

    def test_messages_are_understandable(self):
        """Messages are understandable."""
        self.assertIn("Use resume", self.assert_invalid(self.planner.start, self.paused))
        self.assertIn("Start it first", self.assert_invalid(self.planner.pause, self.todo))
        self.assertIn("because it is done", self.assert_invalid(self.planner.complete, self.done))


class ConstructionTests(unittest.TestCase):
    """Group of tests: construction."""
    def test_duplicate_ids_rejected(self):
        """Duplicate ids rejected."""
        from openstudy.study_sessions import Task

        with self.assertRaises(ValidationError):
            StudyPlanner([Task(1, "a"), Task(1, "b")])

    def test_next_id_never_reuses_existing_ids(self):
        """Next id never reuses existing ids."""
        from openstudy.study_sessions import Task

        planner = StudyPlanner([Task(5, "a")], next_id=1)
        self.assertEqual(planner.add_task("b").id, 6)


if __name__ == "__main__":
    unittest.main()
