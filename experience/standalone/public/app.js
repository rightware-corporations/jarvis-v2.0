'use strict';
const $=s=>document.querySelector(s);
const environments=[
 {id:'presence',name:'Presença',icon:'◈',description:'O espaço pessoal do Issa.'},
 {id:'workspace',name:'Projectos',icon:'▤',kicker:'SPATIAL INTELLIGENCE',title:'Espaço de trabalho',description:'Organiza pedidos de trabalho, projectos e documentos.',cards:[['▤','Projectos','Organizar, acompanhar e analisar projectos.'],['▧','Documentos','Preparar pedidos de leitura, análise e criação.'],['▦','Planeamento','Estruturar objectivos, etapas e decisões.'],['⌘','Contexto','Reunir instruções para uma sessão de trabalho.']]},
 {id:'intelligence',name:'Investigação',icon:'◎',kicker:'INTELLIGENCE',title:'Explorar e compreender',description:'Prepara investigações e análises para o assistente.',cards:[['◎','Internet','Pesquisa e síntese de fontes.'],['◇','Finanças','Mercados, câmbios e cálculos de risco.'],['≋','Análise','Interpretação de informação e comparação.'],['▧','Relatórios','Organização de conclusões e referências.']]},
 {id:'operations',name:'Operações',icon:'⌘',kicker:'OPERATIONAL INTELLIGENCE',title:'Centro de operações',description:'As operações e autorizações reais continuarão no motor existente.',cards:[['⌘','Tarefas','Estado não ligado; abre o ambiente operacional.'],['◇','Autorizações','As decisões reais são apresentadas pelo runtime.'],['▤','Resultados','Não existem resultados carregados nesta interface.'],['◎','Agentes','Gestão nativa ainda não ligada.']]},
 {id:'memory',name:'Memória',icon:'◉',kicker:'PERSONAL CONTEXT',title:'Conhecimento pessoal',description:'Prepara pedidos para consultar ou organizar informação autorizada.',cards:[['◉','Memória','Consulta de contexto ainda não integrada.'],['▧','Conhecimento','Organizar informação e materiais.']]},
 {id:'applications',name:'Aplicações',icon:'▦',kicker:'APPLICATION HUB',title:'Aplicações e capacidades',description:'As aplicações, skills e ferramentas permanecem no runtime operacional.',cards:[['▦','Aplicações','Acesso através da interface nativa.'],['◎','Ferramentas','Descoberta e execução pelo assistente operacional.']]},
 {id:'system',name:'Sistema',icon:'⚙',kicker:'EXPERIENCE SETTINGS',title:'Preferências da experiência',description:'Configuração visual local; não altera permissões nem fornecedores.',cards:[['≋','Movimento','Utiliza o controlo de movimento da navegação.'],['◈','Identidade','JARVIS — Issa Personal Edition.'],['◇','Integração','Sem sessão de motor nesta interface.'],['⌘','Administração','Os controlos efectivos permanecem na aplicação original.']]}
];
let current='presence',nativeOrigin=null,raf=0;
const drafts=new Map();
const media=matchMedia('(prefers-reduced-motion: reduce)');
let reduced=media.matches;
function node(tag,cls,txt){const e=document.createElement(tag);if(cls)e.className=cls;if(txt!==undefined)e.textContent=txt;return e}
function link(el){if(!el)return;if(nativeOrigin){el.href=nativeOrigin+'/?view=chats';el.hidden=false}else{el.removeAttribute('href');el.hidden=true}}
function links(){link($('#native-top'));link($('#native-context'));link($('.native-work'))}
function icon(t){const x=node('span','nav-icon',t);x.setAttribute('aria-hidden','true');return x}
function navButton(env,quick=false){const b=node('button',quick?'':'rail-button');b.type='button';b.append(icon(env.icon),node('span','',env.name));if(quick)b.append(node('span','arrow','↗'));else{b.dataset.view=env.id;b.setAttribute('aria-current',env.id===current?'page':'false')}b.addEventListener('click',()=>navigate(env.id));return b}
function navigate(id){if(!environments.some(x=>x.id===id))id='presence';if(location.hash==='#'+id)render(id);else location.hash=id}
function saveDraft(id,el){el.value=drafts.get(id)||'';el.addEventListener('input',()=>drafts.set(id,el.value))}
async function copy(el,status){if(!el.value.trim()){status.textContent='Escreve primeiro um pedido.';el.focus();return}try{await navigator.clipboard.writeText(el.value);status.textContent='Pedido copiado. Cola-o no JARVIS operacional.'}catch{el.focus();el.select();status.textContent='Seleccionado. Pressiona Ctrl+C para copiar.'}}
function drawOrb(svg,now=0){
 const t=reduced?0:now/10000;
 for(let i=0;i<24;i++){const k=i/23,pts=[];for(let j=0;j<=96;j++){const a=j/96*Math.PI*2;const r=127*(.78+k*.30)*(1+.13*Math.sin(3*a+k*2.5+t)+.07*Math.cos(5*a-k*2+t*.7));pts.push((j?'L':'M')+(250+Math.cos(a)*r+12*Math.sin(2*a+k)).toFixed(2)+' '+(145+Math.sin(a)*r*.51+14*Math.cos(3*a+k)).toFixed(2))}svg.children[i].setAttribute('d',pts.join(' ')+' Z')}
}
function startOrb(){
 const svg=$('#orb');if(!svg)return;
 for(let i=0;i<24;i++){const p=document.createElementNS('http://www.w3.org/2000/svg','path');p.setAttribute('fill','none');p.setAttribute('stroke','#a5d6c3');p.setAttribute('stroke-width',i%5===0?'1.2':'.65');p.setAttribute('opacity',String(.18+i/23*.5));svg.append(p)}
 drawOrb(svg);let last=0;
 function frame(now){if(document.hidden||reduced||!svg.isConnected){raf=0;return}if(now-last>=33){drawOrb(svg,now);last=now}raf=requestAnimationFrame(frame)}
 if(!reduced&&!document.hidden)raf=requestAnimationFrame(frame)
}
function stopOrb(){if(raf)cancelAnimationFrame(raf);raf=0}
function render(id){
 stopOrb();current=id;
 const env=environments.find(x=>x.id===id)||environments[0];current=env.id;
 const v=$('#view');v.replaceChildren();
 for(const b of document.querySelectorAll('[data-view]'))b.setAttribute('aria-current',b.dataset.view===current?'page':'false');
 $('#context-copy').textContent=env.description;
 if(current==='presence'){
  v.append($('#presence-template').content.cloneNode(true));
  const el=$('#draft');saveDraft('presence',el);
  $('#composer').addEventListener('submit',e=>{e.preventDefault();copy(el,$('#draft-status'))});
  for(const id of ['workspace','intelligence','operations','memory'])$('#quick').append(navButton(environments.find(x=>x.id===id),true));
  startOrb()
 }else{
  v.append($('#environment-template').content.cloneNode(true));
  $('#env-kicker').textContent=env.kicker;$('#env-title').textContent=env.title;$('#env-desc').textContent=env.description;
  for(const [ic,title,desc] of env.cards){const card=node('article','spatial-card');card.append(icon(ic),node('h2','',title),node('p','',desc),node('small','','Integração pendente'));$('#env-cards').append(card)}
  const el=$('#workspace-draft');saveDraft(current,el);$('#copy-work').addEventListener('click',()=>copy(el,$('#work-status')))
 }
 links();
}
function motion(value){reduced=value||media.matches;document.documentElement.dataset.motion=reduced?'off':'on';$('#motion').setAttribute('aria-pressed',String(reduced));stopOrb();const svg=$('#orb');if(svg){svg.replaceChildren();startOrb()}}
for(const env of environments)$('#nav-items').append(navButton(env));
$('#motion').addEventListener('click',()=>motion(!reduced));
media.addEventListener('change',()=>motion(media.matches));
document.addEventListener('visibilitychange',()=>{stopOrb();const svg=$('#orb');if(svg&&!document.hidden){svg.replaceChildren();startOrb()}});
window.addEventListener('hashchange',()=>render(location.hash.slice(1)));
render(location.hash.slice(1)||'presence');motion(reduced);
fetch('/config.json',{credentials:'omit',cache:'no-store'}).then(r=>r.ok?r.json():null).then(c=>{
 if(c?.nativeOrigin){const u=new URL(c.nativeOrigin);if(u.protocol==='https:'&&!u.username&&!u.password&&!u.search&&!u.hash){nativeOrigin=u.origin;links()}}
}).catch(()=>{});
