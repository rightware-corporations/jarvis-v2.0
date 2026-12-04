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

    def test_gui_scope_and_actual_task_api(self):
        import tempfile
        from pathlib import Path
        from rightware.gui.server import build_app

        async def inner(scope, receive, send):
            raise AssertionError("not called")

        mission = ProjectMission("fake", engine_factory=lambda: FakeModel([
            lambda _: call("project_inspect"), lambda _: call("project_test"),
            lambda _: {"content": "Estudo concluído."}]))
        with tempfile.TemporaryDirectory() as tmp:
            kwargs = dict(port=8000, models=["fake"], runtime=Path(tmp), inner=inner,
                          adapter_factory=lambda _: Text(), missions=(mission,))
            for owners, origin in [({}, None), ({"x": "lab:x", "y": "lab:y"}, None),
                                   ({"x": "real:x"}, None), ({"x": "lab:x"}, "https://example.com")]:
                with self.subTest(owners=owners, origin=origin), self.assertRaises(ValueError):
                    build_app(**kwargs, owners=owners, public_origin=origin)
            _, bridge = build_app(**kwargs, owners={"operador": "lab:operador"})
            try:
                self.assertIn(CAPABILITY, [c["id"] for c in bridge.capabilities() if c.get("mission")])
                status, data = bridge.task_api("request", {"capability": CAPABILITY})
                self.assertEqual(status, 200)
                self.assertEqual(data["state"], "AUTORIZACAO_NECESSARIA")
                self.assertFalse(bridge.control.running)
                out = bridge.control.authorize_and_run(data["code"])
                self.assertTrue(out.verified, out)
                self.assertIn("PROJECT_TESTS_OK", bridge.outcome_dict(out)["changes"][1])
            finally:
                bridge.control.close()
