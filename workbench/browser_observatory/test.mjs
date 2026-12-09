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
