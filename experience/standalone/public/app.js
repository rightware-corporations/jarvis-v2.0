import {createWorkspace,formatDraft} from './workspace-model.mjs';
import {mountPresence} from './presence-engine.mjs';
import {createIcon} from './icons.mjs';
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
let current='presence',nativeOrigin=null,presenceController=null,focusMode=false;
const drafts=new Map();
const windows=createWorkspace(3);
const windowDrafts=new Map();
let manualReduced=false;
const media=matchMedia('(prefers-reduced-motion: reduce)');
let reduced=media.matches;
function node(tag,cls,txt){const e=document.createElement(tag);if(cls)e.className=cls;if(txt!==undefined)e.textContent=txt;return e}
function link(el){if(!el)return;if(nativeOrigin){el.href=nativeOrigin+'/?view=chats';el.hidden=false}else{el.removeAttribute('href');el.hidden=true}}
function links(){link($('#native-top'));link($('#native-context'));link($('.native-work'))}
const icon=createIcon;
function navButton(env,quick=false){const b=node('button',quick?'':'rail-button');b.type='button';b.append(icon(env.icon),node('span','',env.name));if(quick)b.append(node('span','arrow','↗'));else{b.dataset.view=env.id;b.setAttribute('aria-current',env.id===current?'page':'false')}b.addEventListener('click',()=>navigate(env.id));return b}
function navigate(id){if(!environments.some(x=>x.id===id))id='presence';if(location.hash==='#'+id)render(id);else location.hash=id}
function saveDraft(id,el){el.value=drafts.get(id)||'';el.addEventListener('input',()=>drafts.set(id,el.value))}
async function copy(el,status){if(!el.value.trim()){status.textContent='Escreve primeiro um pedido.';el.focus();return}try{await navigator.clipboard.writeText(el.value);status.textContent='Pedido copiado. Cola-o no JARVIS operacional.'}catch{el.focus();el.select();status.textContent='Seleccionado. Pressiona Ctrl+C para copiar.'}}
function startOrb(){const svg=$('#orb');if(!svg)return;presenceController=mountPresence(svg,{reduced,compact:matchMedia('(max-width:600px)').matches})}
function stopOrb(){presenceController?.destroy();presenceController=null}
function render(id){
 stopOrb();current=id;
 const env=environments.find(x=>x.id===id)||environments[0];current=env.id;document.documentElement.dataset.environment=current;
 const v=$('#view');v.replaceChildren();v.classList.remove('view-enter');void v.offsetWidth;v.classList.add('view-enter');
 for(const b of document.querySelectorAll('[data-view]'))b.setAttribute('aria-current',b.dataset.view===current?'page':'false');
 $('#context-copy').textContent=env.description;
 if(current==='presence'){
  v.append($('#presence-template').content.cloneNode(true));
  const el=$('#draft');saveDraft('presence',el);const counter=()=>{$('#draft-count').textContent=el.value.length+'/4000'};el.addEventListener('input',counter);counter();
  $('#composer').addEventListener('submit',e=>{e.preventDefault();copy(el,$('#draft-status'))});
  for(const id of ['workspace','intelligence','operations','memory'])$('#quick').append(navButton(environments.find(x=>x.id===id),true));
  startOrb()
 }else{
  v.append($('#environment-template').content.cloneNode(true));
  $('#env-kicker').textContent=env.kicker;$('#env-title').textContent=env.title;$('#env-desc').textContent=env.description;
  for(const [key,[ic,title,desc]] of env.cards.entries()){
   const card=node('article','spatial-card');
   card.append(icon(ic),node('h2','',title),node('p','',desc));
   const bottom=node('div','card-bottom');bottom.append(node('small','','Preparação local'));
   const open=node('button','utility','Abrir ↗');open.type='button';open.setAttribute('aria-label','Abrir '+title);
   open.addEventListener('click',()=>{const ok=windows.open(env.id,key);renderWindows(env);$('#window-status').textContent=ok?'':'Fecha uma janela antes de abrir outra.'});
   bottom.append(open);card.append(bottom);$('#env-cards').append(card)
  }
  const el=$('#workspace-draft');saveDraft(current,el);$('#copy-work').addEventListener('click',()=>copy(el,$('#work-status')));
  renderWindows(env)
 }
 links();
}
function renderWindows(env){
 const list=$('#window-list');if(!list)return;
 const focused=document.activeElement?.getAttribute('data-window-action');
 list.replaceChildren();const state=windows.snapshot(env.id);
 $('#window-count').textContent=state.length+'/3 janelas locais';
 if(!state.length){list.append(node('p','empty-windows','Abre um módulo acima para preparar um pedido contextual.'));return}
 for(const w of state){
  const [ic,title,desc]=env.cards[w.key],key=env.id+':'+w.key;
  const panel=node('article','local-window');panel.dataset.window=String(w.key);if(w.expanded)panel.classList.add('expanded-window');
  const head=node('header','window-head');
  const name=node('div','window-name');name.append(icon(ic),node('strong','',title));
  const controls=node('div','window-controls');
  const toggle=node('button','utility',w.minimized?'+':'−');toggle.type='button';toggle.dataset.windowAction=key+':toggle';toggle.setAttribute('aria-label',(w.minimized?'Expandir ':'Minimizar ')+title);toggle.setAttribute('aria-expanded',String(!w.minimized));
  toggle.addEventListener('click',()=>{windows.toggle(env.id,w.key);renderWindows(env)});
  const close=node('button','utility','×');close.type='button';close.dataset.windowAction=key+':close';close.setAttribute('aria-label','Fechar '+title);close.addEventListener('click',()=>{windows.close(env.id,w.key);renderWindows(env);$('#window-status').textContent=title+' fechado. Rascunho mantido nesta sessão.'});
  const expand=node('button','utility window-expand');expand.type='button';expand.append(icon('expand'));expand.setAttribute('aria-label',(w.expanded?'Restaurar ':'Expandir janela ')+title);expand.setAttribute('aria-pressed',String(w.expanded));expand.dataset.windowAction=key+':expand';expand.addEventListener('click',()=>{windows.expand(env.id,w.key);renderWindows(env)});
  controls.append(toggle,expand,close);head.append(name,controls);panel.append(head);
  if(!w.minimized){
   const content=node('div','window-content');content.append(node('p','',desc),node('small','window-tag','SEM DADOS DO MOTOR · RASCUNHO LOCAL'));
   const label=node('label','sr-only','Instruções para '+title);const area=node('textarea');area.id='local-'+env.id+'-'+w.key;label.htmlFor=area.id;area.rows=3;area.maxLength=4000;area.placeholder='O que pretendes fazer?';area.value=windowDrafts.get(key)||'';
   area.addEventListener('input',()=>windowDrafts.set(key,area.value));
   const action=node('button','primary','Adicionar ao pedido');action.type='button';action.addEventListener('click',()=>{
    const v=formatDraft(title,area.value);if(!v){$('#window-status').textContent='Escreve primeiro uma instrução.';area.focus();return}
    const target=$('#workspace-draft'),next=[target.value.trim(),v].filter(Boolean).join('\n\n');
    if(next.length>4000){$('#window-status').textContent='O pedido excede 4000 caracteres.';return}
    target.value=next;drafts.set(env.id,next);$('#window-status').textContent='Pedido contextual adicionado. Ainda não enviado ao motor.';target.focus()
   });
   content.append(label,area,action);panel.append(content)
  }
  list.append(panel)
 }
 if(focused){const restore=[...list.querySelectorAll('[data-window-action]')].find(x=>x.dataset.windowAction===focused);restore?.focus()}
}
const command=$('#command-dialog');
function filterCommands(){
 const q=$('#command-filter').value.trim().toLocaleLowerCase('pt-PT');
 const box=$('#command-items');box.replaceChildren();
 for(const env of environments.filter(e=>(e.name+' '+(e.title||'')).toLocaleLowerCase('pt-PT').includes(q))){
  const b=node('button','command-item');b.type='button';b.append(icon(env.icon),node('span','',env.name),node('span','arrow','↗'));b.addEventListener('click',()=>{command.close();navigate(env.id)});box.append(b)
 }
 if(!box.childElementCount)box.append(node('p','empty-windows','Nenhum ambiente encontrado.'))
}
$('#command-open').addEventListener('click',()=>{if(command.open)return;$('#command-filter').value='';filterCommands();command.showModal();$('#command-filter').focus()});
$('#command-close').addEventListener('click',()=>command.close());
$('#command-filter').addEventListener('input',filterCommands);
document.addEventListener('keydown',e=>{if((e.ctrlKey||e.metaKey)&&e.key.toLowerCase()==='k'&&!command.open){e.preventDefault();$('#command-open').click()}});
function motion(value){manualReduced=value;reduced=manualReduced||media.matches;document.documentElement.dataset.motion=reduced?'off':'on';$('#motion').setAttribute('aria-pressed',String(reduced));presenceController?.setReduced(reduced)}
function setFocus(value){focusMode=Boolean(value);document.documentElement.dataset.focus=focusMode?'on':'off';$('#focus-mode').setAttribute('aria-pressed',String(focusMode));$('#focus-mode span:last-child').textContent=focusMode?'Restaurar':'Concentrar'}
$('#focus-mode .focus-icon').replaceChildren(icon('focus'));
$('#focus-mode').addEventListener('click',()=>setFocus(!focusMode));
for(const env of environments)$('#nav-items').append(navButton(env));
$('#motion').addEventListener('click',()=>motion(!manualReduced));
media.addEventListener('change',()=>motion(manualReduced));

window.addEventListener('hashchange',()=>render(location.hash.slice(1)));
render(location.hash.slice(1)||'presence');motion(false);
fetch('/config.json',{credentials:'omit',cache:'no-store'}).then(r=>r.ok?r.json():null).then(c=>{
 if(c?.nativeOrigin){const u=new URL(c.nativeOrigin);if(u.protocol==='https:'&&!u.username&&!u.password&&!u.search&&!u.hash){nativeOrigin=u.origin;links()}}
}).catch(()=>{});
