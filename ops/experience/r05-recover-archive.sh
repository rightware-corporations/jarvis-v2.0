#!/usr/bin/env bash
# R05-C: one bounded archive retrieval, preserve prior evidence.
set -Eeuo pipefail
umask 077
P="$HOME/.rightware/rescue/personaljarvis-env/bin/python"
ROOT="$HOME/.rightware/rescue/experience-source"
REV=d056cbddd8047b6ca87bd683ab72a433bf60cc0a
mkdir -p "$ROOT"
WORK="$(mktemp -d "$ROOT/r05c.XXXXXX")"
{
echo "=== RIGHTWARE | R05-C | PINNED SOURCE ARCHIVE ==="
echo "PRIOR LOGS (no new PyPI download)"
for f in "$ROOT"/r05b.*/OUTPUT.txt; do
  [[ -f "$f" ]] || continue
  echo "LOG: $f"; tail -n 12 "$f"
done
"$P" -I -B -c 'from importlib.metadata import version; assert version("dodaios")=="6.1.1"'
df -h "$ROOT"
ARCHIVE="$WORK/upstream.tar.gz"
URL="https://codeload.github.com/Dodaios/Dodaios/tar.gz/$REV"
echo "SOURCE_URL: $URL"
# -q disables user curl config; no credentials, bounded download.
if ! curl -q --fail --location --show-error --silent --proto '=https' --proto-redir '=https' --connect-timeout 15 --max-time 100 --max-filesize 209715200 --output "$ARCHIVE" --write-out 'HTTP=%{http_code} BYTES=%{size_download}\n' "$URL"; then
  echo "BLOCKED: public source archive unavailable from Codespace"
  exit 6
fi
"$P" -I -B - "$WORK" "$REV" <<'PY'
from pathlib import Path,PurePosixPath
import hashlib,json,shutil,sys,tarfile,zipfile
work=Path(sys.argv[1]);rev=sys.argv[2];a=work/"upstream.tar.gz"
if a.stat().st_size>200*1024**2 or shutil.disk_usage(work).free<1024**3:
    raise SystemExit("BLOCKED: disk/download budget")
with a.open("rb") as f: print("ARCHIVE_SHA256:",hashlib.file_digest(f,"sha256").hexdigest())
with tarfile.open(a,"r:gz") as t:
    selected=[];roots=set();prefix=None
    for m in t:
        parts=PurePosixPath(m.name).parts
        if not parts or PurePosixPath(m.name).is_absolute() or ".." in parts:
            raise SystemExit("BLOCKED: unsafe path")
        roots.add(parts[0])
        if len(parts)<6 or tuple(parts[1:5]) not in (("dodaios","ui","web","frontend"),("jarvis","ui","web","frontend")):
            continue
        if any(k in ("node_modules","dist",".git","coverage",".cache") for k in parts[5:]):continue
        if m.isdir():continue
        if not m.isfile():raise SystemExit("BLOCKED: nonregular frontend member")
        selected.append((m,parts[5:]))
    if len(roots)!=1 or not next(iter(roots)).endswith("-"+rev):
        raise SystemExit("BLOCKED: unexpected archive root")
    print("ARCHIVE_ROOT:",next(iter(roots)))
    total=sum(m.size for m,_ in selected)
    if not selected or len(selected)>30000 or total>512*1024**2:
        raise SystemExit("BLOCKED: missing frontend or extraction budget")
    print("FRONTEND_FILES:",len(selected),"BYTES:",total)
    dest=work/"frontend";dest.mkdir()
    for m,rel in selected:
        p=dest.joinpath(*rel);p.parent.mkdir(parents=True,exist_ok=True)
        with t.extractfile(m) as f,p.open("xb") as o: shutil.copyfileobj(f,o)
if not ((dest/"package.json").is_file() and (dest/"package-lock.json").is_file() and (dest/"src").is_dir()):
    raise SystemExit("BLOCKED: archive lacks complete build inputs")
print("SOURCE_DIR:",dest)
print("SCRIPTS:",sorted(json.loads((dest/"package.json").read_text()).get("scripts",{})))
print("LOCK_SHA256:",hashlib.sha256((dest/"package-lock.json").read_bytes()).hexdigest())
allowed={".tsx",".ts",".jsx",".js",".css",".scss",".json",".html",".md"}
fs=[p for p in (dest/"src").rglob("*") if p.is_file() and p.suffix in allowed and not any(x.startswith(".") for x in p.relative_to(dest).parts)]
fs.extend(p for p in (dest/"package.json",dest/"package-lock.json",dest/"index.html",dest/"vite.config.ts",dest/"vite.config.js") if p.is_file())
if sum(p.stat().st_size for p in fs)>32*1024**2:raise SystemExit("BLOCKED: review budget")
zpath=work/"R05-SOURCE-REVIEW.zip"
with zipfile.ZipFile(zpath,"x",zipfile.ZIP_DEFLATED) as z:
    for p in sorted(set(fs)):z.write(p,p.relative_to(dest).as_posix())
print("REVIEW_ZIP:",zpath)
print("REVIEW_SHA256:",hashlib.sha256(zpath.read_bytes()).hexdigest())
print("SOURCE_READY: PASS (HTTPS archive pinned to publication commit; Git object verification not performed)")
PY
echo "No installation, build, runtime or configuration changes."
} 2>&1 | tee "$WORK/OUTPUT.txt"
echo "EVIDENCE_DIR: $WORK"
