async function chooseArchive(parent,category,id){
 const info=await api('storage_info');
 if(!parent.isConnected)return;
 const select=labSelect(parent,'Archive destination',info.destinations[category].effective);
 labButton(parent,'Write '+category+' archive',async()=>{
  const saved=await api('storage_archive',{category,id,destination:select.value});
  note.textContent='Saved '+saved.path;
 });
}
async function preferencesDesk(){
 const panelEl=panel('Storage paths');
 panelEl.dataset.guideArea='storage';panelEl.dataset.guideTarget='storage-active';panelEl.tabIndex=-1;
 try {
  const info=await api('storage_info');
  if(!panelEl.isConnected)return;
  for(const key of ['database','batches','exports'])panelEl.append(el('p',key+' · '+info[key]));
  const source=panel('Public queue-pack source'), saved=savedPackSource();
  const label=el('label','Raw GitHub JSON URL at a full commit SHA'),url=el('input');url.type='url';url.value=saved.url||'';label.append(url);source.append(label);
  const toggle=el('label','Load into an empty pack editor when it opens'),check=el('input');check.type='checkbox';check.checked=!!saved.auto;toggle.append(check);source.append(toggle);
  labButton(source,'Save source in this browser',()=>{
   const value=url.value.trim();if(value)publicPackURL(value);
   localStorage.setItem('nsr-public-pack-v1',JSON.stringify({url:value,auto:!!value&&check.checked}));note.textContent='Public pack source saved';
  });
  if(!info.windows){panelEl.append(el('p','Set NSR_DATA_ROOT before launching to choose a persistent workspace.'));return;}
  panelEl.append(el('p','Choose a folder outside the checkout to keep future results across upgrades. Changes apply on the next launch. Existing files stay in their original folders.'));
  for(const [scope,label,value] of [['all','Default for all Workbench versions',info.all],['version','Override for Workbench '+info.version,info.version_path]]){
   const line=el('label',label),input=el('input');input.value=value||'';input.placeholder='Inherit default';
   line.append(input);panelEl.append(line);
   labButton(panelEl,'Save '+label,async()=>{await api('storage_save',{scope,path:input.value.trim()});note.textContent='Preference saved. Restart the launcher to use it.'});
  }
  for(const [category,prefs] of Object.entries(info.destinations)){
   const block=panel(category==='pack'?'Pack export folders':'Sprint export folders');
   block.append(el('p','One absolute folder per line. The first is the default. Clear the list to inherit.'));
   for(const scope of ['all','version']){
    const label=el('label',scope==='all'?'All versions':'This version'), input=el('textarea');
    input.value=prefs[scope].join('\n');label.append(input);block.append(label);
    labButton(block,'Save '+label.firstChild.textContent,async()=>{
     const folders=input.value.split(/\r?\n/).map(x=>x.trim()).filter(Boolean);
     await api('storage_save',{scope,path:folders,category});note.textContent='Export folders saved';
    });
   }
  }
 }catch(err){note.textContent=err.message}
}

async function sprintDesk() {
 const area = panel('Current sprint');
 try {
  const data = await api('sprint_desk');
  if (!area.isConnected) return;
  area.append(el('h3',data.current.title),el('p','Revision '+data.current.revision));
  for (const stage of data.current.stages) {
   const gate = Object.entries(stage.when).map(([id,outcome])=>id+' = '+outcome).join(' and ');
   raw(area,stage.id+' · '+(gate || 'Initial control'),stage);
  }
  labButton(area,'Start current sprint', async () => {
   const run = await api('sprint_start');
   await sprintDeskRuns(run.id);
  });
  const history = panel('Local sprint runs');
  const results = panel('Validation report');
  let generation = 0;
  async function sprintDeskRuns(preferred) {
   const latest = await api('sprint_desk');
   if (!history.isConnected) return;
   history.replaceChildren();
   if (!latest.runs.length) { results.textContent='Start this sprint to collect evidence on this machine.'; return; }
   const select = labSelect(history,'Sprint run',latest.runs.map(r=>r.id));
   for (const [i,run] of latest.runs.entries()) select.options[i].textContent=run.revision+' · '+run.id.slice(0,12);
   if (preferred) select.value=preferred;
   async function show() {
    const token=++generation, id=select.value;
    const report=await api('sprint_report',{id});
    if (!results.isConnected || token!==generation) return;
    results.replaceChildren(el('h2',report.plan.title));
    for (const stage of report.stages) {
     results.append(el('h3',stage.id+' · '+stage.status),el('p',stage.validate));
     if (stage.outcome || stage.detail) results.append(el('p',stage.outcome || stage.detail));
     if (stage.run_id) labButton(results,'Inspect '+stage.id,async()=>{
      const run=await api('property_run',{id:stage.run_id});
      raw(results,stage.id+' · operands and both products',run); results.lastChild.open=true;
     });
    }
    if (!report.finished) {
     results.append(el('p','The launcher processes waiting stages while the worker is running and resumed.'));
     setTimeout(()=>{if(results.isConnected && generation===token)show().catch(e=>note.textContent=e.message);},2500);
     return;
    }
    const label=el('label','Your validation notes'), input=el('textarea');
    input.value=report.review || ''; label.append(input); results.append(label);
    labButton(results,'Save review',async()=>{await api('sprint_review',{id,note:input.value});note.textContent='Review saved';});
    labButton(results,'Save to sprint exports',async()=>{
     await chooseArchive(results,'sprint',id);
    });
    labButton(results,'Download evidence JSON',async()=>{
     const full=await api('sprint_report',{id,evidence:true});
     const url=URL.createObjectURL(new Blob([JSON.stringify(full,null,2)],{type:'application/json'}));
     const link=el('a');link.href=url;link.download='nsr-sprint-'+id.slice(0,12)+'.json';link.click();
     setTimeout(()=>URL.revokeObjectURL(url),1000);
    });
   }
   select.onchange=()=>show().catch(e=>note.textContent=e.message);
   await show();
  }
  await sprintDeskRuns();
 } catch (err) { note.textContent=err.message; }
}
