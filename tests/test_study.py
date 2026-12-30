import tempfile
import unittest

from newton.ai.prompts import chapter_index
from newton.bootstrap import build
from newton.core.registry import ApiError
from newton.modules.study import StudyModule


class StudyTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.ctx, self.registry = build(tmp.name, modules=[StudyModule])
        self.addCleanup(self.ctx.db.close)
        self.call = self.registry.call
        self.module = self.registry.modules["study"]

    def test_stats_with_and_without_focus_table(self):
        self.call("study.log", {"minutes": 30, "subject": "physics"})
        self.assertEqual(self.call("study.stats")["today"], 30)
        self.ctx.db.execute("CREATE TABLE focus_sessions (id INTEGER PRIMARY KEY, "
                            "started_at REAL, minutes REAL, subject TEXT, label TEXT)")
        self.ctx.db.insert("focus_sessions", {"started_at": self.module.now() - 86400,
                                              "minutes": 25, "subject": "physics"})
        stats = self.call("study.stats")
        self.assertEqual((stats["streak"], stats["month_total"]), (2, 55))
        self.assertEqual(stats["subjects"], {"physics": 55})

    def test_chat_events_feed_revision_and_weak_chapters(self):
        tags = {"subject": "physics", "chapter": "phy-kinematics", "difficulty": 2}
        payload = {"conversation_id": 1, "message_id": 1, "tags": tags}
        self.ctx.emit("chat.answered", payload)
        self.assertEqual(self.call("study.queue")["total"], 0)  # due tomorrow
        for _ in range(2):
            self.ctx.emit("chat.feedback", {**payload, "value": "confused"})
        start = self.module.now()
        self.module.now = lambda: start + 2 * 86400
        due = self.call("study.queue")["due"]
        self.assertEqual(len(due), 1)
        self.assertEqual(self.ctx.services["weak_chapters"](), ["Kinematics"])
        self.call("study.review", {"id": due[0]["id"], "outcome": "solid"})
        self.assertEqual(self.call("study.queue")["total"], 0)

    def test_syllabus_scores_and_validation(self):
        self.call("study.set_chapter", {"chapter": "phy-units", "status": "done"})
        self.assertEqual(self.call("study.chapters")[0]["chapters"][0]["status"], "done")
        for score in (100, 160):
            self.call("study.add_test", {"name": "Mock", "score": score, "max_score": 200})
        self.assertEqual(self.call("study.tests")["trend"], 30)
        with self.assertRaises(ApiError):
            self.call("study.log", {"minutes": "nan"})

    def test_weekly_report(self):
        empty = self.call("study.report")
        self.assertEqual((empty["minutes"], empty["strongest"], empty["struggled"]), (0, [], []))
        self.call("study.log", {"minutes": 90, "subject": "physics"})
        self.call("study.set_chapter", {"chapter": "phy-units", "status": "done"})
        for chapter, value, conversation in (("phy-kinematics", "confused", 1),
                                             ("che-mole-concept", "got_it", 2)):
            tags = {"chapter": chapter if chapter in chapter_index() else "phy-units"}
            for _ in range(3):
                self.ctx.emit("chat.feedback", {"conversation_id": conversation, "value": value,
                                                "message_id": 1, "tags": tags})
        report = self.call("study.report")
        self.assertEqual((report["minutes"], report["days_studied"]), (90, 1))
        self.assertEqual(report["goal_minutes"], 240 * 7)
        self.assertEqual([r["chapter"] for r in report["weakest"]], ["phy-kinematics"])
        self.assertEqual(report["struggled"][0]["times"], 3)
        self.assertEqual(report["priorities"][0]["text"], "Rework Kinematics")
        later = self.module.now() + 20 * 86400
        self.module.now = lambda: later
        stale = [r["chapter"] for r in self.call("study.report")["not_revised"]]
        self.assertIn("phy-units", stale)
        self.assertIn("phy-kinematics", stale)


if __name__ == "__main__":
    unittest.main()
