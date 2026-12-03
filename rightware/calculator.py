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
    "expressão pedida tal como é; multiplica por 100 só quando o utilizador pedir uma percentagem.",
    {"expression": {"type": "string", "maxLength": 200, "description": "expressão matemática (ex.: 12*7)"}},
    ("expression",), session_flag="calc", consequential=False, max_calls=6)


def run_calculator(args: dict) -> ToolOutcome:
    """Runner for ``CALC_DEF``: delegates to the pinned upstream CalculatorTool."""
    from openjarvis.tools.calculator import CalculatorTool
    expr = str(args.get("expression", ""))[:200]
    r = CalculatorTool().execute(expression=expr)
    # evidence stays in the per-run ledger (never in receipts()/audit views): expression + result for the host line
    return ToolOutcome("calculator", "OK" if r.success else "FAILED", r.content,
                       {"success": r.success, "expression": expr, "result": str(r.content)[:60]})


def calculator_tools():
    """``extra_tools_factory`` shape used by ToolChatAdapter: ({name: (ToolDef, runner)}, records)."""
    return {"calculator": (CALC_DEF, run_calculator)}, (lambda: [])


# -- deterministic pre-route --------------------------------------------------------------------------------------
_NUM = r"\d+(?:[.,]\d+)?"
_OPS = (r"(?:[+*/×x÷^]|\s-\s|\bvezes\b|\bmais\b|\bmenos\b|\bdividid[oa]s?\s+por\b|\ba\s+dividir\s+por\b|"
        r"\bmultiplicad[oa]s?\s+por\b|\belevad[oa]\s+(?:a|ao|à)\b|\btimes\b|\bplus\b|\bminus\b|\bdivided\s+by\b)")
_EXPR = re.compile(rf"{_NUM}\s*{_OPS}\s*\(?\s*{_NUM}", re.I)
_PCT = re.compile(rf"{_NUM}\s*(?:%|por\s*cento|percent)\s+(?:de|do|da|of)\s+{_NUM}", re.I)
_FUNC = re.compile(rf"\b(?:raiz\s+(?:quadrada|c[úu]bica)\s+de|square\s+root\s+of|sqrt\s*\()\s*{_NUM}", re.I)
_ASK = re.compile(r"\b(?:calcula|calcule|calcular|quanto\s+(?:é|e|são|sao|dá|da)|what\s+is|how\s+much\s+is|"
                  r"compute|calculate)\b", re.I)
_DATEISH = re.compile(r"\b\d{1,4}[-/]\d{1,2}[-/]\d{1,4}\b|\b\d{1,2}:\d{2}\b")


def arithmetic_intent(text: str) -> bool:
    """True only for unequivocal calculation requests (expression, percentage-of, root, or an explicit
    'calcula/quanto é' with two numbers). Dates/times are removed first so '27/11/2026' or '14:22' never count."""
    t = _DATEISH.sub(" ", text or "")[:500]
    if _EXPR.search(t) or _PCT.search(t) or _FUNC.search(t):
        return True
    return bool(_ASK.search(t)) and len(re.findall(_NUM, t)) >= 2


# -- host receipt ---------------------------------------------------------------------------------------------------
RECEIPT_LABEL = re.compile(r"^\s*[*_>\-•]*\s*[✓⚠]?\s*Recibo do anfitri[aã]o", re.I)
_PCT_SIGN = re.compile(r"\d\s*%|por\s*cento", re.I)


def strip_imitated_receipts(answer: str) -> str:
    """The HOST owns receipt lines: model lines imitating them are removed before the real ones are appended."""
    return "\n".join(line for line in answer.split("\n") if not RECEIPT_LABEL.match(line))


def receipt_lines(receipts, outcomes, *, asked: bool, question: str, answer: str) -> list[str]:
    """Host lines from the execution ledger. ``receipts``: ``AgentSession.receipts`` (ExecutionReceipt tuple);
    ``outcomes``: the run's ToolOutcome list (expression/result evidence). Only BOUND, executed receipts count."""
    calc = [r for r in receipts if r.tool == "calculator"]
    ran = [r for r in calc if r.executed and r.binding == "BOUND" and r.status == "OK"]
    evid = [o.evidence for o in outcomes if o.tool == "calculator" and o.status == "OK"]
    lines: list[str] = []
    if ran:
        shown = "; ".join(f"{e.get('expression', '?')} = {e.get('result', '?')}" for e in evid[:4])
        lines.append(f"✓ Recibo do anfitrião: calculadora do OpenJarvis executada {len(ran)} vez(es)"
                     + (f" — {shown}" if shown else "") + " (recibo " + ", ".join(f"#{r.sequence}" for r in ran[:4])
                     + ").")
        unasked_pct = (_PCT_SIGN.search(answer) and not _PCT_SIGN.search(question)
                       and not re.search(r"percent|taxa|margem|varia|cresc|desconto|juro|iva", question, re.I)
                       and not any("*100" in (e.get("expression") or "").replace(" ", "") for e in evid))
        if unasked_pct:
            lines.append("⚠ Recibo do anfitrião: a resposta mostra uma percentagem que não foi pedida nem calculada "
                         "pela calculadora — não a considere confirmada.")
    failed = [r for r in calc if r.status not in ("OK",)]
    if failed:
        lines.append(f"⚠ Recibo do anfitrião: {len(failed)} chamada(s) à calculadora sem resultado válido "
                     f"({', '.join(sorted({str(r.status) for r in failed}))}).")
    if asked and not ran:
        lines.append("⚠ Recibo do anfitrião: nenhuma calculadora foi executada nesta resposta — o resultado "
                     "numérico não foi verificado.")
    return lines
