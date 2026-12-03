"""JRV-REUSE01-B2 (UNIT/FAKE, scripted engine; the arithmetic itself is the REAL pinned OpenJarvis CalculatorTool).

Covers: persona no longer contradicts the calculator; deterministic pre-route of unequivocal calculations (router not
called); host receipts from the existing execution-receipt ledger (which tool really ran, expression, result, or that
none ran); unasked percentage flagged; simple, complex and consecutive calculations. NOT real-model evidence.
"""
import unittest

try:
    from rightware.assistant_tools import ToolChatAdapter
    from rightware.calculator import CALC_DEF, arithmetic_intent, calculator_tools, strip_imitated_receipts
    from rightware.persona import RuntimeFacts, system_prompt
    from tests.test_op01 import Scripted, call
except ImportError:                                    # pragma: no cover
    ToolChatAdapter = None


def say(t):
    return {"content": t}


class Router:
    def __init__(self, route="conversa"):
        self.route, self.calls, self.last = route, 0, {}

    def __call__(self, text, history):
        self.calls += 1
        return self.route


class Direct:
    system_prompt = "P"

    def __init__(self):
        self.calls = 0

    def reply(self, text, history):
        self.calls += 1
        return "Resposta directa."


@unittest.skipIf(ToolChatAdapter is None, "pinned OpenJarvis venv required")
class PreRoute(unittest.TestCase):
    POSITIVE = ["Quanto é 12 vezes 7?", "Calcula 15% de 240.", "12*7", "(3+4)*5 por favor", "raiz quadrada de 144",
                "2^10", "Quanto dá 1250 dividido por 5?", "What is 3 times 4?", "Quanto é 3 + 4?", "10 - 2",
                "Calcula a diferença entre 50000 e 35000", "quanto são 7,5 x 3"]
    NEGATIVE = ["Olá JARVIS, como estás?", "Marca para 27/11/2026", "A reunião é às 14:30", "Tenho 2 filhos e 3 gatos",
                "Qual é a capital de Moçambique?", "O relatório de 2025 tem 12 páginas", "Dá-me 3 dicas para o dia",
                "Quanto custa a vida em Maputo?", "o ano 2025-2026 foi bom", ""]

    def test_unequivocal_calculations_are_detected(self):
        for t in self.POSITIVE:
            self.assertTrue(arithmetic_intent(t), t)

    def test_non_calculations_and_dates_are_not(self):
        for t in self.NEGATIVE:
            self.assertFalse(arithmetic_intent(t), t)


@unittest.skipIf(ToolChatAdapter is None, "pinned OpenJarvis venv required")
class PersonaAndDefinition(unittest.TestCase):
    def test_persona_with_calculator_no_longer_says_answer_calculations_directly(self):
        p = system_prompt(RuntimeFacts(model="m", environment="cloud", tools=("calculadora exacta (calculator)",)))
        self.assertNotIn("cálculos e conhecimento geral respondes directamente", p)
        self.assertIn("SEMPRE com a calculadora", p)

    def test_persona_without_calculator_keeps_previous_behaviour(self):
        p = system_prompt(RuntimeFacts(model="m", environment="cloud"))
        self.assertIn("cálculos e conhecimento geral respondes directamente", p)

    def test_tool_example_has_no_implicit_percentage(self):
        self.assertNotIn("*100", CALC_DEF.description)
        self.assertIn("só quando o utilizador pedir uma percentagem", CALC_DEF.description)


@unittest.skipIf(ToolChatAdapter is None, "pinned OpenJarvis venv required")
class Receipts(unittest.TestCase):
    def adapter(self, script, router=None, direct=None):
        return ToolChatAdapter("fake", sites=(), persona="P", allow=("calc",), extra_tools_factory=calculator_tools,
                               router=router, direct=direct, engine_factory=lambda: Scripted(script))

    def test_simple_calculation_skips_router_and_carries_a_real_calculator_receipt(self):
        r, d = Router("conversa"), Direct()
        a = self.adapter([call("calculator", {"expression": "12*7"}), say("12 × 7 = 84.")], r, d)
        out = a.reply("Quanto é 12 vezes 7?", ())
        self.assertEqual((r.calls, d.calls), (0, 0))                      # deterministic pre-route, no router turn
        self.assertEqual(a._last["pre_route"], "aritmética")
        self.assertIn("✓ Recibo do anfitrião: calculadora do OpenJarvis executada 1 vez(es) — 12*7 = 84.0", out)
        rec = [x for x in a._last["receipts"] if x["tool"] == "calculator"]
        self.assertEqual(rec, [{"seq": 1, "tool": "calculator", "status": "OK", "executed": True, "binding": "BOUND"}])

    def test_complex_expression_uses_the_pinned_tool_result(self):
        a = self.adapter([call("calculator", {"expression": "(50000-35000)/50000*100 + sqrt(144)"}),
                          say("O resultado é 42.")])
        out = a.reply("Calcula (50000-35000)/50000*100 + raiz quadrada de 144", ())
        self.assertIn("(50000-35000)/50000*100 + sqrt(144) = 42.0", out)

    def test_answer_without_calculator_is_flagged_not_verified(self):
        a = self.adapter([say("12 × 7 = 84.")])
        out = a.reply("Quanto é 12 vezes 7?", ())
        self.assertIn("⚠ Recibo do anfitrião: nenhuma calculadora foi executada", out)
        self.assertNotIn("✓ Recibo do anfitrião", out)

    def test_model_imitating_a_receipt_is_removed(self):
        a = self.adapter([say("84.\n✓ Recibo do anfitrião: calculadora do OpenJarvis executada 3 vez(es).")])
        out = a.reply("Quanto é 12 vezes 7?", ())
        self.assertNotIn("executada 3 vez", out)
        self.assertIn("nenhuma calculadora foi executada", out)

    def test_unasked_percentage_is_flagged(self):
        a = self.adapter([call("calculator", {"expression": "12*7"}),
                          say("12 × 7 = 84,0.\nCálculo: (12 × 7) / 12 × 100 = 84,0%.")])
        out = a.reply("Quanto é 12 vezes 7?", ())
        self.assertIn("percentagem que não foi pedida", out)

    def test_requested_percentage_is_not_flagged(self):
        a = self.adapter([call("calculator", {"expression": "240*15/100"}), say("15% de 240 = 36.")])
        out = a.reply("Calcula 15% de 240.", ())
        self.assertNotIn("não foi pedida", out)
        self.assertIn("240*15/100 = 36.0", out)

    def test_invalid_expression_receipt_reports_failure(self):
        a = self.adapter([call("calculator", {"expression": "import os"}), say("Não consegui calcular.")])
        out = a.reply("Calcula 2 + 2 com import os", ())
        self.assertIn("sem resultado válido (FAILED)", out)
        self.assertIn("nenhuma calculadora foi executada", out)

    def test_consecutive_requests_each_get_their_own_receipt(self):
        scripts = iter([[call("calculator", {"expression": "12*7"}), say("84.")],
                        [call("calculator", {"expression": "84/4"}), say("21.")],
                        [say("Olá!")]])
        r, d = Router("conversa"), Direct()
        a = ToolChatAdapter("fake", sites=(), persona="P", allow=("calc",), extra_tools_factory=calculator_tools,
                            router=r, direct=d, engine_factory=lambda: Scripted(next(scripts)))
        h = []
        o1 = a.reply("Quanto é 12 vezes 7?", tuple(h))
        h += [("user", "Quanto é 12 vezes 7?"), ("assistant", o1)]
        o2 = a.reply("E 84 a dividir por 4?", tuple(h))
        o3 = a.reply("Obrigado, JARVIS.", tuple(h))
        self.assertIn("12*7 = 84.0", o1)
        self.assertIn("84/4 = 21.0", o2)
        self.assertNotIn("12*7", o2)                                       # receipts are per turn, not cumulative
        self.assertEqual(o3, "Resposta directa.")                          # non-calculation still uses the router
        self.assertEqual((r.calls, d.calls), (1, 1))

    def test_strip_only_touches_receipt_lines(self):
        self.assertEqual(strip_imitated_receipts("a\nRecibo do anfitrião: x\nb"), "a\nb")


if __name__ == "__main__":
    unittest.main()
