"""Real native file/Python effects, real policy and receipts, scripted model (not Qwen)."""
import unittest
from rightware.control_plane import ControlPlane, State, Refusal
from rightware.project_mission import ProjectMission, CAPABILITY
from rightware.text_facade import TextFacade

try:
    from labs.work07_r3c1.scenarios import FakeModel, call
    from rightware.agent.session import AgentSession
except ImportError as exc:
    raise unittest.SkipTest(str(exc))


class Text:
    def reply(self, text, history):
        return "synthetic"
    def close(self):
        pass


class ProjectTests(unittest.TestCase):
    def plane(self, steps):
        mission = ProjectMission("fake", engine_factory=lambda: FakeModel(list(steps)))
        cp = ControlPlane(TextFacade(adapter=Text()), missions=(mission,))
        self.addCleanup(cp.close)
        return cp

    def test_project_native_execution(self):
        cp = self.plane([lambda _: call("project_inspect"), lambda _: call("project_test"),
                         lambda _: {"content": "Estudo concluído."}])
        state, code = cp.request(CAPABILITY)
        self.assertEqual(state, State.AUTORIZACAO_NECESSARIA)
        out = cp.authorize_and_run(code)
        self.assertEqual(out.state, State.RESULTADO_VERIFICADO, out)
        self.assertTrue(out.verified)
        self.assertIn("total", out.changes[0])
        self.assertIn("PROJECT_TESTS_OK 2/2", out.changes[1])
        self.assertEqual([x[1:] for x in out.receipt_events], [("project_inspect", "OK"), ("project_test", "OK")])
        self.assertIsInstance(cp.authorize_and_run(code), Refusal)

    def test_no_execution_claim_without_receipts(self):
        cp = self.plane([lambda _: {"content": "Executei tudo."}])
        _, code = cp.request(CAPABILITY)
        out = cp.authorize_and_run(code)
        self.assertFalse(out.verified)
        self.assertEqual(out.receipts_count, 0)

    def test_test_requires_inspection(self):
        cp = self.plane([lambda _: call("project_test"), lambda _: {"content": "Done"}])
        _, code = cp.request(CAPABILITY)
        out = cp.authorize_and_run(code)
        self.assertFalse(out.verified)
        self.assertEqual(out.receipt_events[0][1:], ("project_test", "REFUSED"))
