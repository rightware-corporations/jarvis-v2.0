#!/usr/bin/env python3
"""Prepare a browser-session-only visual candidate. Never writes to installed dist."""
from pathlib import Path
from importlib.metadata import distribution
import hashlib, json, re, sys, tempfile

def main():
    d=distribution("dodaios")
    if d.version!="6.1.1": raise SystemExit("BLOCKED: release mismatch")
    root=Path(d.locate_file("dodaios/ui/web/dist/index.html")).resolve().parent
    baseline={
      "index.html":"93d4153b4bd97b2d34516155893c5225aaeeb1e55713f3c6cfae43899f2f743c",
      "m/index.html":"7a241967b6f07b4a01463489697a21473d31fba2d3decaa392d06ab936e65c1f",
      "assets/rw-jarvis-visual.css":"bd2b0e7457192f69082ffcdf8c69469e5f008dbada99ed68dff304934f0dc1ed",
      "assets/rw-jarvis.svg":"76ce90f5b389a3dc74016cee909e568aeca5b5a16d422565b6d5ab22d90a5de2",
      "assets/index-DGWJYwOn.js":"aeca5dbcb80daba3d5e1141adee7e3964bf6ca35f10c343ca5b6cfce232b2530",
      "assets/index-Ud85PiV1.css":"db79f1c613a6cd99b8434bc3e43f2d7fbba8c7689df037b43c7929ee38dea8d3"}
    def check():
        for name,sha in baseline.items():
            if hashlib.sha256((root/name).read_bytes()).hexdigest()!=sha:
                raise SystemExit("BLOCKED: baseline mismatch "+name)
    check()
    print("BASELINE: 6/6 PASS")
    source=Path(__file__).resolve().parent
    css=(source/"candidate.css").read_text()
    # Only exact, narrowly named decorative class tokens observed in installed CSS
    # are eligible, and only if the actual DOM element is explicitly aria-hidden.
    allow=re.compile(r"^(?:winter-composer-(?:hat|ice)(?:-[a-z0-9-]+)?|winter-(?:snow|snowfall|snowflake)(?:-[a-z0-9-]+)?|snowfall(?:-[a-z0-9-]+)?|snowflake(?:-[a-z0-9-]+)?)$")
    tokens=set()
    for f in (root/"assets").glob("*.css"):
        for token in re.findall(r"\.([a-zA-Z][a-zA-Z0-9_-]*)",f.read_text(errors="replace")):
            if allow.fullmatch(token): tokens.add(token)
    # Never target descendants or containers without the accessibility guard.
    if tokens:
        css+="\n"+",\n".join("."+t+'[aria-hidden="true"]' for t in sorted(tokens))+" { display: none !important; }\n"
    snippet="""(() => {
  'use strict';
  const id = 'rw-r06c-session-preview';
  if (location.protocol !== 'https:' && location.hostname !== '127.0.0.1' && location.hostname !== 'localhost') {
    console.warn('Preview cancelled: expected HTTPS or loopback'); return;
  }
  if (!document.getElementById('rw-jarvis-visual')) {
    console.warn('Preview cancelled: R06 visual layer not present in this document'); return;
  }
  const existing = document.getElementById(id);
  if (existing) { existing.remove(); console.info('R06-C preview removed'); return; }
  const style = document.createElement('style');
  style.id = id;
  style.textContent = CSS_PAYLOAD;
  document.head.append(style);
  console.info('R06-C preview active in this tab only. Run again to remove, or reload.');
})();""".replace("CSS_PAYLOAD",json.dumps(css))
    base=Path.home()/".rightware/rescue/experience-delivery"
    base.mkdir(parents=True,exist_ok=True)
    out=Path(tempfile.mkdtemp(prefix="r06c-stage-",dir=base))
    (out/"candidate.css").write_text(css)
    (out/"preview-snippet.js").write_text(snippet)
    evidence={"baseline_matches":6,"observed_css_decorative_tokens":sorted(tokens),"active_runtime_writes":0,"browser_preview":"NOT_RUN","scope":"presentation only, aria-hidden decorative elements"}
    (out/"evidence.json").write_text(json.dumps(evidence,indent=2))
    check()
    print("DECORATIVE_CSS_TOKENS:",json.dumps(sorted(tokens)))
    print("ACTIVE_RUNTIME_FILES_UNCHANGED: PASS")
    print("CANDIDATE:",out/"candidate.css")
    print("BROWSER_SNIPPET:",out/"preview-snippet.js")
    print("EVIDENCE:",out/"evidence.json")
    print("STAGED_ONLY: PASS")
if __name__=="__main__": main()
