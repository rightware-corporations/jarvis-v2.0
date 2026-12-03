"""Cloud-only inventory and direct native tool smoke; no model/network/host-shell grant."""
from __future__ import annotations
import ast
import json
import subprocess
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
VENDOR = ROOT / "vendor/openjarvis"
SRC = VENDOR / "src/openjarvis"
PIN = "f21d902f4d3bd7f0f3f138f1a4613019a394b549"


def inventory():
    assert subprocess.check_output(["git", "-C", str(VENDOR), "rev-parse", "HEAD"], text=True).strip() == PIN
    registrations = {}
    compiled = {}
    for base in (SRC, ROOT / "rightware"):
        files = sorted(base.rglob("*.py"))
        for path in files:
            source = path.read_text(encoding="utf-8")
            compile(source, str(path.relative_to(ROOT)), "exec")
            if base != SRC:
                continue
            for node in ast.walk(ast.parse(source)):
                if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr in {"register", "register_value"} and isinstance(node.func.value, ast.Name) and node.func.value.id.endswith("Registry") and node.args and isinstance(node.args[0], ast.Constant) and isinstance(node.args[0].value, str):
                    registrations.setdefault(node.func.value.id, {}).setdefault(node.args[0].value, []).append(str(path.relative_to(SRC)))
        compiled[str(base.relative_to(ROOT))] = len(files)
    result = {"pin": PIN, "compiled_python_files": compiled,
              "registries": registrations, "counts": {k: len(v) for k, v in registrations.items()},
              "presets": sorted(p.name for p in (VENDOR / "configs/openjarvis/examples").glob("*.toml")),
              "classification": "static literal registry keys, not runtime availability"}
    print(json.dumps(result, sort_keys=True), flush=True)


def smoke():
    from openjarvis.tools.calculator import CalculatorTool
    from openjarvis.tools.file_read import FileReadTool
    from openjarvis.tools.file_write import FileWriteTool
    from openjarvis.tools.code_interpreter import CodeInterpreterTool

    r = CalculatorTool().execute(expression="137*42")
    assert r.success and float(r.content) == 5754, "calculator"
    print("PASS calculator 5754")
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        work = root / "workspace"
        work.mkdir()
        outside = root / "outside.txt"
        outside.write_text("untouched")
        write = FileWriteTool(allowed_dirs=[str(work)])
        read = FileReadTool(allowed_dirs=[str(work)])
        assert write.execute(path="report.txt", content="RIGHTWARE synthetic report").success
        assert read.execute(path="report.txt").content == "RIGHTWARE synthetic report"
        assert (work / "report.txt").read_text() == "RIGHTWARE synthetic report"
        assert not write.execute(path=str(outside), content="unexpected").success
        assert not read.execute(path=str(outside)).success
        assert outside.read_text() == "untouched"
        print("PASS native file creation/read and external-scope rejection")
    r = CodeInterpreterTool().execute(code="print(sum([10,20,30]))")
    assert r.success and r.content.strip() == "60", "code execution"
    assert not CodeInterpreterTool().execute(code="import os").success
    print("PASS native Python execution and disallowed import rejection")
    print("3/3 direct smoke groups; no LLM or browser inference")


if __name__ == "__main__":
    inventory()
    smoke()
