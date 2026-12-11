import {sessionOptions,delayFor,SHARDS} from '/composition.mjs';
const el=id=>document.getElementById(id), state=el('state');
let current=null;
function stop(reason){
  const s=current;if(!s)return;
  current=null;s.cancel.abort();s.worker.terminate();clearTimeout(s.timer);
  if(s.reject)s.reject(new Error('Stopped'));
  if(s.wake)s.wake();
  el('begin').disabled=false;el('end').disabled=true;el('options').disabled=false;
  state.textContent=reason+' '+s.added+' newly verified; '+s.repeated+' repeated. Submitted requests may already be recorded.';
}
const alive=s=>current===s&&!document.hidden&&performance.now()<s.deadline;
async function api(s,path,body){
  const options={signal:s.cancel.signal,cache:'no-store'};
  if(body!==undefined)Object.assign(options,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)});
  const response=await fetch(path,options);
  if(!response.ok)throw new Error('Coordinator unavailable or result rejected.');
  return response.json();
}
function compute(s,id){
  return new Promise((resolve,reject)=>{
    s.reject=reject;
    s.worker.onmessage=e=>{s.reject=null;e.data.error?reject(new Error(e.data.error)):resolve(e.data);};
    s.worker.onerror=()=>{s.reject=null;reject(new Error('Research worker failed'));};
    s.worker.postMessage(id);
  });
}
function rest(s,ms){
  return new Promise(resolve=>{
    const timer=setTimeout(()=>{s.wake=null;resolve();},ms);
    s.wake=()=>{clearTimeout(timer);s.wake=null;resolve();};
  });
}
el('end').onclick=()=>stop('Stopped by you.');
document.addEventListener('visibilitychange',()=>{if(document.hidden)stop('Stopped when window became hidden.');});
window.addEventListener('pagehide',()=>stop('Window closed.'));
el('begin').onclick=async()=>{
  if(current||document.hidden)return;
  let s;
  try{
    const limits=sessionOptions(...['duty','shards','minutes'].map(id=>Number(el(id).value)));
    s={limits,worker:new Worker('/composition-worker.mjs',{type:'module'}),cancel:new AbortController(),
       deadline:performance.now()+limits.minutes*60000,added:0,repeated:0,timer:null,reject:null,wake:null};
    current=s;el('begin').disabled=true;el('end').disabled=false;el('options').disabled=true;
    s.timer=setTimeout(()=>{if(current===s)stop('Session time limit reached.');},limits.minutes*60000);
    state.textContent='Requesting open research shards…';
    const data=await api(s,'/api/composition-progress');
    if(!alive(s))return;
    const done=new Set(data.ids);
    if(!Array.isArray(data.ids)||done.size!==data.ids.length||data.ids.some(id=>!Number.isInteger(id)||id<0||id>=SHARDS))throw new Error('Invalid campaign inventory');
    el('progress').value=done.size;el('campaign').textContent=done.size+' / '+SHARDS+' shards verified at start.';
    const open=Array.from({length:SHARDS},(_,i)=>i).filter(i=>!done.has(i));
    for(let i=0;i<limits.shards&&open.length&&alive(s);i++){
      const [id]=open.splice(Math.floor(Math.random()*open.length),1);
      const {receipt,ms}=await compute(s,id);
      if(!alive(s))break;
      const result=await api(s,'/api/composition',receipt);
      if(!alive(s))break;
      if(result.id!==id||typeof result.added!=='boolean')throw new Error('Invalid verification response');
      s.added+=Number(result.added);s.repeated+=Number(!result.added);done.add(id);
      el('progress').value=done.size;
      el('campaign').textContent=done.size+' known verified shards (refresh on next session).';
      state.textContent=s.added+' newly verified, '+s.repeated+' repeated. Working within your chosen limits.';
      if(i+1<limits.shards&&open.length)await rest(s,delayFor(ms,limits.duty));
    }
    if(current===s)stop(alive(s)?'Session finished.':'Session limit reached.');
  }catch(e){if(s&&current===s)stop(e.message);else if(!s)state.textContent=e.message;}
};
