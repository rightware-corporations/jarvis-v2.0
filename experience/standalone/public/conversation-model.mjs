/* Session-only local conversation model. No files read or transmitted. */
export function createConversations(){
 const threads=new Map();let seq=0,active=null;
 const get=()=>threads.get(active);
 const snapshot=()=>Array.from(threads.values(),t=>({id:t.id,title:t.title,count:t.messages.length}));
 function open(){if(threads.size>=20)return false;const id=String(++seq);threads.set(id,{id,title:'Nova conversa',draft:'',files:[],messages:[]});active=id;return true}
 open();
 return Object.freeze({
  list:snapshot,
  current(){const t=get();return {id:t.id,title:t.title,draft:t.draft,files:t.files.map(f=>({...f})),messages:t.messages.map(m=>({...m,files:m.files.map(f=>({...f}))}))}},
  create:open,
  select(id){if(!threads.has(id))return false;active=id;return true},
  setDraft(value){if(typeof value!=='string'||value.length>4000)return false;get().draft=value;return true},
  attach(file){const t=get();if(!file||typeof file.name!=='string'||!file.name.trim()||file.name.length>255||!Number.isSafeInteger(file.size)||file.size<0||file.size>20*1024*1024||t.files.length>=5)return false;if(t.files.some(f=>f.name===file.name&&f.size===file.size))return false;t.files.push({name:file.name,size:file.size});return true},
  detach(index){const t=get();if(!Number.isInteger(index)||index<0||index>=t.files.length)return false;t.files.splice(index,1);return true},
  addRequest(){const t=get(),body=t.draft.trim();if(!body||t.messages.length>=100)return false;if(!t.messages.length)t.title=body.replace(/\s+/g,' ').slice(0,48);t.messages.push({kind:'request',body,files:t.files.map(f=>({...f}))});t.draft='';t.files=[];return true},
  importReply(value){const t=get();if(typeof value!=='string'||!value.trim()||value.length>12000||!t.messages.some(m=>m.kind==='request')||t.messages.length>=100)return false;t.messages.push({kind:'imported',body:value.trim(),files:[]});return true},
  remove(id){if(!threads.has(id))return false;threads.delete(id);if(active===id){active=threads.keys().next().value??null;if(active===null)open()}return true}
 })
}
export function splitMessage(text){
 const lines=String(text).split(/\r?\n/),out=[];let code=false,buf=[],lang='';
 const flush=()=>{if(buf.length)out.push({kind:code?'code':'text',text:buf.join('\n'),language:code?lang:''});buf=[]};
 for(const line of lines){if(!code&&/^```[a-zA-Z0-9_+.-]*\s*$/.test(line)){flush();code=true;lang=line.slice(3).trim()}else if(code&&/^```\s*$/.test(line)){flush();code=false;lang=''}else buf.push(line)}
 flush();return out
}
