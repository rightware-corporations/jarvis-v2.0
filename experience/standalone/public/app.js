import {createWorkspace,formatDraft} from './workspace-model.mjs';
import {mountPresence} from './presence-engine.mjs';
import {createIcon} from './icons.mjs';
import {createConversations,splitMessage} from './conversation-model.mjs';
import {createMissionPlanner} from './mission-model.mjs';
import {mountVoice} from './voice-ui.mjs';
'use strict';
const $=s=>document.querySelector(s);
const environments=[
 {id:'presence',name:'Presença',icon:'◈',description:'O espaço pessoal do Issa.'},
 {id:'conversation',name:'Conversar',icon:'chat',description:'Diálogo e preparação de pedidos, nesta sessão local.'},
 {id:'voice',name:'Voz',icon:'mic',description:'Presença reactiva ao sinal local do microfone, mediante autorização.'},
 {id:'workspace',name:'Projectos',icon:'▤',kicker:'SPATIAL INTELLIGENCE',title:'Espaço de trabalho',description:'Organiza pedidos de trabalho, projectos e documentos.',cards:[['▤','Projectos','Organizar, acompanhar e analisar projectos.'],['▧','Documentos','Preparar pedidos de leitura, análise e criação.'],['▦','Planeamento','Estruturar objectivos, etapas e decisões.'],['⌘','Contexto','Reunir instruções para uma sessão de trabalho.']]},
 {id:'intelligence',name:'Investigação',icon:'◎',kicker:'INTELLIGENCE',title:'Explorar e compreender',description:'Prepara investigações e análises para o assistente.',cards:[['◎','Internet','Pesquisa e síntese de fontes.'],['◇','Finanças','Mercados, câmbios e cálculos de risco.'],['≋','Análise','Interpretação de informação e comparação.'],['▧','Relatórios','Organização de conclusões e referências.']]},
 {id:'operations',name:'Operações',icon:'⌘',kicker:'OPERATIONAL INTELLIGENCE',title:'Centro de operações',description:'As operações e autorizações reais continuarão no motor existente.',cards:[['⌘','Tarefas','Estado não ligado; abre o ambiente operacional.'],['◇','Autorizações','As decisões reais são apresentadas pelo runtime.'],['▤','Resultados','Não existem resultados carregados nesta interface.'],['◎','Agentes','Gestão nativa ainda não ligada.']]},
 {id:'memory',name:'Memória',icon:'◉',kicker:'PERSONAL CONTEXT',title:'Conhecimento pessoal',description:'Prepara pedidos para consultar ou organizar informação autorizada.',cards:[['◉','Memória','Consulta de contexto ainda não integrada.'],['▧','Conhecimento','Organizar informação e materiais.']]},
 {id:'applications',name:'Aplicações',icon:'▦',kicker:'APPLICATION HUB',title:'Aplicações e capacidades',description:'As aplicações, skills e ferramentas permanecem no runtime operacional.',cards:[['▦','Aplicações','Acesso através da interface nativa.'],['◎','Ferramentas','Descoberta e execução pelo assistente operacional.']]},
 {id:'system',name:'Sistema',icon:'⚙',kicker:'EXPERIENCE SETTINGS',title:'Preferências da experiência',description:'Configuração visual local; não altera permissões nem fornecedores.',cards:[['≋','Movimento','Utiliza o controlo de movimento da navegação.'],['◈','Identidade','JARVIS — Issa Personal Edition.'],['◇','Integração','Sem sessão de motor nesta interface.'],['⌘','Administração','Os controlos efectivos permanecem na aplicação original.']]}
];
let rendered=false;
let current='presence',nativeOrigin=null,presenceController=null,voiceController=null,focusMode=false;
const drafts=new Map();
const conversations=createConversations();
const missions=createMissionPlanner();
const windows=createWorkspace(3);
const windowDrafts=new Map();
let manualReduced=false;
const media=matchMedia('(prefers-reduced-motion: reduce)');
let reduced=media.matches;
function node(tag,cls,txt){const e=document.createElement(tag);if(cls)e.className=cls;if(txt!==undefined)e.textContent=txt;return e}
function link(el){if(!el)return;if(nativeOrigin){el.href=nativeOrigin+'/?view=chats';el.hidden=false}else{el.removeAttribute('href');el.hidden=true}}
function links(){link($('#native-top'));link($('#native-context'));link($('.native-work'));link($('#native-chat'))}
const icon=createIcon;
function navButton(env,quick=false){const b=node('button',quick?'':'rail-button');b.type='button';b.append(icon(env.icon),node('span','',env.name));if(quick)b.append(node('span','arrow','↗'));else{b.dataset.view=env.id;b.setAttribute('aria-current',env.id===current?'page':'false')}b.addEventListener('click',()=>navigate(env.id));return b}
function navigate(id){if(!environments.some(x=>x.id===id))id='presence';if(location.hash==='#'+id)render(id);else location.hash=id}
function saveDraft(id,el){el.value=drafts.get(id)||'';el.addEventListener('input',()=>drafts.set(id,el.value))}
async function copy(el,status){if(!el.value.trim()){status.textContent='Escreve primeiro um pedido.';el.focus();return}try{await navigator.clipboard.writeText(el.value);status.textContent='Pedido copiado. Cola-o no JARVIS operacional.'}catch{el.focus();el.select();status.textContent='Seleccionado. Pressiona Ctrl+C para copiar.'}}
function startOrb(){const svg=$('#orb');if(!svg)return;presenceController=mountPresence(svg,{reduced,compact:matchMedia('(max-width:600px)').matches})}
function stopOrb(){presenceController?.destroy();presenceController=null}
function render(id){
 const previous=current;
 voiceController?.destroy();voiceController=null;stopOrb();current=id;
 const env=environments.find(x=>x.id===id)||environments[0];current=env.id;document.documentElement.dataset.environment=current;
 const v=$('#view');v.replaceChildren();v.classList.remove('view-enter');
 const from=environments.findIndex(x=>x.id===previous),to=environments.findIndex(x=>x.id===current);
 v.dataset.direction=rendered&&to<from?'back':'forward';rendered=true;
 void v.offsetWidth;v.classList.add('view-enter');
 for(const b of document.querySelectorAll('[data-view]'))b.setAttribute('aria-current',b.dataset.view===current?'page':'false');
 $('#context-copy').textContent=env.description;
 $('#scene-name').textContent=env.name;
 $('#scene-index').textContent=String(environments.indexOf(env)+1).padStart(2,'0')+' / '+String(environments.length).padStart(2,'0');
 if(current==='presence'){
  v.append($('#presence-template').content.cloneNode(true));
  const el=$('#draft');saveDraft('presence',el);const counter=()=>{$('#draft-count').textContent=el.value.length+'/4000'};el.addEventListener('input',counter);counter();
  $('#composer').addEventListener('submit',e=>{
   e.preventDefault();const incoming=el.value.trim();
   if(incoming){const existing=conversations.current().draft;const next=[existing.trim(),incoming].filter(Boolean).join('\n\n');if(!conversations.setDraft(next)){$('#draft-status').textContent='O rascunho da conversa excede 4000 caracteres.';return}drafts.set('presence','')}
   navigate('conversation')
  });
  for(const id of ['conversation','voice','workspace','operations'])$('#quick').append(navButton(environments.find(x=>x.id===id),true));
  startOrb()
 }else if(current==='voice'){
  v.append($('#voice-template').content.cloneNode(true));for(let i=0;i<30;i++)$('#voice-meter').append(node('span','voice-bar'));
  $('#voice-back').addEventListener('click',()=>navigate('conversation'));startOrb();voiceController=mountVoice($('#voice-space'),presenceController);
 }else if(current==='operations'){
  v.append($('#operations-template').content.cloneNode(true));mountOperations();
 }else if(current==='conversation'){
  v.append($('#conversation-template').content.cloneNode(true));mountConversation();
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
  $('#send-work').addEventListener('click',()=>{const next=[conversations.current().draft.trim(),el.value.trim()].filter(Boolean).join('\n\n');if(!el.value.trim()||!conversations.setDraft(next)){$('#work-status').textContent='Escreve um pedido válido dentro do limite de 4000 caracteres.';return}drafts.set(env.id,'');navigate('conversation')});
  renderWindows(env)
 }
 links();
}
function mountOperations(){
 const surfaces=$('#operation-surfaces');
 for(const [ic,title,desc] of [['⌘','Tarefas','Sem dados de execução'],['◇','Autorizações','Nenhuma autorização concedida aqui'],['◎','Agentes','Sem ligação aos agentes'],['▤','Evidências','Sem resultados verificados']]){
 const card=node('article','spatial-card');card.append(icon(ic),node('h2','',title),node('p','',desc));surfaces.append(card);
 }
 const status=$('#mission-status');
 function refresh(){
 const list=$('#mission-list');list.replaceChildren();const items=missions.list();$('#mission-count').textContent=items.length+'/20 planos';
 if(!items.length)list.append(node('p','empty-windows','Ainda não existem planos locais.'));
 for(const m of items){const panel=node('article','local-window');const content=node('div','window-content');content.append(node('small','window-tag','PLANO LOCAL · NÃO EXECUTADO'),node('h2','',m.title),node('p','mission-text',m.objective));if(m.steps)content.append(node('p','mission-text',m.steps));
 const stages=node('p','mission-stages','Planeamento local → Autorização pendente no motor → Execução não iniciada → Verificação não realizada');content.append(stages);
 const actions=node('div','actions');const copyButton=node('button','utility','Copiar plano');copyButton.type='button';copyButton.addEventListener('click',()=>copyText(missions.draft(m.id),status));
 const send=node('button','primary','Preparar na conversa');send.type='button';send.addEventListener('click',()=>{const next=[conversations.current().draft.trim(),missions.draft(m.id)].filter(Boolean).join('\n\n');if(!conversations.setDraft(next)){status.textContent='O rascunho excede 4000 caracteres.';return}navigate('conversation')});
 const del=node('button','utility','Eliminar plano');del.type='button';del.addEventListener('click',()=>{if(window.confirm('Eliminar este plano local?')){missions.remove(m.id);refresh();status.textContent='Plano eliminado.'}});actions.append(copyButton,send,del);content.append(actions);panel.append(content);list.append(panel)}
 }
 $('#mission-form').addEventListener('submit',e=>{e.preventDefault();if(!missions.add($('#mission-title').value,$('#mission-objective').value,$('#mission-steps').value)){status.textContent='Preenche os campos ou elimina um plano para respeitar o limite.';return}e.target.reset();refresh();status.textContent='Plano guardado apenas nesta sessão.'});refresh();
}

function renderThreads(){
 const list=$('#thread-list');list.replaceChildren();const active=conversations.current().id;
 for(const t of conversations.list()){
  const item=node('div','thread-row');const b=node('button','thread-button',t.title);b.type='button';b.setAttribute('aria-current',t.id===active?'page':'false');
  b.addEventListener('click',()=>{conversations.select(t.id);refreshConversation()});
  const del=node('button','utility thread-delete','×');del.type='button';del.setAttribute('aria-label','Apagar '+t.title);
  del.addEventListener('click',()=>{if(!window.confirm('Apagar esta conversa local?'))return;conversations.remove(t.id);refreshConversation()});item.append(b,del);list.append(item)
 }
}
function attachmentSize(size){return size<1024?size+' B':size<1048576?(size/1024).toFixed(1)+' KB':(size/1048576).toFixed(1)+' MB'}
function renderAttachments(){
 const list=$('#attachment-list');list.replaceChildren();
 conversations.current().files.forEach((f,i)=>{
  const chip=node('span','attachment-chip');chip.append(icon('▧'),node('span','attachment-name',f.name),node('small','',attachmentSize(f.size)));
  const b=node('button','chip-remove','×');b.type='button';b.setAttribute('aria-label','Remover '+f.name);b.addEventListener('click',()=>{conversations.detach(i);renderAttachments()});chip.append(b);list.append(chip)
 })
}
async function copyText(value,status){try{await navigator.clipboard.writeText(value);status.textContent='Texto copiado.'}catch{status.textContent='Não foi possível copiar automaticamente. Selecciona o texto manualmente.'}}
function renderMessages(){
 const list=$('#message-list');list.replaceChildren();const t=conversations.current();
 if(!t.messages.length){const empty=node('div','chat-empty');empty.append(node('img'),node('h2','','O diálogo começa aqui.'),node('p','','Guarda pedidos localmente e importa respostas do JARVIS operacional, se necessário.'));empty.firstChild.src='/favicon.svg';empty.firstChild.alt='';list.append(empty);return}
 for(const m of t.messages){
  const imported=m.kind==='imported',article=node('article','message '+(imported?'message-imported':'message-request'));
  const head=node('header','message-head');head.append(node('span','message-avatar',imported?'J':'I'),node('strong','',imported?'Resposta importada':'Issa'),node('small','message-label',imported?'COLADA MANUALMENTE':'PEDIDO LOCAL'));
  article.append(head);
  for(const part of splitMessage(m.body)){
   if(part.kind==='code'){
    const block=node('div','code-surface'),bar=node('div','code-head');bar.append(node('span','',part.language||'Código'));
    const b=node('button','utility','Copiar');b.type='button';b.addEventListener('click',()=>copyText(part.text,$('#chat-status')));bar.append(b);
    const pre=node('pre');pre.append(node('code','',part.text));block.append(bar,pre);article.append(block)
   }else article.append(node('div','message-text',part.text))
  }
  if(m.files.length){const files=node('div','message-files');for(const f of m.files)files.append(node('span','attachment-chip',f.name+' · '+attachmentSize(f.size)));article.append(files)}
  const foot=node('div','message-actions');const copyButton=node('button','utility','Copiar texto');copyButton.type='button';copyButton.addEventListener('click',()=>copyText(m.body,$('#chat-status')));foot.append(copyButton);article.append(foot);list.append(article)
 }
}
function refreshConversation(){
 const t=conversations.current();$('#conversation-title').textContent=t.title;
 const el=$('#chat-draft');el.value=t.draft;$('#chat-count').textContent=el.value.length+'/4000';$('#chat-status').textContent='';
 $('#import-open').disabled=!t.messages.some(m=>m.kind==='request');
 renderThreads();renderMessages();renderAttachments()
}
function mountConversation(){
 const el=$('#chat-draft'),status=$('#chat-status'),file=$('#chat-file');
 el.addEventListener('input',()=>{conversations.setDraft(el.value);$('#chat-count').textContent=el.value.length+'/4000'});
 $('#chat-new').addEventListener('click',()=>{if(!conversations.create()){status.textContent='Limite de 20 conversas locais.';return}refreshConversation();el.focus()});
 file.addEventListener('change',()=>{let added=0,rejected=0;for(const f of file.files){if(conversations.attach({name:f.name,size:f.size}))added++;else rejected++}file.value='';renderAttachments();status.textContent=added+' referência(s) local(is) adicionada(s).'+(rejected?' '+rejected+' rejeitada(s): limite, tamanho ou duplicação.':'')});
 $('#chat-voice').addEventListener('click',()=>navigate('voice'));
 $('#chat-copy').addEventListener('click',()=>copy(el,status));
 $('#chat-form').addEventListener('submit',e=>{e.preventDefault();if(!conversations.addRequest()){status.textContent='Escreve um pedido ou cria outra conversa se atingiste o limite.';return}refreshConversation();status.textContent='Pedido guardado localmente. Não foi enviado ao motor.';el.focus()});
 $('#import-open').addEventListener('click',()=>{const d=$('#import-dialog');if(d.open)return;$('#import-text').value='';$('#import-status').textContent='';d.showModal();$('#import-text').focus()});
 refreshConversation()
}
$('#import-close').addEventListener('click',()=>$('#import-dialog').close());
$('#import-save').addEventListener('click',()=>{if(current!=='conversation'){$('#import-dialog').close();return}if(!conversations.importReply($('#import-text').value)){$('#import-status').textContent='Resposta vazia, demasiado longa ou limite de mensagens atingido.';return}$('#import-dialog').close();refreshConversation();$('#chat-status').textContent='Resposta importada manualmente.'});
window.addEventListener('hashchange',()=>{if($('#import-dialog').open)$('#import-dialog').close()});
function renderWindows(env){
 const list=$('#window-list');if(!list)return;
 const focused=document.activeElement?.getAttribute('data-window-action');
 list.replaceChildren();const state=windows.snapshot(env.id);
 $('#window-count').textContent=state.length+'/3 janelas locais';
 renderWorkspaceOverview();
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
  const earlier=node('button','utility','↑'),later=node('button','utility','↓');for(const [button,delta,label] of [[earlier,-1,'Mover para cima'],[later,1,'Mover para baixo']]){button.type='button';button.dataset.windowAction=key+':move'+delta;button.setAttribute('aria-label',label+' '+title);button.disabled=state.indexOf(w)+delta<0||state.indexOf(w)+delta>=state.length;button.addEventListener('click',()=>{windows.move(env.id,w.key,delta);renderWindows(env)})}
  controls.append(earlier,later,toggle,expand,close);head.append(name,controls);panel.append(head);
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
function renderWorkspaceOverview(){
 const target=$('#workspace-overview');if(!target)return;target.replaceChildren();
 for(const group of windows.overview()){const env=environments.find(e=>e.id===group.id);if(!env)continue;const b=node('button','utility',env.name+' · '+group.windows.length);b.type='button';b.setAttribute('aria-current',env.id===current?'page':'false');b.addEventListener('click',()=>navigate(env.id));target.append(b)}
 if(!target.childElementCount)target.append(node('span','window-tag','Sem janelas abertas nesta sessão.'));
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
function motion(value){manualReduced=value;reduced=manualReduced||media.matches;document.documentElement.dataset.motion=reduced?'off':'on';$('#motion').setAttribute('aria-pressed',String(reduced));$('#motion-mobile').setAttribute('aria-pressed',String(reduced));presenceController?.setReduced(reduced)}
function setFocus(value){focusMode=Boolean(value);document.documentElement.dataset.focus=focusMode?'on':'off';$('#focus-mode').setAttribute('aria-pressed',String(focusMode));$('#focus-mode span:last-child').textContent=focusMode?'Restaurar':'Concentrar'}
$('#focus-mode .focus-icon').replaceChildren(icon('focus'));
$('#focus-mode').addEventListener('click',()=>setFocus(!focusMode));
for(const env of environments)$('#nav-items').append(navButton(env));
$('#motion').addEventListener('click',()=>motion(!manualReduced));
$('#motion-mobile').addEventListener('click',()=>motion(!manualReduced));
media.addEventListener('change',()=>motion(manualReduced));

window.addEventListener('hashchange',()=>render(location.hash.slice(1)));
render(location.hash.slice(1)||'presence');motion(false);
fetch('/config.json',{credentials:'omit',cache:'no-store'}).then(r=>r.ok?r.json():null).then(c=>{
 if(c?.nativeOrigin){const u=new URL(c.nativeOrigin);if(u.protocol==='https:'&&!u.username&&!u.password&&!u.search&&!u.hash){nativeOrigin=u.origin;links()}}
}).catch(()=>{});
