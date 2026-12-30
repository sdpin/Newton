import tempfile
import threading
import unittest
from pathlib import Path

from newton.ai.base import Delta, Done, Image, State, Turn
from newton.bootstrap import build
from newton.core.registry import ApiError
from newton.modules.chat import MAX_HISTORY_IMAGES, ChatModule, bound_images
from newton.modules.providers import solid_png


class FakeAI:
    """Each stream says "answer"; clear `gate` to hold one mid-answer."""

    def __init__(self):
        self.gate = threading.Event()
        self.gate.set()
        self.entered = threading.Event()

    def resolve(self, role="default"):
        return {"id": "p", "kind": "gemini", "model": "m", "vision": True}

    def provider(self, profile):
        return self

    def stream(self, request, cancel):
        gate = self.gate
        self.entered.set()
        yield Delta("answer")
        gate.wait(5)
        yield State([{"type": "thought"}])
        yield Done("end", "m")


class ChatTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.ai = FakeAI()
        self.ctx, self.reg = build(Path(tmp.name), secrets=object(), ai=self.ai, modules=[ChatModule])
        self.chat = self.reg.modules["chat"]
        self.addCleanup(self.chat.shutdown)
        self.addCleanup(self.ai.gate.set)

    def wait(self):
        for thread, _ in list(self.chat._active.values()):
            thread.join(5)

    def files(self):
        return list((self.ctx.data_dir / "attachments").glob("*"))

    def test_send_regenerate_search_delete(self):
        cid = self.chat.send("torque doubt")["conversation_id"]
        self.wait()
        first = self.chat.get(cid)["messages"][1]
        self.assertEqual((first["status"], first["content"]), ("done", "answer"))
        image = self.chat.add_attachment(solid_png())
        self.chat.send("again", cid, [image["id"]])
        self.wait()
        self.assertEqual(len(self.chat.search("torq")), 1)
        self.chat.regenerate(first["id"])
        self.wait()
        self.assertEqual(len(self.chat.get(cid)["messages"]), 2)
        self.assertEqual(self.files(), [])  # later screenshots are not orphaned
        self.chat.delete(cid)
        self.assertEqual(self.chat.list(), [])
        self.assertEqual(self.chat.search("torq"), [])

    def test_stop(self):
        self.ai.gate.clear()
        cid = self.chat.send("q")["conversation_id"]
        with self.assertRaises(ApiError):
            self.chat.send("q2", cid)
        self.chat.stop(cid)
        self.ai.gate.set()
        self.wait()
        self.assertEqual(self.chat.get(cid)["messages"][1]["status"], "cancelled")

    def test_deleted_worker_cannot_overwrite_reused_ids(self):
        held = self.ai.gate
        held.clear()
        old = self.chat.send("old")["conversation_id"]
        worker = self.chat._active[old][0]
        self.assertTrue(self.ai.entered.wait(5))
        self.chat.delete(old)
        self.ai.gate = threading.Event()
        new = self.chat.send("new")["conversation_id"]
        held.set()
        worker.join(5)
        self.assertTrue(self.chat.get(new)["busy"])
        self.assertEqual(self.chat.get(new)["messages"][1]["status"], "streaming")
        self.ai.gate.set()
        self.wait()

    def test_stale_attachment_and_image_budget(self):
        with self.assertRaises(ApiError):
            self.chat.send("", attachment_ids=[999])
        self.assertEqual(self.chat.list(), [])
        turns = [Turn("user", "t", [Image("image/png", b"x")] * 5) for _ in range(4)]
        bounded = bound_images(turns)
        self.assertEqual(sum(len(t.images) for t in bounded), MAX_HISTORY_IMAGES)
        self.assertEqual(len(bounded[-1].images), 5)
        self.assertIn("omitted", bounded[0].text)


if __name__ == "__main__":
    unittest.main()
