#!/usr/bin/env python3
"""R06-FAST: presentation-only entrypoint overlay for exact installed Dodaios 6.1.1."""
from pathlib import Path
from importlib.metadata import distribution
from html.parser import HTMLParser
from urllib.parse import urlsplit
import argparse, hashlib, json, os, re, stat, tempfile, time

EXPECTED = {
    "index.html": "d43eeba1e111f8ef53ac4d1b608bcfa2ecd9cd14f3703ee50ff1f57902b7e35f",
    "m/index.html": "743b4ccd8632f61d1039cb540cbbe0291d0db7b5c697c4a929143823b0b89a8c",
    "assets/index-DGWJYwOn.js": "aeca5dbcb80daba3d5e1141adee7e3964bf6ca35f10c343ca5b6cfce232b2530",
    "assets/index-Ud85PiV1.css": "db79f1c613a6cd99b8434bc3e43f2d7fbba8c7689df037b43c7929ee38dea8d3",
}
def digest(data): return hashlib.sha256(data).hexdigest()
def require(ok, why):
    if not ok: raise RuntimeError(why)
def atomic(path, data, mode=0o644):
    fd,tmp=tempfile.mkstemp(prefix=".rw-",dir=path.parent)
    try:
        with os.fdopen(fd,"wb") as f:
            f.write(data); f.flush(); os.fsync(f.fileno())
        os.chmod(tmp,mode)
        os.replace(tmp,path)
    finally:
        if os.path.exists(tmp): os.unlink(tmp)
class Head(HTMLParser):
    def __init__(self):
        super().__init__(); self.refs=[]
    def handle_starttag(self, tag, attrs):
        a=dict(attrs)
        if tag in ("script","link"):
            self.refs.append((tag,a.get("src") or a.get("href") or "",a.get("rel","")))
def make_entry(data, entry):
    text=data.decode("utf-8")
    require("rw-jarvis-visual" not in text,"already patched")
    require(len(re.findall(r"</head\s*>",text,re.I))==1,"unexpected head")
    require(len(re.findall(r"<title(?:\s[^>]*)?>.*?</title\s*>",text,re.I|re.S))==1,"unexpected title")
    parser=Head(); parser.feed(text)
    prefix=None
    for tag,ref,rel in parser.refs:
        p=urlsplit(ref)
        if p.scheme or p.netloc: continue
        match=re.match(r"^(/assets/|\./assets/|\.\./assets/|assets/)[^/]+\.(?:js|css)$",p.path)
        if not match: continue
        candidate=match.group(1)
        # Resolve relative paths from the actual entrypoint directory.
        virtual=Path("/") / Path(entry).parent
        resolved=os.path.normpath(os.path.join(str(virtual),candidate))
        if resolved=="/assets": prefix=candidate;break
    require(prefix is not None,"no confirmed same-origin asset prefix for "+entry)
    text=re.sub(r"(<title(?:\s[^>]*)?>).*?(</title\s*>)",lambda m:m[1]+"JARVIS — Issa Personal Edition"+m[2],text,count=1,flags=re.I|re.S)
    # Preserve original icons and notices. Last icon is the new presentation icon.
    marker='\n<link id="rw-jarvis-visual" rel="stylesheet" href="'+prefix+'rw-jarvis-visual.css">\n<link rel="icon" type="image/svg+xml" href="'+prefix+'rw-jarvis.svg">\n'
    text=re.sub(r"</head\s*>",lambda m:marker+m[0],text,count=1,flags=re.I)
    check=Head();check.feed(text)
    require(all(x in check.refs for x in parser.refs),"native resource changed")
    return text.encode("utf-8")

def self_test():
    for entry,prefix in (("index.html","/assets/"),("index.html","./assets/"),("m/index.html","../assets/"),("m/index.html","/assets/")):
        raw=('<!doctype html><html><head><title>Original</title><script type="module" src="'+prefix+'app.js"></script><link rel="stylesheet" href="'+prefix+'app.css"></head><body><div id="root"></div></body></html>').encode()
        result=make_entry(raw,entry).decode()
        require("JARVIS — Issa Personal Edition" in result,"title")
        require(prefix+"rw-jarvis-visual.css" in result,"asset prefix")
        require('<div id="root"></div>' in result and prefix+"app.js" in result,"native markup")
        try: make_entry(result.encode(),entry)
        except RuntimeError: pass
        else: raise RuntimeError("duplicate overlay was accepted")
    print("ENTRY_FIXTURES: PASS (4)")
def main():
    p=argparse.ArgumentParser(); p.add_argument("action",choices=["apply","rollback","self-test"]); p.add_argument("--backup",type=Path);args=p.parse_args()
    if args.action=="self-test": self_test();return
    self_test()
    d=distribution("dodaios");require(d.version=="6.1.1","installed release mismatch")
    root=Path(d.locate_file("dodaios/ui/web/dist/index.html")).resolve().parent
    require(root.is_dir() and root.is_relative_to(Path(os.sys.prefix).resolve()),"unexpected dist location")
    if args.action=="rollback":
        require(args.backup is not None,"--backup required")
        backup=args.backup.resolve()
        info=json.loads((backup/"manifest.json").read_text())
        require(info["root"]==str(root),"backup belongs to other runtime")
        for name,item in info["entries"].items():
            require(name in ("index.html","m/index.html"),"unexpected backup entry")
            old=(backup/name).read_bytes()
            require(digest(old)==item["original"],"backup integrity")
            current=(root/name).read_bytes()
            require(digest(current) in (item["original"],item["candidate"]),"entry changed since application; stop")
        for name,item in info["entries"].items():
            atomic(root/name,(backup/name).read_bytes(),item["mode"])
        for name,sha in info["assets"].items():
            require(name in ("rw-jarvis-visual.css","rw-jarvis.svg"),"unexpected asset")
            target=root/"assets"/name
            if target.exists() and digest(target.read_bytes())==sha: target.unlink()
        print("ROLLBACK: PASS");return
    for name,sha in EXPECTED.items():
        require(digest((root/name).read_bytes())==sha,"baseline mismatch: "+name)
    css=(root/"assets/index-Ud85PiV1.css").read_text(errors="replace")
    require(all(re.search(r"--"+v+r"\s*:",css) for v in ("background","foreground","card","primary","accent","border")),"theme variable contract not found")
    require(re.search(r"hsl\(\s*var\(--(?:background|foreground|primary|accent)\)",css),"HSL theme contract not found")
    src=Path(__file__).resolve().parent
    assets={"rw-jarvis-visual.css":(src/"visual.css").read_bytes(),"rw-jarvis.svg":(src/"favicon.svg").read_bytes()}
    for name in assets: require(not (root/"assets"/name).exists(),"asset collision: "+name)
    entries={}
    for name in ("index.html","m/index.html"):
        path=root/name; old=path.read_bytes()
        try: new=make_entry(old,name)
        except RuntimeError as exc:
            if name=="index.html": raise
            print("MOBILE_ENTRY_SKIPPED:",str(exc));continue
        entries[name]=(old,new,stat.S_IMODE(path.stat().st_mode))
    home=Path.home()/".rightware/rescue/experience-delivery"
    home.mkdir(parents=True,exist_ok=True)
    backup=Path(tempfile.mkdtemp(prefix="r06-backup-",dir=home))
    info={"root":str(root),"entries":{},"assets":{name:digest(data) for name,data in assets.items()}}
    for name,(old,new,mode) in entries.items():
        target=backup/name;target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(old)
        info["entries"][name]={"original":digest(old),"candidate":digest(new),"mode":mode}
    (backup/"manifest.json").write_text(json.dumps(info,indent=2))
    written=[]
    try:
        for name,data in assets.items():
            path=root/"assets"/name
            with path.open("xb") as f:
                written.append(path);f.write(data)
            os.chmod(path,0o644)
        for name,(old,new,mode) in entries.items(): atomic(root/name,new,mode)
        for name,(_,new,_) in entries.items(): require(digest((root/name).read_bytes())==digest(new),"write verification")
        for name,sha in EXPECTED.items():
            if name not in entries: require(digest((root/name).read_bytes())==sha,"native bundle changed")
    except BaseException:
        for name,(old,_,mode) in entries.items(): atomic(root/name,old,mode)
        for path in written: path.unlink(missing_ok=True)
        raise
    print("OVERLAY_APPLIED: PASS")
    print("NATIVE_JS_CSS_UNCHANGED: PASS")
    print("BACKUP:",backup)
    print("ROLLBACK_COMMAND:",os.sys.executable, str(Path(__file__).resolve()),"rollback --backup",backup)
    print("LIVE_BROWSER_SMOKE: NOT_RUN; refresh authenticated existing page")
if __name__=="__main__":
    try: main()
    except Exception as e:
        print("BLOCKED:",type(e).__name__,str(e));raise SystemExit(1)
