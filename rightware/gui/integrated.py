"""Integrated Linux cloud launcher; never provisions a host or exposes a public port."""
from __future__ import annotations
import argparse
import json
import os
import subprocess
import sys
from pathlib import Path
from rightware.gui import runtime as R

def launch_args(state, model, port, project=None, research=None):
    args=["-m","labs.presentation.serve","--offline","--voz","--donos","operador=lab:operador",
          "--documentos","--state-dir",str(state),"--model",model,"--port",str(port),
          "--projeto-ensaio","--browser-ensaio","--terminal-ensaio","--tarefa-ensaio"]
    if research:
        reference, started, minutes = research
        args[args.index("--offline")] = "--pesquisa-publica"
        args.extend(["--unified-local-trial", "--autorizacao", reference, "--janela-inicio",
                     str(started), "--janela-minutos", str(minutes)])
    if project:
        args.extend(["--projeto-zip-ensaio",str(project)])
    return args

def readiness(state, model):
    from rightware.gui.recovery import preflight
    from rightware.gui.voice import MODEL_SHA256
    import hashlib
    from rightware.gateway.image import BASE_IMAGE
    report=preflight(state,model,voice=True)
    checks=report["checks"]
    def check(name, fn):
        try: checks[name]=bool(fn())
        except Exception: checks[name]=False
    def voice_hashes():
        return all(p.is_file() and hashlib.sha256(p.read_bytes()).hexdigest()==digest
                   for p,digest in MODEL_SHA256.items())
    def browser_present():
        from playwright.sync_api import sync_playwright
        with sync_playwright() as pw:
            return Path(pw.chromium.executable_path).is_file()
    check("voice_hashes",voice_hashes)
    check("voice_imports",lambda: all(__import__(m) is not None for m in
          ("av","faster_whisper","ctranslate2","kokoro_onnx","onnxruntime","soundfile")))
    check("chromium_installed",browser_present)
    check("docker_daemon",lambda: subprocess.run(["docker","info"],stdout=subprocess.DEVNULL,
          stderr=subprocess.DEVNULL,timeout=10).returncode==0)
    check("terminal_image",lambda: subprocess.run(["docker","image","inspect",BASE_IMAGE],
          stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=10).returncode==0)
    report["ready"]=all(checks.values())
    return report

def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("action", choices=("prepare","check","start","_check"))
    p.add_argument("--state-dir", required=True)
    p.add_argument("--model", default="qwen3.5:2b")
    p.add_argument("--port", type=int, default=8000)
    p.add_argument("--project-zip",type=Path,help="Synthetic ZIP selected by the cloud host operator")
    p.add_argument("--research-window", nargs=3, metavar=("REFERENCE", "START_EPOCH", "MINUTES"),
                   help="Existing bounded public research authorization for the loopback trial")
    a=p.parse_args(argv)
    if a.research_window and (a.action != "start" or a.project_zip):
        p.error("a bounded research window requires start without a project archive")
    if sys.platform!="linux" or not 1024<=a.port<=65535:
        p.error("Linux cloud host and valid unprivileged port required")
    os.umask(0o077)
    from rightware.gui.recovery import private_root,state_files
    state=private_root(a.state_dir,existing=a.action!="prepare" or Path(a.state_dir).expanduser().exists())
    py=str(R.paths()["python"])
    def run(*args):
        subprocess.run(list(args),cwd=R.ROOT,check=True)
    if a.action=="_check":
        report=readiness(state,a.model)
        print(json.dumps(report,indent=2))
        return 0 if report["ready"] else 2
    if a.action=="prepare":
        if state.exists():
            state_files(state)
        run(sys.executable,"-m","rightware.gui","setup")
        run(sys.executable,"-m","rightware.gui","frontend-build")
        run(sys.executable,"-m","rightware.gui","voice-setup")
        run("uv","pip","install","--python",py,"playwright==1.56.0")
        run(py,"-m","playwright","install","chromium")
        from rightware.gateway.image import BASE_IMAGE
        run("docker","pull",BASE_IMAGE)
        if not state.exists():
            run(py,"-m","rightware.gui.recovery","init","--state-dir",str(state))
    run(py,"-m","rightware.gui.integrated","_check","--state-dir",str(state),"--model",a.model)
    if a.action=="start":
        project=a.project_zip.resolve(strict=True) if a.project_zip else None
        if a.model == "jarvis-qwen:2b":
            os.environ.setdefault("JARVIS_NUM_CTX", "2048")
        run(py,*launch_args(state,a.model,a.port,project,a.research_window))
    return 0

if __name__=="__main__":
    raise SystemExit(main())
