import {geometry} from './presence-geometry.mjs';
const NS='http://www.w3.org/2000/svg';
const clamp=n=>Math.max(-1,Math.min(1,n));
export function mountPresence(svg,{reduced=false,compact=false}={}){
 const count=compact?14:26,paths=[];
 let frame=0,last=0,phase=0,disposed=false,targetX=0,targetY=0,x=0,y=0,signal=0;
 const scene=svg.closest('.orb-wrap')||svg;
 svg.replaceChildren();
 for(let i=0;i<count;i++){
  const p=document.createElementNS(NS,'path');
  p.setAttribute('fill','none');p.setAttribute('stroke',i%7===0?'#d4eee3':'#a5d6c3');
  p.setAttribute('stroke-width',i%6===0?'1.25':'.65');
  p.setAttribute('opacity',String(.18+i/(count-1)*.53));
  paths.push(p);svg.append(p)
 }
 function paint(){
  paths.forEach((p,i)=>{p.setAttribute('d',geometry(i,count,phase,x,y));p.setAttribute('opacity',String(Math.min(1,.18+i/(count-1)*.53+signal*.25)))})
 }
 function tick(now){
  frame=0;if(disposed||reduced||document.hidden||!svg.isConnected)return;
  if(!last||now-last>=33){
   const delta=last?Math.min(65,now-last):0;last=now;phase+=delta*(.00026+signal*.00038);
   x+=(targetX-x)*.12;y+=(targetY-y)*.12;paint()
  }
  frame=requestAnimationFrame(tick)
 }
 function stop(){if(frame)cancelAnimationFrame(frame);frame=0;last=0}
 function start(){if(!frame&&!disposed&&!reduced&&!document.hidden)frame=requestAnimationFrame(tick)}
 function pointer(e){
  if(reduced||!e.isPrimary)return;
  const r=scene.getBoundingClientRect();if(!r.width||!r.height)return;
  targetX=clamp((e.clientX-r.left-r.width/2)/(r.width/2));
  targetY=clamp((e.clientY-r.top-r.height/2)/(r.height/2))
 }
 function reset(){targetX=targetY=0}
 function visibility(){stop();start()}
 scene.addEventListener('pointermove',pointer);scene.addEventListener('pointerdown',pointer);
 scene.addEventListener('pointerleave',reset);scene.addEventListener('pointerup',reset);scene.addEventListener('pointercancel',reset);
 document.addEventListener('visibilitychange',visibility);
 paint();start();
 return Object.freeze({
  setLevel(value){signal=Number.isFinite(value)?Math.max(0,Math.min(1,value)):0;if(reduced)paint()},
  setReduced(value){reduced=Boolean(value);stop();if(reduced){x=y=targetX=targetY=0;phase=0;paint()}else start()},
  destroy(){disposed=true;stop();for(const event of ['pointermove','pointerdown'])scene.removeEventListener(event,pointer);for(const event of ['pointerleave','pointerup','pointercancel'])scene.removeEventListener(event,reset);document.removeEventListener('visibilitychange',visibility)}
 })
}
