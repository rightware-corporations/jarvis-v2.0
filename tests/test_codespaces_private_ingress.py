"""Synthetic ASGI regression tests; not evidence of real proxy security."""
import asyncio
import time
import unittest
from labs.presentation.codespaces_access import CodespacesPrivateIngress, expected_origin
from rightware.gui.policy import PolicyApp, AuditLog
from rightware.gui.auth import LocalAuth

ENV = {"CODESPACES": "true", "CODESPACE_NAME": "synthetic-test",
       "GITHUB_CODESPACES_PORT_FORWARDING_DOMAIN": "app.github.dev"}
ORIGIN = expected_origin(ENV)
HEADERS = [(b"host", b"localhost:8000"), (b"origin", b"https://localhost:8000"),
           (b"x-forwarded-host", ORIGIN[8:].encode()), (b"x-forwarded-proto", b"https"),
           (b"sec-fetch-site", b"same-origin")]

async def inner(scope, receive, send):
    await send({"type":"http.response.start","status":200,"headers":[]})
    await send({"type":"http.response.body","body":b"ok"})

def request(app, path, headers, method="POST", body=b"", query=b"", client=("127.0.0.1", 12345)):
    messages = []
    async def send(message):
        messages.append(message)
    async def receive():
        return {"type":"http.request","body":body,"more_body":False}
    scope = {"type":"http","method":method,"path":path,"raw_path":path.encode(),
             "query_string":query,"headers":headers,"client":client}
    asyncio.run(app(scope,receive,send))
    return messages

class CodespacesIngressTests(unittest.TestCase):
    def setUp(self):
        self.auth = LocalAuth(single_use=True, token_ttl=300, session_ttl=300, owner="lab:operador")
        self.policy = PolicyApp(inner=inner, bridge=inner, static_dir=None, port=8000,
                                audit=AuditLog(None), auth=self.auth,
                                public_origin=ORIGIN, public_until=time.time()+300)
        self.app = CodespacesPrivateIngress(self.policy, ENV)

    def test_scope_is_explicit(self):
        with self.assertRaises(ValueError):
            CodespacesPrivateIngress(self.policy, {})
        with self.assertRaises(ValueError):
            CodespacesPrivateIngress(self.policy, {**ENV,"CODESPACE_NAME":"different"})

    def test_isolated_preview_requires_its_own_exact_proxy_envelope(self):
        origin = expected_origin(ENV, 8001)
        policy = PolicyApp(inner=inner, bridge=inner, static_dir=None, port=8001, audit=AuditLog(None),
                           auth=self.auth, public_origin=origin, public_until=time.time()+300)
        app = CodespacesPrivateIngress(policy, ENV)
        headers = [(b"host", b"localhost:8001"), (b"origin", b"http://localhost:8001"),
                   (b"x-forwarded-host", origin[8:].encode()), (b"x-forwarded-proto", b"https"),
                   (b"sec-fetch-site", b"same-origin")]
        self.assertEqual(request(app, "/v1/chat/completions", headers)[0]["status"], 401)
        self.assertIn(b"CODESPACES_ENVELOPE_REFUSED", request(app, "/rw-login", HEADERS)[1]["body"])
        self.assertIn(b"SUPERVISED_TASKS_LOCAL_ONLY", request(app, "/v1/rightware/tasks/request", headers)[1]["body"])

    def test_default_policy_refuses_rewritten_origin(self):
        result = request(self.policy,"/health",HEADERS)
        self.assertEqual(result[0]["status"],403)
        self.assertIn(b"CROSS_ORIGIN",result[1]["body"])

    def test_expected_envelope_still_obeys_allowlist(self):
        result = request(self.app,"/health",HEADERS)
        self.assertEqual(result[0]["status"],403)
        self.assertIn(b"NOT_IN_ALLOWLIST",result[1]["body"])

    def test_missing_duplicate_or_wrong_headers_denied(self):
        for key, value in HEADERS:
            without = [(k,v) for k,v in HEADERS if k!=key]
            for hs in [without, HEADERS+[(key,value)], without+[(key,b"wrong")]]:
                with self.subTest(key=key, headers=hs):
                    result = request(self.app,"/rw-login",hs)
                    self.assertIn(b"CODESPACES_ENVELOPE_REFUSED",result[1]["body"])

    def test_cross_site_and_local_http_denied(self):
        for value in (b"cross-site",b"same-site",b"none"):
            hs = [(k,value if k==b"sec-fetch-site" else v) for k,v in HEADERS]
            self.assertIn(b"CODESPACES_ENVELOPE_REFUSED",request(self.app,"/rw-login",hs)[1]["body"])
        for value in (b"null",b"http://localhost:8000",b"https://evil.invalid"):
            hs = [(k,value if k==b"origin" else v) for k,v in HEADERS]
            self.assertIn(b"CODESPACES_ENVELOPE_REFUSED",request(self.app,"/rw-login",hs)[1]["body"])
        self.assertIn(b"CODESPACES_ENVELOPE_REFUSED",
                      request(self.app,"/rw-login",HEADERS,client=("192.0.2.10",12345))[1]["body"])

    def test_unauthenticated_access_still_denied(self):
        self.assertEqual(request(self.app,"/health",HEADERS,method="GET")[0]["status"],401)
        self.assertEqual(request(self.app,"/v1/chat/completions",HEADERS)[0]["status"],401)

    def test_challenge_login_session_and_replay(self):
        cid,csrf = self.auth.challenge(self.auth.token)
        body = ("csrf="+csrf).encode()
        hs = HEADERS+[(b"cookie",("rw_challenge="+cid).encode()),
                      (b"content-type",b"application/x-www-form-urlencoded"),
                      (b"content-length",str(len(body)).encode())]
        result=request(self.app,"/rw-login",hs,body=body)
        self.assertEqual(result[0]["status"],303)
        cookie=next(v for k,v in result[0]["headers"] if k==b"set-cookie" and v.startswith(b"rw_session="))
        for attr in (b"Secure",b"HttpOnly",b"SameSite=Strict"):
            self.assertIn(attr,cookie)
        self.assertEqual(request(self.app,"/rw-login",hs,body=body)[0]["status"],403)
        authorized=HEADERS+[(b"cookie",cookie.split(b";")[0])]
        self.assertEqual(request(self.app,"/v1/chat/completions",authorized)[0]["status"],200)
        self.assertEqual(request(self.app,"/unlisted",authorized)[0]["status"],403)

    def test_expiry_preserved(self):
        self.policy.public_until = time.time()-1
        self.assertIn(b"PUBLIC_ACCESS_EXPIRED",request(self.app,"/rw-login",HEADERS)[1]["body"])

if __name__ == "__main__":
    unittest.main()
