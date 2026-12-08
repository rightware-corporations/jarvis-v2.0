"""Operator identity comes from the creator-only Codespaces port and the JARVIS session."""
import asyncio
import json
import os
import subprocess

from labs.presentation.codespaces_access import CodespacesPrivateIngress, expected_origin
from rightware.gui.policy import send_json


def _gh(*args):
    return subprocess.check_output(["gh", *args], stderr=subprocess.DEVNULL, timeout=12, text=True).strip()


def private_port():
    ports = json.loads(_gh("codespace", "ports", "-c", os.environ["CODESPACE_NAME"],
                           "--json", "sourcePort,visibility"))
    return [p["visibility"] for p in ports if p["sourcePort"] == 8000] == ["private"]


def verify_operator(port, origin, owners, deadline, minutes):
    import time
    if (port != 8000 or origin != expected_origin(port=8000) or owners != {"operador": "lab:operador"}
            or minutes != 45 or not deadline or not time.time() < deadline <= time.time() + 2700):
        raise ValueError("OPERATOR_PROFILE_REFUSED")
    owner = _gh("api", "/user/codespaces/" + os.environ["CODESPACE_NAME"], "--jq", ".owner.id")
    if not owner.isdecimal() or _gh("api", "user", "--jq", ".id") != owner or not private_port():
        raise ValueError("OPERATOR_IDENTITY_OR_VISIBILITY_REFUSED")
    return owner


class OperatorIngress(CodespacesPrivateIngress):
    """Same authenticated policy app, with an additional provider check on every write or login."""
    def __init__(self, app):
        super().__init__(app)
        self.proxy_origin = b"http://localhost:8000"

    def proxy_origins(self):
        # Observed real Chrome and prior authenticated smoke use distinct schemes.
        # Only creator-private operator ingress accepts these two exact origins.
        return (self.proxy_origin, b"https://localhost:8000")

    async def __call__(self, scope, receive, send):
        if scope["type"] == "http" and (scope["method"] != "GET" or scope["path"] == "/rw-login" or scope["path"].startswith("/v1/")):
            try:
                allowed = await asyncio.to_thread(private_port)
            except (OSError, KeyError, ValueError, subprocess.SubprocessError):
                allowed = False
            if not allowed:
                self.app.audit.record("http", scope["method"], scope["path"], "DENY", "PRIVATE_PORT_REQUIRED")
                return await send_json(send, 403, {"error": "PRIVATE_PORT_REQUIRED"})
        return await super().__call__(scope, receive, send)
