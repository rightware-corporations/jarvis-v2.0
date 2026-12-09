#!/usr/bin/env bash
# R05-B — exact source recovery with bounded Git fallback. No install/build/deploy.
set -Eeuo pipefail
umask 077
P="$HOME/.rightware/rescue/personaljarvis-env/bin/python"
REPO="/workspaces/jarvis-v2.0"
REF="410fa2c0efccab22e376953fe44a7043f60a129b"
REV="d056cbddd8047b6ca87bd683ab72a433bf60cc0a"
ROOT="$HOME/.rightware/rescue/experience-source"
mkdir -p "$ROOT"
WORK="$(mktemp -d "$ROOT/r05b.XXXXXX")"
exec > >(tee "$WORK/OUTPUT.txt") 2>&1
echo "=== RIGHTWARE | R05-B | EXACT FRONTEND ==="
"$P" -I -B -c 'from importlib.metadata import version; assert version("dodaios")=="6.1.1"'
df -h "$ROOT"
git -C "$REPO" show "$REF:ops/experience/r05-recover-frontend.sh" > "$WORK/recover.sh"
bash -n "$WORK/recover.sh"
SRC=""
# Reuse an earlier successful source only when its source archive digest is verified.
for candidate in "$ROOT"/r05.*/frontend; do
  [[ -f "$candidate/package.json" && -f "$candidate/package-lock.json" && -d "$candidate/src" ]] || continue
  # Never trust previously extracted files merely because an archive exists.
  # The first recovery script below re-extracts from verified distribution.
  echo "Prior source candidate found; not reusing without verified tree."
  break
done
if timeout 180s bash "$WORK/recover.sh" > "$WORK/sdist.txt" 2>&1; then
  cat "$WORK/sdist.txt"
  SRC="$(sed -n 's/^SOURCE_DIR: //p' "$WORK/sdist.txt" | tail -n 1)"
  echo "PROVENANCE: pinned PyPI sdist"
else
  tail -n 18 "$WORK/sdist.txt"
  echo "FALLBACK: exact Git revision, shallow filtered fetch"
  G="$WORK/upstream"
  git init -q "$G"
  git -C "$G" remote add origin https://github.com/Dodaios/Dodaios.git
  # Do not use account credentials or interactive authentication.
  export GIT_TERMINAL_PROMPT=0 GIT_CONFIG_GLOBAL=/dev/null GIT_CONFIG_SYSTEM=/dev/null
  timeout 100s git -C "$G" -c credential.helper= -c core.hooksPath=/dev/null fetch --no-tags --depth=1 --filter=blob:none origin "$REV"
  test "$(git -C "$G" rev-parse FETCH_HEAD)" = "$REV"
  git -C "$G" config remote.origin.promisor true
  git -C "$G" config remote.origin.partialclonefilter blob:none
  PREFIX=""
  for candidate in dodaios/ui/web/frontend jarvis/ui/web/frontend; do
    if git -C "$G" cat-file -e "$REV:$candidate/package.json" && git -C "$G" cat-file -e "$REV:$candidate/src"; then PREFIX="$candidate";break;fi
  done
  test -n "$PREFIX" || { echo "BLOCKED: frontend not found in exact revision";exit 4; }
  # Inspect sizes via tree metadata only after paths have been identified.
  mkdir "$WORK/extract"
  timeout 120s git -C "$G" -c credential.helper= -c core.hooksPath=/dev/null archive "$REV" "$PREFIX" > "$WORK/frontend.tar"
  "$P" -I -B - "$WORK/frontend.tar" "$WORK/extract" <<'PY'
from pathlib import Path, PurePosixPath
import sys,tarfile,shutil
a,d=map(Path,sys.argv[1:])
with tarfile.open(a) as t:
    ms=t.getmembers()
    if len(ms)>30000 or sum(m.size for m in ms)>512*1024**2: raise SystemExit("BLOCKED: source budget")
    for m in ms:
        p=PurePosixPath(m.name)
        if p.is_absolute() or ".." in p.parts or not (m.isdir() or m.isfile()): raise SystemExit("BLOCKED: unsafe archive member")
        q=d.joinpath(*p.parts)
        if m.isdir(): q.mkdir(parents=True,exist_ok=True)
        else:
            q.parent.mkdir(parents=True,exist_ok=True)
            with t.extractfile(m) as f,q.open("xb") as o: shutil.copyfileobj(f,o)
PY
  SRC="$WORK/extract/$PREFIX"
  echo "PROVENANCE: Git commit $REV"
fi
test -f "$SRC/package.json" && test -f "$SRC/package-lock.json" && test -d "$SRC/src" || { echo "BLOCKED: incomplete source";exit 5; }
"$P" -I -B - "$SRC" "$WORK" <<'PY'
from pathlib import Path
import hashlib, json, re, sys, zipfile
src,work=map(Path,sys.argv[1:])
p=json.loads((src/"package.json").read_text())
print("SOURCE_DIR:",src)
print("SCRIPTS:",sorted(p.get("scripts",{})))
print("LOCK_SHA256:",hashlib.sha256((src/"package-lock.json").read_bytes()).hexdigest())
allowed={".ts",".tsx",".js",".jsx",".css",".scss",".json",".html",".md"}
# Source review only: upstream public source, no runtime or user data.
fs=[x for x in (src/"src").rglob("*") if x.is_file() and not x.is_symlink() and x.suffix in allowed and not any(k.startswith(".") for k in x.relative_to(src).parts)]
fs.extend(x for x in (src/"package.json",src/"package-lock.json",src/"index.html",src/"vite.config.ts",src/"vite.config.js") if x.is_file() and not x.is_symlink())
total=sum(x.stat().st_size for x in fs)
if total>32*1024**2: raise SystemExit("BLOCKED: review archive exceeds 32 MiB")
out=work/"R05-SOURCE-REVIEW.zip"
with zipfile.ZipFile(out,"x",zipfile.ZIP_DEFLATED) as z:
    for f in sorted(set(fs)): z.write(f,f.relative_to(src).as_posix())
print("REVIEW_FILES:",len(set(fs)),"BYTES:",out.stat().st_size)
print("REVIEW_ZIP:",out)
print("REVIEW_SHA256:",hashlib.sha256(out.read_bytes()).hexdigest())
print("=== SOURCE ENTRYPOINTS ===")
for f in sorted(set(fs)):
    rel=f.relative_to(src).as_posix()
    if re.search(r"(^src/[^/]+\.(tsx|ts)$|shell|layout|desktop|sidebar|composer|winter|look|i18n|locale|navigation)",rel,re.I):
        print(rel)
print("SOURCE_READY: PASS")
print("No install, build, runtime or configuration changes.")
PY
echo "EVIDENCE_DIR: $WORK"
