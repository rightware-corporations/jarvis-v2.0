"""Supervised Chromium fixture capability, reusing the pinned native browser tools.
Only host-owned HTML and selectors; no general navigation or filesystem write.
"""
from __future__ import annotations

import base64
import hashlib
import json
import threading
import time

from rightware.agent.policy import ToolDef, Budgets
from rightware.control_plane import State, TaskOutcome, model_text_only
from rightware.project_mission import verified_reports

CAPABILITY = "browser-ensaio"
TOOL = "browser_fixture"
DEF = ToolDef(TOOL, "Executa o formulário sintético autorizado no Chromium e verifica o resultado.",
              {}, (), "browser-fixture", False, 1)
_LOCK = threading.Lock()
HTML = """<!doctype html><html><head><title>RIGHTWARE lab</title></head><body>
<input id="query"><button id="submit" onclick="document.getElementById('result').textContent =
document.getElementById('query').value">Mostrar</button><div id="result"></div></body></html>"""


def browser_fixture():
    # The pinned browser session is process-global and Playwright sync objects are thread-affine.
    # Start, use and close within one tool invocation; never keep a browser across owners or turns.
    from openjarvis.tools import browser as B
    with _LOCK:
        if B._session._page is not None:
            raise RuntimeError("browser session already active")
        try:
            page = B._session.page
            page.context.route("**/*", lambda route: route.abort())
            page.set_content(HTML)
            if not B.BrowserTypeTool().execute(selector="#query", text="JARVIS browser fixture").success:
                raise RuntimeError("type failed")
            if not B.BrowserClickTool().execute(selector="#submit").success:
                raise RuntimeError("click failed")
            result = B.BrowserExtractTool().execute(selector="#result")
            if not result.success or result.content != "JARVIS browser fixture":
                raise RuntimeError("unexpected DOM result")
            screenshot = B.BrowserScreenshotTool().execute()
            if not screenshot.success:
                raise RuntimeError("screenshot failed")
            png = base64.b64decode(screenshot.metadata["screenshot_base64"], validate=True)
            if not png.startswith(b"\x89PNG\r\n\x1a\n") or len(png) <= 100:
                raise RuntimeError("invalid screenshot")
            return {"dom": result.content, "png_bytes": len(png), "png_sha256": hashlib.sha256(png).hexdigest()}
        finally:
            B._session.close()


class BrowserMission:
    capability = CAPABILITY
    description = "Chromium: preencher, clicar, extrair e verificar screenshot num formulário SINTÉTICO sem rede."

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
        from rightware.agent.session import AgentSession, ToolOutcome
        started = time.monotonic()
        reports = {}

        def invoke(_):
            if cancelled.is_set():
                return ToolOutcome(TOOL, "CANCELLED", "Cancelado.", {})
            report = json.dumps(browser_fixture(), sort_keys=True)
            reports[TOOL] = report
            return ToolOutcome(TOOL, "OK", report, {"file_id": "browser-report",
                               "file_sha256": hashlib.sha256(report.encode()).hexdigest()})

        if self.engine_factory is None:
            from openjarvis.engine.ollama import OllamaEngine
            engine = OllamaEngine(host="http://127.0.0.1:11434", timeout=120)
        else:
            engine = self.engine_factory()
        agent = AgentSession(engine, self.model, allow={"browser-fixture"}, confirm=lambda _: None,
                             extra_tools={TOOL: (DEF, invoke)}, receipts=True,
                             budgets=Budgets(max_calls=2, deadline_seconds=120), max_turns=3)
        with self._lock:
            self._agent = agent
        try:
            if on_start:
                on_start()
            if cancelled.is_set():
                agent.cancel()
            reply = agent.run("Executa browser_fixture e apresenta o resultado real do formulário sintético.")
            receipts = agent.receipts
        finally:
            with self._lock:
                self._agent = None
        good = verified_reports(receipts, reports)
        verified = TOOL in good and not cancelled.is_set() and reply.halted is None
        state = (State.TAREFA_CANCELADA if cancelled.is_set() else State.RESULTADO_VERIFICADO if verified
                 else State.RESULTADO_DESCONHECIDO)
        return TaskOutcome(state, CAPABILITY, "BROWSER_VERIFIED" if verified else "BROWSER_INCOMPLETE", verified,
                           (reports[TOOL],) if verified else None,
                           ((TOOL, "VERIFIED" if TOOL in good else "UNKNOWN", good.get(TOOL)),),
                           len(receipts), tuple((q.sequence, q.tool, q.status) for q in receipts),
                           "CANCELLED" if cancelled.is_set() else "NONE", "NONE",
                           model_text_only(reply.text), round(time.monotonic() - started, 2))
