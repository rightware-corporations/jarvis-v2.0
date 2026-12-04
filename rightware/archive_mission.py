"""Read-only study of a host-selected synthetic project ZIP, without extraction or execution."""
from __future__ import annotations
import ast
import hashlib
import io
import json
import stat
import zipfile
from pathlib import PurePosixPath

from rightware.agent.policy import ToolDef
from rightware.fixture_mission import SingleFixtureMission

CAPABILITY = "estudar-projeto-selecionado"
TOOL = "project_archive_inspect"
DEF = ToolDef(TOOL, "Analisa a estrutura e as declarações do projecto ZIP autorizado pelo anfitrião.",
              {}, (), "project-archive", False, 1)
MAX_ZIP = 2 * 1024 * 1024
MAX_TOTAL = 1024 * 1024
MAX_FILE = 64 * 1024
MAX_ENTRIES = 100
ALLOWED = {".py", ".js", ".ts", ".tsx", ".jsx", ".java", ".go", ".rs", ".md", ".json", ".toml", ".txt"}
BLOCK = {".git", ".env", ".ssh", "node_modules", "__pycache__", ".runtime", "secrets", "credentials"}


def inspect_archive(data: bytes):
    if not isinstance(data, bytes) or not 0 < len(data) <= MAX_ZIP:
        raise ValueError("archive size")
    rows, total, seen = [], 0, set()
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        entries = z.infolist()
        if not 0 < len(entries) <= MAX_ENTRIES:
            raise ValueError("entry count")
        for info in entries:
            name = info.filename
            path = PurePosixPath(name)
            parts = path.parts
            if (not parts or path.is_absolute() or "\\" in name or ":" in name or
                    any(p in (".", "..") or p.startswith(".") or p.lower() in BLOCK for p in parts)
                    or any(ord(c) < 32 for c in name) or len(name) > 160
                    or name.rstrip("/") != path.as_posix()):
                raise ValueError("unsafe archive path")
            canonical = path.as_posix().casefold()
            if canonical in seen:
                raise ValueError("duplicate archive path")
            seen.add(canonical)
            mode = (info.external_attr >> 16) & 0xffff
            if stat.S_IFMT(mode) not in (0, stat.S_IFREG, stat.S_IFDIR):
                raise ValueError("nonregular archive entry")
            if info.is_dir():
                continue
            if (path.suffix.lower() not in ALLOWED or info.flag_bits & 1
                    or info.file_size > MAX_FILE or total + info.file_size > MAX_TOTAL):
                raise ValueError("unsupported archive entry")
            with z.open(info) as fh:
                raw = fh.read(MAX_FILE + 1)
            if len(raw) != info.file_size or len(raw) > MAX_FILE or b"\x00" in raw:
                raise ValueError("invalid text entry")
            text = raw.decode("utf-8", errors="strict")
            total += len(raw)
            row = {"path": name, "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest(),
                   "lines": len(text.splitlines())}
            if path.suffix.lower() == ".py":
                try:
                    tree = ast.parse(text)
                except SyntaxError:
                    row["syntax"] = "INVALID"
                else:
                    row["syntax"] = "OK"
                    row["declarations"] = [n.name for n in tree.body
                        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))][:30]
                    row["imports"] = sorted({a.name for n in tree.body if isinstance(n, ast.Import)
                                             for a in n.names} |
                                            {n.module or "" for n in tree.body if isinstance(n, ast.ImportFrom)})[:30]
            rows.append(row)
    if not rows:
        raise ValueError("empty project")
    return {"archive_sha256": hashlib.sha256(data).hexdigest(), "files": rows,
            "total_bytes": total, "execution": "NOT_RUN"}


class ArchiveMission(SingleFixtureMission):
    capability = CAPABILITY
    description = "Estudo de ZIP sintético escolhido pelo anfitrião; só metadados e AST Python, sem execução."
    definition = DEF
    instruction = "Chama project_archive_inspect e explica a estrutura comprovada. Não afirmes ter executado testes."
    verified_state = "ARCHIVE_INVENTORY_VERIFIED"
    incomplete_state = "ARCHIVE_INCOMPLETE"

    def __init__(self, data, model="qwen3.5:2b", *, engine_factory=None):
        super().__init__(model, engine_factory=engine_factory)
        self._report = inspect_archive(data)

    def fixture(self):
        # The exact bounded archive was inspected at host registration; no later path lookup.
        return json.loads(json.dumps(self._report))
