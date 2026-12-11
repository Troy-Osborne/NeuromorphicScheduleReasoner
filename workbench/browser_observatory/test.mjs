import assert from 'node:assert/strict';
import server,{reference,controllerReference} from './dist/server/index.js';
import {evaluate} from './src/client.mjs';
const ledger = new Map();
const env = {BUCKET:{
  async list({prefix}) {return {objects:[...ledger.keys()].filter(k=>k.startsWith(prefix)).map(key=>({key}))};},
  async put(key,value,opts) {
    assert.equal(opts.onlyIf.etagDoesNotMatch,'*');
    if (ledger.has(key)) return null;
    ledger.set(key,value); return {};
  }
}};
function send(body) {
  return server.fetch(new Request('https://test/api/result',{method:'POST',headers:{'Content-Type':'application/json'},body}),env);
}
let masked = 0;
for (let id = 0; id < 256; id++) {
  const tables=evaluate(id);
  assert.deepEqual(tables,reference(id));
  if (tables[0]===tables[1]) masked++;
  const body=JSON.stringify({id,tables});
  const replies=await Promise.all([send(body),send(body)]);
  assert.deepEqual((await Promise.all(replies.map(r=>r.json()))).map(r=>r.added).sort(),[false,true]);
}
assert.equal(masked,112);
for (const [body,code] of [['x',400],['{}',422],['x'.repeat(129),413],[JSON.stringify({id:0,tables:[1,2]}),422]]) assert.equal((await send(body)).status,code);
const result=await server.fetch(new Request('https://test/api/results'),env);
assert.equal((await result.json()).results.length,256);
console.log('Verified every circuit, duplicate submissions, bounded ingress and export.');

const {tune}=await import('./src/controller.mjs');
const postController=body=>server.fetch(new Request('https://test/api/controller',{method:'POST',headers:{'Content-Type':'application/json'},body}),env);
for(let id=0;id<64;id++){
  const scores=tune(id);
  assert.deepEqual(scores,controllerReference(id));
  const body=JSON.stringify({id,scores});
  const replies=await Promise.all([postController(body),postController(body)]);
  assert.deepEqual((await Promise.all(replies.map(r=>r.json()))).map(r=>r.added).sort(),[false,true]);
}
assert.equal((await postController(JSON.stringify({id:0,scores:Array(8).fill(0)}))).status,422);
assert.equal((await postController(JSON.stringify({id:64,scores:tune(0)}))).status,422);
const controllers=await server.fetch(new Request('https://test/api/controllers'),env);
assert.equal((await controllers.json()).results.length,64);
assert.equal((await (await server.fetch(new Request('https://test/api/results'),env)).json()).results.length,256);
console.log('64 training policies independently replayed, deduplicated, and exported.');

const {evaluateComposition,sessionOptions,delayFor}=await import('./src/composition.mjs');
const {compositionReference}=await import('./dist/server/index.js');
const postComposition=body=>server.fetch(new Request('https://test/api/composition',{method:'POST',headers:{'Content-Type':'application/json'},body}),env);
const totals=[{masked:0,changed:0},{masked:0,changed:0}];
for(let id=0;id<512;id++){
  const receipt=evaluateComposition(id);
  assert.deepEqual(receipt.differences,compositionReference(id));
  for(const diff of receipt.differences)totals[id>>8][diff===0?'masked':'changed']++;
  const replies=await Promise.all([postComposition(JSON.stringify(receipt)),postComposition(JSON.stringify(receipt))]);
  assert.deepEqual((await Promise.all(replies.map(r=>r.json()))).map(r=>r.added).sort(),[false,true]);
}
assert.equal(totals.reduce((n,r)=>n+r.masked+r.changed,0),8192);
const bad=evaluateComposition(0);bad.differences[0]^=1;
for(const [body,status] of [[JSON.stringify(bad),422],[JSON.stringify({...evaluateComposition(1),secret:'x'}),422],['x'.repeat(513),413]])assert.equal((await postComposition(body)).status,status);
const progress=await (await server.fetch(new Request('https://test/api/composition-progress'),env)).json();
assert.equal(progress.ids.length,512);
const exported=await (await server.fetch(new Request('https://test/api/compositions'),env)).json();
assert.equal(exported.results.length,512);
assert.deepEqual(exported.results.map(x=>x.differences),Array.from({length:512},(_,i)=>compositionReference(i)));
assert.equal((await (await server.fetch(new Request('https://test/api/results'),env)).json()).results.length,256);
assert.deepEqual(sessionOptions(5,8,1),{duty:5,shards:8,minutes:1});
assert.throws(()=>sessionOptions(100,8,1));
assert.throws(()=>sessionOptions(5,512,1));
assert.throws(()=>sessionOptions(5,8,1440));
assert.equal(delayFor(1,5),250);assert.equal(delayFor(100,5),1900);
const page=await server.fetch(new Request('https://test/research'),env);
assert.equal(page.status,200);assert.match(page.headers.get('Content-Security-Policy'),/worker-src 'self'/);
assert.match(await page.text(),/Start my research session/);
for(const f of ['composition.mjs','composition-worker.mjs','session-ui.mjs','preference-ui.mjs'])assert.equal((await server.fetch(new Request('https://test/'+f),env)).status,200);
console.log('Three-stage exact campaign:',JSON.stringify(totals),'512 independently verified shards, 8192 contexts; legacy campaigns preserved.');
