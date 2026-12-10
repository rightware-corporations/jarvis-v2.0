import {createCapture} from './voice-capture.mjs';
export function mountVoice(root,orb){
 const $=id=>root.querySelector(id),start=$('#voice-start'),stop=$('#voice-stop'),label=$('#voice-state'),value=$('#voice-value'),meter=$('#voice-meter'),consent=$('#voice-consent');
 const bars=[...root.querySelectorAll('.voice-bar')],status=$('#voice-status');
 const supported=window.isSecureContext&&!!navigator.mediaDevices?.getUserMedia&&!!(window.AudioContext||window.webkitAudioContext);
 let lastDraw=0,smoothed=0,dead=false;
 const words={idle:'Microfone desligado',requesting:'A aguardar autorização',active:'Microfone activo · análise local',denied:'Acesso recusado',unavailable:'Microfone indisponível',ended:'Microfone desligado pelo dispositivo',error:'Não foi possível iniciar ou manter o microfone'};
 function level(raw){
  if(dead)return;
  const now=performance.now();if(raw!==0&&now-lastDraw<80)return;lastDraw=now;
  smoothed=raw===0?0:smoothed*.55+raw*.45;
  const normalized=Math.min(1,smoothed*3.5),percent=Math.round(normalized*100);
  value.textContent=percent+'%';meter.setAttribute('aria-valuenow',String(percent));
  bars.forEach((bar,i)=>bar.classList.toggle('lit',i<Math.ceil(normalized*bars.length)));
  orb?.setLevel(normalized)
 }
 function state(s){
  if(dead)return;
  label.textContent=words[s]||words.error;root.dataset.voiceState=s;
  const busy=s==='requesting'||s==='active';start.disabled=!supported||busy||!consent.checked;
  consent.disabled=busy;stop.disabled=!busy;
  status.textContent=s==='active'?'O sinal é analisado neste dispositivo. Não é gravado nem transmitido.':s==='denied'?'Verifica as permissões do navegador se quiseres tentar novamente.':s==='unavailable'?'Não foi encontrado um dispositivo de entrada.':s==='error'?'O navegador pode não suportar esta configuração de áudio.':s==='ended'?'Para voltar a utilizar o microfone, activa-o novamente.':'';
 }
 const capture=createCapture({
  request:()=>navigator.mediaDevices.getUserMedia({audio:true,video:false}),
  context:()=>new (window.AudioContext||window.webkitAudioContext)(),
  visible:()=>!document.hidden&&root.isConnected,
  onState:state,onLevel:level,schedule:cb=>requestAnimationFrame(cb),cancel:id=>cancelAnimationFrame(id)
 });
 const visibility=()=>{if(document.hidden)capture.stop()};
 const leave=()=>capture.stop();
 consent.addEventListener('change',()=>state(capture.state()));
 start.addEventListener('click',()=>{if(consent.checked&&supported)void capture.start()});
 stop.addEventListener('click',()=>capture.stop());
 document.addEventListener('visibilitychange',visibility);window.addEventListener('pagehide',leave);
 state('idle');level(0);
 if(!supported){label.textContent='Microfone não suportado neste contexto';status.textContent='É necessário um navegador compatível e um endereço HTTPS ou localhost.'}
 return Object.freeze({destroy(){capture.destroy();dead=true;document.removeEventListener('visibilitychange',visibility);window.removeEventListener('pagehide',leave)}})
}
