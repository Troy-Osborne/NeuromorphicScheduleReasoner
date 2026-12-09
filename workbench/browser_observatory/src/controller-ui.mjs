const el = id => document.getElementById(id);
const start = el('train-start'), stop = el('train-stop'), status = el('train-status');
let active = false, cancel = false, worker, abort;
async function get(path, options={}) {
  const r = await fetch(path,options);
  if (!r.ok) throw new Error('Coordinator unavailable; no automatic retry.');
  return r.json();
}
async function refresh() {
  const data = await get('/api/controllers');
  const done = new Set(data.results.map(r=>r.id));
  el('train-count').textContent = done.size + ' / 64 candidates verified';
  start.disabled = active || done.size===64;
  return Array.from({length:64},(_,i)=>i).filter(i=>!done.has(i));
}
function compute(id) {
  return new Promise((resolve,reject)=>{
    worker.onmessage = e => {abort=null; e.data.error ? reject(new Error(e.data.error)) : resolve(e.data);};
    worker.onerror = () => {abort=null;reject(new Error('Worker stopped'));};
    abort=()=>reject(new Error('Stopped'));
    worker.postMessage(id);
  });
}
stop.onclick = () => { cancel=true; if(worker) worker.terminate(); if(abort) abort(); stop.disabled=true; };
start.onclick = async () => {
  if(active) return;
  active=true; cancel=false; start.disabled=true; stop.hidden=false;stop.disabled=false;
  try {
    let open=await refresh(), added=0;
    if(cancel) return;
    worker=new Worker('/controller-worker.mjs',{type:'module'});
    for(let n=0;n<8 && open.length && !cancel;n++){
      const [id]=open.splice(Math.floor(Math.random()*open.length),1);
      const receipt=await compute(id);
      if(cancel) break;
      const result=await get('/api/controller',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(receipt)});
      added+=Number(result.added);
      status.textContent=added+' new candidates verified this batch.';
    }
    if(cancel) status.textContent='Stopped. Submitted results may already be recorded.';
    else status.textContent=added+' new candidates recorded. Select again to contribute more.';
  } catch(e){status.textContent=cancel?'Stopped.':e.message;}
  finally { if(worker)worker.terminate();worker=null;abort=null;active=false;stop.hidden=true;start.disabled=true;refresh().catch(()=>{status.textContent='Cannot refresh campaign. Reload to retry.';}); }
};
refresh().catch(e=>{status.textContent=e.message;});
