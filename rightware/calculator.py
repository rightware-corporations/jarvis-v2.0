"""JRV-REUSE01-B2: one product definition of the calculator tool, its deterministic pre-route and its host receipt.

REUSE: the arithmetic is the pinned OpenJarvis ``openjarvis.tools.calculator.CalculatorTool`` (safe AST evaluation);
nothing here evaluates expressions. RIGHTWARE adds only:
* ``CALC_DEF``: the model-facing tool definition (neutral example: no implicit ×100 / percentage);
* ``arithmetic_intent``: a conservative, deterministic detector of unequivocal calculation requests, so the host
  sends them to the tool path instead of spending a router turn (ambiguous text still goes to the router);
* ``receipt_lines``: host lines built from the EXISTING execution receipt ledger (``rightware.agent.receipts``)
  that state which tool actually ran, with which expression and result, or that none ran.
"""
from __future__ import annotations

import re

from rightware.agent.policy import ToolDef
from rightware.agent.session import ToolOutcome

CALC_DEF = ToolDef(
    "calculator",
    "Calculadora exacta do OpenJarvis. Usa-a para QUALQUER conta com números (ex.: 12*7, 2^10, sqrt(144), "
    "(50000-35000)/50000) e responde com o resultado que ela devolver; não faças contas de cabeça. Escreve a "
    "expressão pedida tal como é; X% de Y escreve-se Y*X/100 (ex.: 15% de 240 → 240*15/100); multiplica por 100 só "
    "quando o utilizador pedir uma percentagem.",
    {"expression": {"type": "string", "maxLength": 200, "description": "expressão matemática (ex.: 12*7)"}},
    ("expression",), session_flag="calc", consequential=False, max_calls=6)


def run_calculator(args: dict) -> ToolOutcome:
    """Runner for ``CALC_DEF``: delegates to the pinned upstream CalculatorTool.

    ``args_sha256`` is computed exactly as the receipt ledger keys a call (``rightware.agent.policy.canonical`` over the
    same params dict), so every receipt can be bound to the one outcome that carries its expression and result."""
    from openjarvis.tools.calculator import CalculatorTool
    from rightware.agent.policy import canonical
    expr = str(args.get("expression", ""))[:200]
    r = CalculatorTool().execute(expression=expr)
    # evidence stays in the per-run ledger (never in receipts()/audit views): expression + result for the host line
    return ToolOutcome("calculator", "OK" if r.success else "FAILED", r.content,
                       {"success": r.success, "expression": expr, "result": str(r.content)[:60],
                        "args_sha256": canonical("calculator", args)})


def calculator_tools():
    """``extra_tools_factory`` shape used by ToolChatAdapter: ({name: (ToolDef, runner)}, records)."""
    return {"calculator": (CALC_DEF, run_calculator)}, (lambda: [])


# -- deterministic pre-route --------------------------------------------------------------------------------------
_NUM = r"\d+(?:[.,]\d+)?"
# strong operators are unequivocal on their own; weak ones ("/", "x", " - ", mais/menos) also appear in dates
# (27/11), resolutions (1920x1080), ranges (10 - 12 h) and prose, so they need an explicit ask or a bare expression.
_STRONG = (r"(?:[*×÷^+]|\bvezes\b|\bdividid[oa]s?\s+por\b|\ba\s+dividir\s+por\b|\bmultiplicad[oa]s?\s+por\b|"
           r"\belevad[oa]\s+(?:a|ao|à)\b|\btimes\b|\bdivided\s+by\b|\bmultiplied\s+by\b)")
_WEAK = r"(?:/|x|\s-\s|\bmais\b|\bmenos\b|\bplus\b|\bminus\b)"
_EXPR_STRONG = re.compile(rf"(?<![\w.+-]){_NUM}\s*{_STRONG}\s*\(?\s*{_NUM}", re.I)
_EXPR_WEAK = re.compile(rf"{_NUM}\s*{_WEAK}\s*\(?\s*{_NUM}", re.I)
_BARE = re.compile(r"^[\s\d.,()+*/×x÷^=?%-]+$", re.I)
_PCT = re.compile(rf"{_NUM}\s*(?:%|por\s*cento|percent)\s+(?:de|do|da|of)\s+{_NUM}", re.I)
_FUNC = re.compile(rf"\b(?:raiz\s+(?:quadrada|c[úu]bica)\s+de|square\s+root\s+of|sqrt\s*\()\s*{_NUM}", re.I)
_ASK = re.compile(r"\b(?:calcula|calcule|calcular|quanto\s+(?:é|e|são|sao|dá|da)|what\s+is|how\s+much\s+is|"
                  r"compute|calculate)\b", re.I)
_DATEISH = re.compile(r"\b\d{1,4}[-/]\d{1,2}[-/]\d{1,4}\b|\b\d{1,2}:\d{2}\b")
_IDENT = re.compile(r"\b[vV]?\d+(?:\.\d+){2,}\b|\b[A-Za-z]+[-_]\d[\w-]*\b|\+\d{6,}")   # 1.2.3, INV-2025-0012, +258…


_BINARY_REQUEST = re.compile(
    r"\s*(?:(?:quanto [eé]|calcula|calculate|what is)\s+)?"
    r"(\d{1,15}(?:[.,]\d{1,8})?)\s*(vezes|times|[×*+÷/−-]|dividido por|mais|menos)\s*"
    r"(\d{1,15}(?:[.,]\d{1,8})?)\s*\??\s*"
    r"(?:responde com o resultado num[ée]rico\.?)?\s*", re.I)


def binary_expression(text: str) -> str | None:
    """Translate one complete binary calculation into the pinned calculator's notation."""
    match = _BINARY_REQUEST.fullmatch(text)
    if not match or not arithmetic_intent(text):
        return None
    left, op, right = match.groups()
    operators = {"vezes": "*", "times": "*", "×": "*", "÷": "/", "dividido por": "/",
                 "mais": "+", "menos": "-", "−": "-"}
    return left.replace(",", ".") + operators.get(op.lower(), op) + right.replace(",", ".")


def arithmetic_intent(text: str) -> bool:
    """True only for unequivocal calculation requests: an expression with a strong operator, a bare expression,
    X% de Y, a root, or an explicit 'calcula/quanto é' with two numbers. Dates, times, versions, identifiers and
    phone numbers are removed first. Anything else (ambiguous) is left to the router."""
    raw = (text or "")[:500]
    t = _IDENT.sub(" ", _DATEISH.sub(" ", raw))
    asked = bool(_ASK.search(t))
    if _EXPR_STRONG.search(t) or _PCT.search(t) or _FUNC.search(t):
        return True
    if _EXPR_WEAK.search(t) and (asked or _BARE.match(raw)):
        return True
    return asked and len(re.findall(_NUM, t)) >= 2


# -- host receipt ---------------------------------------------------------------------------------------------------
RECEIPT_LABEL = re.compile(r"^\s*[*_>\-•]*\s*[✓⚠]?\s*Recibo do anfitri[aã]o", re.I)
# B3 (real Qwen INT01): the model imitated receipts with OTHER wording ("✓ Execução da calculadora do OpenJarvis:
# expressão … — #3") without any calculator run. Any line claiming a receipt/execution of the calculator is host-owned.
IMITATION = re.compile(r"recibo do anfitri[aã]o|execu[cç][aã]o da calculadora|calculadora do openjarvis|"
                       r"openjarvis calculator|calculator (?:receipt|execution)|^\W*[✓✔✅]\W*.*\bcalculad", re.I)
CLAIM_USE = re.compile(r"\b(?:fonte\s*:\s*calculadora|a\s+calculadora\s+(?:confirm|mostr|indic|d[áa]|deu|devolv|calcul)|usei\s+a\s+calculadora|"
                       r"(?:com|pela|na|usando|utilizando)\s+(?:a\s+)?calculadora|feito\s+com\s+(?:a\s+)?calculadora|calculator\s+(?:confirm|show|gave|return)|"
                       r"(?:used|using)\s+the\s+calculator)", re.I)
_PCT_SIGN = re.compile(r"\d\s*%|por\s*cento", re.I)


def strip_imitated_receipts(answer: str) -> str:
    """The HOST owns receipt lines: model lines imitating them are removed before the real ones are appended."""
    return "\n".join(line for line in answer.split("\n") if not (RECEIPT_LABEL.match(line) or IMITATION.search(line)))


def direct_claim_line(answer: str) -> str:
    """Direct (no-tool) path: no calculator can have run, so any claim of using it is flagged by the host."""
    if CLAIM_USE.search(answer or ""):
        return ("\n\n⚠ Recibo do anfitrião: a resposta afirma ter usado a calculadora, mas nesta resposta não foi "
                "executada nenhuma ferramenta — não a considere verificada.")
    return ""


def clean_history(history) -> tuple:
    """Host receipt lines are not conversation: remove them (and imitations) from previous assistant turns before
    the model or the router sees the history, so the model does not learn to reproduce them."""
    out = []
    for role, text in tuple(history or ()):
        out.append((role, strip_imitated_receipts(text) if role == "assistant" and isinstance(text, str) else text))
    return tuple(out)


def _num(s: str) -> float | None:
    try:
        return float(str(s).strip())
    except ValueError:
        return None


def _answer_has(value: float, answer: str) -> bool:
    from rightware.research.text import numbers
    return any(abs(v - value) <= max(1e-9, abs(value) * 1e-9) or round(v, 2) == round(value, 2)
               for _, v in numbers(answer))


def bind(receipts, outcomes) -> list[dict]:
    """One entry per calculator receipt, bound EXACTLY to the outcome produced by that call: same canonical
    args hash (the ledger's key), consumed one-to-one in order. No outcome → ``expression``/``result`` None."""
    pool = [o for o in outcomes if o.tool == "calculator"]
    out = []
    for r in receipts:
        if r.tool != "calculator":
            continue
        match = None
        if r.executed and r.args_sha256:
            for o in pool:
                if o.evidence.get("args_sha256") == r.args_sha256:
                    match = o
                    break
            if match is not None:
                pool.remove(match)
        ev = match.evidence if match is not None else {}
        state = ("DENIED" if not r.authorized and r.binding == "BOUND" else
                 "ORPHAN" if r.binding != "BOUND" else
                 "LATE" if r.late else
                 "UNBOUND" if r.executed and match is None else
                 r.status)
        out.append({"seq": r.sequence, "state": state, "status": r.status, "executed": r.executed,
                    "expression": ev.get("expression"), "result": ev.get("result") if r.status == "OK" else None})
    return out


def receipt_lines(receipts, outcomes, *, asked: bool, question: str, answer: str) -> list[str]:
    """Host lines from the execution ledger, each bound to its own expression/result (``bind``). Only BOUND,
    authorised, executed, on-time OK calls count as "executed". A receipt proves EXECUTION of the pinned
    calculator, never the correctness of the final answer; the host only states whether the bound results appear
    in the answer."""
    b = bind(receipts, outcomes)
    ok = [x for x in b if x["state"] == "OK"]
    lines: list[str] = []
    if ok:
        lines.append(f"✓ Recibo do anfitrião: calculadora do OpenJarvis executada {len(ok)} vez(es) — "
                     + "; ".join(f"#{x['seq']}: `{(x['expression'] or '?').replace('`', chr(39))}` = {x['result']}" for x in ok[:4])
                     + ". O recibo prova a execução, não a correcção da resposta.")
        vals = [(x, _num(x["result"])) for x in ok]
        missing = [x for x, v in vals if v is not None and not _answer_has(v, answer)]
        if missing:
            lines.append("⚠ Recibo do anfitrião: o resultado da calculadora "
                         + ", ".join(f"#{x['seq']} = {x['result']}" for x in missing[:4])
                         + " não aparece na resposta — confira a resposta com o recibo.")
        unasked_pct = (_PCT_SIGN.search(answer) and not _PCT_SIGN.search(question)
                       and not re.search(r"percent|taxa|margem|varia|cresc|desconto|juro|iva|rate|growth", question, re.I)
                       and not any("*100" in (x["expression"] or "").replace(" ", "") for x in ok))
        if unasked_pct:
            lines.append("⚠ Recibo do anfitrião: a resposta mostra uma percentagem que não foi pedida nem calculada "
                         "pela calculadora — não a considere confirmada.")
    other = [x for x in b if x["state"] != "OK"]
    if other:
        names = {"DENIED": "recusada pela política", "ORPHAN": "execução não vinculada a nenhuma decisão",
                 "LATE": "terminou depois do prazo (resultado não usado)", "UNBOUND": "sem resultado vinculado",
                 "NOT_EXECUTED": "aprovada mas não executada", "TIMED_OUT": "excedeu o tempo",
                 "FAILED": "expressão inválida ou erro"}
        lines.append("⚠ Recibo do anfitrião: " + "; ".join(
            f"#{x['seq']} {names.get(x['state'], x['state'])}" for x in other[:6]) + " — não contam como cálculo.")
    if not ok and CLAIM_USE.search(answer):
        lines.append("⚠ Recibo do anfitrião: a resposta afirma ter usado a calculadora, mas nenhuma execução foi "
                     "registada nesta resposta — não a considere verificada.")
    elif asked and not ok:
        lines.append("⚠ Recibo do anfitrião: nenhuma calculadora foi executada nesta resposta — o resultado "
                     "numérico não foi verificado.")
    return lines
