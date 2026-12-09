/* RIGHTWARE — JARVIS Presence. Isolated renderer; NOT a Dodaios event adapter. */
const STATES = Object.freeze({
  unknown: ['Estado indisponível', '#819198'], idle: ['Repouso', '#a5d6c3'],
  listening: ['A ouvir', '#8be0c0'], processing: ['A processar', '#a9c3d9'],
  speaking: ['A responder', '#e2f4e9'], executing: ['A executar', '#b6d6ec'],
  authorization: ['A aguardar autorização', '#d6ae72'], error: ['Erro', '#f0a0a4'],
  offline: ['Offline', '#819198']
});
const voice = s => s === 'listening' || s === 'speaking';
const animated = s => s === 'processing' || s === 'executing';
export function createPresence(canvas, label, { light = false } = {}) {
  const ctx = canvas.getContext('2d', { alpha: true });
  if (!ctx) throw new Error('Canvas 2D indisponível');
  const media = matchMedia('(prefers-reduced-motion: reduce)');
  let reduced = media.matches, state = 'unknown', level = 0, at = 0, raf = 0;
  let disposed = false, last = 0, start = performance.now();
  const cancel = () => { if (raf) cancelAnimationFrame(raf); raf = 0; };
  function paint(now) {
    const w = canvas.clientWidth, h = canvas.clientHeight;
    if (!w || !h) return;
    const dpr = Math.min(devicePixelRatio || 1, light ? 1 : 1.5);
    const pw = Math.max(1, Math.round(w*dpr)), ph = Math.max(1, Math.round(h*dpr));
    if (canvas.width !== pw) canvas.width = pw;
    if (canvas.height !== ph) canvas.height = ph;
    ctx.setTransform(pw/w, 0, 0, ph/h, 0, 0); ctx.clearRect(0,0,w,h);
    const color = STATES[state][1], r = Math.min(w,h)*0.34;
    const a = voice(state) ? level*Math.max(0,1-Math.max(0,now-at-200)/350) : 0;
    const phase = !reduced && animated(state) ? (now-start)/1800 : 0;
    const cx = w/2, cy = h/2;
    const glow = ctx.createRadialGradient(cx,cy,0,cx,cy,r*1.65);
    glow.addColorStop(0,color+'25'); glow.addColorStop(1,color+'00');
    ctx.fillStyle=glow; ctx.fillRect(0,0,w,h);
    const count = light ? 10 : 24, steps = light ? 72 : 120;
    for (let i=0;i<count;i++) {
      const k=i/(count-1), spread=0.78+k*0.30;
      ctx.beginPath();
      for(let j=0;j<=steps;j++) {
        const t=j/steps*Math.PI*2;
        const wave=1+0.13*Math.sin(3*t+k*2.5+phase)+0.07*Math.cos(5*t-k*2+phase);
        const x=cx+Math.cos(t)*r*spread*wave*(1+a*0.24)+r*0.10*Math.sin(2*t+k);
        const y=cy+Math.sin(t)*r*0.48*spread*wave*(1+a*0.42)+r*0.13*Math.cos(3*t+k);
        if(j===0) ctx.moveTo(x,y); else ctx.lineTo(x,y);
      }
      ctx.closePath(); ctx.strokeStyle=color; ctx.globalAlpha=0.22+k*0.46;
      ctx.lineWidth=i%5===0?1.35:0.65; ctx.stroke();
    }
    ctx.globalAlpha=1;
  }
  function tick(now) {
    raf=0;
    if(disposed || document.hidden) return;
    if(now-last>= (light?1000/30:1000/60)-1) { paint(now); last=now; }
    if((!reduced && animated(state)) || (voice(state)&&level>0&&now-at<550)) raf=requestAnimationFrame(tick);
    else if(voice(state)) paint(now);
  }
  function refresh() {
    cancel(); if(disposed || document.hidden) return;
    paint(performance.now());
    if((!reduced && animated(state)) || (voice(state)&&level>0&&performance.now()-at<550)) raf=requestAnimationFrame(tick);
  }
  function setState(next) {
    state=typeof next==='string' && Object.hasOwn(STATES,next)?next:'unknown';
    level=0; at=0; start=performance.now(); label.textContent=STATES[state][0]; refresh();
  }
  function setLevel(value) {
    if(!voice(state) || typeof value!=='number' || !Number.isFinite(value)) return false;
    level=Math.max(0,Math.min(1,value)); at=performance.now(); refresh(); return true;
  }
  function onMotion() { reduced=media.matches; refresh(); }
  const resize=new ResizeObserver(refresh); resize.observe(canvas);
  media.addEventListener('change',onMotion); document.addEventListener('visibilitychange',refresh);
  setState('unknown');
  return Object.freeze({setState,setLevel,setLight(value){light=Boolean(value);refresh();},destroy(){
    disposed=true;cancel();resize.disconnect();media.removeEventListener('change',onMotion);
    document.removeEventListener('visibilitychange',refresh);ctx.clearRect(0,0,canvas.width,canvas.height);
  }});
}
