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
