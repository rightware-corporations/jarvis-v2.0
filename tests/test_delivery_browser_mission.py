"""Actual Chromium and control plane with scripted model; no Qwen or external pages."""
import json
import unittest
from labs.work07_r3c1.scenarios import FakeModel, call
from rightware.browser_mission import BrowserMission, CAPABILITY, TOOL
from rightware.control_plane import ControlPlane, State
from rightware.text_facade import TextFacade


class Text:
    def reply(self, text, history):
        return "synthetic"
    def close(self):
        pass


class BrowserTests(unittest.TestCase):
    def test_native_browser_control_plane(self):
        mission = BrowserMission("fake", engine_factory=lambda: FakeModel([
            lambda _: call(TOOL), lambda _: {"content": "Concluído."}]))
        cp = ControlPlane(TextFacade(adapter=Text()), missions=(mission,))
        self.addCleanup(cp.close)
        state, code = cp.request(CAPABILITY)
        self.assertEqual(state, State.AUTORIZACAO_NECESSARIA)
        out = cp.authorize_and_run(code)
        self.assertEqual(out.state, State.RESULTADO_VERIFICADO, out)
        self.assertTrue(out.verified)
        self.assertEqual(out.receipt_events, ((1, TOOL, "OK"),))
        report = json.loads(out.changes[0])
        self.assertEqual(report["dom"], "JARVIS browser fixture")
        self.assertGreater(report["png_bytes"], 100)
        self.assertEqual(len(report["png_sha256"]), 64)
        from openjarvis.tools import browser as B
        self.assertIsNone(B._session._page)
