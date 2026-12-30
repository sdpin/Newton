import base64
import tempfile
import threading
import unittest
from pathlib import Path

from newton.ai.base import Delta, Done, Image, ProviderError, State, Turn
from newton.bootstrap import build
from newton.core.registry import ApiError
from newton.modules.chat import MAX_HISTORY_IMAGES, ChatModule, bound_images
from newton.modules.providers import solid_png


def tiny_pdf(text="Projectile motion") -> bytes:
    """A one-page PDF, with selectable text unless `text` is empty."""
    content = f"BT /F1 18 Tf 20 100 Td ({text}) Tj ET".encode() if text else b""
    objects = [
        b"<</Type/Catalog/Pages 2 0 R>>",
        b"<</Type/Pages/Kids[3 0 R]/Count 1>>",
        b"<</Type/Page/Parent 2 0 R/MediaBox[0 0 300 200]/Contents 4 0 R"
        b"/Resources<</Font<</F1 5 0 R>>>>>>",
        b"<</Length %d>>stream\n%s\nendstream" % (len(content), content),
        b"<</Type/Font/Subtype/Type1/BaseFont/Helvetica>>",
    ]
    out, offsets = b"%PDF-1.4\n", []
    for number, body in enumerate(objects, start=1):
        offsets.append(len(out))
        out += b"%d 0 obj\n%s\nendobj\n" % (number, body)
    start = len(out)
    out += b"xref\n0 6\n0000000000 65535 f \n" + b"".join(b"%010d 00000 n \n" % o for o in offsets)
    return out + b"trailer\n<</Size 6/Root 1 0 R>>\nstartxref\n%d\n%%%%EOF\n" % start


class FakeAI:
    """Each stream says "answer"; clear `gate` to hold one mid-answer."""

    def __init__(self):
        self.gate = threading.Event()
        self.gate.set()
        self.entered = threading.Event()

    kind = "gemini"
    host = "generativelanguage.googleapis.com"

    def resolve(self, role="default"):
        return {"id": "p", "kind": self.kind, "model": "m", "vision": True}

    def destination(self, role="default"):
        return {"host": self.host, "model": "m", "local": self.host == "localhost"}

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

    def call(self, method, **params):
        return self.reg.call(f"chat.{method}", params)

    def attach_pdf(self, data=None):
        encoded = base64.b64encode(data or tiny_pdf()).decode()
        return self.call("attach", data_b64=encoded, name="kinematics.pdf")

    def test_pdf_native_or_extracted(self):
        pdf = self.attach_pdf()
        self.assertEqual((pdf["mime"], pdf["pages"]), ("application/pdf", 1))
        sent = self.call("send", attachment_ids=[pdf["id"]])
        self.wait()
        cid, answer = sent["conversation_id"], sent["assistant_message"]["id"]
        self.assertEqual(self.call("list")[0]["title"], "kinematics.pdf")
        native = self.chat.build_turns(cid, answer, "gemini")[0]
        self.assertEqual(native.documents[0].mime, "application/pdf")
        self.assertNotIn("<material>", native.text)
        for kind in ("openai", "ollama"):
            plain = self.chat.build_turns(cid, answer, kind)[0]
            self.assertEqual(plain.documents, [])
            self.assertIn("Projectile motion", plain.text)
        self.call("delete", conversation_id=cid)
        self.assertEqual(self.files(), [])

    def test_bad_pdfs(self):
        for data in (b"%PDF-1.4 rubbish", b"%PDF-" + b"0" * (12 * 1024 * 1024)):
            with self.assertRaises(ApiError):
                self.attach_pdf(data)
        self.assertEqual(self.files(), [])
        self.ai.kind = "ollama"
        scanned = self.attach_pdf(tiny_pdf(""))
        with self.assertRaisesRegex(ApiError, "no selectable text"):
            self.call("send", attachment_ids=[scanned["id"]])

    def test_subject_and_saved(self):
        sent = self.call("send", text="q")
        self.wait()
        cid, answer = sent["conversation_id"], sent["assistant_message"]["id"]
        self.call("set_subject", conversation_id=cid, subject="physics")
        with self.assertRaises(ApiError):
            self.call("set_subject", conversation_id=cid, subject="history")
        self.assertEqual(len(self.call("list", subject="physics")), 1)
        self.assertEqual(self.call("list", subject="chemistry"), [])
        self.call("bookmark", message_id=answer)
        self.assertEqual(self.call("bookmarks", subject="physics")[0]["question"], "q")
        self.assertEqual(self.call("bookmarks", subject="chemistry"), [])

    def test_confirm_before_files_leave(self):
        self.ctx.settings.set("privacy.confirm_external", True)
        image = self.chat.add_attachment(solid_png())
        preview = self.call("outgoing", attachment_ids=[image["id"]])
        self.assertTrue(preview["confirm"])
        self.assertEqual(preview["host"], self.ai.host)
        with self.assertRaisesRegex(ApiError, "Confirm"):
            self.call("send", attachment_ids=[image["id"]])
        sent = self.call("send", attachment_ids=[image["id"]], confirmed=True)
        self.wait()
        cid, answer = sent["conversation_id"], sent["assistant_message"]["id"]
        for method, params in (("send", {"text": "more", "conversation_id": cid}),
                               ("regenerate", {"message_id": answer})):
            with self.assertRaisesRegex(ApiError, "Confirm"):
                self.call(method, **params)  # history re-uploads the image
        self.assertEqual(len(self.call("get", conversation_id=cid)["messages"]), 2)
        self.ai.host = "localhost"
        self.assertFalse(self.call("outgoing", conversation_id=cid)["confirm"])

    def test_token_limit_blocks_before_anything_changes(self):
        def over():
            raise ProviderError("Monthly token limit reached")

        sent = self.call("send", text="q")
        self.wait()
        self.ai.check_limit = over
        with self.assertRaisesRegex(ApiError, "token limit"):
            self.call("send", text="again")
        with self.assertRaisesRegex(ApiError, "token limit"):
            self.call("regenerate", message_id=sent["assistant_message"]["id"])
        self.assertEqual(len(self.call("list")), 1)
        messages = self.call("get", conversation_id=sent["conversation_id"])["messages"]
        self.assertEqual(messages[1]["content"], "answer")

    def test_send_regenerate_search_delete(self):
        cid = self.call("send", text="torque doubt")["conversation_id"]
        self.wait()
        first = self.chat.get(cid)["messages"][1]
        self.assertEqual((first["status"], first["content"]), ("done", "answer"))
        image = self.chat.add_attachment(solid_png())
        self.call("send", text="again", conversation_id=cid, attachment_ids=[image["id"]])
        self.wait()
        self.assertEqual(len(self.chat.search("torq")), 1)
        self.call("regenerate", message_id=first["id"])
        self.wait()
        self.assertEqual(len(self.chat.get(cid)["messages"]), 2)
        self.assertEqual(self.files(), [])  # later screenshots are not orphaned
        self.chat.delete(cid)
        self.assertEqual(self.chat.list(), [])
        self.assertEqual(self.chat.search("torq"), [])

    def test_stop(self):
        self.ai.gate.clear()
        cid = self.call("send", text="q")["conversation_id"]
        with self.assertRaises(ApiError):
            self.call("send", text="q2", conversation_id=cid)
        self.chat.stop(cid)
        self.ai.gate.set()
        self.wait()
        self.assertEqual(self.chat.get(cid)["messages"][1]["status"], "cancelled")

    def test_deleted_worker_cannot_overwrite_reused_ids(self):
        held = self.ai.gate
        held.clear()
        old = self.call("send", text="old")["conversation_id"]
        worker = self.chat._active[old][0]
        self.assertTrue(self.ai.entered.wait(5))
        self.chat.delete(old)
        self.ai.gate = threading.Event()
        new = self.call("send", text="new")["conversation_id"]
        held.set()
        worker.join(5)
        self.assertTrue(self.chat.get(new)["busy"])
        self.assertEqual(self.chat.get(new)["messages"][1]["status"], "streaming")
        self.ai.gate.set()
        self.wait()

    def test_stale_attachment_and_image_budget(self):
        with self.assertRaises(ApiError):
            self.call("send", attachment_ids=[999])
        self.assertEqual(self.chat.list(), [])
        turns = [Turn("user", "t", [Image("image/png", b"x")] * 5) for _ in range(4)]
        bounded = bound_images(turns)
        self.assertEqual(sum(len(t.images) for t in bounded), MAX_HISTORY_IMAGES)
        self.assertEqual(len(bounded[-1].images), 5)
        self.assertIn("omitted", bounded[0].text)


if __name__ == "__main__":
    unittest.main()
