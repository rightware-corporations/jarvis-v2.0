import test from 'node:test';
import assert from 'node:assert/strict';
import {createWorkspace,formatDraft} from '../public/workspace-model.mjs';
test('workspace opens at most three windows; state isolated per environment',()=>{
 const w=createWorkspace();assert.equal(w.open('a',0),true);assert.equal(w.open('a',1),true);assert.equal(w.open('a',2),true);assert.equal(w.open('a',3),false);assert.equal(w.open('b',3),true);assert.equal(w.snapshot('b').length,1);assert.equal(w.snapshot('a').length,3)
});
test('minimize, reopen, close, immutable snapshots',()=>{
 const w=createWorkspace();w.open('a',0);assert.equal(w.toggle('a',0),true);assert.equal(w.snapshot('a')[0].minimized,true);w.open('a',0);assert.equal(w.snapshot('a')[0].minimized,false);const s=w.snapshot('a');s[0].minimized=true;assert.equal(w.snapshot('a')[0].minimized,false);assert.equal(w.close('a',0),true);assert.equal(w.close('a',0),false)
});
test('draft formatting and empty input',()=>{
 assert.equal(formatDraft('Projectos','  Rever plano  '),'Projectos\n\nRever plano');assert.equal(formatDraft('Projectos','  '),'');assert.throws(()=>formatDraft(null,'x'))
});

test('single expanded window per space and minimization clears expansion',()=>{const w=createWorkspace();w.open('a',0);w.open('a',1);assert.equal(w.expand('a',0),true);assert.equal(w.snapshot('a')[0].expanded,true);w.expand('a',1);assert.equal(w.snapshot('a')[0].expanded,false);assert.equal(w.snapshot('a')[1].expanded,true);w.toggle('a',1);assert.equal(w.snapshot('a')[1].expanded,false);assert.equal(w.expand('a',9),false)});
