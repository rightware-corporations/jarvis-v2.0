"""DELIVERY-01 (UNIT/FAKE): per-message language hint appended to the unchanged persona; no hint when ambiguous."""
import unittest

try:
    from rightware.assistant_tools import ToolChatAdapter, detect_language, language_hint
    from rightware.calculator import calculator_tools
    from tests.test_op01 import Scripted
except ImportError:                                    # pragma: no cover
    ToolChatAdapter = None


@unittest.skipIf(ToolChatAdapter is None, "pinned OpenJarvis venv required")
class LanguageHint(unittest.TestCase):
    def test_detection(self):
        for t, lang in [("What is 23 times 19?", "en"), ("Hello JARVIS, how are you?", "en"),
                        ("Can you help me with the report?", "en"), ("Quanto é 12 vezes 7?", "pt"),
                        ("Olá", "pt"), ("Lembra-te que prefiro meticais", "pt"), ("12*7", None), ("OK", None),
                        ("Thanks!", None), ("", None)]:
            self.assertEqual(detect_language(t), lang, t)

    def test_tool_path_gets_the_hint_after_the_persona(self):
        eng = Scripted([{"content": "437."}])
        a = ToolChatAdapter("fake", sites=(), persona="PERSONA", allow=(), engine_factory=lambda: eng)
        a.reply("What is the capital of Mozambique, please?", ())
        system = str(eng.seen[0][0][1])
        self.assertTrue(system.startswith("PERSONA"))
        self.assertTrue(system.rstrip().endswith("Reply in English (keep every other rule above)."))
        self.assertEqual(a._last["language_hint"], "en")

    def test_direct_path_gets_the_hint_and_the_persona_is_restored(self):
        seen = {}

        class Direct:
            system_prompt = "PERSONA"

            def reply(self, text, history):
                seen["p"] = self.system_prompt
                return "Hello!"
        d = Direct()
        a = ToolChatAdapter("fake", sites=(), persona="PERSONA", allow=(), router=lambda t, h: "conversa", direct=d,
                            engine_factory=lambda: Scripted([]))
        a.reply("Hello JARVIS, how are you?", ())
        self.assertEqual(seen["p"], "PERSONA" + language_hint("Hello JARVIS, how are you?"))
        self.assertEqual(d.system_prompt, "PERSONA")

    def test_ambiguous_message_leaves_the_persona_untouched(self):
        eng = Scripted([{"content": "ok"}])
        a = ToolChatAdapter("fake", sites=(), persona="PERSONA", allow=(), engine_factory=lambda: eng)
        a.reply("OK", ())
        from rightware.agent.session import TOOL_RULES
        self.assertEqual(str(eng.seen[0][0][1]), "PERSONA " + TOOL_RULES)
        self.assertIsNone(a._last["language_hint"])

    def test_calculator_retry_keeps_the_hint_last(self):
        e1 = Scripted([{"content": "437."}])
        e2 = Scripted([{"content": "437."}])
        it = iter([e1, e2])
        a = ToolChatAdapter("fake", sites=(), persona="PERSONA", allow=("calc",), extra_tools_factory=calculator_tools,
                            engine_factory=lambda: next(it))
        a.reply("Please explain what is 23 times 19.", ())
        system = str(e2.seen[0][0][1])
        self.assertIn("INSTRUÇÃO DO ANFITRIÃO", system)
        self.assertTrue(system.rstrip().endswith("Reply in English (keep every other rule above)."))


if __name__ == "__main__":
    unittest.main()
