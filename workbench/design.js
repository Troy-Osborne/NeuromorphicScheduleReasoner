// A declaration fixes the target. Each alternative is a separate, immutable world.
let selectedDesign = null;
async function designStudio() {
 const start = panel('Declare an object');
 const mark = (node,key) => {node.dataset.guideTarget=key;return node;};
 function action(parent,key,title,fn) {
  const b=mark(el('button',title),key);parent.append(b);
  b.onclick=async()=>{b.disabled=true;try{await fn();}catch(err){note.textContent=err.message;}finally{b.disabled=false;}};
  return b;
 }
 function entry(parent,title,value='') {
  const l=el('label',title), n=el('input');n.value=value;l.append(n);parent.append(l);return n;
 }
 try {
  const catalog=await api('design_desk');
  if(!start.isConnected)return;
  start.dataset.guideArea='declaration';
  const example='Three-input carry detector';
  const name=entry(start,'Object name',example);
  start.append(el('p','Declare the output you want for every input. The example goes high when at least two of A, B and N are high. E is unused.'));
  const grid=el('fieldset');grid.className='design-grid';grid.append(el('legend','Expected output · tick for 1'));start.append(grid);
  const bits=[];
  for(let i=0;i<16;i++){
   const row=i.toString(2).padStart(4,'0'),l=el('label',row),box=el('input');
   box.type='checkbox';box.checked=[...row.slice(0,3)].filter(x=>x==='1').length>=2;
   box.setAttribute('aria-label','Output for A B N E '+row);bits.push(box);l.prepend(box);grid.append(l);
  }
  action(start,'design-declare','Save object',async()=>{
   selectedDesign=(await api('design_declare',{name:name.value,table:bits.map(b=>Number(b.checked))})).id;
   guideCompleted('design-declare');render();
  });
  if(!catalog.objects.length){renderGuide();return;}
  const editor=panel('Propose a construction');editor.dataset.guideArea='route';
  const picker=labSelect(editor,'Saved object',catalog.objects.map(o=>o.id));
  catalog.objects.forEach((o,i)=>picker.options[i].textContent=o.name+' · '+o.id.slice(0,8));
  if(catalog.objects.some(o=>o.id===selectedDesign))picker.value=selectedDesign;
  selectedDesign=picker.value;
  picker.onchange=()=>{selectedDesign=picker.value;render();};
  const obj=selectedDesign, report=await api('design_inspect',{object:obj});
  if(!editor.isConnected)return;
  raw(editor,'Saved target · '+report.goal.name,report.goal);
  const parent=labSelect(editor,'Build from',['Original proposal',...report.worlds.map(w=>w.id)]);
  report.worlds.forEach((w,i)=>parent.options[i+1].textContent=w.name+' · '+w.id.slice(0,8));
  const title=entry(editor,'Candidate path name'), why=entry(editor,'Why might this construction work?');
  let draftChanged=false;
  const steps=[], preview=el('p');editor.append(preview);
  const part=labSelect(editor,'Component to add',Object.keys(catalog.parts)),pins=el('div');editor.append(pins);
  let links=[];
  function trackDraft(){
   draftChanged=true;
   for(const b of body.querySelectorAll('[data-guide-target="design-fork"]'))b.dataset.replacesDraft='yes';
   if(guideIsOpen())renderGuide();
  }
  title.oninput=why.oninput=trackDraft;
  function draw(){
   preview.textContent=steps.map((s,i)=>'s'+(i+1)+' = '+s.part+'('+s.inputs.join(', ')+')').join(' → ') || 'Choose a component and its inputs to begin.';
   pins.replaceChildren();
   const wires=['a','b','n','e',...steps.map((_,i)=>'s'+(i+1))];
   links=Array.from({length:catalog.parts[part.value]},(_,i)=>labSelect(pins,'Input '+(i+1),wires));
   links.forEach((n,i)=>n.value=wires[i]);
  }
  part.onchange=draw;
  function replaceSteps(next) {steps.splice(0,steps.length,...next);draw();}
  let previousParent=parent.value;
  parent.onchange=()=>{
   if(draftChanged && !confirm('Replace the current unsaved route draft with this starting point?')){
    parent.value=previousParent;return false;
   }
   previousParent=parent.value;draftChanged=false;
   for(const b of body.querySelectorAll('[data-guide-target="design-fork"]'))delete b.dataset.replacesDraft;
   const w=report.worlds.find(w=>w.id===parent.value);
   if(w){replaceSteps(structuredClone(w.steps));title.value=w.name+' revision';why.value='';}
   else {replaceSteps([]);title.value='';why.value='';}
  };
  part.value='full_adder_carry';draw();
  action(editor,'design-add','Add component',()=>{
   if(steps.length>=16)throw Error('A route supports up to 16 components.');
   steps.push({part:part.value,inputs:links.map(l=>l.value)});draw();trackDraft();
  });
  action(editor,'design-undo','Remove last draft component',()=>{if(steps.length){steps.pop();draw();trackDraft();}});
  action(editor,'design-save','Save candidate path',async()=>{
   await api('design_propose',{object:obj,parent:parent.selectedIndex?parent.value:null,name:title.value,why:why.value,steps});
   guideCompleted('design-save');render();
  });
  const lab=panel('Test and compare routes');lab.dataset.guideArea='route-tests';
  lab.append(el('p','Each test drives all 16 inputs through the proposed wiring and compares its output with the saved target.'));
  for(const w of report.worlds){
   const card=el('section');lab.append(card);card.append(el('h3',w.name),el('p',w.why));
   const ancestor=report.worlds.find(other=>other.id===w.parent);
   card.append(el('small',ancestor?'Alternative to '+ancestor.name:'Original human proposal'));
   card.append(el('p',({awaiting_test:'Awaiting test',counterexample:'Counterexample found',meets_symbolic_target:'Symbolic target met',incomplete_evidence:'Evidence needs review'})[w.triage.verdict]));
   if(!w.evidence)action(card,'design-check','Run the 16-row test',async()=>{
    await api('design_check',{world:w.id});guideCompleted('design-check');render();
   });
   else if(w.triage.verdict==='incomplete_evidence'){
    card.append(el('p','Receipt status: '+w.evidence_status+'. Recheck before using this route.'));
    raw(card,'Inspect conflicting or incomplete receipt',w.evidence);
    action(card,'design-check','Recheck reference',async()=>{
     await api('design_check',{world:w.id});render();
    });
   }
   else{
    const result=w.evidence.result, misses=result.mismatch_indices;
    card.append(el('p',(16-misses.length)+'/16 rows match · physical behaviour unmeasured'));
    if(misses.length){
     const i=misses[0];card.append(el('p','Revise against input '+i.toString(2).padStart(4,'0')+
      ': expected '+report.goal.table[i]+', observed '+result.observed_table[i]+'.'));
    }else if(w.followup){
     const plan=w.followup, cuts=plan.binding_interventions;
     card.append(el('p','Next apparatus proposal: '+plan.isolated_instances.length+' isolated instances, '+cuts.length+' binding cuts. Physical execution is blocked pending measured implementations and frozen contexts.'));
     for(const cut of cuts)card.append(el('p',cut.target+' input '+(cut.port+1)+' · '+cut.changed_rows.length+'/16 predicted changed rows'+(cut.discriminating?'':' · no-change control')));
     raw(card,'Physical test proposal (symbolic predictions only)',plan);
     action(card,'design-export','Download physical test proposal',()=>saveJSON('nsr-followup-'+plan.id.slice(0,12)+'.json',plan));
    }
    raw(card,'Receipt, wiring and physical test obligations',w.evidence);
   }
   action(card,'design-export','Export runnable composite',()=>saveJSON('nsr-composite-'+w.id.slice(0,12)+'.json',w.request));
   action(card,'design-fork','Use this route as a starting point',()=>{
    parent.value=w.id;parent.onchange();title.focus();
   });
  }
  const comparison=report.comparison_panel;
  if(report.worlds.length){
   const area=panel('Which tests distinguish the routes?');
   const names=new Map(comparison.routes.map(r=>[r.id,r.name+' · '+r.id.slice(0,6)]));
   if(comparison.excluded.length)area.append(el('p','Outside this comparison: '+
    comparison.excluded.map(r=>r.name+' ('+r.reason.replaceAll('_',' ')+')').join(', ')));
   if(comparison.routes.length<2)area.append(el('p','Test at least two routes to compare their outputs.'));
   else{
    if(comparison.steps.length)area.append(el('p','Apply these inputs in order. Each step separates the largest number of route pairs that still agree on the earlier inputs.'));
    else area.append(el('p','All tested routes agree on every declared input.'));
    comparison.steps.forEach((step,i)=>{
     area.append(el('h3','Test '+(i+1)+' · A B N E = '+step.inputs.join(' ')),
      el('p','Target '+step.expected+' · '+step.pairs+' newly distinguished '+(step.pairs===1?'pair':'pairs')));
     step.outputs.forEach((ids,value)=>area.append(el('p','Predict '+value+' — '+ids.map(id=>names.get(id)).join(', '))));
    });
    for(const group of comparison.groups.filter(g=>g.length>1))
     area.append(el('p','Same outputs on all 16 rows: '+group.map(id=>names.get(id)).join(', ')+'. Internal wiring can still differ.'));
    action(area,'design-export','Download comparison plan',()=>saveJSON('nsr-route-comparison-'+obj.slice(0,12)+'.json',comparison));
   }
  }
  if(!report.worlds.length)lab.append(el('p','Save a candidate path above to generate its first test.'));
  renderGuide();
 }catch(err){note.textContent=err.message;}
}
