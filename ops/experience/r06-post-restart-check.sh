#!/usr/bin/env bash
# RIGHTWARE | Front B | read-only post-restart comparison
set -Eeuo pipefail
umask 077
P="$HOME/.rightware/rescue/personaljarvis-env/bin/python"
OUT="$HOME/.rightware/rescue/experience-delivery"
mkdir -p "$OUT"
LOG="$(mktemp "$OUT/POST-RESTART-XXXXXX.txt")"
{
echo "=== RIGHTWARE | POST-RESTART CHECK ==="
date -u +%FT%TZ
"$P" -I -B - <<'PY'
from importlib.metadata import distribution
from pathlib import Path
from dodaios.ui.looks.install import installed_ids
import hashlib, subprocess, re, sys
expected={
"index.html":"93d4153b4bd97b2d34516155893c5225aaeeb1e55713f3c6cfae43899f2f743c",
"m/index.html":"7a241967b6f07b4a01463489697a21473d31fba2d3decaa392d06ab936e65c1f",
"assets/rw-jarvis-visual.css":"bd2b0e7457192f69082ffcdf8c69469e5f008dbada99ed68dff304934f0dc1ed",
"assets/rw-jarvis.svg":"76ce90f5b389a3dc74016cee909e568aeca5b5a16d422565b6d5ab22d90a5de2",
"assets/index-DGWJYwOn.js":"aeca5dbcb80daba3d5e1141adee7e3964bf6ca35f10c343ca5b6cfce232b2530",
"assets/index-Ud85PiV1.css":"db79f1c613a6cd99b8434bc3e43f2d7fbba8c7689df037b43c7929ee38dea8d3"}
d=distribution("dodaios")
root=Path(d.locate_file("dodaios/ui/web/dist/index.html")).resolve().parent
failed=[]
print("VERSION:",d.version)
if d.version!="6.1.1":failed.append("version")
if not root.is_relative_to(Path(sys.prefix).resolve()):failed.append("runtime location")
print("=== HASH COMPARISON ===")
matched=0
for name,sha in expected.items():
    p=root/name
    actual=hashlib.sha256(p.read_bytes()).hexdigest() if p.is_file() else "MISSING"
    ok=actual==sha
    matched+=int(ok)
    print("PASS" if ok else "FAIL",name,actual)
    if not ok:
        print("EXPECTED:",sha)
        failed.append(name)
print(f"HASH_MATCHES: {matched}/6")
look="rightware-presence" in installed_ids()
print("RIGHTWARE_PRESENCE:", "PASS" if look else "FAIL")
if not look:failed.append("Look")
listener=subprocess.run(["ss","-H","-ltnp","sport = :47821"],capture_output=True,text=True,check=True).stdout.strip()
print("LISTENER:",listener or "MISSING")
pids=set(re.findall(r"pid=(\d+)",listener))
if "132056" in pids:print("EXPECTED_RUNTIME_PID: PASS")
else:print("EXPECTED_RUNTIME_PID: NOT_CONFIRMED");failed.append("runtime PID")
for name,pid in (("CORE_MCP",135790),("FINANCE_MCP",135791)):
    alive=Path(f"/proc/{pid}").is_dir()
    print(name,"PID_PRESENT" if alive else "PID_NOT_FOUND",pid)
    if not alive:failed.append(name+" reported PID")
print("MCP_PID_CHECK: presence only; not functional test")
print("LIVE_BROWSER_SMOKE: NOT_RUN")
if failed:
    print("POST_RESTART_CHECK: FAIL",failed)
    raise SystemExit(1)
print("POST_RESTART_CHECK: PASS")
PY
} 2>&1 | tee "$LOG"
echo "EVIDENCE_FILE: $LOG"
