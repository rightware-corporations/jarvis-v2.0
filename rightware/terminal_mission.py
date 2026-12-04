"""Real container console fixture; uses pinned native DockerShellExecTool.
Only fixed host commands; no host mounts, no network, no arbitrary shell from model/user.
"""
from __future__ import annotations

import json
import re
import subprocess
import threading

from rightware.agent.policy import ToolDef
from rightware.fixture_mission import SingleFixtureMission
from rightware.gateway import image as GI

CAPABILITY = "terminal-ensaio"
TOOL = "terminal_fixture"
DEF = ToolDef(TOOL, "Executa comandos fixos num contentor isolado e devolve stdout e código de saída.",
              {}, (), "terminal-fixture", False, 1)
_LOCK = threading.Lock()


def _docker(*args):
    p = subprocess.run(["docker", *args], capture_output=True, text=True, timeout=25)
    if p.returncode:
        raise RuntimeError("docker operation failed")
    return p.stdout.strip()


def terminal_fixture():
    from openjarvis.tools.docker_shell_exec import DockerShellExecTool, get_active_container, set_active_container
    with _LOCK:
        if get_active_container() is not None:
            raise RuntimeError("container already active")
        cid = None
        bound = False
        try:
            # Host preparation must pull the exact existing gateway base digest separately.
            cid = _docker("create", "--pull=never", "--network", "none", "--user", GI.RUNTIME_USER,
                          *GI.hardening_args(), "--memory", "256m", "--cpus", "1", "--pids-limit", "32",
                          "--workdir", "/tmp", "--entrypoint", "/bin/sh", GI.BASE_IMAGE, "-c", "sleep 90")
            if not re.fullmatch(r"[0-9a-f]{64}", cid):
                raise RuntimeError("invalid container id")
            info = json.loads(_docker("inspect", cid))[0]
            cfg, host = info["Config"], info["HostConfig"]
            if (cfg["User"] != GI.RUNTIME_USER or host["NetworkMode"] != "none" or host["Privileged"]
                    or not host["ReadonlyRootfs"] or host.get("Binds")
                    or any(m["Type"] != "tmpfs" for m in info.get("Mounts", []))
                    or "ALL" not in host.get("CapDrop", [])
                    or "no-new-privileges" not in host.get("SecurityOpt", [])
                    or host["Memory"] != 268435456 or host["PidsLimit"] != 32):
                raise RuntimeError("container isolation check failed")
            _docker("start", cid)
            set_active_container(cid)
            bound = True
            command = "pwd; python -c 'print(6*7)'"
            result = DockerShellExecTool().execute(command=command, working_dir="/tmp", timeout=10)
            meta = result.metadata
            if not result.success or meta["exit_code"] != 0 or meta["stdout"].splitlines() != ["/tmp", "42"]:
                raise RuntimeError("unexpected terminal result")
            return {"command": command, "stdout": meta["stdout"], "stderr": meta["stderr"],
                    "exit_code": 0, "network": "none", "user": GI.RUNTIME_USER}
        finally:
            if bound:
                set_active_container(None)
            if cid is not None and re.fullmatch(r"[0-9a-f]{64}", cid):
                _docker("rm", "-f", cid)


class TerminalMission(SingleFixtureMission):
    capability = CAPABILITY
    description = "Terminal de ensaio: comandos fixos num contentor descartável isolado, sem acesso ao anfitrião."
    definition = DEF
    fixture = staticmethod(terminal_fixture)
    instruction = "Executa terminal_fixture e apresenta a saída verdadeira do terminal."
    verified_state = "TERMINAL_VERIFIED"
    incomplete_state = "TERMINAL_INCOMPLETE"
