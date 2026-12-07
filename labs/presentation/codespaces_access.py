"""Experimental Codespaces transport adapter; never enabled by default.

The private proxy rewrites a browser's HTTPS Origin to https://localhost:8000.
Only the exact observed envelope is eligible for normalization. Fetch Metadata
is browser-controlled; it is NOT authentication. Local processes are trusted
host-side principals, as in B6. Session/CSRF/expiry and route policy remain
authoritative. No claim that arbitrary proxies preserve Fetch Metadata.
"""
import os
import re
from rightware.gui.policy import send_json

PORT = 8000

def expected_origin(env=None):
    env = os.environ if env is None else env
    name = env.get("CODESPACE_NAME", "")
    if (env.get("CODESPACES") != "true"
            or env.get("GITHUB_CODESPACES_PORT_FORWARDING_DOMAIN") != "app.github.dev"
            or not re.fullmatch(r"[a-z0-9](?:[a-z0-9-]{0,110}[a-z0-9])?", name)):
        raise ValueError("CODESPACES_ENV_REFUSED")
    return f"https://{name}-{PORT}.app.github.dev"

class CodespacesPrivateIngress:
    """Narrow adapter for a synthetic, explicitly authorized private preview."""
    def __init__(self, app, env=None):
        origin = expected_origin(env)
        if (not app.public or app.port != PORT
                or app.public_origin != origin.encode()
                or app.auth is None or not app.auth.single_use):
            raise ValueError("CODESPACES_SCOPE_REFUSED")
        self.app = app
        self.origin = origin.encode()
        self.host = origin.removeprefix("https://").encode()

    def __getattr__(self, name):
        return getattr(self.app, name)

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http" or scope.get("method") == "GET":
            return await self.app(scope, receive, send)
        # Require unique exact values; do not accept comma lists, null, missing
        # metadata, same-site sibling origins, or generic localhost origins.
        headers = scope.get("headers", [])
        required = {
            b"host": b"localhost:8000",
            b"origin": b"https://localhost:8000",
            b"x-forwarded-host": self.host,
            b"x-forwarded-proto": b"https",
            b"sec-fetch-site": b"same-origin",
        }
        client = scope.get("client")
        valid = (bool(client) and client[0] in ("127.0.0.1", "::1")
                 and all([v for k, v in headers if k.lower() == key] == [value]
                         for key, value in required.items()))
        if not valid:
            self.app.audit.record("http", scope.get("method", ""), scope.get("path", ""),
                                  "DENY", "CODESPACES_ENVELOPE_REFUSED")
            return await send_json(send, 403, {"error": "BLOQUEADO_PELA_POLITICA_RIGHTWARE",
                                               "reason": "CODESPACES_ENVELOPE_REFUSED"})
        normalized = dict(scope)
        normalized["headers"] = [(k, self.origin if k.lower() == b"origin" else v)
                                 for k, v in headers]
        return await self.app(normalized, receive, send)
