"""Supervised Chromium fixture capability, reusing the pinned native browser tools.
Only host-owned HTML and selectors; no general navigation or filesystem write.
"""
from __future__ import annotations

import base64
import hashlib
import threading

from rightware.agent.policy import ToolDef
from rightware.fixture_mission import SingleFixtureMission

CAPABILITY = "browser-ensaio"
TOOL = "browser_fixture"
DEF = ToolDef(TOOL, "Executa o formulário sintético autorizado no Chromium e verifica o resultado.",
              {}, (), "browser-fixture", False, 1)
_LOCK = threading.Lock()
HTML = """<!doctype html><html><head><title>RIGHTWARE lab</title></head><body>
<input id="query"><button id="submit" onclick="document.getElementById('result').textContent =
document.getElementById('query').value">Mostrar</button><div id="result"></div></body></html>"""


def browser_fixture():
    # The pinned browser session is process-global and Playwright sync objects are thread-affine.
    # Start, use and close within one tool invocation; never keep a browser across owners or turns.
    from openjarvis.tools import browser as B
    with _LOCK:
        if B._session._page is not None:
            raise RuntimeError("browser session already active")
        try:
            page = B._session.page
            page.context.route("**/*", lambda route: route.abort())
            page.set_content(HTML)
            if not B.BrowserTypeTool().execute(selector="#query", text="JARVIS browser fixture").success:
                raise RuntimeError("type failed")
            if not B.BrowserClickTool().execute(selector="#submit").success:
                raise RuntimeError("click failed")
            result = B.BrowserExtractTool().execute(selector="#result")
            if not result.success or result.content != "JARVIS browser fixture":
                raise RuntimeError("unexpected DOM result")
            screenshot = B.BrowserScreenshotTool().execute()
            if not screenshot.success:
                raise RuntimeError("screenshot failed")
            png = base64.b64decode(screenshot.metadata["screenshot_base64"], validate=True)
            if not png.startswith(b"\x89PNG\r\n\x1a\n") or len(png) <= 100:
                raise RuntimeError("invalid screenshot")
            return {"dom": result.content, "png_bytes": len(png), "png_sha256": hashlib.sha256(png).hexdigest()}
        finally:
            B._session.close()


class BrowserMission(SingleFixtureMission):
    capability = CAPABILITY
    description = "Chromium: preencher, clicar, extrair e verificar screenshot num formulário SINTÉTICO sem rede."
    definition = DEF
    fixture = staticmethod(browser_fixture)
    instruction = "Executa browser_fixture e apresenta o resultado real do formulário sintético."
    verified_state = "BROWSER_VERIFIED"
    incomplete_state = "BROWSER_INCOMPLETE"
