import tempfile
import unittest

from newton.bootstrap import build
from newton.core.registry import ApiError
from newton.modules.calendar import Calendar
from newton.modules.notes import Notes


class NotesCalendarTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.ctx, self.registry = build(tmp.name, modules=[Notes, Calendar])
        self.call = self.registry.call

    def test_notes(self):
        note = self.call("notes.create", {"title": "Kinematics", "body": "$v=u+at$", "subject": "physics"})
        other = self.call("notes.create", {"title": "", "body": "100% yield", "subject": ""})
        self.assertEqual(other["title"], "Untitled note")
        self.call("notes.update", {"id": note["id"], "pinned": True, "formula": True})
        self.assertEqual(self.call("notes.list")[0]["id"], note["id"])
        self.assertEqual(len(self.call("notes.list", {"formula": True})), 1)
        self.assertEqual(len(self.call("notes.list", {"query": "v=u", "subject": "physics"})), 1)
        self.assertEqual([n["id"] for n in self.call("notes.list", {"query": "%"})], [other["id"]])
        self.assertEqual(self.call("notes.get", {"id": note["id"]})["body"], "$v=u+at$")
        self.call("notes.delete", {"id": note["id"]})
        with self.assertRaises(ApiError):
            self.call("notes.get", {"id": note["id"]})

    def test_builtin_dates(self):
        dates = [e["date"] for e in self.call("calendar.list")]
        self.assertEqual(len(dates), 13)
        self.assertEqual((dates[0], dates[-1]), ("2027-01-20", "2027-05-23"))
        self.assertNotIn("2027-01-25", dates)
        with self.assertRaises(ApiError):
            self.call("calendar.delete", {"id": "jee-2027-01-20"})

    def test_events(self):
        event = self.call("calendar.add", {"title": "Mock", "date": "2027-01-01", "kind": "mock", "time": "09:00"})
        upcoming = self.call("calendar.upcoming", {"limit": 2, "today": "2026-12-30"})
        self.assertEqual([(e["title"], e["days_left"]) for e in upcoming],
                         [("Mock", 2), ("JEE Main 2027 Session 1", 21)])
        for bad in ({"date": "2027-02-30"}, {"date": "20270101"}, {"time": "25:00"}, {"kind": "x"}, {"title": " "}):
            with self.assertRaises(ApiError):
                self.call("calendar.add", {"title": "a", "date": "2027-01-01", **bad})
        self.call("calendar.delete", {"id": event["id"]})
        self.assertEqual(len(self.call("calendar.list", {"end": "2027-01-19"})), 0)


if __name__ == "__main__":
    unittest.main()
