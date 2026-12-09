#!/usr/bin/env bash
# Build only; no install, restart, auth changes or writes to site-packages.
set -Eeuo pipefail
umask 077
REPO="/workspaces/jarvis-v2.0"
REF="${1:-34385a8a21c1633fbdafd2b74bd7ee6db2ecac6a}"
P="$HOME/.rightware/rescue/personaljarvis-env/bin/python"
OUT="$HOME/.rightware/rescue/experience-delivery"
mkdir -p "$OUT"
WORK="$(mktemp -d "$OUT/build.XXXXXX")"
for f in look.json index.html preview.svg; do
  git -C "$REPO" show "$REF:experience/r04/look/$f" > "$WORK/$f"
done
"$P" -I -B - "$WORK" "$OUT" <<'PY'
from pathlib import Path
from importlib.metadata import distribution
import json, sys, hashlib, zipfile, ast, re
work,out=map(Path,sys.argv[1:])
d=distribution("dodaios")
if d.version!="6.1.1": raise SystemExit("BLOCKED: wrong installed release")
builtin=Path(d.locate_file("dodaios/ui/looks/builtin/pulse-ring/look.json"))
original=json.loads(builtin.read_text())
m=json.loads((work/"look.json").read_text())
assert set(m)==set(original), "Manifest shape differs"
assert m["format"]==original["format"]=="dodaios-look/1"
assert m["id"]=="rightware-presence" and m["id"]!=original["id"]
assert m["entry"]=="index.html" and m["preview"]=="preview.svg"
html=(work/"index.html").read_text()
sample=builtin.with_name("index.html").read_text()
for token in ("look:ready","look:init","look:state","look:levels","reducedMotion"):
    assert token in html and token in sample, token
assert not re.search(r'<script[^>]+src\s*=|<link[^>]+href\s*=|\bfetch\s*\(|getUserMedia\s*\(',html,re.I)
assert sum(p.stat().st_size for p in work.iterdir())<250*1024
dest=out/"rightware-presence-1.0.0.zip"
if dest.exists(): 
    dest=work/"rightware-presence-1.0.0.zip"
with zipfile.ZipFile(dest,"x",compression=zipfile.ZIP_DEFLATED) as z:
    for name in ("look.json","index.html","preview.svg"): z.write(work/name,name)
with zipfile.ZipFile(dest) as z:
    assert z.testzip() is None
    assert set(z.namelist())=={"look.json","index.html","preview.svg"}
print("PACKAGE:",dest)
print("SHA256:",hashlib.sha256(dest.read_bytes()).hexdigest())
print("BYTES:",dest.stat().st_size)
print("PACKAGE_CHECKS: PASS (not native import)")
print("\n=== READ-ONLY NATIVE IMPORT ROUTE SIGNATURES ===")
for name in ("dodaios/ui/web/looks_routes.py","dodaios/ui/looks/install.py","dodaios/ui/looks/manifest.py","dodaios/ui/web/designs_routes.py","dodaios/ui/designs/presets.py","dodaios/i18n/locales.py"):
    p=Path(d.locate_file(name))
    if not p.is_file(): continue
    tree=ast.parse(p.read_text())
    print("FILE:",name)
    for node in ast.walk(tree):
        if isinstance(node,(ast.FunctionDef,ast.AsyncFunctionDef)):
            if re.search(r"look|install|import|upload|design|locale|language|preset",node.name,re.I):
                print("FUNCTION:",node.name,"ARGS:",ast.unparse(node.args))
            for dec in node.decorator_list:
                val=ast.unparse(dec)
                if re.search(r"\.(get|post|patch|put|delete)\(",val):
                    print("ROUTE:",val)
print("\n=== IMPORT UI EXCERPTS ===")
for f in d.files or ():
    if not re.search(r"/(?:LookSettingsPanel|DesignsView|language-select|language\.pt)[^/]*\.js$",str(f)): continue
    p=Path(d.locate_file(f))
    if not p.is_file(): continue
    data=p.read_text(errors="replace")
    print("FILE:",str(f))
    for key in ("import","upload","install","zip","snow","seasonal","christmas","pt-PT"):
        matches=list(re.finditer(re.escape(key),data,re.I))
        for match in matches[:3]:
            print(key, data[max(0,match.start()-100):match.end()+150].replace("\n"," "))
print("=== END ===")
PY
echo "No native settings changed."
