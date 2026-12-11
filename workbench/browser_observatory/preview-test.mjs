import assert from 'node:assert/strict';
import {mkdtemp,rm,readFile,writeFile} from 'node:fs/promises';
import {tmpdir} from 'node:os';
import {join} from 'node:path';
import {launch} from './preview.mjs';
import {evaluateComposition} from './src/composition.mjs';
const dir=await mkdtemp(join(tmpdir(),'nsr-browser-'));
let instance;
try{
  instance=await launch(dir,0);
  await assert.rejects(launch(dir,0));
  const url=()=> 'http://127.0.0.1:'+instance.port;
  const send=body=>fetch(url()+'/api/composition',{method:'POST',headers:{'Content-Type':'application/json'},body});
  assert.equal((await fetch(url()+'/research')).status,200);
  const body=JSON.stringify(evaluateComposition(0));
  const replies=await Promise.all([send(body),send(body)]);
  assert.deepEqual((await Promise.all(replies.map(r=>r.json()))).map(x=>x.added).sort(),[false,true]);
  assert.equal((await send(JSON.stringify({id:0,differences:Array(16).fill(1)}))).status,422);
  assert.equal((await fetch(url()+'/api/composition-progress').then(r=>r.json())).ids.length,1);
  await instance.close();instance=null;
  instance=await launch(dir,0);
  const exported=await fetch(url()+'/api/compositions').then(r=>r.json());
  assert.deepEqual(exported.results,[evaluateComposition(0)]);
  assert.equal((await send(body).then(r=>r.json())).added,false);
  await instance.close();instance=null;
  const f=join(dir,'nsr-or-xor-three-stage-v1--0.json');
  const saved=await readFile(f,'utf8');await writeFile(f,'{}');
  await assert.rejects(launch(dir,0));
  await writeFile(f,saved);
  instance=await launch(dir,0);
  console.log('Loopback HTTP, exclusive ownership, concurrent duplicate rejection, restart and tamper refusal passed.');
}finally{
  if(instance)await instance.close();
  await rm(dir,{recursive:true,force:true});
}
