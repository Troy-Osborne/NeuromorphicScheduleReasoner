/* Strategy learning laboratory: bounded, synthetic, no native queue actions. */
let strategyDraft='', strategyReport=null, strategyChecked=null;
function strategyLab(){
 const intro=panel('Design an overnight strategy pool');
 intro.dataset.guideArea='strategy-intro';
 intro.append(el('p','Two different modes: the reviewed G0/G1 overnight runner performs native research. This laboratory compares scheduling policies on synthetic development tasks. Optimisation here cannot validate physical results or change evidence gates.'));
 const native=el('pre','python -m workbench.overnight_session start ../nsr-night-01 --hours 2 --until smoke --policy adaptive');
 intro.append(el('p','Native overnight command (requires local tests and a clean checkout):'),native,el('pre','python -m workbench.overnight_session status ../nsr-night-01\npython -m workbench.overnight_session resume ../nsr-night-01 --hours 8\npython -m workbench.overnight_session verify ../nsr-night-01 --require-stage smoke\npython -m workbench.overnight_session export ../nsr-night-01 ../nsr-night-01.zip'),el('p','First run the attended smoke stage. Resume verifies completed receipts and never retries recorded failures. Adaptive scheduling ranks only remaining frozen G1 candidates using design diversity and unresolved nearby observations. Full declared timeouts still control admission. An incomplete intent requires explicit confirmation after the old process stops.'));
 const editor=panel('1 · Declare candidates and a fair test');editor.dataset.guideArea='strategy-editor';
 const desc=el('p','Each strategy has integer weights (0–4) for importance, uncertainty and cheapness. Choose a baseline, at least two benchmark families and shared development seeds. Every policy gets the same budget and tasks.');
 editor.append(desc);
 const example=el('button','Load teaching example');example.dataset.guideTarget='strategy-example';editor.append(example);
 const e=el('textarea');e.rows=18;e.value=strategyDraft;e.setAttribute('aria-label','Strategy pool JSON');editor.append(e);
 const fields=el('div');editor.append(fields);
 const outcome=el('div');editor.append(outcome);
 const validate=el('button','Validate frozen pool');validate.dataset.guideTarget='strategy-validate';editor.append(validate);
 const download=el('button','Download pool');download.dataset.guideTarget='strategy-download';download.disabled=true;editor.append(download);
 const run=el('button','Run bounded development comparison');run.dataset.guideTarget='strategy-run';run.disabled=true;editor.append(run);
 let checked=strategyChecked;
 if(checked){download.disabled=false;run.disabled=false;outcome.append(el('p','Frozen pool '+checked.id.slice(0,12)+' · at most '+checked.trials+' matched trials'));}
 function reset(){strategyDraft=e.value;checked=null;strategyChecked=null;strategyReport=null;download.disabled=true;run.disabled=true;outcome.replaceChildren();show();guideInvalidated('strategy-validate','strategy-download','strategy-run');}
 function editFields(){
  fields.replaceChildren();
  let pool;try{pool=JSON.parse(e.value);if(!Array.isArray(pool.candidates)||!pool.objective||!pool.search||!Array.isArray(pool.benchmarks)||!Array.isArray(pool.dev_seeds))return}catch{return}
  function update(){e.value=JSON.stringify(pool,null,2);reset();editFields()}
  function control(parent,label,value,change,choices){
   const l=el('label',label),n=el(choices?'select':'input');
   if(choices){for(const x of choices){const o=el('option',x);o.value=x;n.append(o)}}
   else if(typeof value==='number'){n.type='number';n.step='1'}
   n.value=value;n.onchange=()=>{change(typeof value==='number'?Number(n.value):n.value);update()};
   l.append(n);parent.append(l);return n;
  }
  const form=el('div');form.append(el('h3','Pool editor'));
  const table=el('table'),header=el('tr');
  for(const x of ['Candidate','Importance','Uncertainty','Cheapness','Remove'])header.append(el('th',x));table.append(header);
  for(const [i,c] of pool.candidates.entries()){
   if(!c||!Array.isArray(c.weights)||c.weights.length!==3)return;
   const row=el('tr');
   const name=el('td');control(name,'Name',c.name,v=>{if(pool.baseline===c.name)pool.baseline=v;c.name=v});row.append(name);
   for(let j=0;j<3;j++){const td=el('td');const n=control(td,['Importance','Uncertainty','Cheapness'][j],c.weights[j],v=>{c.weights[j]=v});n.min=0;n.max=4;row.append(td)}
   const td=el('td'),remove=el('button','Remove');remove.disabled=pool.candidates.length<=2||c.name===pool.baseline;remove.dataset.guideTarget='strategy-remove';
   remove.onclick=()=>{if(!confirm('Remove this candidate from the unsaved pool?'))return;pool.candidates.splice(i,1);update()};td.append(remove);row.append(td);table.append(row);
  }
  form.append(table);
  const add=el('button','Add candidate');add.disabled=pool.candidates.length>=16;add.dataset.guideTarget='strategy-add';
  add.onclick=()=>{let i=pool.candidates.length+1;while(pool.candidates.some(c=>c.name==='candidate-'+i))i++;pool.candidates.push({name:'candidate-'+i,weights:[2,2,2]});update()};
  form.append(add);
  control(form,'Baseline',pool.baseline,v=>pool.baseline=v,pool.candidates.map(c=>c.name));
  const bs=el('fieldset');bs.append(el('legend','Benchmark families'));
  for(const b of ['discrimination','broad_discovery','cost_pressure']){const l=el('label',b),n=el('input');n.type='checkbox';n.checked=pool.benchmarks.includes(b);n.onchange=()=>{pool.benchmarks=n.checked?[...pool.benchmarks,b]:pool.benchmarks.filter(x=>x!==b);update()};l.append(n);bs.append(l)}
  form.append(bs);
  control(form,'Development seeds (comma-separated)',pool.dev_seeds.join(','),v=>{pool.dev_seeds=v.split(',').map(x=>x.trim()===''?null:Number(x))});
  control(form,'Budget per trial',pool.budget,v=>pool.budget=v);
  const obj=el('fieldset');obj.append(el('legend','Objective weights · budget use is a penalty'));
  for(const k of ['gain','coverage','efficiency','budget_used'])control(obj,k,pool.objective[k],v=>pool.objective[k]=v);
  form.append(obj);
  control(form,'Search method',pool.search.method,v=>pool.search.method=v,['none','grid','genetic']);
  control(form,'Additional candidates',pool.search.limit,v=>pool.search.limit=v);
  control(form,'Search seed',pool.search.seed,v=>pool.search.seed=v);
  fields.append(form);renderGuide();
 }
 e.oninput=()=>{reset();editFields()};
 example.onclick=async()=>{if(e.value&&!confirm('Replace the unsaved strategy draft?'))return;try{const p=await api('strategy_pool_example');if(!e.isConnected)return;e.value=JSON.stringify(p,null,2);reset();editFields();guideCompleted('strategy-example')}catch(err){note.textContent=err.message}};
 validate.onclick=async()=>{const source=e.value;try{const p=JSON.parse(source);const v=await api('strategy_pool_validate',{pool:p});if(!e.isConnected||e.value!==source)return;checked=v;strategyChecked=v;download.disabled=false;run.disabled=false;outcome.replaceChildren(el('p','Frozen pool '+v.id.slice(0,12)+' · at most '+v.trials+' matched trials'));guideCompleted('strategy-validate')}catch(err){note.textContent=err.message}};
 download.onclick=()=>{if(checked){saveJSON('strategy-pool.json',checked.pool);guideCompleted('strategy-download')}};
 const metrics=panel('2 · Interpret metrics and search');metrics.dataset.guideArea='strategy-metrics';
 metrics.append(el('p','Gain = synthetic discoveries / 24 tasks; coverage = visited groups / 4; efficiency = discoveries / spent units; budget_used = spent / allowed (lower is better). Weights define the scalar objective; the Pareto front retains trade-offs. Compare paired deltas against your baseline for each benchmark, not only aggregate ranking.'));
 metrics.append(el('p','Grid search samples distinct weight ratios; genetic search selects from four leading candidates, crosses their weights and mutates one bounded integer. Both use development results. PSO, gradient ascent and ACO require additional typed encodings and are not implemented.'));
 const report=panel('3 · Compare results');report.dataset.guideArea='strategy-results';report.dataset.guideTarget='strategy-results';
 function show(){report.replaceChildren(el('h2','3 · Compare results'));if(!strategyReport){report.append(el('p','Validate and run a pool to see results.'));return}
  const v=strategyReport;report.append(el('p',v.warning),el('p','Pareto front: '+v.pareto.join(', ')));
  const table=el('table'),head=el('tr');for(const t of ['Candidate','Objective','Gain','Coverage','Efficiency','Budget used'])head.append(el('th',t));table.append(head);
  for(const x of v.leaderboard){const row=el('tr');for(const t of [x.candidate.name,x.objective,...['gain','coverage','efficiency','budget_used'].map(k=>x.metrics[k])])row.append(el('td',typeof t==='number'?t.toFixed(3):t));table.append(row)}report.append(table);
  raw(report,'Paired differences by benchmark',v.paired);raw(report,'Search lineage',v.lineage);raw(report,'Equivalent weight ratios (negative controls)',v.equivalent_policies);
  const save=el('button','Download full result and traces');save.onclick=()=>saveJSON('strategy-pool-result.json',v);report.append(save);
 }
 run.onclick=async()=>{if(!checked)return;const source=e.value;run.disabled=true;try{const v=await api('strategy_pool_run',{pool:checked.pool,id:checked.id});if(!e.isConnected||e.value!==source||!checked||checked.id!==v.pool_sha256)return;strategyReport=v;show();guideCompleted('strategy-run')}catch(err){note.textContent=err.message}finally{run.disabled=!checked}};
 const cli=panel('4 · Longer research process');cli.dataset.guideArea='strategy-cli';cli.dataset.guideTarget='strategy-cli';
 cli.append(el('p','For a durable pre-execution ledger, save the pool and run this separate CLI with a fresh output directory. The current finite synthetic suite is deliberately cheap, not an all-night native campaign.'),el('pre','python -m workbench.strategy_pool strategy-pool.json ../strategy-pool-01'),el('p','After comparing development strategies, freeze a new independent validation campaign. Do not optimise on it or treat synthetic winners as validated native policies.'));
 show();editFields();
 tournamentLab(()=>strategyChecked?.pool);
}


let tournamentDraft='',tournamentCheck=null,tournamentReport=null;
function tournamentLab(getPool){
 const p=panel('5 · Compare optimisers');p.dataset.guideArea='tournament';
 p.append(el('p','Test random, combinatorial, genetic and quantised particle swarm search under equal evaluation budgets. The conditional policy can reward unvisited groups and prioritise cheaper tasks late in the budget. Search cannot see separate evaluation seed outcomes.'));
 const sample=el('button','Build tournament from current pool');sample.dataset.guideTarget='tournament-example';p.append(sample);
 const e=el('textarea');e.rows=15;e.value=tournamentDraft;e.setAttribute('aria-label','Tournament declaration JSON');p.append(e);
 const status=el('div');p.append(status);
 const check=el('button','Validate and freeze study');check.dataset.guideTarget='tournament-validate';p.append(check);
 const save=el('button','Download frozen study');save.dataset.guideTarget='tournament-save';p.append(save);
 const run=el('button','Compare optimisers and evaluate selected policies');run.dataset.guideTarget='tournament-run';p.append(run);
 const output=panel('6 · Optimiser comparison');output.dataset.guideArea='tournament-results';output.dataset.guideTarget='tournament-results';
 function show(){
  save.disabled=!tournamentCheck;run.disabled=!tournamentCheck;
  status.replaceChildren(el('p',tournamentCheck?'Study '+tournamentCheck.id.slice(0,12)+' · '+tournamentCheck.trials+' synthetic trials':'Unvalidated draft'));
  output.replaceChildren(el('h2','6 · Optimiser comparison'));
  if(!tournamentReport){output.append(el('p','No current tournament result.'));return}
  const v=tournamentReport;output.append(el('p',v.warning));
  const table=el('table'),head=el('tr');
  for(const x of ['Optimiser','Development','Evaluation','Δ vs baseline','Evaluations / search','Fallbacks'])head.append(el('th',x));table.append(head);
  for(const a of v.summary){const row=el('tr');for(const x of [a.method,a.mean_development.toFixed(3),a.mean_evaluation.toFixed(3),a.mean_evaluation_delta.toFixed(3),a.evaluations_per_search,a.total_fallbacks])row.append(el('td',String(x)));table.append(row)}output.append(table);
  for(const a of v.arms){raw(output,a.method+' · search seed '+a.search_seed,{winner:a.winner.weights,search:a.history,paired:a.paired})}
  const b=el('button','Download tournament report');b.onclick=()=>saveJSON('strategy-tournament-result.json',v);output.append(b);
 }
 function reset(){tournamentDraft=e.value;tournamentCheck=null;tournamentReport=null;show();guideInvalidated('tournament-validate','tournament-save','tournament-run')}
 e.oninput=reset;
 sample.onclick=async()=>{if(e.value&&!confirm('Replace the unsaved tournament?'))return;try{const pool=getPool();const v=await api('strategy_tournament_example',pool?{pool}:{});if(!e.isConnected)return;e.value=JSON.stringify(v,null,2);reset();guideCompleted('tournament-example')}catch(err){note.textContent=err.message}};
 check.onclick=async()=>{const source=e.value;try{const v=await api('strategy_tournament_validate',{study:JSON.parse(source)});if(!e.isConnected||e.value!==source)return;tournamentCheck=v;show();guideCompleted('tournament-validate')}catch(err){note.textContent=err.message}};
 save.onclick=()=>{if(tournamentCheck){saveJSON('strategy-tournament.json',tournamentCheck.study);guideCompleted('tournament-save')}};
 run.onclick=async()=>{const frozen=tournamentCheck;if(!frozen)return;run.disabled=true;try{const v=await api('strategy_tournament_run',{study:frozen.study,id:frozen.id});if(!e.isConnected||tournamentCheck!==frozen||v.study_sha256!==frozen.id)return;tournamentReport=v;show();guideCompleted('tournament-run')}catch(err){note.textContent=err.message}finally{run.disabled=!tournamentCheck}};
 p.append(el('p','For durable candidate intents and outcomes:'),el('pre','python -m workbench.tournament_session start strategy-tournament.json ../strategy-study-01\npython -m workbench.tournament_session resume ../strategy-study-01\npython -m workbench.tournament_session verify ../strategy-study-01'));
 show();
}
