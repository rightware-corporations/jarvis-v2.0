"""Supervised project-study mission. Host-owned synthetic Python project; no arbitrary shell or user paths.
Reuses AgentSession, AgentPolicy, ReceiptLedger, OpenJarvis file reader and code interpreter.
"""
from __future__ import annotations

import ast
import hashlib
import json
import tempfile
import threading
import time
from pathlib import Path

from rightware.control_plane import State, TaskOutcome, model_text_only
from rightware.agent.policy import ToolDef, Budgets

CAPABILITY = "estudar-projeto-ensaio"
SOURCE = "def total(values):\n    return sum(values)\n"
TESTS = "assert total([2, 3, 5]) == 10\nassert total([]) == 0\nprint('PROJECT_TESTS_OK 2/2')\n"
FILES = {"app.py": SOURCE, "test_app.py": TESTS}
INSTRUCTION = ("Estuda o projecto Python sintético autorizado. Chama project_inspect e depois project_test. "
               "Explica a estrutura e o resultado dos testes com base nas ferramentas, sem inventar.")
DEFS = {name: ToolDef(name, desc, {}, (), "project-study", False, 1) for name, desc in (
    ("project_inspect", "Lê e analisa os dois ficheiros do projecto de ensaio autorizado."),
    ("project_test", "Executa os dois testes fixos do projecto de ensaio e devolve a saída real."),
)}


def verified_reports(receipts, results):
    good = {}
    for receipt in receipts:
        report = results.get(receipt.tool)
        if (report is not None and receipt.authorized and receipt.executed and receipt.binding == "BOUND"
                and not receipt.late and receipt.audit == "OK" and receipt.status == "OK"
                and dict(receipt.file_evidence or ()).get("file_sha256") == hashlib.sha256(report.encode()).hexdigest()):
            good[receipt.tool] = receipt.sequence
    return good


class ProjectMission:
    capability = CAPABILITY
    description = ("Estudar projecto Python SINTÉTICO: ler estrutura e código, identificar funções e executar "
                   "dois testes fixos. Sem acesso a projectos pessoais, shell arbitrário ou Internet.")

    def __init__(self, model="qwen3.5:2b", *, engine_factory=None):
        self.model, self.engine_factory = model, engine_factory
        self._agent = None
        self._lock = threading.Lock()

    def cancel(self):
        with self._lock:
            if self._agent is None:
                return False
            self._agent.cancel()
            return True

    def run(self, cancelled, on_start=None):
        from openjarvis.tools.file_read import FileReadTool
        from openjarvis.tools.code_interpreter import CodeInterpreterTool
        from rightware.agent.session import AgentSession, ToolOutcome

        started = time.monotonic()
        results = {}
        with tempfile.TemporaryDirectory(prefix="jrv-project-") as tmp:
            root = Path(tmp)
            for name, source in FILES.items():
                (root / name).write_text(source, encoding="utf-8")
            reader = FileReadTool(allowed_dirs=[tmp])

            def inspect(_):
                if cancelled.is_set():
                    return ToolOutcome("project_inspect", "CANCELLED", "Tarefa cancelada.", {})
                rows = []
                for name, expected in FILES.items():
                    read = reader.execute(path=name)
                    if not read.success or read.content != expected:
                        return ToolOutcome("project_inspect", "FAILED", "Leitura não confirmada.", {})
                    tree = ast.parse(read.content, filename=name)
                    rows.append({"file": name, "functions": [n.name for n in tree.body if isinstance(n, ast.FunctionDef)],
                                 "sha256": hashlib.sha256(read.content.encode()).hexdigest()})
                report = json.dumps(rows, ensure_ascii=False, sort_keys=True)
                results["project_inspect"] = report
                return ToolOutcome("project_inspect", "OK", report,
                                   {"file_id": "project-inventory", "file_sha256": hashlib.sha256(report.encode()).hexdigest()})

            def test(_):
                if cancelled.is_set() or "project_inspect" not in results:
                    return ToolOutcome("project_test", "REFUSED", "Inspecção obrigatória antes dos testes.", {})
                # Never execute model-provided or file-provided code. This exact code is host-owned.
                out = CodeInterpreterTool(timeout=10).execute(code=SOURCE + TESTS)
                if not out.success or out.content.strip() != "PROJECT_TESTS_OK 2/2":
                    return ToolOutcome("project_test", "FAILED", "Testes falharam ou saída inesperada.", {})
                report = "Python: 2/2 testes executados; stdout: " + out.content.strip()
                results["project_test"] = report
                return ToolOutcome("project_test", "OK", report,
                                   {"file_id": "project-tests", "file_sha256": hashlib.sha256(report.encode()).hexdigest()})

            if self.engine_factory is None:
                from openjarvis.engine.ollama import OllamaEngine
                engine = OllamaEngine(host="http://127.0.0.1:11434", timeout=120)
            else:
                engine = self.engine_factory()
            agent = AgentSession(engine, self.model, allow={"project-study"}, confirm=lambda _: None,
                                 extra_tools={"project_inspect": (DEFS["project_inspect"], inspect),
                                              "project_test": (DEFS["project_test"], test)},
                                 receipts=True, budgets=Budgets(max_calls=4, deadline_seconds=120),
                                 max_turns=4)
            with self._lock:
                self._agent = agent
            try:
                if on_start:
                    on_start()
                if cancelled.is_set():
                    agent.cancel()
                reply = agent.run(INSTRUCTION)
                receipts = agent.receipts
            finally:
                with self._lock:
                    self._agent = None
        good = verified_reports(receipts, results)
        verified = set(good) == set(DEFS) and not cancelled.is_set() and reply.halted is None
        state = (State.TAREFA_CANCELADA if cancelled.is_set() else State.RESULTADO_VERIFICADO if verified
                 else State.EXECUCAO_PARCIAL if good else State.RESULTADO_DESCONHECIDO)
        return TaskOutcome(state, CAPABILITY, "PROJECT_VERIFIED" if verified else "PROJECT_INCOMPLETE", verified,
                           tuple(results[n] for n in DEFS) if verified else None,
                           tuple((n, "VERIFIED" if n in good else "UNKNOWN", good.get(n)) for n in DEFS),
                           len(receipts), tuple((q.sequence, q.tool, q.status) for q in receipts),
                           "CANCELLED" if cancelled.is_set() else "NONE", "NONE",
                           model_text_only(reply.text), round(time.monotonic() - started, 2))
