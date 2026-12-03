"""Delivery regression: presentation tasks are explicit, single-owner and loopback-only."""
import ast
import tempfile
import unittest
from pathlib import Path

from rightware.gui.delivery import validate_trial_scope
from rightware.gui.server import build_app


class DeliveryTaskTests(unittest.TestCase):
    def test_scope(self):
        validate_trial_scope("operador=lab:operador", None, None)
        for owners, static, origin in [
            ("", None, None),
            ("operador=lab:operador,cliente=lab:cliente", None, None),
            ("operador=real:cliente", None, None),
            ("operador=lab:operador", "lab:other", None),
            ("operador=lab:operador", None, "https://example.com"),
        ]:
            with self.subTest(owners=owners, static=static, origin=origin):
                with self.assertRaises(ValueError):
                    validate_trial_scope(owners, static, origin)

    def test_launcher_wires_flag_and_guard(self):
        source = Path(__file__).resolve().parents[1] / "labs/presentation/serve.py"
        tree = ast.parse(source.read_text(encoding="utf-8"))
        calls = [n for n in ast.walk(tree) if isinstance(n, ast.Call)]
        launcher = next(n for n in calls if isinstance(n.func, ast.Name) and n.func.id == "build_app")
        self.assertEqual(ast.unparse(next(k.value for k in launcher.keywords if k.arg == "trial")), "x.tarefa_ensaio")
        guard = next(n for n in calls if isinstance(n.func, ast.Name) and n.func.id == "validate_trial_scope")
        self.assertLess(guard.lineno, launcher.lineno)

    def test_existing_gui_task_controller(self):
        class FakeText:
            def reply(self, text, history):
                return "synthetic"
            def close(self):
                pass

        async def inner(scope, receive, send):
            raise AssertionError("inner not invoked")

        for enabled in (False, True):
            with tempfile.TemporaryDirectory() as tmp:
                _, bridge = build_app(port=8000, models=["qwen3.5:2b"], trial=enabled,
                                      runtime=Path(tmp), inner=inner, adapter_factory=lambda _: FakeText(),
                                      owners={"operador": "lab:operador"})
                if not enabled:
                    self.assertEqual(bridge.task_api("request", {"capability": "comparar-versoes-ensaio"})[0], 409)
                else:
                    self.addCleanup(bridge.control.close)
                    cap = "comparar-versoes-ensaio"
                    self.assertIn(cap, [x["id"] for x in bridge.capabilities() if x.get("mission")])
                    status, payload = bridge.task_api("request", {"capability": cap})
                    self.assertEqual(status, 200)
                    self.assertEqual(payload["state"], "AUTORIZACAO_NECESSARIA")
                    self.assertFalse(bridge.control.running)
                    self.assertRegex(payload["code"], r"^[0-9A-F]{6}$")
                    self.assertIsNone(bridge.task_outcome)
