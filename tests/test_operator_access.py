"""Operator gate regressions. No network access or model inference."""
import asyncio
import threading
import unittest
from unittest.mock import AsyncMock, Mock, patch

from labs.presentation.codespaces_access import expected_origin
from rightware.gui.bridge import ChatBridge
from rightware.gui.operator_access import OperatorIngress, verify_operator
from rightware.memory.identity import CURRENT_OWNER

ENV = {"CODESPACES": "true", "CODESPACE_NAME": "test-space", "GITHUB_CODESPACES_PORT_FORWARDING_DOMAIN": "app.github.dev"}


class OperatorTests(unittest.TestCase):
    def test_scope_requires_owner_and_claiming_session(self):
        bridge = ChatBridge.__new__(ChatBridge)
        bridge.control = object()
        bridge.operator_id = "123"
        bridge._task_scope_lock = threading.Lock()
        bridge._task_scope = None
        token = CURRENT_OWNER.set("lab:operador")
        try:
            self.assertFalse(bridge._task_scope_allowed("b"))
            self.assertTrue(bridge._task_scope_allowed("a", claim=True))
            self.assertFalse(bridge._task_scope_allowed("b", claim=True))
            self.assertTrue(bridge._task_scope_allowed("a"))
            CURRENT_OWNER.set("lab:other")
            self.assertFalse(bridge._task_scope_allowed("a"))
        finally:
            CURRENT_OWNER.reset(token)

    @patch.dict("os.environ", ENV)
    @patch("rightware.gui.operator_access.private_port", return_value=False)
    @patch("rightware.gui.operator_access._gh", return_value="123")
    def test_visibility_and_creator_are_mandatory(self, gh, visibility):
        import time
        args = (8000, expected_origin(), {"operador": "lab:operador"}, time.time()+120, 45)
        with self.assertRaises(ValueError):
            verify_operator(*args)
        visibility.return_value = True
        gh.side_effect = ["123", "456"]
        with self.assertRaises(ValueError):
            verify_operator(*args)

    @patch.dict("os.environ", ENV)
    @patch("rightware.gui.operator_access.asyncio.to_thread", new_callable=AsyncMock, return_value=False)
    def test_visibility_change_refuses_before_dispatch(self, provider_check):
        app = Mock(port=8000, public=True, public_origin=expected_origin(ENV).encode())
        app.auth.single_use = True
        send = AsyncMock()
        asyncio.run(OperatorIngress(app)({"type": "http", "method": "POST",
                                         "path": "/v1/rightware/tasks/authorize"}, AsyncMock(), send))
        self.assertEqual(send.await_args_list[0].args[0]["status"], 403)
        provider_check.assert_awaited_once()
        app.assert_not_called()
