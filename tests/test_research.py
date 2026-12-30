"""Research module with a fake AI and a fake fetcher. No network."""

import json
import tempfile
import unittest
from pathlib import Path

from newton.core.db import Database
from newton.core.events import EventBus
from newton.core.registry import ApiError, Context
from newton.modules import research

QUOTE = "Angular momentum is conserved when no external torque acts."


class FakeAi:
    def __init__(self):
        self.calls = []
        self.on_call = lambda cancel: None

    def complete(self, role, system, turns, cancel):
        self.calls.append(turns[0].text)
        self.on_call(cancel)
        if system == research.PLAN_SYSTEM:
            reply = {"queries": ["a", "b", "c", "d", "e"]}
        elif system == research.READ_SYSTEM:
            reply = {"claims": [{"source": 1, "claim": "conserved", "quote": QUOTE},
                                {"source": 1, "claim": "made up", "quote": "This sentence is not on the page at all."}]}
        else:
            reply = {"blocks": [{"text": "It is conserved.", "cites": [1, 9]}, {"text": "Extra.", "cites": []}]}
        return "```json\n" + json.dumps(reply) + "\n```", None


def fake_fetch(url, cancel):
    assert research.allowed(url)
    if "api.php" in url:
        return {"query": {"search": [{"title": "Angular momentum"}]}}
    return {"html": f"<p>{QUOTE}</p><p>{'filler ' * 50}</p>", "latest": {"id": 7}}


def run(module):
    module.start_research("Why is angular momentum conserved?")
    module._thread.join(5)
    return module.status()


class ResearchTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        db = Database(Path(tmp.name) / "t.db")
        db.migrate("research", research.ResearchModule.migrations)
        self.ai = FakeAi()
        ctx = Context(db, EventBus(), None, None, Path(tmp.name), {"ai": self.ai})
        self.module = research.ResearchModule(ctx, fetch=fake_fetch)

    def test_report_keeps_only_verified_citations(self):
        state = run(self.module)
        self.assertEqual(state["stage"], "done", state)
        self.assertEqual(len(state["queries"]), 4)
        report = self.module.open_report(state["report_id"])
        self.assertEqual([e["quote"] for e in report["evidence"]], [QUOTE])
        self.assertEqual([b["cites"] for b in report["blocks"]], [[1], []])
        self.assertEqual(len(self.module.list_reports()), 1)
        self.module.delete_report(state["report_id"])
        self.assertEqual(self.module.list_reports(), [])
        with self.assertRaises(ApiError):
            self.module.open_report(state["report_id"])

    def test_cancel_saves_nothing(self):
        self.ai.on_call = lambda cancel: cancel.cancel()
        self.assertEqual(run(self.module)["stage"], "cancelled")
        self.assertEqual(self.module.list_reports(), [])
        self.assertEqual(len(self.ai.calls), 1)

    def test_allow_list(self):
        self.assertTrue(research.allowed("https://en.wikipedia.org/w/api.php"))
        for url in ("http://en.wikipedia.org/", "https://evil.test/", "https://en.wikipedia.org.evil.test/",
                    "https://user@en.wikipedia.org/", "https://en.wikipedia.org:8443/"):
            self.assertFalse(research.allowed(url), url)

    def test_text_keeps_fractions_and_drops_hidden(self):
        html = ('<p>I = <span class="mwe-math-element"><span class="mwe-math-mathml-inline" style="display: none;"><math><mfrac><mi>L</mi>'
                '<mi>ω</mi></mfrac></math></span><img src="x"></span></p><style>no</style><p hidden>no</p>')
        self.assertEqual(research.page_text(html), "I = L/ω")
