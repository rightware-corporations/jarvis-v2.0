"""ISSA PRESENTATION RELEASE (LAB launcher, EXPERIMENTAL tools/transport): the REAL GUI (B6 auth + HUD + JARVIS
persona) whose chat runs through AgentSession/Orchestrator (native tool calling, AgentPolicy, receipts) with ONLY two
host-declared tools:
  get_exchange_rate — BM bulletins (USD/MZN & other MZN pairs, XAU/USD) + optional ECB (Frankfurter) for EUR/USD, GBP/USD;
  web_research      — Wikipedia (pt/en) search + read best article.
Answers get host-built source lines and a financial integrity check (labs/f01/integrity.py).
Modes: --offline (replay of the documents collected in OP01-FX-REAL-PROXY; research → NOT_RETRIEVED, no network)
       --proxy   (session-proxy transport; requires --autorizacao and --janela-inicio of an operator authorisation).
Usage: .runtime/gui/venv/bin/python -m labs.presentation.serve --offline|--proxy [...] [--public-origin URL --public-minutes N]"""
import argparse
import re
import datetime as dt
import json
from pathlib import Path

from labs.f01.bm_fx import TOOL_SPEC, ExchangeRateTool, Source
from labs.f01.integrity import check
from labs.f01.research_tool import SPEC as RSPEC, ResearchTool
from rightware.agent.policy import ToolDef
from rightware.agent.session import ToolOutcome
from rightware.agent.web import WebRefused
from rightware.assistant_tools import ToolChatAdapter
from rightware.calculator import CALC_DEF, run_calculator
from rightware.gui.server import build_app, serve
from rightware.persona import RuntimeFacts, system_prompt

BM = ("www.bancomoc.mz", "bancomoc.mz")
WIKI = ("pt.wikipedia.org", "en.wikipedia.org")
ECB = ("api.frankfurter.dev",)     # 25/11: .app now 301-redirects here; needs a NEW authorisation including this host
TEMPLATES = {"pt": "https://pt.wikipedia.org/w/index.php?search={q}&fulltext=1&ns0=1",
             "en": "https://en.wikipedia.org/w/index.php?search={q}&fulltext=1&ns0=1"}
FX_DEF = ToolDef("get_exchange_rate", TOOL_SPEC["function"]["description"],
                 {"base_currency": {"type": "string", "maxLength": 3, "description": "ISO: USD, EUR, GBP, ZAR, XAU…"},
                  "quote_currency": {"type": "string", "maxLength": 3, "description": "ISO: MZN ou USD"},
                  "reference_date": {"type": "string", "maxLength": 10, "description": "AAAA-MM-DD ou latest"}},
                 ("base_currency",), session_flag="fx", consequential=False, max_calls=4)
C_DEF = CALC_DEF                                   # REUSE01-B2: one product definition (rightware.calculator)
R_DEF = ToolDef("web_research", RSPEC["function"]["description"],
                {"query": {"type": "string", "maxLength": 120, "description": "2 a 6 palavras-chave"},
                 "language": {"type": "string", "enum": ["pt", "en"], "maxLength": 2, "description": "pt ou en"}},
                ("query",), session_flag="research", consequential=False, max_calls=3)


def proxy_source(fetcher, store: Path) -> Source:
    """BM/ECB documents through the experimental fetcher; bytes read back from its audited store (sha256)."""
    def get(url):
        try:
            fetcher.fetch(url, host_allowed=lambda h: True)
        except WebRefused:
            pass
        last = fetcher.audit[-1] if fetcher.audit else {}
        if last.get("status") != 200 or not last.get("sha256"):
            return None
        return (store / f"{last['sha256']}.bin").read_bytes(), last.get("content_type", ""), last["utc"]
    return Source(get, "Banco de Moçambique / BCE via transporte EXPERIMENTAL session_proxy")


HOST_LABEL = re.compile(r"^\s*[*_>\-•]*\s*(Fonte:|\*\*Fonte|✓ Verificação do anfitrião|⚠ Verificação do anfitrião|"
                        r"⚠ Nenhuma ferramenta financeira)", re.I)


def strip_imitated(answer: str) -> tuple[str, int]:
    """The HOST owns its labels: model lines imitating host source/verification annotations are removed."""
    kept, removed = [], 0
    for line in answer.split("\n"):
        if HOST_LABEL.match(line) and ("anfitrião" in line or "bancomoc.mz" in line or "wikipedia.org" in line
                                       or "frankfurter" in line or "Nenhuma ferramenta" in line):
            removed += 1
            continue
        kept.append(line)
    return "\n".join(kept), removed


def annotate(answer, records, question):
    fx = [r for r in records if r.get("tool") == "get_exchange_rate"]
    rs = [r for r in records if r.get("tool") == "web_research" and r.get("status") == "OK"]
    lines = []
    for r in fx:
        if r.get("status") in ("OK", "DERIVED"):
            p = r["provenance"]
            lines.append(f"Fonte: {p['document_url']} — dados de {r.get('reference_date')}"
                         + (f", boletim {p['bulletin']}" if p.get("bulletin") else "") + f" (obtido {p['retrieved_at']})")
    for r in rs:
        lines.append(f"Fonte: {r['read_url']} (lida pelo JARVIS; conteúdo externo não verificado)")
    if fx:
        c = check(answer, fx, question)
        if c["issues"]:
            lines.append("⚠ Verificação do anfitrião: valores sem correspondência no registo da ferramenta: "
                         + ", ".join(sorted({i["value"] for i in c["issues"]})) + " — não os considere confirmados.")
        elif c["sustained"]:
            lines.append(f"✓ Verificação do anfitrião: {len(c['sustained'])} valor(es) financeiro(s) conferem com o registo.")
    elif any(k in answer.lower() for k in ("cotação", "taxa de câmbio", "xau", "onça")) and not records:
        lines.append("⚠ Nenhuma ferramenta financeira foi consultada nesta resposta: valores numéricos não confirmados.")
    return ("\n\n" + "\n".join(lines)) if lines else ""


if __name__ == "__main__":
    a = argparse.ArgumentParser()
    m = a.add_mutually_exclusive_group(required=True)
    m.add_argument("--offline", action="store_true")
    m.add_argument("--proxy", action="store_true")
    m.add_argument("--pesquisa-publica", action="store_true", help="Pesquisa HTTPS pública directa, ensaio sintético autorizado; câmbio em replay")
    a.add_argument("--unified-local-trial", action="store_true",
                   help="Explicit synthetic loopback integration trial; bounded public research and supervised missions")
    a.add_argument("--autorizacao", default="")
    a.add_argument("--janela-inicio", type=float)
    a.add_argument("--janela-minutos", type=float, default=60.0)   # authorised window length (operator decision)
    a.add_argument("--port", type=int, default=8000)
    a.add_argument("--model", default="qwen3.5:2b")
    a.add_argument("--hoje", default=dt.date.today().isoformat())
    a.add_argument("--public-origin")
    a.add_argument("--public-minutes", type=float)
    a.add_argument("--public-deadline", type=float, help="LIVE02: original absolute expiry as Unix UTC seconds; never extend on recovery")
    a.add_argument("--storage", choices=("sqlite", "postgres"), default="sqlite", help="DB01: explicit storage selection; never fall back")
    a.add_argument("--state-dir", help="LIVE02: existing private persistent directory outside checkout; missing/corrupt stores refuse startup")
    a.add_argument("--voz", action="store_true")
    a.add_argument("--projeto-zip-ensaio", help="ZIP sintético escolhido pelo anfitrião; leitura limitada, sem execução")
    a.add_argument("--terminal-ensaio", action="store_true", help="Terminal Docker supervisionado, comandos fixos sem rede")
    a.add_argument("--browser-ensaio", action="store_true", help="Chromium supervisionado, formulário sintético sem rede")
    a.add_argument("--projeto-ensaio", action="store_true", help="Estudo supervisionado de projecto Python sintético")
    a.add_argument("--tarefa-ensaio", action="store_true",
                   help="Activa a comparação supervisionada de ficheiros SINTÉTICOS P1 (um operador apenas)")
    a.add_argument("--memoria-dono", help="JRV-M01: activa a memória pessoal persistente deste dono (ex.: lab:alfa, "
                                          "local:issa). Um dono por processo; nunca a sessão B6.")
    a.add_argument("--donos", default="", help="INT01: rótulo=dono separados por vírgula (ex.: operador=lab:operador,"
                                               "issa=lab:issa); a 1.ª ligação é do 1.º rótulo; memória e documentos "
                                               "seguem o dono da sessão autenticada")
    a.add_argument("--documentos", action="store_true", help="JRV-K01: biblioteca documental do mesmo dono "
                                                              "(exige --memoria-dono)")
    a.add_argument("--documentos-ficheiro", default=None, help="SQLite dos documentos (por omissão .runtime/knowledge/…)")
    a.add_argument("--memoria-ficheiro", default=None, help="SQLite (por omissão .runtime/memory/jarvis-memory.sqlite3)")
    a.add_argument("--codespaces-private", action="store_true",
                   help="Experimental Codespaces-only synthetic private ingress; explicit opt-in")
    a.add_argument("--codespaces-operator", action="store_true", help="Integrated creator-only HTTPS profile")
    x = a.parse_args()
    if x.codespaces_operator and (x.codespaces_private or x.unified_local_trial or not x.pesquisa_publica
            or not x.voz or not x.documentos or not x.state_dir or x.storage != "sqlite"
            or x.donos != "operador=lab:operador" or x.memoria_dono or x.projeto_zip_ensaio
            or not all((x.tarefa_ensaio, x.terminal_ensaio, x.browser_ensaio, x.projeto_ensaio))):
        a.error("OPERATOR_PROFILE_REFUSED")
    if x.codespaces_private:
        import math
        import time
        from labs.presentation.codespaces_access import expected_origin
        try:
            expected = expected_origin(port=x.port)
        except ValueError as exc:
            a.error(str(exc))
        if (not x.offline or x.public_origin != expected
                or x.public_minutes != 45 or x.public_deadline is None
                or not math.isfinite(x.public_deadline)
                or not time.time() < x.public_deadline <= time.time() + 2700
                or x.storage != "sqlite" or not x.state_dir or not x.documentos
                or x.donos != "operador=lab:operador" or x.memoria_dono
                or x.tarefa_ensaio or x.projeto_ensaio or x.browser_ensaio
                or x.terminal_ensaio or x.projeto_zip_ensaio):
            a.error("CODESPACES_PRIVATE_SCOPE_REFUSED")
    if x.unified_local_trial:
        if (not x.pesquisa_publica or x.public_origin is not None or x.codespaces_private
                or x.storage != "sqlite" or not x.state_dir or not x.documentos
                or x.donos != "operador=lab:operador" or x.memoria_dono is not None
                or x.projeto_zip_ensaio or not x.voz):
            a.error("UNIFIED_LOCAL_TRIAL_SCOPE_REFUSED")
        from rightware.gui.delivery import validate_trial_scope
        validate_trial_scope(x.donos, x.memoria_dono, x.public_origin)
    research_window = None
    if x.pesquisa_publica:
        from rightware.gui.research_window import ResearchWindow
        try:
            research_window = ResearchWindow(authorization=x.autorizacao, started=x.janela_inicio,
                                             minutes=x.janela_minutos, owners=x.donos, static_owner=x.memoria_dono)
        except ValueError as exc:
            a.error(str(exc))
        effects = (x.tarefa_ensaio or x.projeto_ensaio or x.browser_ensaio or x.terminal_ensaio or x.projeto_zip_ensaio)
        if ((x.public_origin and not x.codespaces_operator) or x.storage != "sqlite"
                or (effects and not (x.unified_local_trial or x.codespaces_operator))):
            a.error("Pesquisa pública: apenas loopback, SQLite sintético; integração exige ensaio local explícito")
    if x.tarefa_ensaio or x.projeto_ensaio or x.browser_ensaio or x.terminal_ensaio or x.projeto_zip_ensaio:
        from rightware.gui.delivery import validate_trial_scope
        try:
            if not x.codespaces_operator:
                validate_trial_scope(x.donos, x.memoria_dono, x.public_origin)
        except ValueError as exc:
            a.error(str(exc))
    postgres = None
    if x.storage == "postgres":
        if x.state_dir or x.memoria_ficheiro or x.documentos_ficheiro or not x.donos or not x.documentos or x.memoria_dono:
            a.error("DB01 requires --donos and --documentos, without SQLite paths or static owner")
        if x.public_origin and x.public_deadline is None:
            a.error("DB01 private access requires --public-deadline")
        # DB01 network/storage activation is separate from the presentation web-tool authorization.
        # No schema creation, no credentials in CLI args, no fallback on failed startup.
        from rightware.persistence.postgres import PostgresDatabase, DatabaseUnavailable
        try:
            postgres = PostgresDatabase.from_env()
        except (ValueError, DatabaseUnavailable):
            a.error("DB01 PostgreSQL preflight refused (configuration, identity, role, connection or schema)")
    if x.state_dir:
        if x.memoria_ficheiro or x.documentos_ficheiro or not x.donos or not x.documentos:
            a.error("--state-dir requires --donos and --documentos; do not combine with explicit DB files")
        from rightware.gui.recovery import preflight, state_files
        report = preflight(x.state_dir, x.model, voice=x.voz)
        if not report["ready"]:
            a.error("LIVE02 preflight refused: " + ", ".join(k for k, ok in report["checks"].items() if not ok))
        files = state_files(x.state_dir)
        x.memoria_ficheiro, x.documentos_ficheiro = files["memory"], files["documents"]
        import os
        os.umask(0o077)  # protect future SQLite sidecars in the dedicated cloud state directory
        if x.public_origin and x.public_deadline is None:
            a.error("persistent public recovery requires the original --public-deadline")
    if x.public_deadline is not None:
        from rightware.gui.recovery import absolute_expiry
        if not x.public_origin:
            a.error("--public-deadline requires --public-origin")
        try:
            absolute_expiry(x.public_minutes or 0, x.public_deadline)
        except ValueError as e:
            a.error(str(e))
    if x.proxy:
        from labs.op01.proxy_transport import SessionProxyFetcher
        if not x.autorizacao or x.janela_inicio is None:
            a.error("--proxy exige --autorizacao e --janela-inicio")
        store = Path(".runtime/presentation-net")
        fetcher = SessionProxyFetcher(BM + WIKI + ECB, authorisation=x.autorizacao, store=store,
                                      window_start=x.janela_inicio, per_question=8, per_window=80,
                                      window_s=min(x.janela_minutos, 90.0) * 60)
        src, ecb, rfetch, label = proxy_source(fetcher, store), proxy_source(fetcher, store), fetcher, "EXPERIMENTAL session_proxy"
    else:
        from labs.f01.offline import replay_source
        from labs.f01.run import ReplayFetcher
        src, ecb, rfetch, label = replay_source(), None, ReplayFetcher(), "OFFLINE (documentos recolhidos a 24/11/2026)"
        fetcher = None

    def tools():
        fx = ExchangeRateTool(src, today=x.hoje, ecb=ecb)
        rt = ResearchTool(rfetch, templates=TEMPLATES, article_hosts=WIKI)

        def model_view(r):
            """What the MODEL sees: unambiguous values only (number + formatted text with unit); the printed
            document form and full provenance stay in the HOST record (used for sources and the integrity check)."""
            def fmt(v):
                return None if v is None else f"{v:,.2f}".replace(",", " ").replace(".", ",")
            unit = r.get("unit", "")
            keep = {k: r[k] for k in ("status", "detail", "reference_date", "instrument", "rate_type", "note",
                                      "consulted_on", "derivation") if r.get(k) is not None}
            for f, label in (("buy", "compra"), ("sell", "venda"), ("mid", "média"), ("value", "valor")):
                if r.get(f) is not None:
                    keep[label] = f"{fmt(r[f])} {unit}"
            if r.get("inverse"):
                keep["inverso"] = f"{r['inverse']['value']} {r['inverse']['unit']}"
            return keep

        def run_fx(args):
            r = fx(args.get("base_currency", ""), args.get("quote_currency", "MZN"), args.get("reference_date"))
            return ToolOutcome("get_exchange_rate", "OK" if r["status"] in ("OK", "DERIVED") else "FAILED",
                               json.dumps(model_view(r), ensure_ascii=False), {"status": r["status"]})

        def run_r(args):
            r = rt(args.get("query", ""), args.get("language", "pt"))
            return ToolOutcome("web_research", "OK" if r["status"] == "OK" else "FAILED",
                               json.dumps(r, ensure_ascii=False), {"status": r["status"]})
        available = {"get_exchange_rate": (FX_DEF, run_fx), "calculator": (C_DEF, run_calculator)}
        if research_window is None:
            available["web_research"] = (R_DEF, run_r)
        return available, lambda: fx.records + rt.records

    tool_list = ("calculadora exacta (calculator) para qualquer conta",
                 "cotações oficiais com data e fonte (get_exchange_rate: Banco de Moçambique — metical e "
                 "ouro XAU/USD; BCE — EUR/USD, GBP/USD)", "pesquisa geral numa enciclopédia autorizada "
                 "(web_research)")
    if research_window is not None:
        tool_list = tool_list[:2] + ("pesquisa geral HTTPS (web_search, web_read, doc_read); câmbio em replay, não dados actuais",)
        label = "PESQUISA PÚBLICA AUTORIZADA (câmbio em replay)"
    unavailable = RuntimeFacts.__dataclass_fields__["unavailable"].default
    if x.voz:
        unavailable = tuple(u for u in unavailable if u != "voz")
    if x.memoria_dono or x.donos:
        tool_list += ("memória pessoal permanente (memory_save, memory_update, memory_forget, memory_list) — só "
                      "quando o utilizador pedir para lembrar, corrigir ou esquecer",)
        unavailable = tuple(u for u in unavailable if "memória" not in u)
    if x.documentos:
        tool_list += ("documentos carregados pelo utilizador (doc_list, doc_search, doc_open, doc_delete) — responde "
                      "com as passagens e cita [S#]",)
    facts = RuntimeFacts(model=x.model, environment="cloud", tools=tool_list, unavailable=unavailable)
    from rightware.assistant_tools import ModelRouter, shared_num_ctx
    from rightware.text_adapter import LocalSimpleTextAdapter
    persona = system_prompt(facts)
    router = ModelRouter(x.model, "cotações em replay quando offline, pesquisa geral, calculadora")
    direct = LocalSimpleTextAdapter(x.model, timeout_seconds=240, max_tokens=768, system_prompt=persona,
                                    num_ctx=shared_num_ctx())    # same runner as router + tools (no reloads)
    annotate.clean = strip_imitated
    memory = None
    owners = {}
    if x.donos:
        from rightware.memory.identity import Owner
        for item in x.donos.split(","):
            owner_label, _, oid = item.partition("=")
            Owner(oid.strip(), "operator-config")                          # validates the id format
            owners[owner_label.strip()] = oid.strip()
    if x.memoria_dono or owners:
        from rightware.memory.identity import SessionOwner, StaticOwner
        from rightware.memory.personal import PersonalMemory
        from rightware.memory.store import DEFAULT_PATH, MemoryStore
        fallback = (StaticOwner(x.memoria_dono, "lab-synthetic" if x.memoria_dono.startswith("lab:")
                                else "operator-config") if x.memoria_dono and not owners else None)
        if postgres is not None:
            from rightware.persistence.pg_memory import PostgresMemoryStore
            store = PostgresMemoryStore(postgres)
        else:
            store = MemoryStore(x.memoria_ficheiro or DEFAULT_PATH)
        memory = PersonalMemory(store, SessionOwner(fallback))
    documents = None
    if x.documentos:
        if memory is None:
            a.error("--documentos exige --donos ou --memoria-dono (o dono dos documentos)")
        from rightware.knowledge.library import DocumentLibrary
        from rightware.knowledge.store import KnowledgeStore
        if postgres is not None:
            from rightware.persistence.pg_knowledge import PostgresKnowledgeStore
            doc_store = PostgresKnowledgeStore(postgres)
        else:
            doc_store = KnowledgeStore(x.documentos_ficheiro) if x.documentos_ficheiro else KnowledgeStore()
        documents = DocumentLibrary(doc_store, memory.owner_provider)
    adapter = ToolChatAdapter(x.model, sites=(), persona=persona,
                              allow=("fx", "websearch", "calc") if research_window else ("fx", "research", "calc"),
                              research_factory=research_window.toolkit if research_window else None,
                              extra_tools_factory=tools, post_check=annotate, timeout_seconds=240,
                              browser_fetcher=fetcher, router=router, direct=direct, memory=memory,
                              documents=documents,
                              channel="texto/voz")
    missions = ()
    if x.projeto_ensaio:
        from rightware.project_mission import ProjectMission
        missions += (ProjectMission(x.model),)
    if x.browser_ensaio:
        from rightware.browser_mission import BrowserMission
        missions += (BrowserMission(x.model),)
    if x.terminal_ensaio:
        from rightware.terminal_mission import TerminalMission
        missions += (TerminalMission(x.model),)
    if x.projeto_zip_ensaio:
        from rightware.archive_mission import ArchiveMission, MAX_ZIP
        with open(x.projeto_zip_ensaio, "rb") as archive:
            missions += (ArchiveMission(archive.read(MAX_ZIP + 1), x.model),)
    # Keep the simultaneous private preview's login and issuer separate from the local lab.
    auth_dir = Path(x.state_dir) / "preview-session" if x.codespaces_private and x.port == 8001 else None
    app, bridge = build_app(operator_access=x.codespaces_operator, auth_dir=auth_dir, port=x.port, models=[x.model], deadline=240.0, adapter_factory=lambda m: adapter,
                            trial=x.tarefa_ensaio, missions=missions,
                            public_origin=x.public_origin, public_minutes=x.public_minutes, voice=x.voz,
                            owners=owners or None, memory=memory, documents=documents,
                            public_deadline=x.public_deadline)
    bridge.adapters = {x.model: adapter}
    bridge.tools_label = lambda m: f"ferramentas: cotações oficiais e pesquisa ({label})"
    print(f"JARVIS — apresentação ({label}).", flush=True)
    if x.public_origin:
        print("Acesso privado B6 activo; ligação escrita no ficheiro de sessão protegido.", flush=True)
    else:
        print("Ligação de sessão local disponível em .runtime/gui/session-url (0600).", flush=True)
    if x.codespaces_private:
        from labs.presentation.codespaces_access import CodespacesPrivateIngress
        app = CodespacesPrivateIngress(app)
        print("Codespaces private transport candidate active (synthetic preview only).", flush=True)
    serve(app, x.port, auth_dir=auth_dir)
