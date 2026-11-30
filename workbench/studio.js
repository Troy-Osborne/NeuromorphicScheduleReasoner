/* Reusable local workbench widgets. Descriptors and availability come from Prolog. */
let packDraft='', packCheck=null, layoutDraft=null;
function saveJSON(name,value){
 const url=URL.createObjectURL(new Blob([JSON.stringify(value,null,2)],{type:'application/json'}));
 const a=el('a');a.href=url;a.download=name;a.click();setTimeout(()=>URL.revokeObjectURL(url),10000);
}
function cellText(v){return v===null||v===undefined?'—':typeof v==='object'?JSON.stringify(v):String(v)}
function studioTable(parent,columns,rows){
 const t=el('table'),h=el('tr');for(const c of columns)h.append(el('th',c.label));t.append(h);
 for(const r of rows){const tr=el('tr');for(const c of columns)tr.append(el('td',cellText(r[c.key])));t.append(tr)}
 parent.append(t);if(!rows.length)parent.append(el('small','No records'));
}
function publicPackURL(value){
  const url=new URL(value);
  if(url.origin!=='https://raw.githubusercontent.com'||url.username||url.password||url.search||url.hash||
     !/^\/[\w.-]+\/[\w.-]+\/[0-9a-f]{40}\/.+\.json$/i.test(url.pathname))throw Error('Choose a raw GitHub JSON URL pinned to a full commit SHA.');
 return url;
}
function savedPackSource(){
 try{return JSON.parse(localStorage.getItem('nsr-public-pack-v1')) || {};}catch{return {};}
}
function packLab(s){
 const p=panel('Bulk experiment packs');p.dataset.guideArea='pack-editor';p.append(el('p','Drop an NSR queue pack JSON here, or choose a file. Preview checks the actual plan blobs, source pins and cumulative job timeout budget. Import is atomic and idempotent.'));
 const example=el('button','Load quick-check pack');
 example.type='button';example.dataset.guideTarget='pack-example';p.append(example);
 const drop=el('button','Choose or drop a queue pack');
 drop.className='wb-drop';drop.type='button';p.append(drop);
 const file=el('input');file.type='file';file.accept='.json,application/json';file.hidden=true;p.append(file);
 const e=el('textarea');e.setAttribute('aria-label','Queue pack JSON');e.value=packDraft;p.append(e);
 const output=el('div');p.append(output);
 function display(){output.replaceChildren();if(!packCheck)return;
  output.append(el('p',packCheck.jobs+' jobs · '+(packCheck.timeout_seconds/3600).toFixed(2)+' h cumulative job timeouts (not expected runtime)'));
  studioTable(output,[{key:'stage',label:'Stage'},{key:'name',label:'Plan'},{key:'jobs',label:'Jobs'},{key:'timeout_seconds',label:'Timeout seconds'}],packCheck.stages);
 }
 const f=el('form');field(f,'priority','Priority (−100 to 100)',null,0);p.append(f);
 const preview=el('button','Validate and preview');preview.type='button';preview.dataset.guideTarget='pack_preview';p.append(preview);
 const submit=el('button','Import entire pack');submit.type='button';submit.dataset.guideTarget='pack_import';submit.className='primary';p.append(submit);
 function reset(){packDraft=e.value;packCheck=null;submit.disabled=true;display();guideInvalidated('pack_preview','pack_import','pack_report')}
 e.oninput=reset;
 async function load(fl){try{if(!fl||fl.size>1048576)throw Error('Choose a JSON file of at most 1 MiB');e.value=await fl.text();reset();note.textContent='Queue pack loaded; validate before import'}catch(err){note.textContent=err.message}}
 example.onclick=async()=>{
  example.disabled=true;
  const previous=e.value;
  try{
   const response=await fetch('/quick-check.json');
   if(!response.ok)throw Error('Could not load the quick-check pack');
   const text=await response.text();
   if(!e.isConnected||e.value!==previous)return;
   e.value=text;
   reset();
   guideCompleted('pack-example');
   note.textContent='Quick-check pack loaded';
  }catch(err){note.textContent=err.message}
  finally{example.disabled=false}
 };
 const remoteLabel=el('label','Public queue-pack URL (raw GitHub file at a full commit SHA)');
 const remote=el('input');remote.type='url';remoteLabel.append(remote);p.append(remoteLabel);
 const savedSource=savedPackSource();remote.value=savedSource.url||'';
 async function loadRemote(){
  const url=publicPackURL(remote.value);
  const previous=e.value;
  const response=await fetch(url,{credentials:'omit',redirect:'error',referrerPolicy:'no-referrer'});
  if(!response.ok)throw Error('GitHub returned '+response.status);
  const reader=response.body.getReader(),decoder=new TextDecoder('utf-8',{fatal:true});
  let size=0,text='';
  try{while(true){const {done,value}=await reader.read();if(done)break;
   size+=value.length;if(size>1048576)throw Error('Pack exceeds 1 MiB');
   text+=decoder.decode(value,{stream:true});
  }text+=decoder.decode();}finally{await reader.cancel();}
  if(!e.isConnected||e.value!==previous)return;
  const pack=JSON.parse(text);if(pack?.schema!=='nsr.queue_pack/1')throw Error('Expected nsr.queue_pack/1');
  e.value=text;reset();note.textContent='Public pack loaded. Preview its plans before queuing.';
 }
 labButton(p,'Load pack from URL',loadRemote);
 if(savedSource.auto && !e.value)loadRemote().catch(err=>{if(e.isConnected)note.textContent=err.message;});
 file.onchange=()=>{if(file.files.length)load(file.files[0]);file.value=''};drop.ondragover=ev=>{ev.preventDefault();drop.classList.add('over')};drop.ondragleave=()=>drop.classList.remove('over');drop.ondrop=ev=>{ev.preventDefault();drop.classList.remove('over');if(ev.dataTransfer.files.length!==1){note.textContent='Drop one pack file at a time';return}load(ev.dataTransfer.files[0])};
 drop.onclick=()=>file.click();
 preview.onclick=async()=>{preview.disabled=true;const text=e.value;try{const r=await api('pack_preview',{text});if(!e.isConnected||e.value!==text)return;packCheck=r;packDraft=text;display();submit.disabled=false;guideCompleted('pack_preview');note.textContent='Preflight passed'}catch(err){if(e.isConnected&&e.value===text){reset();note.textContent=err.message}}finally{preview.disabled=false}};
 submit.onclick=async()=>{submit.disabled=true;try{const priority=Number(new FormData(f).get('priority'));const r=await api('pack_import',{text:e.value,priority});packCheck=null;guideCompleted('pack_import',r.pack_id);await refresh();note.textContent=(r.already_imported?'Already imported: ':'Queued: ')+r.pack_id}catch(err){note.textContent=err.message;submit.disabled=false}};
 submit.disabled=!packCheck;display();
 for(const k of s.packs){const q=panel(k.name);q.dataset.guideArea='pack-report';q.append(el('small',k.pack_id),el('p',k.jobs+' jobs · ordered stages; failure blocks successors'));
  studioTable(q,[{key:'stage',label:'Stage'},{key:'jobs',label:'Jobs'},{key:'status',label:'Run state'},{key:'blocked_by_predecessor',label:'Blocked'},{key:'attempt',label:'Attempt'}],k.stages);
  labButton(q,'Save pack archive to exports',async()=>{await chooseArchive(q,'pack',k.pack_id);});
  const b=el('button','Download current queue report');b.dataset.guideTarget='pack_report';b.dataset.packId=k.pack_id;q.append(b);b.onclick=async()=>{try{saveJSON('nsr-'+k.pack_id.slice(0,12)+'-report.json',await api('pack_report',{pack_id:k.pack_id}));guideCompleted('pack_report',k.pack_id);note.textContent='Queue report downloaded; raw artifacts remain local'}catch(err){note.textContent=err.message}};
  const cmd=el('pre','python -m workbench.queue_pack export '+k.pack_id+' nsr-'+k.pack_id.slice(0,12)+'.zip');q.append(el('small','For raw evidence, run from the repository root (terminal stages only):'),cmd);
  const go=el('button','Open native queue');q.append(go);go.onclick=()=>openTab('native');
 }
}
function freshLayout(){return {name:'my_workspace',title:'My research workspace',widgets:['worker','packs'],enabled:true,author:'human',expected_revision:0}}
function studioLab(s){
 const p=panel('Workspace designer');p.append(el('p','Drag a widget from the palette into the ordered workspace. Drag to reorder, or use arrow buttons. Save a new tab revision. The same schema is available to the expert system.'));
 if(!layoutDraft)layoutDraft=freshLayout();const d=layoutDraft;
 const choose=el('select');for(const v of [{name:'',title:'New workspace'},...s.layouts]){const o=el('option',v.title);o.value=v.name;choose.append(o)}choose.value=s.layouts.some(x=>x.name===d.name&&d.expected_revision>0)?d.name:'';p.append(choose);
 const load=v=>{layoutDraft=v?{name:v.name,title:v.title,widgets:[...v.widgets],enabled:v.enabled,author:'human',expected_revision:v.revision}:freshLayout();render()};
 choose.onchange=()=>load(s.layouts.find(v=>v.name===choose.value));
 const f=el('form');field(f,'name','Stable tab ID',null,d.name);field(f,'title','Tab title',null,d.title);field(f,'author','Revision author',['human','system','joint'],d.author);field(f,'enabled','Enabled',['yes','no'],d.enabled?'yes':'no');p.append(f);
 f.oninput=()=>{d.name=f.elements.name.value;d.title=f.elements.title.value;d.author=f.elements.author.value;d.enabled=f.elements.enabled.value==='yes'};
 const grid=el('div');grid.className='wb-studio-grid';p.append(grid);const palette=el('div'),canvas=el('div');palette.className='wb-palette';canvas.className='wb-canvas';grid.append(palette,canvas);
 const specs=model.studio_widgets||[];
 function redraw(){palette.replaceChildren(el('h2','Widget palette'));canvas.replaceChildren(el('h2','Workspace preview'));
  for(const spec of specs){const id=spec.id,b=el('button','＋ '+spec.title);b.type='button';b.draggable=true;b.disabled=d.widgets.includes(id);b.ondragstart=ev=>{ev.dataTransfer.setData('text/plain',id);ev.dataTransfer.effectAllowed='copy'};b.onclick=()=>{if(!d.widgets.includes(id)){d.widgets.push(id);redraw()}};palette.append(b)}
  for(const [i,id] of d.widgets.entries()){const spec=specs.find(x=>x.id===id);if(!spec)continue;const item=el('div');item.className='wb-widget';item.draggable=true;item.ondragstart=ev=>{ev.dataTransfer.setData('text/plain',id);ev.dataTransfer.effectAllowed='move'};
   item.ondragover=ev=>{ev.preventDefault();ev.stopPropagation()};item.ondrop=ev=>{ev.preventDefault();ev.stopPropagation();move(ev.dataTransfer.getData('text/plain'),i)};
   item.append(el('strong','⋮⋮ '+spec.title));for(const [label,delta] of [['↑',-1],['↓',1]]){const b=el('button',label);b.type='button';b.setAttribute('aria-label',label==='↑'?'Move up':'Move down');b.disabled=i+delta<0||i+delta>=d.widgets.length;b.onclick=()=>{[d.widgets[i],d.widgets[i+delta]]=[d.widgets[i+delta],d.widgets[i]];redraw()};item.append(b)}
   const rm=el('button','Remove');rm.type='button';rm.onclick=()=>{d.widgets.splice(i,1);redraw()};item.append(rm);const preview=el('div');preview.className='wb-widget-preview';renderStudioWidget(preview,spec,s,true);item.append(preview);canvas.append(item);
  }if(!d.widgets.length)canvas.append(el('p','Drop widgets here'));}
 function move(id,index){if(!specs.some(x=>x.id===id))return;const old=d.widgets.indexOf(id);if(old>=0){d.widgets.splice(old,1);if(old<index)index--}d.widgets.splice(index,0,id);redraw()}
 canvas.ondragover=ev=>ev.preventDefault();canvas.ondrop=ev=>{ev.preventDefault();move(ev.dataTransfer.getData('text/plain'),d.widgets.length)};redraw();
 p.append(el('small','Base revision '+d.expected_revision+' · author label is provenance, not authentication.'));
 const b=el('button','Save workspace revision');b.className='primary';p.append(b);b.onclick=async()=>{b.disabled=true;try{const r=await api('layout_save',{...d,widgets:[...d.widgets]});d.expected_revision=r.revision;await refresh();note.textContent='Saved workspace revision '+r.revision}catch(err){note.textContent=err.message}finally{b.disabled=false}};
 const hist=el('button','Inspect revision history');hist.disabled=d.expected_revision===0;p.append(hist);hist.onclick=async()=>{try{raw(p,'Revision history',await api('layout_history',{name:d.name}))}catch(err){note.textContent=err.message}};
}
function atPath(data,path){return (path||[]).reduce((v,k)=>v==null?undefined:v[k],data)}
function renderStudioWidget(parent,spec,s,preview=false){
 const data=atPath(s,spec.path);
 if(spec.kind==='table'){studioTable(parent,spec.columns,Array.isArray(data)?data.slice(0,spec.limit||10):[])}
 else if(spec.kind==='fields'){for(const f of spec.columns)parent.append(el('p',f.label+': '+cellText(data&&data[f.key])))}
 else if(spec.kind==='actions'){for(const a of spec.actions||[]){if(preview)parent.append(el('small',a.label+' · '));else command(parent,a.label,a.action)}}
 else parent.append(el('small','Renderer unavailable: '+spec.kind));
}
function renderStudioTab(s,tab){for(const spec of tab.widgets||[])renderStudioWidget(panel(spec.title),spec,s)}
