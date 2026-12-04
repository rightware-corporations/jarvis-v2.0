"""Native Chromium smoke using exact pinned browser tools on host-owned synthetic HTML.
No live web access, user data, external URL or credentials. One process/thread owns the browser.
"""
import base64
import hashlib
from openjarvis.tools import browser as B

def main():
    try:
        page = B._session.page
        page.context.route("**/*", lambda route: route.abort())
        page.set_content("""<!doctype html><html><head><title>RIGHTWARE lab</title></head><body>
        <input id="query"><button id="submit" onclick="document.getElementById('result').textContent =
        document.getElementById('query').value">Mostrar</button><div id="result"></div></body></html>""")
        assert B.BrowserTypeTool().execute(selector="#query", text="JARVIS browser fixture").success
        assert B.BrowserClickTool().execute(selector="#submit").success
        result = B.BrowserExtractTool().execute(selector="#result")
        assert result.success and result.content == "JARVIS browser fixture"
        screenshot = B.BrowserScreenshotTool().execute()
        assert screenshot.success
        png = base64.b64decode(screenshot.metadata["screenshot_base64"], validate=True)
        assert png.startswith(b"\x89PNG\r\n\x1a\n") and len(png) > 100
        print("PASS native Chromium type/click/extract, DOM result independently checked")
        print("PASS native screenshot PNG", len(png), hashlib.sha256(png).hexdigest())
    finally:
        B._session.close()

if __name__ == "__main__":
    main()
