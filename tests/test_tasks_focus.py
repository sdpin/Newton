import tempfile
import time
import unittest
from datetime import date, timedelta

from newton.bootstrap import build
from newton.core.registry import ApiError
from newton.modules.focus import FocusModule
from newton.modules.tasks import TasksModule


class TasksFocusTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.ctx, self.reg = build(tmp.name, modules=[TasksModule, FocusModule])
        self.addCleanup(self.reg.shutdown)
        self.events = []
        self.ctx.events.subscribe(lambda topic, payload: self.events.append(topic))

    def call(self, method, **params):
        return self.reg.call(method, params)

    def test_task_lifecycle_and_recurrence(self):
        task = self.call("tasks.add", title="Revise", subject="physics", recurrence="daily")
        self.call("tasks.update", task_id=task["id"], title="Revise optics", priority=2)
        self.assertEqual(self.call("tasks.today")[0]["title"], "Revise optics")
        self.call("tasks.set_done", task_id=task["id"], done=True)
        self.assertIn("tasks.completed", self.events)
        upcoming = self.call("tasks.list", filter="upcoming")
        self.assertEqual(upcoming[0]["due"], (date.today() + timedelta(days=1)).isoformat())
        self.call("tasks.set_done", task_id=task["id"], done=False)
        self.assertEqual(self.call("tasks.list", filter="upcoming"), [])
        self.call("tasks.delete", task_id=task["id"])
        self.assertEqual(self.call("tasks.today"), [])
        with self.assertRaises(ApiError):
            self.call("tasks.add", title="  ")

    def test_checklists(self):
        self.assertEqual(len(self.call("tasks.templates")["subjects"]), 3)
        chapter = self.call("tasks.templates")["subjects"][0]["chapters"][0]["id"]
        made = self.call("tasks.add_checklist", template="chapter", chapter=chapter)
        self.assertEqual((made["total"], made["done_count"], made["subject"]), (6, 0, "physics"))
        self.call("tasks.set_item", item_id=made["items"][0]["id"])
        self.assertEqual(self.call("tasks.checklists")[0]["done_count"], 1)
        with self.assertRaises(ApiError):
            self.call("tasks.add_checklist", template="chapter", chapter=chapter)
        mock = self.call("tasks.add_checklist", template="mock")
        self.assertEqual(mock["due"], date.today().isoformat())
        self.call("tasks.delete_checklist", checklist_id=made["id"])
        self.assertEqual(len(self.call("tasks.checklists")), 1)

    def test_pause_keeps_time_and_stop_logs_nothing(self):
        self.assertEqual(self.call("focus.start")["remaining_seconds"], 25 * 60)
        self.assertTrue(self.call("focus.pause")["paused"])
        self.assertFalse(self.call("focus.resume")["paused"])
        self.assertFalse(self.call("focus.stop")["running"])
        self.assertEqual(self.call("focus.sessions"), [])

    def test_finished_work_session_is_logged(self):
        self.call("focus.start", minutes=0.001, subject="chemistry", label="Mole concept")
        time.sleep(0.4)
        state = self.call("focus.state")
        self.assertEqual((state["running"], state["phase"]), (False, "short"))
        [row] = self.call("focus.sessions")
        self.assertEqual((row["subject"], row["label"]), ("chemistry", "Mole concept"))
        self.assertEqual(self.events.count("focus.finished"), 1)


if __name__ == "__main__":
    unittest.main()
