#!/usr/bin/env bash
# RIGHTWARE R04-D: official Look library install, no activation or restart.
set -Eeuo pipefail
umask 077
P="$HOME/.rightware/rescue/personaljarvis-env/bin/python"
ZIP="$HOME/.rightware/rescue/experience-delivery/rightware-presence-1.0.0.zip"
OUT="$HOME/.rightware/rescue/experience-delivery"
mkdir -p "$OUT"
"$P" -I -B - "$ZIP" <<'PY'
from importlib.metadata import distribution
from pathlib import Path
from tempfile import TemporaryDirectory
import hashlib, zipfile, json, sys, inspect
d=distribution("dodaios")
if d.version != "6.1.1": raise SystemExit("BLOCKED: release mismatch")
p=Path(sys.argv[1])
data=p.read_bytes()
digest=hashlib.sha256(data).hexdigest()
expected="ec12c405341aba0d6d4c15373fcb8f4239e98392139f6a92d32f7d951a8fbcd1"
if digest!=expected: raise SystemExit("BLOCKED: ZIP hash mismatch")
id="rightware-presence"
with zipfile.ZipFile(p) as z:
    assert len(z.infolist())==3 and set(z.namelist())=={"look.json","index.html","preview.svg"}
    assert z.testzip() is None
    assert sum(i.file_size for i in z.infolist())<250*1024
    m=json.loads(z.read("look.json"))
    assert m["id"]==id and m["format"]=="dodaios-look/1"
print("PACKAGE_INTEGRITY: PASS",digest)
from dodaios.ui.looks.install import install_archive, installed_ids
print("NATIVE_INSTALL_SIGNATURE:",inspect.signature(install_archive))
print("=== STAGE: disposable data directory ===")
with TemporaryDirectory(prefix="rw-look-stage-") as temp:
    root=Path(temp)
    before=set(installed_ids(data_dir=root))
    if id in before: raise SystemExit("BLOCKED: unexpected staged collision")
    install_archive(data,look_id=id,sha256=digest,data_dir=root)
    after=set(installed_ids(data_dir=root))
    if after-before!={id}: raise SystemExit("BLOCKED: native stage did not register only target")
    manifests=list(root.rglob("look.json"))
    assert len(manifests)==1
    actual=json.loads(manifests[0].read_text())
    assert actual["id"]==id
    for f in ("index.html","preview.svg"):
        assert (manifests[0].parent/f).is_file()
    print("NATIVE_STAGE: PASS")
print("=== REGISTER: default native Look library ===")
before=set(installed_ids())
print("EXISTING_CUSTOM_LOOK_COUNT:",len(before))
if id in before:
    print("BLOCKED: ID already present; no overwrite attempted")
    raise SystemExit(5)
install_archive(data,look_id=id,sha256=digest)
after=set(installed_ids())
if after-before!={id} or before-after:
    raise SystemExit("BLOCKED: unexpected native library delta; inspect before further action")
print("NATIVE_LIBRARY_REGISTER: PASS")
print("REGISTERED_ID:",id)
print("ACTIVATION: NOT_RUN; select manually in authenticated native UI")
print("No restart, no bundle edits, no direct API calls.")
PY

echo "=== VISUAL CONTROLS (PUBLIC SOURCE ONLY) ==="
"$P" -I -B - <<'PY'
from importlib.metadata import distribution
from pathlib import Path
import re
d=distribution("dodaios")
for f in d.files or ():
    s=str(f)
    if not re.search(r"/(?:DesignsView|WinterComposerHat|LookSettingsPanel)[^/]*\.js$",s): continue
    p=Path(d.locate_file(f))
    if not p.is_file():continue
    t=p.read_text(errors="replace")
    print("FILE:",s)
    for pattern in (r"[a-zA-Z_]*winter[a-zA-Z_]*",r"[a-zA-Z_]*snow[a-zA-Z_]*",r"[a-zA-Z_]*seasonal[a-zA-Z_]*",r"designs\.[a-zA-Z_.]+",r"looks\.[a-zA-Z_.]+"):
        found=list(dict.fromkeys(re.findall(pattern,t,re.I)))
        if found:print("MARKERS:",found[:35])
    if "WinterComposerHat" in s:
        print("SOURCE_EXCERPT:",t[:3500])
    if "DesignsView" in s:
        for m in list(re.finditer(r"winter|snow|seasonal",t,re.I))[:10]:
            print("CONTEXT:",t[max(0,m.start()-180):m.end()+240])
print("=== END ===")
PY
