import test from 'node:test';
import assert from 'node:assert/strict';
import {spawn} from 'node:child_process';
import {once} from 'node:events';
import {fileURLToPath} from 'node:url';
test('isolated dev server: files, native link, deny writes and unlisted routes',async()=>{
 const child=spawn(process.execPath,[fileURLToPath(new URL('../server.mjs',import.meta.url))],{env:{...process.env,PORT:'0',JARVIS_RUNTIME_ORIGIN:'https://example.invalid'},stdio:['ignore','pipe','pipe']});
 try{
  const origin=await new Promise((resolve,reject)=>{
   const timer=setTimeout(()=>reject(new Error('startup timeout')),5000);
   child.once('exit',()=>{clearTimeout(timer);reject(new Error('server exited'))});
   let s='';child.stdout.on('data',d=>{s+=d;const m=s.match(/http:\/\/127\.0\.0\.1:\d+/);if(m){clearTimeout(timer);resolve(m[0])}});
  });
  const r=await fetch(origin);assert.equal(r.status,200);assert.match(await r.text(),/Issa Personal Edition/);
  assert.match(r.headers.get('content-security-policy'),/frame-ancestors 'none'/);
  for(const path of ['/app.js','/styles.css','/favicon.svg','/workspace-model.mjs','/presence-engine.mjs','/presence-geometry.mjs','/icons.mjs','/conversation-model.mjs','/voice-capture.mjs','/voice-ui.mjs'])assert.equal((await fetch(origin+path)).status,200);
  const c=await (await fetch(origin+'/config.json')).json();assert.equal(c.connected,false);assert.equal(c.nativeOrigin,'https://example.invalid');
  assert.equal((await fetch(origin+'/api/chat',{method:'POST'})).status,405);
  assert.equal((await fetch(origin+'/api/chat')).status,404);
  assert.equal((await fetch(origin+'/package.json')).status,404);
 }finally{if(child.exitCode===null){child.kill();await once(child,'exit')}}
});
