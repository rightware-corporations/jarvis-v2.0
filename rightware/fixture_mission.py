"""Reuse the same AgentSession, ControlPlane and receipt-bound verifier for host fixtures."""
from __future__ import annotations

import hashlib
import json
import threading
import time
from rightware.agent.policy import Budgets
from rightware.control_plane import State, TaskOutcome, model_text_only
from rightware.project_mission import verified_reports

class SingleFixtureMission:
    """One host-defined synthetic fixture, with existing authorization and receipts."""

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
        definition, tool = self.definition, self.definition.name

        def invoke(_):
            if cancelled.is_set():
                return ToolOutcome(tool, "CANCELLED", "Cancelado.", {})
            report = json.dumps(self.fixture(), sort_keys=True)
            reports[tool] = report
            return ToolOutcome(tool, "OK", report, {"file_id": "fixture-report",
                               "file_sha256": hashlib.sha256(report.encode()).hexdigest()})

        if self.engine_factory is None:
            from openjarvis.engine.ollama import OllamaEngine
            engine = OllamaEngine(host="http://127.0.0.1:11434", timeout=120)
        else:
            engine = self.engine_factory()
        agent = AgentSession(engine, self.model, allow={definition.session_flag}, confirm=lambda _: None,
                             extra_tools={tool: (definition, invoke)}, receipts=True,
                             budgets=Budgets(max_calls=2, deadline_seconds=120), max_turns=3)
        with self._lock:
            self._agent = agent
        try:
            if on_start:
                on_start()
            if cancelled.is_set():
                agent.cancel()
            reply = agent.run(self.instruction)
            receipts = agent.receipts
        finally:
            with self._lock:
                self._agent = None
        good = verified_reports(receipts, reports)
        verified = tool in good and not cancelled.is_set() and reply.halted is None
        state = (State.TAREFA_CANCELADA if cancelled.is_set() else State.RESULTADO_VERIFICADO if verified
                 else State.RESULTADO_DESCONHECIDO)
        return TaskOutcome(state, self.capability, self.verified_state if verified else self.incomplete_state, verified,
                           (reports[tool],) if verified else None,
                           ((tool, "VERIFIED" if tool in good else "UNKNOWN", good.get(tool)),),
                           len(receipts), tuple((q.sequence, q.tool, q.status) for q in receipts),
                           "CANCELLED" if cancelled.is_set() else "NONE", "NONE",
                           model_text_only(reply.text), round(time.monotonic() - started, 2))
