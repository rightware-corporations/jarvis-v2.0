"""One-shot actual Qwen + speech + native task acceptance, synthetic inputs only."""
import json
import time
from rightware.control_plane import ControlPlane
from rightware.text_facade import TextFacade
from rightware.project_mission import ProjectMission
from rightware.browser_mission import BrowserMission
from rightware.terminal_mission import TerminalMission
from rightware.archive_mission import ArchiveMission
from rightware.gui import voice
from rightware.text_adapter import LocalSimpleTextAdapter
import io
import zipfile

def main():
    buf=io.BytesIO()
    with zipfile.ZipFile(buf,"w") as z:
        z.writestr("src/main.py","def total(values):\n    return sum(values)\n")
        z.writestr("README.md","Synthetic acceptance project")
    model="qwen3.5:2b"
    adapter=LocalSimpleTextAdapter(model,timeout_seconds=120,max_tokens=128)
    cp=ControlPlane(TextFacade(adapter=adapter),missions=(
        ProjectMission(model),BrowserMission(model),TerminalMission(model),ArchiveMission(buf.getvalue(),model)))
    failures=[]
    try:
        for name in cp.capabilities:
            started=time.monotonic()
            _,code=cp.request(name)
            result=cp.authorize_and_run(code)
            verified=getattr(result,"verified",False)
            print(json.dumps({"capability":name,"verified":verified,
                "state":result.state.value,"seconds":round(time.monotonic()-started,2),
                "receipts":getattr(result,"receipt_count",0)}),flush=True)
            if not verified: failures.append(name)
        tts=voice.make_tts().synthesize("Bom dia. O sistema está pronto.")
        stt=voice.whisper_backend().transcribe(tts.audio,format="wav",language="pt")
        ok=len(tts.audio)>8000 and "dia" in stt.text.lower() and "sistema" in stt.text.lower()
        print(json.dumps({"capability":"synthetic_speech_roundtrip","verified":ok,
                          "wav_bytes":len(tts.audio),"transcript_chars":len(stt.text)}),flush=True)
        if not ok: failures.append("speech")
    finally:
        cp.close()
    if failures: raise SystemExit("FAILED: "+", ".join(failures))

if __name__=="__main__":
    main()
