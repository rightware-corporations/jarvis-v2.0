"""Integrated installation entrypoint for an explicitly provisioned Linux cloud host.
Reuses pinned GUI setup and recovery; does not provision hosting or download model weights.
"""
import argparse
import json
import os
import subprocess
import sys
from pathlib import Path
from rightware.gui import runtime as R

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("action", choices=("prepare","check","start"))
    p.add_argument("--state-dir", required=True)
    p.add_argument("--model", default="qwen3.5:2b")
    p.add_argument("--port", type=int, default=8000)
    a=p.parse_args()
    if sys.platform != "linux" or not 1024 <= a.port <= 65535:
        p.error("Linux cloud host and valid unprivileged port required")
    os.umask(0o077)
    state=Path(a.state_dir).expanduser()
    py=str(R.paths()["python"])
    def run(*args):
        subprocess.run(list(args),cwd=R.ROOT,check=True)
    if a.action=="prepare":
        from rightware.gui.recovery import private_root
        private_root(state,existing=state.exists())
        if state.exists():
            from rightware.gui.recovery import state_files
            state_files(state)
        run(sys.executable,"-m","rightware.gui","setup")
        run(sys.executable,"-m","rightware.gui","frontend-build")
        run(sys.executable,"-m","rightware.gui","voice-setup")
        run("uv","pip","install","--python",py,"playwright==1.56.0")
        run(py,"-m","playwright","install","chromium")
        run("docker","pull",__import__("rightware.gateway.image",fromlist=["BASE_IMAGE"]).BASE_IMAGE)
        if not state.exists():
            run(py,"-m","rightware.gui.recovery","init","--state-dir",str(state))
    run(py,"-m","rightware.gui.recovery","check","--state-dir",str(state),"--model",a.model,"--voice")
    if a.action=="start":
        run(py,"-m","labs.presentation.serve","--offline","--voz","--donos","operador=lab:operador",
            "--documentos","--state-dir",str(state),"--model",a.model,"--port",str(a.port),
            "--projeto-ensaio","--browser-ensaio","--terminal-ensaio","--tarefa-ensaio")
    return 0

if __name__=="__main__":
    raise SystemExit(main())
