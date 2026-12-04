"""Delivery launcher research boundary: no live network or inference in these tests."""
import ast
import unittest
from pathlib import Path
from rightware.agent.web import WebRefused
from rightware.gui.research_window import ResearchWindow


class ResearchWindowTests(unittest.TestCase):
    def window(self, **kwargs):
        opts = dict(authorization="DELIVERY-LAB", started=100.0, minutes=2,
                    owners="operador=lab:operador", clock=lambda: self.now, max_hops=2)
        opts.update(kwargs)
        return ResearchWindow(**opts)

    def setUp(self):
        self.now = 101.0

    def test_requires_bounded_synthetic_scope(self):
        for opts in (dict(authorization=""), dict(started=None), dict(started=102),
                     dict(minutes=59), dict(started=-100), dict(owners="x=real:client"),
                     dict(owners="x=lab:a,y=lab:b"), dict(static_owner="lab:x")):
            with self.subTest(opts=opts), self.assertRaises(ValueError):
                self.window(**opts)

    def test_window_budget_shared_by_fresh_toolkits(self):
        w = self.window()
        a, b = w.toolkit(), w.toolkit()
        self.assertTrue(a.verifies_destination and b.verifies_destination)
        self.assertIsNot(a, b)
        a.fetcher.url_guard("https://example.com/a")
        b.fetcher.url_guard("https://example.org/b")
        with self.assertRaises(WebRefused):
            w.toolkit().fetcher.url_guard("https://example.net/c")

    def test_expiry_and_static_redirect_rules(self):
        w = self.window()
        for url in ("http://example.com", "https://localhost/a",
                    "https://example.com/login", "https://example.org/installer.exe",
                    "https://127.0.0.1/a"):
            with self.subTest(url=url), self.assertRaises(WebRefused):
                w.guard(url)
        self.assertEqual(w.hops, 0)
        self.now = 220
        with self.assertRaises(WebRefused):
            w.guard("https://example.com")

    def test_existing_research_and_launcher_wiring(self):
        w = self.window()
        t = w.toolkit()
        t.begin("Lê https://example.com/public")
        self.assertIsNotNone(t.prov.resolve("U1")[0])
        self.assertIsNone(t.prov.resolve("https://other.example/page")[0])
        self.assertEqual(set(t.tools()), {"web_search", "web_read", "doc_read"})
        path = Path(__file__).resolve().parents[1] / "labs/presentation/serve.py"
        tree = ast.parse(path.read_text(encoding="utf-8"))
        call = next(n for n in ast.walk(tree) if isinstance(n, ast.Call)
                    and isinstance(n.func, ast.Name) and n.func.id == "ToolChatAdapter")
        opts = {k.arg: ast.unparse(k.value) for k in call.keywords}
        self.assertIn("research_window.toolkit", opts["research_factory"])
        self.assertIn("websearch", opts["allow"])
