import {evaluate} from '/client.mjs';
const byId = id => document.getElementById(id);
const start = byId('start'), stop = byId('stop'), status = byId('status');
let open = [], running = false, stopped = false;
async function api(path, options) {
  const r = await fetch(path, options);
  if (!r.ok) throw new Error('Coordinator unavailable. Try again shortly.');
  return r.json();
}
async function refresh() {
  const {results} = await api('/api/results');
  const done = new Map(results.map(r => [r.id, r]));
  open = [];
  const ctx = byId('map').getContext('2d');
  for (let id = 0; id < 256; id++) {
    const r = done.get(id);
    if (!r) open.push(id);
    ctx.fillStyle = !r ? '#40545e' : r.tables[0] === r.tables[1] ? '#7eaeef' : '#92dfac';
    ctx.fillRect(16*(id%16)+1, 16*(id>>4)+1, 14, 14);
  }
  byId('count').textContent = done.size + ' of 256 gate pairs verified';
  start.disabled = running || !open.length;
}
stop.onclick = () => { stopped = true; stop.disabled = true; };
start.onclick = async () => {
  if (running) return;
  running = true; stopped = false; start.disabled = true; stop.hidden = false; stop.disabled = false;
  let count = 0, repeats = 0;
  try {
    await refresh();
    for (let i = 0; open.length && i < 8 && !stopped; i++) {
      const [id] = open.splice(Math.floor(Math.random()*open.length),1);
      const response = await api('/api/result', {method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({id,tables:evaluate(id)})});
      if (response.added) count++; else repeats++;
      status.textContent = 'Verified ' + (i+1) + ' pairs this batch.';
    }
    await refresh();
    status.textContent = count + ' new pairs recorded. ' + repeats + ' independently repeated.';
  } catch (e) { status.textContent = e.message; }
  finally { running = false; stop.hidden = true; start.disabled = false; if (byId('count').textContent.startsWith('256 of')) start.disabled = true; }
};
refresh().catch(e => {status.textContent = e.message; start.disabled = false;});
