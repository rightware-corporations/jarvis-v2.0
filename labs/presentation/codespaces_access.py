"""Opt-in Codespaces transport adapter for a bounded authenticated preview.

The proxy rewrites HTTPS Origin to https://localhost:8000 on the original profile
and http://localhost:8001 on the isolated client profile.
Only the exact observed envelope is eligible for normalization. Fetch Metadata
is browser-controlled; it is NOT authentication. Local processes are trusted
host-side principals, as in B6. Session/CSRF/expiry and route policy remain
authoritative. No claim that arbitrary proxies preserve Fetch Metadata.
"""
import os
import re
from rightware.gui.policy import send_json

PORT = 8000

def expected_origin(env=None, port=PORT):
    if port not in (PORT, 8001):
        raise ValueError("CODESPACES_SCOPE_REFUSED")
    env = os.environ if env is None else env
    name = env.get("CODESPACE_NAME", "")
    if (env.get("CODESPACES") != "true"
            or env.get("GITHUB_CODESPACES_PORT_FORWARDING_DOMAIN") != "app.github.dev"
            or not re.fullmatch(r"[a-z0-9](?:[a-z0-9-]{0,110}[a-z0-9])?", name)):
        raise ValueError("CODESPACES_ENV_REFUSED")
    return f"https://{name}-{port}.app.github.dev"

class CodespacesPrivateIngress:
    """Narrow adapter for a synthetic, explicitly authorized private preview."""
    def __init__(self, app, env=None):
        origin = expected_origin(env, app.port)
        if (not app.public
                or app.public_origin != origin.encode()
                or app.auth is None or not app.auth.single_use):
            raise ValueError("CODESPACES_SCOPE_REFUSED")
        self.local_host = f"localhost:{app.port}".encode()
        # Port 8001 is an HTTP loopback backend behind the TLS-terminating Codespaces proxy.
        self.proxy_origin = (b"http://" if app.port == 8001 else b"https://") + self.local_host
        self.app = app
        self.origin = origin.encode()
        self.host = origin.removeprefix("https://").encode()

    def __getattr__(self, name):
        return getattr(self.app, name)

    def proxy_origins(self):
        return (self.proxy_origin,)

    async def __call__(self, scope, receive, send):
        if self.app.port == 8001 and scope.get("path", "").startswith("/v1/rightware/tasks/"):
            return await send_json(send, 403, {"error": "SUPERVISED_TASKS_LOCAL_ONLY"})
        if scope["type"] != "http" or scope.get("method") == "GET":
            return await self.app(scope, receive, send)
        # Require unique exact values; do not accept comma lists, null, missing
        # metadata, same-site sibling origins, or generic localhost origins.
        headers = scope.get("headers", [])
        required = {
            b"host": self.local_host,
            b"origin": self.proxy_origin,
            b"x-forwarded-host": self.host,
            b"x-forwarded-proto": b"https",
            b"sec-fetch-site": b"same-origin",
        }
        client = scope.get("client")
        def matches(key, value):
            values = [v for k, v in headers if k.lower() == key]
            if key == b"origin":
                return len(values) == 1 and values[0] in self.proxy_origins()
            return values == [value]
        valid = (bool(client) and client[0] in ("127.0.0.1", "::1")
                 and all(matches(key, value) for key, value in required.items()))
        if not valid:
            # Finite diagnostics only, never record header values, URLs, or credentials.
            mismatch = [key.decode() for key, value in required.items()
                        if not matches(key, value)]
            origins = [v for k, v in headers if k.lower() == b"origin"]
            origin_exact = origins == [self.origin]
            origin_shape = "missing" if not origins else "other"
            if len(origins) == 1 and re.fullmatch(rb"(?:https?://(?:localhost|127\.0\.0\.1)(?::[0-9]{1,5})?/?|null)", origins[0]):
                origin_shape = origins[0].decode()
            self.app.audit.record("http", scope.get("method", ""), scope.get("path", ""),
                                  "DENY", "CODESPACES_ENVELOPE_REFUSED",
                                  mismatch=",".join(mismatch), original_origin=origin_exact, origin_shape=origin_shape,
                                  loopback=bool(client and client[0] in ("127.0.0.1", "::1")))
            return await send_json(send, 403, {"error": "BLOQUEADO_PELA_POLITICA_RIGHTWARE",
                                               "reason": "CODESPACES_ENVELOPE_REFUSED"})
        normalized = dict(scope)
        normalized["headers"] = [(k, self.origin if k.lower() == b"origin" else v)
                                 for k, v in headers]
        return await self.app(normalized, receive, send)
