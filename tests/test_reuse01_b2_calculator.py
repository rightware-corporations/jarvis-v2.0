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
        self.assertIn("✓ Recibo do anfitrião: calculadora do OpenJarvis executada 1 vez(es) — #1: `12*7` = 84.0", out)
        self.assertIn("prova a execução, não a correcção", out)
        self.assertNotIn("não aparece na resposta", out)
        rec = [x for x in a._last["receipts"] if x["tool"] == "calculator"]
        self.assertEqual(rec, [{"seq": 1, "tool": "calculator", "status": "OK", "executed": True, "binding": "BOUND"}])

    def test_explicit_numeric_only_turn_gets_first_pass_calculator_instruction(self):
        engine = Scripted([call("calculator", {"expression": "17*19"}), say("323.")])
        a = ToolChatAdapter("fake", sites=(), persona="P", allow=("calc",),
                            extra_tools_factory=calculator_tools, engine_factory=lambda: engine)
        out = a.reply("Quanto e 17 vezes 19? Responde com o resultado numerico.", ())
        self.assertIn("Responde apenas com o resultado numérico.", str(engine.seen[0]))
        self.assertFalse(a._last["calc_retry"])
        self.assertIn("`17*19` = 323.0", out)

    def test_complex_expression_uses_the_pinned_tool_result(self):
        a = self.adapter([call("calculator", {"expression": "(50000-35000)/50000*100 + sqrt(144)"}),
                          say("O resultado é 42.")])
        out = a.reply("Calcula (50000-35000)/50000*100 + raiz quadrada de 144", ())
        self.assertIn("`(50000-35000)/50000*100 + sqrt(144)` = 42.0", out)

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
        self.assertIn("`240*15/100` = 36.0", out)

    def test_invalid_expression_receipt_reports_failure(self):
        a = self.adapter([call("calculator", {"expression": "import os"}), say("Não consegui calcular.")])
        out = a.reply("Calcula 2 + 2 com import os", ())
        self.assertIn("#1 expressão inválida ou erro", out)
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
        self.assertIn("`12*7` = 84.0", o1)
        self.assertIn("`84/4` = 21.0", o2)
        self.assertNotIn("12*7", o2)                                       # receipts are per turn, not cumulative
        self.assertEqual(o3, "Resposta directa.")                          # non-calculation still uses the router
        self.assertEqual((r.calls, d.calls), (1, 1))

    def test_expression_is_code_formatted_so_markdown_cannot_eat_operators(self):
        # REAL INT01 run5: '#1: 23*19 = 437.0; #2: 23*19 …' rendered as '2319' (asterisks became italics)
        a = self.adapter([call("calculator", {"expression": "23*19"}), say("437.")])
        self.assertIn("#1: `23*19` = 437.0", a.reply("What is 23 times 19?", ()))

    def test_strip_only_touches_receipt_lines(self):
        self.assertEqual(strip_imitated_receipts("a\nRecibo do anfitrião: x\nb"), "a\nb")


@unittest.skipIf(ToolChatAdapter is None, "pinned OpenJarvis venv required")
class B3Binding(unittest.TestCase):
    """B3-B: each receipt is bound to ITS expression/result by the ledger's canonical args hash, not by order."""

    @staticmethod
    def rec(seq, expr, *, status="OK", authorized=True, executed=True, binding="BOUND", late=False):
        from rightware.agent.policy import canonical
        from rightware.agent.receipts import ExecutionReceipt
        return ExecutionReceipt(run_id="r", sequence=seq, call_id=f"c{seq}", call_id_status="SUPPLIED",
                                tool="calculator", args_sha256=canonical("calculator", {"expression": expr}),
                                authorized=authorized, executed=executed, status=status, binding=binding,
                                policy_reason=None, audit="OK", late=late, final_url=None, http_status=None,
                                content_type=None, raw_sha256=None, hash_scope=None, truncated=None)

    @staticmethod
    def out(expr):
        from rightware.calculator import run_calculator
        return run_calculator({"expression": expr})

    def test_binding_is_by_args_hash_not_by_order(self):
        from rightware.calculator import bind
        b = bind([self.rec(1, "12*7"), self.rec(2, "2^10")], [self.out("2^10"), self.out("12*7")])  # swapped
        self.assertEqual([(x["seq"], x["expression"], x["result"]) for x in b],
                         [(1, "12*7", "84.0"), (2, "2^10", "1024.0")])

    def test_identical_expressions_bind_one_to_one(self):
        from rightware.calculator import bind
        b = bind([self.rec(1, "3*3"), self.rec(2, "3*3")], [self.out("3*3")])
        self.assertEqual([x["state"] for x in b], ["OK", "UNBOUND"])

    def test_denied_orphan_late_not_executed_timed_out_never_count(self):
        from rightware.calculator import bind, receipt_lines
        rs = [self.rec(1, "1+1", status="DENIED", authorized=False, executed=False),
              self.rec(0, "2+2", binding="ORPHAN", authorized=False),
              self.rec(3, "3+3", late=True),
              self.rec(4, "4+4", status="NOT_EXECUTED", executed=False),
              self.rec(5, "5+5", status="TIMED_OUT")]
        outs = [self.out("2+2"), self.out("3+3")]
        self.assertEqual([x["state"] for x in bind(rs, outs)], ["DENIED", "ORPHAN", "LATE", "NOT_EXECUTED", "UNBOUND"])
        lines = receipt_lines(rs, outs, asked=True, question="Quanto é 3+3?", answer="6")
        self.assertFalse(any(l.startswith("✓") for l in lines))
        self.assertIn("#1 recusada pela política", lines[0])
        self.assertIn("execução não vinculada", lines[0])
        self.assertIn("terminou depois do prazo", lines[0])
        self.assertIn("nenhuma calculadora foi executada", lines[-1])

    def test_execution_is_not_answer_correctness(self):
        from rightware.calculator import receipt_lines
        lines = receipt_lines([self.rec(1, "12*7")], [self.out("12*7")], asked=True,
                              question="Quanto é 12 vezes 7?", answer="12 vezes 7 são 74.")
        self.assertIn("#1: `12*7` = 84.0", lines[0])
        self.assertIn("não aparece na resposta", lines[1])

    def test_portuguese_formatting_of_the_result_is_recognised(self):
        from rightware.calculator import receipt_lines
        lines = receipt_lines([self.rec(1, "1234.5*2")], [self.out("1234.5*2")], asked=True,
                              question="Calcula 1234,5 vezes 2", answer="O resultado é 2 469,0.")
        self.assertEqual(len(lines), 1, lines)

    def test_multiple_calls_in_one_turn_through_the_real_ledger(self):
        a = ToolChatAdapter("fake", sites=(), persona="P", allow=("calc",), extra_tools_factory=calculator_tools,
                            engine_factory=lambda: Scripted([call("calculator", {"expression": "96-60"}, "a"),
                                                             call("calculator", {"expression": "36/60*100"}, "b"),
                                                             say("A diferença é 36, ou seja 60% de 60.")]))
        out = a.reply("Calcula a diferença entre 96 e 60 e a percentagem sobre 60.", ())
        self.assertIn("#1: `96-60` = 36.0; #2: `36/60*100` = 60.0", out)
        self.assertNotIn("não foi pedida", out)                    # legitimate, requested percentage

    def test_policy_denied_call_is_reported_through_the_real_ledger(self):
        # tools not enabled are refused when the session is built (fail closed); RUNTIME denial: batch > max_calls=6
        batch = {"tool_calls": [call("calculator", {"expression": f"{i}*2"}, f"c{i}")["tool_calls"][0]
                                for i in range(1, 8)]}
        steps = [batch, say("2, 4, 6, 8, 10 e 12; o sétimo não foi calculado.")]
        a = ToolChatAdapter("fake", sites=(), persona="P", allow=("calc",), extra_tools_factory=calculator_tools,
                            max_turns=10, engine_factory=lambda: Scripted(steps))
        out = a.reply("Calcula 1*2, 2*2, 3*2, 4*2, 5*2, 6*2 e 7*2", ())
        # existing AgentPolicy: a batch over the per-tool budget is refused as a whole (fail-closed batch)
        self.assertNotIn("✓ Recibo", out)
        self.assertIn("#1 recusada pela política", out)
        self.assertIn("nenhuma calculadora foi executada", out)
        self.assertTrue(all(r["status"] == "DENIED" and not r["executed"]
                            for r in a._last["receipts"] if r["tool"] == "calculator"))


@unittest.skipIf(ToolChatAdapter is None, "pinned OpenJarvis venv required")
class B3Imitation(unittest.TestCase):
    """Observed with REAL Qwen (INT01 B3, 03/12): no calculator run, but the answer carried
    '✓ Execução da calculadora do OpenJarvis: expressão completa 15*240/100 — #3.'"""

    def test_observed_imitation_wording_is_removed_and_flagged(self):
        a = ToolChatAdapter("fake", sites=(), persona="P", allow=("calc",), extra_tools_factory=calculator_tools,
                            engine_factory=lambda: Scripted([say(
                                "15% de 240 = 36,0.\n✓ Execução da calculadora do OpenJarvis: expressão completa "
                                "15*240/100 — #3.")]))
        out = a.reply("Quanto é 15% de 240?", ())
        self.assertNotIn("Execução da calculadora", out)
        self.assertIn("nenhuma calculadora foi executada", out)
        self.assertIn("36,0", out)                                   # the model's own answer line is kept

    def test_host_receipt_lines_never_reach_the_model_in_history(self):
        eng = Scripted([call("calculator", {"expression": "240*20/100"}), say("48.")])
        a = ToolChatAdapter("fake", sites=(), persona="P", allow=("calc",), extra_tools_factory=calculator_tools,
                            engine_factory=lambda: eng)
        hist = (("user", "Quanto é 15% de 240?"),
                ("assistant", "36.\n\n✓ Recibo do anfitrião: calculadora do OpenJarvis executada 1 vez(es) — #1: "
                              "15*240/100 = 36.0. O recibo prova a execução, não a correcção da resposta."))
        a.reply("Calcula 20% de 240", hist)
        seen = " ".join(str(c) for msgs in eng.seen for _, c in msgs)
        self.assertNotIn("Recibo do anfitrião", seen)
        self.assertIn("36.", seen)                                   # the conversation itself is preserved


@unittest.skipIf(ToolChatAdapter is None, "pinned OpenJarvis venv required")
class B3Retry(unittest.TestCase):
    """Observed with REAL Qwen (INT01 B3 run2): on later turns the model answered a detected calculation without
    calling the calculator ('A calculadora confirma que 15% de 240 é 36,0'). One bounded host retry."""

    def adapter(self, engines):
        it = iter(engines)
        return ToolChatAdapter("fake", sites=(), persona="P", allow=("calc",), extra_tools_factory=calculator_tools,
                               engine_factory=lambda: next(it))

    def test_skipped_tool_triggers_one_retry_and_the_first_answer_is_discarded(self):
        e1 = Scripted([say("A calculadora confirma que 15% de 240 é 36,0.")])
        e2 = Scripted([call("calculator", {"expression": "240*15/100"}), say("15% de 240 = 36.")])
        a = self.adapter([e1, e2])
        out = a.reply("Quanto é 15% de 240?", ())
        self.assertTrue(a._last["calc_retry"])
        self.assertNotIn("confirma que", out)
        self.assertIn("#1: `240*15/100` = 36.0", out)
        self.assertIn("INSTRUÇÃO DO ANFITRIÃO", str(e2.seen[0]))           # host-owned note, retry run only
        self.assertNotIn("INSTRUÇÃO DO ANFITRIÃO", str(e1.seen[0]))

    def test_retry_that_still_skips_the_tool_flags_the_false_claim(self):
        a = self.adapter([Scripted([say("A calculadora confirma 36.")]), Scripted([say("A calculadora confirma 36.")])])
        out = a.reply("Quanto é 15% de 240?", ())
        self.assertIn("afirma ter usado a calculadora, mas nenhuma execução foi registada", out)
        self.assertNotIn("✓ Recibo", out)

    def test_no_retry_when_something_was_executed(self):
        e1 = Scripted([call("calculator", {"expression": "import os"}), say("Não consegui.")])
        a = self.adapter([e1, Scripted([say("não devia correr")])])
        out = a.reply("Calcula 2 + 2 com import os", ())
        self.assertFalse(a._last["calc_retry"])
        self.assertNotIn("não devia correr", out)

    def test_no_retry_for_non_calculations(self):
        a = self.adapter([Scripted([say("Olá!")]), Scripted([say("não devia correr")])])
        self.assertEqual(a.reply("Olá JARVIS", ()), "Olá!")
        self.assertFalse(a._last["calc_retry"])

    def test_retry_runs_without_history(self):
        e1 = Scripted([say("36.")])
        e2 = Scripted([call("calculator", {"expression": "240*15/100"}), say("36.")])
        a = self.adapter([e1, e2])
        a.reply("Quanto é 15% de 240?", (("user", "Olá"), ("assistant", "Olá, em que posso ajudar?")))
        self.assertIn("Olá, em que posso ajudar?", str(e1.seen[0]))
        self.assertNotIn("Olá, em que posso ajudar?", str(e2.seen[0]))

    def test_observed_run3_claim_wording_is_flagged(self):
        from rightware.calculator import receipt_lines
        for ans in ("Cálculo feito com a calculadora:  23 × 19 = 437", "Calculei usando a calculadora: 36"):
            self.assertIn("afirma ter usado", receipt_lines((), [], asked=True, question="q", answer=ans)[0], ans)

    def test_direct_route_claim_is_flagged(self):
        # REAL INT01 run6: router → conversa; answer '… = 48,0 [Fonte: Calculadora exacta]' with no tool at all
        class D(Direct):
            def reply(self, text, history):
                return "240 × 20 / 100 = 48,0 [Fonte: Calculadora exacta]"
        a = ToolChatAdapter("fake", sites=(), persona="P", allow=("calc",), extra_tools_factory=calculator_tools,
                            router=Router("conversa"), direct=D(), engine_factory=lambda: Scripted([]))
        out = a.reply("E se forem 20%?", (("user", "Quanto é 15% de 240?"), ("assistant", "36.")))
        self.assertIn("nesta resposta não foi executada nenhuma ferramenta", out)

    def test_plain_direct_answer_is_untouched(self):
        a = ToolChatAdapter("fake", sites=(), persona="P", allow=("calc",), extra_tools_factory=calculator_tools,
                            router=Router("conversa"), direct=Direct(), engine_factory=lambda: Scripted([]))
        self.assertEqual(a.reply("Olá", ()), "Resposta directa.")

    def test_false_claim_flagged_even_without_detected_intent(self):
        from rightware.calculator import receipt_lines
        lines = receipt_lines((), [], asked=False, question="E se forem 20%?",
                              answer="A calculadora confirma que 20% de 240 é 48,0.")
        self.assertEqual(len(lines), 1)
        self.assertIn("afirma ter usado a calculadora", lines[0])


@unittest.skipIf(ToolChatAdapter is None, "pinned OpenJarvis venv required")
class B3OtherIntents(unittest.TestCase):
    NOT_ARITHMETIC = ["Lembra-te que a versão 2.1.3 saiu ontem", "A fatura INV-2025-0012 está paga?",
                      "O meu ecrã é 1920x1080", "A reunião é dia 27/11", "Liga para +258841234567",
                      "Trabalho das 8 - 17 h", "O relatório diz 96 milhões e 60 milhões de receita",
                      "Lembra-te que prefiro relatórios em meticais", "Esquece a minha preferência de 2 cafés",
                      "Which version, 3.11 or 3.12?", "Tenho 3 reuniões mais 2 chamadas hoje",
                      "Abre o documento relatorio-2025.pdf na página 4"]
    ARITHMETIC = ["No relatório, quanto é 96 menos 60?", "84/4", "12x7", "Quanto é 27/11?", "What is 15 plus 4?",
                  "Calcula 2,5% de 1 200", "quanto dá 3 elevado a 4"]

    def test_other_intents_are_left_to_their_own_routes(self):
        for t in self.NOT_ARITHMETIC:
            self.assertFalse(arithmetic_intent(t), t)

    def test_mixed_and_bare_calculations_are_detected(self):
        for t in self.ARITHMETIC:
            self.assertTrue(arithmetic_intent(t), t)

    def test_pre_route_never_removes_tools_of_other_intents(self):
        # the pre-route only skips the router; the tool path still gets every tool the host enabled
        seen = {}

        def tools():
            d, r = calculator_tools()
            seen["n"] = seen.get("n", 0) + 1
            return d, r
        a = ToolChatAdapter("fake", sites=(), persona="P", allow=("calc",), extra_tools_factory=tools,
                            router=Router("conversa"), direct=Direct(),
                            engine_factory=lambda: Scripted([say("ok")]))
        a.reply("Lembra-te que a versão 2.1.3 saiu ontem", ())
        self.assertNotIn("n", seen)                                # not arithmetic → router decided (conversa)


if __name__ == "__main__":
    unittest.main()
