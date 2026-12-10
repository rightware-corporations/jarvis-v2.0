import test from 'node:test';import assert from 'node:assert/strict';import {rms,createCapture} from '../public/voice-capture.mjs';

function harness({requestOverride,visible=()=>true}={}){
 let stopped=0,closed=0,disconnected=0,states=[],levels=[],callbacks=new Map(),next=0,ended;
 const track={readyState:'live',stop(){stopped++},addEventListener(name,cb){ended=cb},removeEventListener(){ended=null}};
 const stream={getTracks:()=>[track],getAudioTracks:()=>[track]};
 const ctx={resume:async()=>{},close:async()=>{closed++},createAnalyser:()=>({fftSize:512,getFloatTimeDomainData:a=>a.fill(.2)}),createMediaStreamSource:()=>({connect(){},disconnect(){disconnected++}})};
 const c=createCapture({request:requestOverride||(()=>Promise.resolve(stream)),context:()=>ctx,visible,onState:s=>states.push(s),onLevel:l=>levels.push(l),schedule:cb=>{callbacks.set(++next,cb);return next},cancel:id=>callbacks.delete(id)});
 return {c,stream,states,levels,step(){const entry=callbacks.entries().next().value;if(entry){callbacks.delete(entry[0]);entry[1]()}},counts:()=>({stopped,closed,disconnected,queued:callbacks.size}),end:()=>ended?.()}
}

test('rms finite and bounded',()=>{assert.equal(rms([]),0);assert.equal(rms([.5,-.5]),.5);assert.equal(rms([NaN]),0)});
test('explicit capture and complete cleanup',async()=>{const a=harness();assert.equal(await a.c.start(),true);a.step();assert.ok(Math.abs(a.levels.at(-1)-.2)<.00001);assert.equal(await a.c.start(),false);a.c.stop();assert.deepEqual(a.counts(),{stopped:1,closed:1,disconnected:1,queued:0})});
test('cancelled pending permission releases late stream',async()=>{let resolve;const wait=new Promise(r=>resolve=r);const a=harness({requestOverride:()=>wait});const p=a.c.start();a.c.stop();resolve(a.stream);assert.equal(await p,false);assert.equal(a.counts().stopped,1);assert.equal(a.c.state(),'idle')});
test('denied, hidden, ended and disposed',async()=>{const d=harness({requestOverride:async()=>{const e=new Error();e.name='NotAllowedError';throw e}});assert.equal(await d.c.start(),false);assert.equal(d.c.state(),'denied');let visible=true;const h=harness({visible:()=>visible});await h.c.start();visible=false;h.step();assert.equal(h.c.state(),'idle');const a=harness();await a.c.start();a.end();assert.equal(a.c.state(),'ended');a.c.destroy();assert.equal(await a.c.start(),false)});
