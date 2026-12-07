"""DEL-01: exercise the actual integrated launcher over authenticated loopback HTTP."""
import argparse
import json
import os
from pathlib import Path
import signal
import re
import tempfile
import subprocess
import sys
import time
from urllib.parse import urlsplit
import httpx

def run_missions(client):
    # Synthetic catalogue only; explicit operator opt-in to this lab mode.
    for cap in ("terminal-ensaio", "browser-ensaio", "estudar-projeto-ensaio"):
        print(json.dumps({"capability": cap, "phase": "HTTP_START"}), flush=True)
        start = time.monotonic()
        response = client.post("/v1/rightware/tasks/request", json={"capability": cap})
        response.raise_for_status()
        pending = response.json()
        assert pending["state"] == "AUTORIZACAO_NECESSARIA"
        response = client.post("/v1/rightware/tasks/authorize", json={"code": pending["code"]})
        response.raise_for_status()
        assert response.json()["state"] == "SUBMETIDO"
        deadline = time.monotonic() + 150
        while time.monotonic() < deadline:
            hud = client.get("/v1/rightware/state")
            hud.raise_for_status()
            snapshot = hud.json()
            last = snapshot.get("last") or {}
            if not snapshot["task"]["running"] and last.get("capability") == cap:
                break
            time.sleep(1)
        else:
            client.post("/v1/rightware/tasks/cancel", json={})
            raise RuntimeError("HTTP mission deadline: " + cap)
        verified = last.get("verified") is True and bool(last.get("receipts"))
        print(json.dumps({"capability": cap, "verified": verified,
                          "state": last.get("state"), "receipts": len(last.get("receipts") or []),
                          "seconds": round(time.monotonic()-start, 2)}), flush=True)
        assert verified, "HTTP mission not verified: " + cap


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("state", type=Path)
    parser.add_argument("--missions-only", action="store_true",
                        help="Explicitly authorize synthetic catalogue missions via loopback HTTP")
    args = parser.parse_args()
    state = args.state
    origin = "http://127.0.0.1:8000"
    link = Path(".runtime/gui/session-url")
    link.unlink(missing_ok=True)
    with tempfile.TemporaryFile(mode="w+b") as quiet:
        proc = subprocess.Popen([sys.executable, "-m", "rightware.gui.integrated",
                                 "start", "--state-dir", str(state)],
                                stdout=quiet, stderr=quiet, start_new_session=True)
        try:
            with httpx.Client(base_url=origin, timeout=250, follow_redirects=False, trust_env=False) as client:
                deadline = time.monotonic() + 180
                while time.monotonic() < deadline:
                    if proc.poll() is not None:
                        quiet.seek(0)
                        diagnostic = quiet.read().decode("utf-8", "replace")
                        # Emit only recognized exception types and source locations; never URLs or token values.
                        for line in diagnostic.splitlines():
                            if re.match(r"^\s*File ", line):
                                print(line.split(", in ")[0], flush=True)
                            elif re.match(r"^[A-Za-z_][A-Za-z0-9_.]*(Error|Exception):", line):
                                print(line.split(":", 1)[0], flush=True)
                        raise RuntimeError(f"integrated launcher exited before readiness: {proc.returncode}")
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
                if args.missions_only:
                    run_missions(client)
                    return
                start = time.monotonic()
                response = client.post("/v1/chat/completions", json={
                    "model": "qwen3.5:2b", "stream": False,
                    "messages": [{"role": "user", "content": "Quanto e 17 vezes 19? Responde com o resultado numerico."}]})
                assert response.status_code == 200
                answer = response.json()["choices"][0]["message"]["content"]
                elapsed = round(time.monotonic()-start, 2)
                assert "323" in answer
                hud = client.get("/v1/rightware/state")
                assert hud.status_code == 200
                activity = hud.json().get("activity") or {}
                receipts = activity.get("receipts") or []
                verified = any(r.get("tool") == "calculator" and r.get("status") == "OK"
                               and r.get("executed") is True and r.get("binding") == "BOUND"
                               for r in receipts)
                print(json.dumps({"http_chat": "PASS", "seconds": elapsed,
                                  "calculator_receipt_verified": verified,
                                  "pre_route": activity.get("pre_route"),
                                  "route": activity.get("route"),
                                  "tool_calls": activity.get("tool_calls")}), flush=True)
                assert verified, "Calculator execution not independently verified by host receipt"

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
