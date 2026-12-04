import io
import zipfile
import stat
import unittest
from rightware.archive_mission import ArchiveMission, inspect_archive, CAPABILITY, TOOL
from rightware.control_plane import ControlPlane, State
from rightware.text_facade import TextFacade
from labs.work07_r3c1.scenarios import FakeModel, call

def archive(entries):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        for name, body in entries:
            z.writestr(name, body)
    return buf.getvalue()

class Text:
    def reply(self, text, history): return "synthetic"
    def close(self): pass

class ArchiveTests(unittest.TestCase):
    def test_selected_project(self):
        data = archive([("src/main.py", "import math\nclass Calc:\n    pass\ndef total():\n    return 42\n"),
                        ("README.md", "Synthetic project")])
        report = inspect_archive(data)
        self.assertEqual(report["files"][0]["declarations"], ["Calc", "total"])
        self.assertEqual(report["files"][0]["imports"], ["math"])
        self.assertEqual(report["execution"], "NOT_RUN")
        mission = ArchiveMission(data, "fake", engine_factory=lambda: FakeModel([
            lambda _: call(TOOL), lambda _: {"content":"Inventário concluído."}]))
        cp = ControlPlane(TextFacade(adapter=Text()), missions=(mission,))
        self.addCleanup(cp.close)
        state, code = cp.request(CAPABILITY)
        self.assertEqual(state, State.AUTORIZACAO_NECESSARIA)
        out = cp.authorize_and_run(code)
        self.assertTrue(out.verified, out)
        self.assertIn("NOT_RUN", out.changes[0])

    def test_reject_unsafe_entries(self):
        for name in ("../escape.py", "/etc/passwd", "a/../../b.py", "a\\b.py",
                     ".env", "src/.git/config", "secret.pem", "a//b.py"):
            with self.subTest(name=name), self.assertRaises(ValueError):
                inspect_archive(archive([(name, "x")]))
        link = zipfile.ZipInfo("link.py")
        link.create_system = 3
        link.external_attr = (stat.S_IFLNK | 0o777) << 16
        with self.assertRaises(ValueError):
            inspect_archive(archive([(link, "/etc/passwd")]))
        with self.assertRaises(ValueError):
            inspect_archive(archive([("A.py","x"),("a.py","y")]))
        with self.assertRaises(ValueError):
            inspect_archive(archive([("big.py","x"*65537)]))

    def test_invalid_syntax_is_not_execution_failure(self):
        report = inspect_archive(archive([("broken.py","def :")]))
        self.assertEqual(report["files"][0]["syntax"], "INVALID")
        self.assertEqual(report["execution"], "NOT_RUN")
