// The server publishes the script templates and typed port signatures.
async function openPropertyLab(key) {
 const area = panel(key === 'scripting' ? 'Property scripts' : 'Wire a typed graph');
 try {
  const catalog = await api('property_catalog');
  if (!area.isConnected) return;
  if (key === 'scripting') scriptEditor(area, catalog);
  else graphEditor(area, catalog);
 } catch (err) { note.textContent = err.message; }
}

function labSelect(parent, label, choices) {
 const wrapper = el('label', label), select = el('select');
 select.setAttribute('aria-label',label);
 for (const name of choices) select.append(new Option(name, name));
 wrapper.append(select); parent.append(wrapper);
 return select;
}

function labButton(parent, label, action) {
 const button = el('button', label);
 button.onclick = async () => {
  button.disabled = true;
  try { await action(); } catch (err) { note.textContent = err.message; }
  finally { button.disabled = false; }
 };
 parent.append(button);
}

function scriptEditor(area, catalog) {
 const templates = Object.keys(catalog.templates);
 const picker = labSelect(area, 'Script template', templates);
 const draft = el('textarea');
 draft.setAttribute('aria-label', 'JSON scripts with frozen operands');
 let parent = null;
 draft.oninput = () => { parent = null; };
 const load = () => { parent = null; draft.value = JSON.stringify([catalog.templates[picker.value]], null, 2); };
 picker.onchange = load; load(); area.append(draft);
 const reports = panel('Computational property registry');
 for (const [key, law] of Object.entries(catalog.definitions)) reports.append(el('p', key+' · '+law));
 const observations = el('div'); reports.append(observations);
 const showCounts = rows => { observations.replaceChildren(); for (const row of rows) observations.append(el('p',row.algebra+' · '+row.property+' · '+row.counterexamples+' counterexamples in '+row.comparisons+' comparisons')); };
 showCounts(catalog.observations);
 const records = el('div'); reports.append(records);
 const detail = el('div'); reports.append(detail);
 function showRuns(runs) {
  records.replaceChildren();
  const select = labSelect(records, 'Recorded run', runs.map(r => r.id));
  if (!runs.length) return;
  labButton(records, 'Load recorded script', async () => {
   const run = await api('property_run', {id:select.value});
   parent = null; draft.value = JSON.stringify([run.script], null, 2); draft.focus();
  });
  labButton(records, 'Inspect evidence', async () => {
   const run = await api('property_run', {id:select.value});
   detail.replaceChildren(); raw(detail, run.script.algebra+' · '+run.rows.length+' comparisons', run);
   detail.firstChild.open = true;
  });
  labButton(records, 'Generate follow-up draft', async () => {
   const next = await api('property_followup', {id:select.value});
   parent = next.parent;
   draft.value = JSON.stringify(next.scripts, null, 2);
   note.textContent = next.reason+' · parent '+next.parent.slice(0,12)+' · case '+next.case;
   draft.focus();
  });
 }
 showRuns(catalog.runs);
 labButton(area, 'Validate and run batch', async () => {
  const result = await api('script_submit', {scripts:JSON.parse(draft.value), parent});
  const latest = await api('property_catalog'); showRuns(latest.runs); showCounts(latest.observations);
  note.textContent = result.comparisons+' comparisons completed';
 });
}

function graphEditor(area, catalog) {
 const template = labSelect(area, 'Frozen operand manifest', Object.keys(catalog.templates));
 const caseSelect = labSelect(area, 'Operand triple', []);
 function fillCases() {
  caseSelect.replaceChildren();
  catalog.templates[template.value].operands.forEach((_, i) => caseSelect.append(new Option(String(i), i)));
 }
 fillCases(); template.onchange = fillCases;
 let nodes = [{op:'x', inputs:[]}, {op:'y', inputs:[]}];
 let customInputs = null;
 template.addEventListener('change', () => { customInputs = null; });
 caseSelect.onchange = () => { if (caseSelect.value !== 'saved') { customInputs = null; caseSelect.querySelector('option[value=saved]')?.remove(); } };
 const canvas = el('div'), controls = el('div'), output = el('pre');
 area.append(canvas, controls, output);
 function draw() {
  canvas.replaceChildren(); controls.replaceChildren();
  const svg = document.createElementNS('http://www.w3.org/2000/svg', 'svg');
  const h = Math.max(48, nodes.length * 40);
  svg.setAttribute('viewBox', '0 0 360 '+h); svg.style.maxWidth = '480px';
  svg.setAttribute('role', 'img'); svg.setAttribute('aria-label','Ordered typed nodes and input connections');
  function shape(tag, attrs, label) {
   const n = document.createElementNS(svg.namespaceURI, tag);
   for (const [k,v] of Object.entries(attrs)) n.setAttribute(k,v);
   if (label) n.textContent = label;
   svg.append(n);
  }
  nodes.forEach((n,i) => {
   for (const [port,src] of n.inputs.entries()) {
    const bend = 18+(i-src)*4+port*5;
    shape('path',{d:'M 133 '+(src*40+22)+' Q '+(120-bend)+' '+((src+i)*20+22)+' 133 '+(i*40+20+port*4),fill:'none',stroke:'#a3e7c4'});
   }
   shape('rect',{x:133,y:i*40+5,width:218,height:32,rx:5,fill:'#263932'});
   shape('text',{x:141,y:i*40+26,fill:'#eaf1e8','font-size':13},i+' · '+n.op+'('+n.inputs.join(', ')+') → '+catalog.ports[n.op][1]);
  });
  canvas.append(svg);
  const op = labSelect(controls, 'Operation', Object.keys(catalog.ports));
  const pins = el('div'); controls.append(pins);
  let links = [];
  function setPins() {
   pins.replaceChildren();
   links = catalog.ports[op.value][0].map((type,i) =>
    labSelect(pins, 'Input '+(i+1)+' · '+type, nodes.flatMap((n,j) => catalog.ports[n.op][1]===type ? [String(j)] : [])));
  }
  op.onchange = setPins; setPins();
  labButton(controls,'Add node', () => {
   if (nodes.length>=32 || links.some(p=>p.value==='')) throw Error('Choose a compatible source for every port, up to 32 nodes.');
   nodes.push({op:op.value, inputs:links.map(p=>Number(p.value))}); output.textContent=''; draw();
  });
  if (nodes.length) labButton(controls,'Remove last node', () => { nodes.pop(); output.textContent=''; draw(); });
 }
 draw();
 const saved = labSelect(area, 'Saved graph', catalog.graphs.map(g=>g.id));
 labButton(area,'Load graph', () => {
  const g=catalog.graphs.find(item=>item.id===saved.value);
  if (!g) throw Error('Select a saved graph');
  if (!catalog.templates[g.algebra]) {
   catalog.templates[g.algebra]={algebra:g.algebra, operands:[g.operands]};
   template.append(new Option(g.algebra,g.algebra));
  }
  nodes=structuredClone(g.nodes); template.value=g.algebra; fillCases(); customInputs=g.operands;
  const i=catalog.templates[g.algebra]?.operands.findIndex(t=>JSON.stringify(t)===JSON.stringify(g.operands));
  if(i>=0) caseSelect.value=String(i);
  else { caseSelect.append(new Option('Saved triple','saved')); caseSelect.value='saved'; }
  output.textContent=JSON.stringify(g.result); draw();
 });
 labButton(area,'Evaluate and save', async () => {
  const manifest=catalog.templates[template.value];
  const operands=customInputs || manifest.operands[Number(caseSelect.value)];
  const args={algebra:manifest.algebra, operands, nodes:structuredClone(nodes)};
  const result=await api('graph_save', args);
  output.textContent=JSON.stringify(result,null,2);
  if (!catalog.graphs.some(g=>g.id===result.id)) {
   catalog.graphs.unshift({...args,id:result.id,result}); saved.prepend(new Option(result.id,result.id));
  }
  saved.value=result.id;
 });
}
