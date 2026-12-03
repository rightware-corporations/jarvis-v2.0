# JRV-DELIVERY — OCI A1 installation path
Date: 2026-12-03. Prepared; OCI NOT PROVISIONED. Budget zero. Synthetic data only.
 
## 1. Host acceptance (operator console)
- Oracle Free Tier, home region with actual A1 availability. Confirm Always Free eligibility in console, no paid upgrade. Current free aggregate: 2 OCPUs, 12 GB RAM, 200 GB boot/block storage. Ubuntu 24.04 ARM64 candidate. Choose a single VM; proposed 80 GB boot disk within total allowance. No availability guarantee or idle-reclaim workaround.
- Restrict SSH to authorized management source. No inbound 8000, 11434, PostgreSQL, Docker or arbitrary browser access. Do not send private keys/credentials through chat/Git. Operator provisions account and instance; no OCI connector was found in this session.
- Use a non-root dedicated account on the VM, private HOME and persistent disk. No user PC installation. Confirm actual free resource allocation and no paid SKU before creation.
- Official reference: https://docs.oracle.com/en-us/iaas/Content/FreeTier/freetier_topic-Always_Free_Resources.htm

## 2. Reuse existing preparation, on that VM only
After host is authorized, install compatible Linux toolchain (Git, Python 3.12 or 3.13, uv, Node >=22.22 compatible with locked dependencies, npx, Ollama ARM64; required OS audio libraries). Confirm versions/architecture and free space. Review installers; use official distribution/pinned versions; downloads/model artifacts require explicit scope. No blanket system-access preset or sudo agent.
 
```bash
umask 077
git clone --branch integration/jrv-b6-private-access-20261123 --recurse-submodules https://github.com/rightware-corporations/jarvis-v2.0.git
cd jarvis-v2.0
git rev-parse HEAD
test "$(git -C vendor/openjarvis rev-parse HEAD)" = f21d902f4d3bd7f0f3f138f1a4613019a394b549
python3 -m rightware.gui setup
python3 -m rightware.gui frontend-build
python3 -m rightware.gui voice-setup
```

Existing setup creates isolated venv and builds UI from frozen pin. Run voice-setup after setup; setup can recreate venv. voice-setup installs existing voice pins and verifies Kokoro model hashes; it does NOT download models. Stop if models_ok is false or Whisper cache missing. Obtain only approved model assets from known sources, verify recorded hashes (Kokoro) and model provenance; do not copy personal caches. For initial run use existing Qwen 2B reference. Ollama service binds loopback only, OLLAMA_NO_CLOUD=1 in server environment. No new inference/model pull until explicitly authorized for this host. Confirm actual model in /api/tags. Never expose its API.
 
## 3. Fresh private persistence and local startup
Run only on fresh synthetic state. Existing state must be checked, not reinitialized.

```bash
PY=.runtime/gui/venv/bin/python
STATE="$HOME/jarvis-state"
# Only for first installation; refuses existing directory.
"$PY" -m rightware.gui.recovery init --state-dir "$STATE"
"$PY" -m rightware.gui.recovery check --state-dir "$STATE" --voice
```

Only after readiness and explicit inference/launch authorization:
 
```bash
"$PY" -m labs.presentation.serve --offline --voz --donos operador=lab:operador --documentos --state-dir "$STATE"
```

Loopback-only. Launcher prints a local session URL; treat terminal output as private. Never put it in evidence or shared logs. Offline means web research NOT_RETRIEVED and financial data replay; not live Internet. No scheduled real tasks or host-shell activation. The existing B6 private window is temporary, not a permanent public service. Client onboarding and permanent authenticated HTTPS, restart service, backup/restore and secure access architecture require separate acceptance/authorization. Do not work around the B6 60-minute limit.

## 4. Functional acceptance on actual VM
- Same-SHA bundle match; real Qwen text + synthetic voice; physical browser STT and playback in separately approved HTTPS access window.
- Save synthetic preference, restart, check retrieval and owner isolation; document upload/read/page/delete.
- Monitor memory, cold/warm latency, disk usage; OCI has fewer CPU/RAM resources than free GitHub ARM CI. Confirm recovery after host restart.
- Native tool/reference experiment in separate workspace and HOME; no unrestricted shell, no customer data. Actual agent-mediated tasks and web access are distinct gates.
- Identity and SIC: local persona/profile and SQLite memory first. SIC is separate experimental backend, not a deployment dependency. Never mix user identities or claim shared memory integration. 
- No release or delivery claim until user-facing tests and persistent access verified.
 
## Evidence status
Previous ARM wheel resolution only: docs/evidence/infra01/arm64-compat-20261126.json. New actual ARM runner check: GitHub Actions 47094219198 (status tracked in HANDOFF). This is an ephemeral test, not OCI hosting.
