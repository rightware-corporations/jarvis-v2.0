"""Actual Docker terminal via the product mission and scripted model, no Qwen."""
import json
import unittest
from labs.work07_r3c1.scenarios import FakeModel, call
from rightware.terminal_mission import TerminalMission, CAPABILITY, TOOL
from rightware.control_plane import ControlPlane, State
from rightware.text_facade import TextFacade

class Text:
    def reply(self, text, history):
        return "synthetic"
    def close(self):
        pass

class TerminalTests(unittest.TestCase):
    def test_native_terminal_control_plane(self):
        mission = TerminalMission("fake", engine_factory=lambda: FakeModel([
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
        self.assertEqual(report["stdout"].splitlines(), ["/tmp", "42"])
        self.assertEqual(report["exit_code"], 0)
        self.assertEqual(report["network"], "none")
        from openjarvis.tools.docker_shell_exec import get_active_container
        self.assertIsNone(get_active_container())
        print("PASS native Docker terminal: /tmp, 42, exit=0, network=none; cleared active container")
