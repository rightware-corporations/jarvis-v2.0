"""OP01: the conversational JARVIS core WITH tools, as a TextModel adapter (same ``reply/abort/close`` interface as
``LocalSimpleTextAdapter``), so TextFacade sessions, ControlPlane, cancellation and the GUI bridge stay unchanged.

Each turn runs through the EXISTING, audited ``AgentSession`` (pinned OpenJarvis OrchestratorAgent in
``function_calling`` mode = native Ollama tool calling) with:
* the host-built persona (``rightware.persona``) and the conversation history (continuity);
* ONLY the ``browse`` capability: ``web_open/web_type/web_submit/web_follow/web_find`` through ``PublicBrowser``,
  restricted to an EXACT host allowlist given by the host, GET only, SSRF guards, budgets, receipts;
* ``AgentPolicy`` deciding every call (deny-by-default) — the model only PROPOSES tools.
The model may answer directly (no tool) when its own knowledge is adequate. Search is a tool, not a pipeline.

``activity()`` reports the CURRENT phase derived from the live policy log of the running session (real events
only): A interpretar → A pesquisar (search form) / A consultar fontes (page reads) → A analisar → Resposta concluída.
No network is opened here: real hosts need a host fetcher AND a specific operator authorisation."""
from __future__ import annotations

import re
import threading
import time

from rightware.agent.policy import Budgets
from rightware.memory.identity import CURRENT_SESSION

SEARCH_TOOLS = ("web_search", "web_type", "web_submit", "web_find")
READ_TOOLS = ("web_open", "web_follow", "web_read", "doc_read")
MAX_REPLY = 4000
CALC_RETRY_NOTE = (" INSTRUÇÃO DO ANFITRIÃO para esta mensagem: o pedido é um cálculo; chama a ferramenta calculator com "
                   "a expressão exacta ANTES de responder e responde com o resultado que ela devolver.")


ROUTER_SYSTEM = (
    "Decides se a última mensagem do utilizador precisa de ferramentas. Responde só com JSON "
    "{\"rota\": \"conversa\"} ou {\"rota\": \"ferramentas\"}. Escolhe \"ferramentas\" quando a resposta exige dados "
    "externos ou actuais (cotações, câmbio, ouro, notícias, factos que não sabes com segurança) ou um cálculo numérico "
    "exacto. Escolhe \"conversa\" para cumprimentos, perguntas sobre ti, conselhos, planos e explicações gerais que "
    "não dependem de dados externos nem de contas exactas. Ferramentas disponíveis: {tools}.")


_EN = {"the", "what", "is", "are", "how", "please", "can", "could", "you", "your", "my", "times", "of", "and", "do",
       "does", "which", "when", "where", "why", "who", "hello", "hi", "thanks", "thank", "calculate", "tell", "me",
       "about", "with", "this", "that", "for", "much", "many", "plus", "minus", "divided", "good", "morning", "hey",
       "would", "should", "will", "it", "in", "to", "explain", "help", "need", "want", "remember", "i"}
_PT = {"o", "os", "as", "é", "do", "da", "dos", "das", "que", "quanto", "quanta", "qual", "quais", "como", "por",
       "favor", "olá", "ola", "obrigado", "obrigada", "não", "nao", "meu", "minha", "vezes", "são", "está", "esta",
       "um", "uma", "para", "calcula", "bom", "dia", "tarde", "noite", "você", "voce", "tu", "lembra", "sobre",
       "qual", "porque", "onde", "quando", "eu", "isto", "isso", "e", "se", "forem", "mais", "menos", "ajuda"}
HINT = {"en": " LANGUAGE OF THIS MESSAGE: English. Reply in English (keep every other rule above).",
        "pt": " LÍNGUA DESTA MENSAGEM: português. Responde em português de Moçambique."}


def detect_language(text: str) -> str | None:
    """'en' / 'pt' only when the message is clearly in that language; None for ambiguous, mixed or numeric text."""
    words = re.findall(r"[a-záàâãéêíóôõúç]+", (text or "").lower())
    en, pt = sum(w in _EN for w in words), sum(w in _PT for w in words)
    if re.search(r"[ãõçáéíóúâêô]", (text or "").lower()):
        pt += 1
    if en >= 2 and en > 2 * pt:
        return "en"
    if pt >= 1 and pt > 2 * en:
        return "pt"
    return None


def language_hint(text: str) -> str:
    lang = detect_language(text)
    return HINT[lang] if lang else ""


def shared_num_ctx() -> int:
    """REUSE01-B: the ONE context size every local call on the shared model uses.

    Ollama keeps one runner per model; a request whose ``num_ctx`` differs from the loaded runner forces a full
    reload (observed 26–27/11: router 4096 ↔ tools 16384, each switch a multi-second-to->60 s reload on 4 vCPU).
    Reuses the pinned OpenJarvis engine default (``openjarvis.engine.ollama._default_num_ctx``, env JARVIS_NUM_CTX)
    so router, direct conversation and the tool path all match the engine's own requests.
    """
    try:
        from openjarvis.engine.ollama import _default_num_ctx
        return int(_default_num_ctx())
    except Exception:
        return 16384


class ModelRouter:
    """The MODEL decides whether a turn needs tools (no keyword rules). One short JSON call to the local model;
    any failure or unexpected output → "ferramentas" (fail-safe: the tool path has the policy and receipts)."""

    def __init__(self, model: str, tools_description: str, call=None):
        self.model, self.system = model, ROUTER_SYSTEM.replace("{tools}", tools_description)
        self._call = call
        self.last: dict = {}

    def __call__(self, text: str, history: tuple[tuple[str, str], ...]) -> str:
        import json as _json
        import time as _time
        t0 = _time.monotonic()
        # JRV-U01: a standalone initial greeting needs no tools or model classifier.
        # Keep the model-driven router for all substantive requests and follow-ups.
        if self._call is None and not history and re.fullmatch(
                r"\s*(?:ol[áa]|oi|hello|hi|hey|bom dia|boa tarde|boa noite)(?:[, ]+jarvis)?[.!?]*\s*",
                text, re.I):
            self.last = {"route": "conversa", "seconds": 0.0, "reason": "standalone_greeting"}
            return "conversa"
        recent = "\n".join(f"{r}: {t[:300]}" for r, t in tuple(history)[-4:])
        user = (f"Conversa recente:\n{recent}\n\n" if recent else "") + f"Última mensagem: {text}"
        try:
            raw = self._call(self.system, user) if self._call else self._ollama(user)
            route = _json.loads(raw).get("rota")
        except Exception:
            route = None
        route = route if route in ("conversa", "ferramentas") else "ferramentas"
        self.last = {"route": route, "seconds": round(_time.monotonic() - t0, 2)}
        return route

    def _ollama(self, user: str) -> str:
        import json as _json
        import urllib.request
        body = _json.dumps({"model": self.model, "stream": False, "format": "json", "think": False,
                            "keep_alive": "15m",
                            "messages": [{"role": "system", "content": self.system}, {"role": "user", "content": user}],
                            "options": {"temperature": 0, "num_predict": 20, "num_ctx": shared_num_ctx()}}).encode()
        req = urllib.request.Request("http://127.0.0.1:11434/api/chat", data=body,
                                     headers={"Content-Type": "application/json"})
        with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(req, timeout=60) as r:
            return _json.loads(r.read())["message"]["content"]


class ToolChatAdapter:
    def __init__(self, model: str, *, sites: tuple[str, ...], persona: str, browser_fetcher=None,
                 start_url: str | None = None, search_template: str | None = None,
                 allow: tuple[str, ...] = ("browse",), extra_tools_factory=None, post_check=None,
                 router=None, direct=None, research_factory=None, memory=None, documents=None,
                 channel: str = "texto",
                 engine_factory=None, budgets: Budgets | None = None, max_turns: int = 6, timeout_seconds: float = 180.0,
                 audit_path=None, clock=time.monotonic):
        if "browse" in allow and not sites:
            raise ValueError("ToolChatAdapter exige sites autorizados (allowlist exacta)")
        self.allow, self.extra_tools_factory, self.post_check = tuple(allow), extra_tools_factory, post_check
        self.router, self.direct = router, direct    # optional: model-decided direct conversation (no tools)
        # JRV-R02 (optional): a fresh host research toolkit per question (web_search/web_read/doc_read, provenance,
        # citation validation); requires the "websearch" capability in ``allow``.
        if research_factory is not None and "websearch" not in allow:
            raise ValueError("research_factory exige a capacidade 'websearch'")
        self.research_factory, self.research = research_factory, None
        # JRV-M01 (optional): persistent personal memory of the host-declared owner (rightware.memory). Recall goes
        # into the prompt of BOTH paths (direct and tools); writes only through policy-checked memory tools.
        self.memory, self.channel = memory, channel
        # JRV-K01 (optional): the owner's document library (rightware.knowledge); bounded passages for document
        # questions in the prompt, document tools, host source lines. Documents never change memory.
        self.documents = documents
        self.model, self.sites, self.persona = model, tuple(sites), persona
        self.start_url = start_url                 # host-declared search/entry page (https, inside the allowlist)
        self.search_template = search_template     # host-declared search URL with {q} → model tool web_search(query)
        self.browser_fetcher, self.budgets, self.max_turns = browser_fetcher, budgets, max_turns
        self.timeout_seconds, self.audit_path, self._clock = timeout_seconds, audit_path, clock
        self._engine_factory = engine_factory
        self._lock = threading.RLock()
        self._session = None
        self._activity_lock = threading.Lock()
        self._activity_session = None
        self._abort_backend = None
        self._phase, self._since, self._last = "Pronto", clock(), None

    # -- engine (same loopback Ollama + abortable sockets as the tool-free adapter) ------------------------------
    def _engine(self):
        if self._engine_factory is not None:
            return self._engine_factory()
        from openjarvis.engine.ollama import OllamaEngine
        from rightware.text_adapter import abortable_client
        engine = OllamaEngine(host="http://127.0.0.1:11434", timeout=self.timeout_seconds)
        client, self._abort_backend = abortable_client("http://127.0.0.1:11434", self.timeout_seconds)
        engine._client.close()
        engine._client = client
        return engine

    def reply_memory(self, text, history):
        if self.memory is None or not self.memory.owner():
            return "Memória indisponível nesta sessão."
        return self.reply(text, history, memory_only=True)

    def reply(self, text: str, history: tuple[tuple[str, str], ...], *, memory_only=False) -> str:
        from rightware.agent.session import AgentSession
        from rightware.calculator import (arithmetic_intent, binary_expression, clean_history, direct_claim_line, receipt_lines,
                                          strip_imitated_receipts)
        history = clean_history(history)            # REUSE01-B3: host receipt lines never reach the model
        with self._lock:
            self._phase, self._since = "A interpretar", self._clock()
            with self._activity_lock:
                self._last = None
                self._activity_session = CURRENT_SESSION.get()
            persona, mem_info, mem_intent = self.persona, None, False
            memory = self.memory if self.memory is not None and self.memory.owner() else None
            documents = self.documents if not memory_only and self.documents is not None and self.documents.owner() else None
            if memory is not None:
                from rightware.memory.policy import intents
                recalled = memory.recall(text)
                persona = self.persona + memory.context_block(recalled)
                mem_intent = memory_only or bool(intents(text))       # policy: explicit memory requests always reach the tools
                mem_info = {"owner": memory.owner(), "recalled": [m.id for m in recalled], "writes": []}
            doc_intent, doc_info = False, None
            if documents is not None:
                documents.begin(text)
                block = documents.context_block(text)
                doc_intent = bool(block)              # policy: document questions go to the tools path
                persona += block
            # REUSE01-B2: unequivocal calculations go to the tool path deterministically (no router turn, no model
            # arithmetic on the direct path); ambiguous text still goes to the router. Permissions are unchanged:
            # the tool path applies the same AgentPolicy.
            calc_intent = arithmetic_intent(text)
            # Explicit public-page requests must not be sent to tool-free conversation.
            read_intent = bool(self.research_factory is not None and re.search(
                r"^\s*(?:consulta|consulta-me|l[eê]|abre|analisa|visita|read|open|visit|check)\s+https://",
                text, re.I))
            research_intent = read_intent or bool(self.research_factory and re.match(
                r"^\s*(?:pesquisa|pesquise|procura|procure|search for|look up)\s+", text, re.I))
            # DELIVERY-01: per-message language hint appended at the END of the unchanged persona (the 2B model
            # answered "What is 23 times 19?" in Portuguese in INT01 B3 runs 4-6). Ambiguous text: no hint.
            lang = detect_language(text)
            hint = HINT[lang] if lang else ""
            if (self.router is not None and self.direct is not None and not mem_intent and not doc_intent
                    and not calc_intent and not research_intent and self.router(text, tuple(history)) == "conversa"):
                base = getattr(self.direct, "system_prompt", None)
                swap = base is not None and (memory is not None or hint)
                if swap:                                 # same persona + this turn's recalled memory/language hint
                    self.direct.system_prompt = (persona if memory is not None else base) + hint
                try:
                    out = self.direct.reply(text, tuple(history))      # same persona, no tools, no receipts
                finally:
                    if swap:
                        self.direct.system_prompt = base
                out = strip_imitated_receipts(out)
                out += direct_claim_line(out)            # REUSE01-B3: real INT01 run6 "[Fonte: Calculadora exacta]"
                if memory is not None:
                    out = memory.strip_imitated(out)
                    out += memory.annotate(out, [])
                self._last = {"language_hint": lang, "completion": "ANSWERED_DIRECT", "sources": [], "tools": [], "halted": None, "flags": [],
                              "tool_calls": 0, "route": "conversa", "memory": mem_info, "pre_route": None,
                              "route_s": getattr(self.router, "last", {}).get("seconds")}
                self._phase, self._since = "Resposta concluída", self._clock()
                return out
            begin = getattr(self.browser_fetcher, "begin_question", None)
            if callable(begin):                       # per-question HTTP budget (experimental proxy transport)
                begin()
            extra, records = (self.extra_tools_factory() if self.extra_tools_factory and not memory_only else (None, lambda: []))
            allow, mem_records = (set() if memory_only else set(self.allow)), []
            if memory is not None:
                mem_tools, mem_records = memory.tools(text, self.channel)
                extra = {**(extra or {}), **mem_tools}
                allow.add("memory")
            if documents is not None and documents.store.list(documents.owner()):
                extra = {**(extra or {}), **documents.tools(text)}
                allow.add("documents")
            def run_session(note, hist, initial_call=None):
                session = AgentSession(self._engine(), self.model, allow=allow, confirm=lambda q: None,
                                       sites=self.sites, browser_fetcher=self.browser_fetcher, budgets=self.budgets,
                                       extra_tools=extra,
                                       max_turns=self.max_turns, audit_path=self.audit_path, receipts=True,
                                       persona=persona, turn_note=note, start_url=self.start_url,
                                       search_template=self.search_template,
                                       research=(self.research_factory() if self.research_factory and not memory_only else None))
                self.research = session.research
                self._session = session
                try:
                    options = {"initial_call": initial_call} if initial_call else {}
                    return session, session.run(text, history=tuple(hist), **options)
                finally:
                    self._session = None
            expression = binary_expression(text) if calc_intent else None
            first_call = None
            if not mem_intent and not doc_intent:
                if expression and "calculator" in (extra or {}) and "calc" in allow:
                    first_call = ("calculator", {"expression": expression})
                elif (read_intent and "websearch" in allow
                      and len(re.findall(r"https?://", text, re.I)) == 1):
                    first_call = ("web_read", {"target": "U1"})
            session, result = run_session(hint, history, first_call)
            receipts = tuple(getattr(session, "receipts", ()) or ())
            calc_retry = False
            # REUSE01-B3 (observed with real Qwen 2B in INT01): on later turns the model answered a detected
            # calculation without calling the calculator. ONE bounded host retry, only when NOTHING was executed in
            # the first run (no side effects to repeat), the run was not halted/cancelled, and the calculator is
            # enabled. The first answer is discarded; receipts and policy are those of the retry run. The retry has
            # NO history: a detected calculation carries its numbers in the message itself, and run3 showed the 2B
            # model calls the tool on a first turn but copies earlier direct answers on later turns.
            if (first_call is None and calc_intent and "calculator" in (extra or {}) and result.halted is None
                    and not any(r.executed for r in receipts)):
                calc_retry = True
                session, result = run_session(CALC_RETRY_NOTE + hint, ())
                receipts = tuple(getattr(session, "receipts", ()) or ())
            log = list(getattr(getattr(session, "_policy", None), "log", []) or [])
            self._last = {"completion": result.completion, "sources": [s.get("final_url") for s in result.sources],
                          "tools": [o.tool for o in result.outcomes], "halted": result.halted, "flags": result.flags,
                          "tool_calls": len(receipts), "route": "ferramentas" if self.router is not None else None,
                          "pre_route": "pesquisa" if research_intent else ("aritmética" if calc_intent else None),
                          "calc_retry": calc_retry, "language_hint": lang,
                          "receipts": [{"seq": r.sequence, "tool": r.tool, "status": r.status, "executed": r.executed,
                                        "binding": r.binding} for r in receipts][:12],
                          "research": result.verification.get("research"),
                          "denials": [(e.get("tool"), e.get("reason")) for e in log if not e.get("allowed")][:10],
                          "memory": mem_info,
                          "route_s": getattr(self.router, "last", {}).get("seconds") if self.router is not None else None}
            self._phase, self._since = "Resposta concluída", self._clock()
            out = result.text.strip()
            if research_intent and not result.sources:
                out = ("Não consegui consultar a página pedida. Nenhuma fonte foi lida nesta resposta; "
                       "não posso apresentar uma resposta como verificada.")
                self._last["flags"] = list(self._last["flags"]) + ["RESEARCH_NOT_READ"]
            if self.post_check is not None:              # host annotations (sources, integrity) from tool records
                clean = getattr(self.post_check, "clean", None)
                if callable(clean):                        # remove model lines imitating host labels first
                    out, _ = clean(out)
                out += self.post_check(out, records(), text)
            if "calculator" in (extra or {}):        # REUSE01-B2: which tool actually ran, from the receipt ledger
                out = strip_imitated_receipts(out)
                calc_lines = receipt_lines(receipts, result.outcomes, asked=calc_intent, question=text, answer=out)
                if calc_lines:
                    out += "\n\n" + "\n".join(calc_lines)
            if documents is not None:               # document sources/verification from the host only
                out = "\n".join(l for l in out.split("\n")
                                if not re.match(r"^\s*[*_>\-•]*\s*(Fonte: documento|[✓⚠]?\s*Verifica[cç][aã]o do "
                                                r"anfitri[aã]o \(documentos\))", l))
                out, revise_lines = documents.revise(out)
                suffix, doc_info = documents.finalize(out)
                out += suffix + ("\n" + "\n".join(revise_lines) if revise_lines else "")
                self._last["documents"] = doc_info
            if memory is not None:                  # confirmations come only from real database writes
                mem_info["writes"] = [{k: r.get(k) for k in ("tool", "status", "action", "memory_id", "reason", "content")}
                                      for r in mem_records]
                out = memory.strip_imitated(out)
                doc_effect = documents is not None and any(
                    r.get("tool") == "doc_delete" and r.get("status") == "OK" for r in documents.records)
                confirmation = memory.annotate(out, mem_records, other_effects=doc_effect)
                if memory_only and confirmation and mem_records:
                    out = confirmation.strip()
                else:
                    out += confirmation
            return out if len(out) <= MAX_REPLY else out[:MAX_REPLY] + "\n(resposta truncada pelo limite da interface)"

    def activity(self) -> dict:
        """Real phase of the running turn, from the live AgentPolicy log (no simulation)."""
        with self._activity_lock:
            if self._activity_session != CURRENT_SESSION.get():
                return {"phase": "Pronto", "since": self._clock(), "tool_calls": 0, "sources": [], "last": None}
            return self._current_activity()

    def _current_activity(self) -> dict:
        session = self._session
        phase = self._phase
        policy = getattr(session, "_policy", None) if session is not None else None
        log = list(getattr(policy, "log", []) or [])
        if session is not None and log:
            last = log[-1]
            if not last.get("allowed"):
                phase = "A analisar"                    # refused call: the model is told and continues
            elif "outcome" not in last:
                phase = "A pesquisar" if last["tool"] in SEARCH_TOOLS else "A consultar fontes"
            else:
                phase = "A analisar"
        calls = len(session.receipts) if session is not None else (self._last or {}).get("tool_calls", 0)
        return {"phase": phase, "since": self._since, "tool_calls": calls,
                "sources": list((self._last or {}).get("sources", [])) if session is None and self.research_factory else [],
                "last": self._last}

    def abort(self) -> bool:
        session = self._session
        if session is not None:
            session.cancel()
        backend, self._abort_backend = self._abort_backend, None
        if backend is not None:
            backend.abort_all()
        return session is not None

    def close(self) -> None:
        self.abort()
