"""DEL-01: exercise the actual integrated launcher over authenticated loopback HTTP."""
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import time
from urllib.parse import urlsplit
import httpx

def main():
    state = Path(sys.argv[1])
    origin = "http://127.0.0.1:8000"
    link = Path(".runtime/gui/session-url")
    link.unlink(missing_ok=True)
    with open(os.devnull, "wb") as quiet:
        proc = subprocess.Popen([sys.executable, "-m", "rightware.gui.integrated",
                                 "start", "--state-dir", str(state)],
                                stdout=quiet, stderr=quiet, start_new_session=True)
        try:
            with httpx.Client(base_url=origin, timeout=250, follow_redirects=False, trust_env=False) as client:
                deadline = time.monotonic() + 180
                while time.monotonic() < deadline:
                    if proc.poll() is not None:
                        raise RuntimeError("integrated launcher exited before readiness")
                    try:
                        if link.is_file() and client.get("/health", timeout=2).status_code == 401:
                            break
                    except httpx.TransportError:
                        pass
                    time.sleep(1)
                else:
                    raise RuntimeError("HTTP readiness timeout")
                print("PASS unauthenticated health refused", flush=True)
                url = urlsplit(link.read_text().strip())
                assert url.scheme == "http" and url.netloc == "127.0.0.1:8000" and url.path == "/rw-login"
                assert client.get(url.path + "?" + url.query).status_code == 303
                assert client.cookies.get("rw_session")
                assert client.get("/health").status_code == 200
                page = client.get("/")
                assert page.status_code == 200 and "<html" in page.text.lower()
                assert client.get("/v1/rightware/state").status_code == 200
                print("PASS authenticated health, frontend and HUD", flush=True)
                start = time.monotonic()
                response = client.post("/v1/chat/completions", json={
                    "model": "qwen3.5:2b", "stream": False,
                    "messages": [{"role": "user", "content": "Quanto e 17 vezes 19? Responde com o resultado numerico."}]})
                assert response.status_code == 200
                answer = response.json()["choices"][0]["message"]["content"]
                assert "323" in answer
                print(json.dumps({"http_chat": "PASS", "seconds": round(time.monotonic()-start, 2)}), flush=True)
                assert client.get("/v1/speech/health").status_code == 200
                assert client.get("/v1/speech/tts/health").status_code == 200
                print("PASS speech endpoints", flush=True)
        finally:
            try:
                os.killpg(proc.pid, signal.SIGTERM)
            except ProcessLookupError:
                pass
            try:
                proc.wait(timeout=20)
            except subprocess.TimeoutExpired:
                os.killpg(proc.pid, signal.SIGKILL)
                proc.wait()

if __name__ == "__main__":
    main()
