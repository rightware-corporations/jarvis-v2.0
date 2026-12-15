import http from 'node:http';
import {readFile} from 'node:fs/promises';
import {fileURLToPath} from 'node:url';

const port=Number(process.env.PORT ?? 5173);
if(!Number.isInteger(port)||port<0||port>65535||port===47821)throw new Error('Invalid development port');
const files=new Map([
  ['/', ['index.html','text/html; charset=utf-8']],
  ['/index.html',['index.html','text/html; charset=utf-8']],
  ['/styles.css',['styles.css','text/css; charset=utf-8']],
  ['/app.js',['app.js','text/javascript; charset=utf-8']],
  ['/workspace-model.mjs',['workspace-model.mjs','text/javascript; charset=utf-8']],
  ['/presence-engine.mjs',['presence-engine.mjs','text/javascript; charset=utf-8']],
  ['/presence-geometry.mjs',['presence-geometry.mjs','text/javascript; charset=utf-8']],
  ['/icons.mjs',['icons.mjs','text/javascript; charset=utf-8']],
  ['/conversation-model.mjs',['conversation-model.mjs','text/javascript; charset=utf-8']],
  ['/voice-capture.mjs',['voice-capture.mjs','text/javascript; charset=utf-8']],
  ['/mission-model.mjs',['mission-model.mjs','text/javascript; charset=utf-8']],
  ['/voice-ui.mjs',['voice-ui.mjs','text/javascript; charset=utf-8']],
  ['/favicon.svg',['favicon.svg','image/svg+xml']]
]);
function runtimeUrl(){
  let raw=process.env.JARVIS_RUNTIME_ORIGIN||'';
  if(!raw && /^[a-z0-9-]+$/.test(process.env.CODESPACE_NAME||''))
    raw='https://'+process.env.CODESPACE_NAME+'-47821.app.github.dev';
  if(!raw)return null;
  const u=new URL(raw);
  if(u.protocol!=='https:'||u.username||u.password||u.pathname!=='/'||u.search||u.hash)
    throw new Error('JARVIS_RUNTIME_ORIGIN must be an HTTPS origin without secrets or paths');
  return u.origin;
}
const nativeOrigin=runtimeUrl();
const base=new URL('./public/',import.meta.url);
const headers={
  'Cache-Control':'no-store',
  'X-Content-Type-Options':'nosniff',
  'Referrer-Policy':'no-referrer',
  'Permissions-Policy':'microphone=(self), camera=(), geolocation=()',
  'Content-Security-Policy':"default-src 'none'; script-src 'self'; style-src 'self'; img-src 'self'; connect-src 'self'; base-uri 'none'; frame-ancestors 'none'; form-action 'none'",
};
const server=http.createServer(async(req,res)=>{
  try{
    if(req.method!=='GET'&&req.method!=='HEAD'){res.writeHead(405,{...headers,Allow:'GET, HEAD'});return res.end()}
    const path=req.url?.split('?')[0]||'/';
    if(path==='/config.json'){
      res.writeHead(200,{...headers,'Content-Type':'application/json; charset=utf-8'});
      return res.end(req.method==='HEAD'?'':JSON.stringify({nativeOrigin,mode:'development',connected:false}));
    }
    const entry=files.get(path);
    if(!entry){res.writeHead(404,headers);return res.end('Not found')}
    const data=await readFile(fileURLToPath(new URL(entry[0],base)));
    res.writeHead(200,{...headers,'Content-Type':entry[1],'Content-Length':data.length});
    res.end(req.method==='HEAD'?undefined:data);
  }catch{res.writeHead(500,headers);res.end('Development server error')}
});
server.listen(port,'127.0.0.1',()=>console.log('JARVIS EXPERIENCE | http://127.0.0.1:'+server.address().port+' | DEV ONLY | native runtime untouched'));
