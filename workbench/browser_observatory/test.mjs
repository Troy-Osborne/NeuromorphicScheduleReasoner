import assert from 'node:assert/strict';
import server,{reference} from './dist/server/index.js';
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
