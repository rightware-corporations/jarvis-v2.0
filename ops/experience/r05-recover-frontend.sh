#!/usr/bin/env bash
# RIGHTWARE R05-A: recover exact upstream frontend without touching active runtime
set -Eeuo pipefail
umask 077
P="$HOME/.rightware/rescue/personaljarvis-env/bin/python"
ROOT="$HOME/.rightware/rescue/experience-source"
mkdir -p "$ROOT"
WORK="$(mktemp -d "$ROOT/r05.XXXXXX")"
"$P" -I -B - "$WORK" <<'PY' | tee "$WORK/OUTPUT.txt"
from importlib.metadata import distribution
from pathlib import Path, PurePosixPath
import hashlib, json, shutil, sys, tarfile, urllib.request

root=Path(sys.argv[1])
version="6.1.1"
expected="7e1a358b77cd589cc71791618371a67c95864fcd53420c8034ebb7386b7a3ced"
if distribution("dodaios").version!=version:
    raise SystemExit("BLOCKED: installed version differs")
if shutil.disk_usage(root).free < 1024**3:
    raise SystemExit("BLOCKED: less than 1 GiB free")
with urllib.request.urlopen("https://pypi.org/pypi/dodaios/6.1.1/json",timeout=20) as r:
    release=json.load(r)
assets=[a for a in release["urls"] if a["packagetype"]=="sdist"]
if len(assets)!=1:
    raise SystemExit("BLOCKED: ambiguous source artifact")
a=assets[0]
if a["digests"]["sha256"]!=expected:
    raise SystemExit("BLOCKED: official digest differs from recorded baseline")
if a["size"]>100*1024**2:
    raise SystemExit("BLOCKED: archive exceeds download budget")
archive=root/"source.tar.gz"
digest=hashlib.sha256()
size=0
with urllib.request.urlopen(a["url"],timeout=30) as response, archive.open("xb") as target:
    while chunk:=response.read(1024*1024):
        size+=len(chunk)
        if size>a["size"]:
            raise SystemExit("BLOCKED: unexpected archive size")
        target.write(chunk);digest.update(chunk)
if size!=a["size"] or digest.hexdigest()!=expected:
    raise SystemExit("BLOCKED: archive integrity mismatch")
print("SOURCE_INTEGRITY: PASS",digest.hexdigest(),size,flush=True)
dst=root/"frontend"
prefix=("dodaios","ui","web","frontend")
with tarfile.open(archive,"r:gz") as t:
    selected=[]
    for m in t.getmembers():
        parts=PurePosixPath(m.name).parts
        if len(parts)<6 or tuple(parts[1:5])!=prefix:
            continue
        rel=parts[5:]
        if not rel or any(p in ("..",".","") for p in rel):
            raise SystemExit("BLOCKED: invalid member path")
        if any(p in ("node_modules","dist",".git","coverage",".cache") for p in rel):
            continue
        if m.isdir(): continue
        if not m.isfile():
            raise SystemExit("BLOCKED: non-regular frontend member")
        selected.append((m,rel))
    total=sum(m.size for m,rel in selected)
    print("FRONTEND_SOURCE_FILES:",len(selected),"EXTRACTED_BYTES:",total)
    if total>512*1024**2 or len(selected)>30000:
        raise SystemExit("BLOCKED: source exceeds extraction budget")
    if not selected:
        raise SystemExit("BLOCKED: sdist lacks frontend source; exact Git commit recovery needed")
    dst.mkdir()
    for m,rel in selected:
        dest=dst.joinpath(*rel)
        dest.parent.mkdir(parents=True,exist_ok=True)
        with t.extractfile(m) as src,dest.open("xb") as out:
            shutil.copyfileobj(src,out)
print("SOURCE_DIR:",dst)
package=dst/"package.json"
lock=dst/"package-lock.json"
src=dst/"src"
print("PACKAGE_JSON:",package.is_file())
print("LOCKFILE:",lock.is_file())
print("SRC:",src.is_dir())
if not (package.is_file() and lock.is_file() and src.is_dir()):
    raise SystemExit("BLOCKED: source incomplete for reproducible npm build")
data=json.loads(package.read_text())
print("BUILD_SCRIPTS:",sorted(data.get("scripts",{})))
print("DEPENDENCIES:",sorted(data.get("dependencies",{})))
print("=== SHELL / UI CANDIDATES ===")
import re
pattern=re.compile(r"app|shell|layout|desktop|workspace|window|chat|composer|voice|orb|look|design|theme|winter|locale|i18n|navigation|sidebar|agent|command",re.I)
files=[p.relative_to(dst).as_posix() for p in src.rglob("*") if p.is_file() and p.suffix in (".tsx",".ts",".jsx",".css",".json")]
for path in sorted(x for x in files if pattern.search(Path(x).name))[:180]:
    print(path)
print("SOURCE_READY: PASS")
print("No npm install, build, restart or modification to active runtime.")
PY
echo "EVIDENCE: $WORK/OUTPUT.txt"
