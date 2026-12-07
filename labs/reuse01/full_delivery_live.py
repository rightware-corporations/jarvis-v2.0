"""One-shot actual Qwen + speech + native task acceptance, synthetic inputs only."""
import argparse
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
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--only', action='append', help='Select a native capability or speech; repeat as needed')
    args = parser.parse_args()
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
        selected = set(args.only or (*cp.capabilities, 'speech'))
        if selected - set((*cp.capabilities, 'speech')):
            parser.error('Unknown acceptance capability')
        for name in cp.capabilities:
            if name not in selected:
                continue
            print(json.dumps({'capability': name, 'phase': 'START'}), flush=True)
            started=time.monotonic()
            _,code=cp.request(name)
            result=cp.authorize_and_run(code)
            verified=getattr(result,"verified",False)
            print(json.dumps({"capability":name,"verified":verified,
                "state":result.state.value,"seconds":round(time.monotonic()-started,2),
                "receipts":len(getattr(result,"receipt_events",()) or ()),
                "error_code":getattr(result,"error_code",None),
                "halt":getattr(result,"halt_reason_code",None)}),flush=True)
            if not verified: failures.append(name)
        if "speech" in selected:
            print(json.dumps({"capability":"speech","phase":"TTS_START"}),flush=True)
            started=time.monotonic()
            tts=voice.make_tts().synthesize("Bom dia. O sistema está pronto.")
            print(json.dumps({"capability":"speech","phase":"STT_START","tts_seconds":round(time.monotonic()-started,2)}),flush=True)
            started=time.monotonic()
            stt=voice.whisper_backend().transcribe(tts.audio,format="wav",language="pt")
            ok=len(tts.audio)>8000 and "dia" in stt.text.lower() and "sistema" in stt.text.lower()
            print(json.dumps({"capability":"synthetic_speech_roundtrip","verified":ok,
                              "wav_bytes":len(tts.audio),"transcript_chars":len(stt.text),
                              "stt_seconds":round(time.monotonic()-started,2)}),flush=True)
            if not ok: failures.append("speech")
    finally:
        cp.close()
    if failures: raise SystemExit("FAILED: "+", ".join(failures))

if __name__=="__main__":
    main()
