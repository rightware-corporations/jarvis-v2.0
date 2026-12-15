// Pure local workspace model. No runtime calls or persistent storage.
export function createWorkspace(limit=3){
 if(!Number.isInteger(limit)||limit<1)throw new TypeError('limit');
 const spaces=new Map();
 const space=id=>{if(!spaces.has(id))spaces.set(id,[]);return spaces.get(id)};
 const snapshot=id=>space(id).map(x=>({...x}));
 return Object.freeze({
  open(id,key){const s=space(id);let existing=s.find(x=>x.key===key);
   if(existing){existing.minimized=false; s.splice(s.indexOf(existing),1);s.push(existing);return true}
   if(s.length>=limit)return false;
   s.push({key,minimized:false,expanded:false});return true},
  close(id,key){const s=space(id),i=s.findIndex(x=>x.key===key);if(i>=0)s.splice(i,1);return i>=0},
  toggle(id,key){const x=space(id).find(x=>x.key===key);if(!x)return false;x.minimized=!x.minimized;if(x.minimized)x.expanded=false;return true},
  expand(id,key){const s=space(id),x=s.find(w=>w.key===key);if(!x)return false;const next=!x.expanded;s.forEach(w=>w.expanded=false);x.expanded=next;if(next)x.minimized=false;return true},
  overview(){return [...spaces].filter(([,items])=>items.length).map(([id,items])=>({id,windows:items.map(x=>({...x}))}))},
  move(id,key,delta){const s=space(id),i=s.findIndex(x=>x.key===key);if(i<0||![-1,1].includes(delta)||i+delta<0||i+delta>=s.length)return false;[s[i],s[i+delta]]=[s[i+delta],s[i]];return true},
  snapshot
 });
}
export function formatDraft(title,body){
 if(typeof title!=='string'||typeof body!=='string')throw new TypeError('draft');
 return body.trim()?title+'\n\n'+body.trim():'';
}
