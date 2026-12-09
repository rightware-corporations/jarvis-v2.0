#!/usr/bin/env bash
# RIGHTWARE JRV-EXP-R04 — read-only installed UI inventory
set -Eeuo pipefail
umask 077
P="${HOME}/.rightware/rescue/personaljarvis-env/bin/python"
if [[ ! -x "$P" ]]; then
  echo "BLOCKED: expected runtime Python missing"; exit 2
fi
OUT="${HOME}/.rightware/rescue/experience-evidence"
mkdir -p "$OUT"
LOG="$OUT/JRV-EXP-R04-$(date -u +%Y%m%dT%H%M%SZ)-$$.txt"
(
  echo "=== RIGHTWARE | JRV-EXP-R04 | BASELINE ==="
  date -Iseconds
  "$P" --version
  df -h /workspaces "$HOME" || true
  free -h || true
  git -C /workspaces/jarvis-v2.0 rev-parse HEAD || true
  node --version 2>/dev/null || true
  npm --version 2>/dev/null || true
  ss -ltn | grep ':47821' || true
  "$P" -I -B - <<'PY'
from importlib.metadata import distribution, PackageNotFoundError
from pathlib import Path
from collections import Counter
import hashlib, json, re, sys
prefix = Path(sys.prefix).resolve()
try:
    d = distribution("dodaios")
except PackageNotFoundError:
    print("BLOCKED: dodaios distribution missing")
    raise SystemExit(3)
print("VERSION:", d.version)
print("LICENSE:", d.metadata.get("License-Expression", "not declared"))
if d.version != "6.1.1":
    print("BLOCKED: version mismatch"); raise SystemExit(4)
files=[]
for f in d.files or ():
    s=str(f)
    if not s.startswith(("dodaios/", "personal_jarvis/", "personaljarvis/")):
        continue
    p=Path(d.locate_file(f)).resolve()
    if not p.is_relative_to(prefix) or not p.is_file():
        continue
    files.append((s,p))
print("PACKAGE_FILES:", len(files))
ui=[(s,p) for s,p in files if "/ui/" in s.lower() or "/frontend/" in s.lower()]
print("UI_FILE_TYPES:", dict(Counter(p.suffix for s,p in ui)))
print("UI_SOURCE_COUNT:", sum(p.suffix in (".ts",".tsx",".jsx") for s,p in ui))
keywords=re.compile(r"look|orb|avatar|design|theme|locale|i18n|christmas|xmas|snow|seasonal|holiday|window|workspace",re.I)
print("=== PUBLIC UI PATHS (names only) ===")
matches=[s for s,p in files if keywords.search(s)]
for s in matches[:180]: print(s)
print("MATCH_COUNT:",len(matches), "TRUNCATED:",len(matches)>180)
print("=== PUBLIC BUILD FILES ===")
for s,p in ui:
    if p.name not in ("package.json","package-lock.json","vite.config.ts","vite.config.js","index.html"): continue
    print("PATH:",s,"BYTES:",p.stat().st_size)
    if p.name=="package.json":
        try:
            v=json.loads(p.read_text(encoding="utf-8"))
            print("SCRIPTS:", sorted(v.get("scripts",{})))
            print("DEPENDENCIES:", sorted(v.get("dependencies",{})))
        except (ValueError,OSError): print("PACKAGE_PARSE_FAILED")
print("=== INSTALLED BUILT-IN LOOK MANIFESTS ===")
manifests=[(s,p) for s,p in ui if p.name=="look.json" and "builtin" in s.lower()]
for s,p in manifests[:12]:
    print("MANIFEST:",s)
    if p.stat().st_size<=32768:
        try: print(json.dumps(json.loads(p.read_text(encoding="utf-8")), ensure_ascii=False,sort_keys=True))
        except (ValueError,OSError): print("MANIFEST_PARSE_FAILED")
print("BUILTIN_MANIFEST_COUNT:",len(manifests))
print("=== PUBLIC PULSE RING SOURCE ===")
for s,p in ui:
    if not re.search(r"pulse[-_]?ring",s,re.I) or "builtin" not in s.lower(): continue
    if p.suffix.lower() not in (".html",".js",".mjs",".css",".ts",".tsx"): continue
    print("SOURCE:",s,"BYTES:",p.stat().st_size)
    if p.stat().st_size<=24000:
        print(p.read_text(encoding="utf-8",errors="replace"))
    else:
        print("OMITTED: source exceeds output budget")
print("=== PUBLIC LOCALE FILES ===")
locale=[s for s,p in ui if re.search(r"locale|i18n|translation",s,re.I)]
for s in locale[:100]: print(s)
print("LOCALE_COUNT:",len(locale))
print("=== HOST EVENT / SEASONAL EXCERPTS (public UI source only) ===")
needles=("look:ready","look:state","look:levels","look:init","christmas","snowfall","seasonal","prefers-reduced-motion","pt-PT")
seen=set()
for s,p in ui:
    if p.suffix not in (".js",".mjs",".ts",".tsx",".jsx",".html",".css") or p.stat().st_size>24*1024*1024: continue
    if len(seen)==len(needles): break
    try: t=p.read_text(encoding="utf-8",errors="replace")
    except OSError: continue
    for needle in needles:
        if needle in seen: continue
        m=re.search(re.escape(needle),t,re.I)
        if not m: continue
        seen.add(needle)
        print("MARKER:",needle,"PATH:",s)
        print(t[max(0,m.start()-360):min(len(t),m.end()+560)].replace("\n"," "))
print("MARKERS_FOUND:",sorted(seen))
print("=== BUNDLE SHA256 ===")
bundles=[(s,p) for s,p in ui if p.suffix in (".js",".css",".html") and any(x in s.lower() for x in ("/dist/","/static/","/assets/"))]
for s,p in bundles:
    with p.open("rb") as fh:
        digest=hashlib.file_digest(fh,"sha256").hexdigest()
    print(digest,p.stat().st_size,s)
print("BUNDLE_COUNT:",len(bundles))
print("LOCAL_INVENTORY_COMPLETE: review exact schema and contracts before application")
PY
  echo "=== END ==="
) 2>&1 | tee "$LOG"
echo "EVIDENCE_FILE=$LOG"
