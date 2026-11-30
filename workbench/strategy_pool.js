/* Strategy learning laboratory: bounded, synthetic, no native queue actions. */
let strategyDraft='', strategyReport=null;
function strategyLab(){
 const intro=panel('Design an overnight strategy pool');
 intro.dataset.guideArea='strategy-intro';
 intro.append(el('p','Two different modes: the reviewed G0/G1 overnight runner performs native research. This laboratory compares scheduling policies on synthetic development tasks. Optimisation here cannot validate physical results or change evidence gates.'));
 const native=el('pre','python -m workbench.overnight_research ../nsr-night-01 --hours 8');
 intro.append(el('p','Native overnight command (requires reviewed governance PR #62, local tests and a clean checkout):'),native);
 const editor=panel('1 · Declare candidates and a fair test');editor.dataset.guideArea='strategy-editor';
 const desc=el('p','Each strategy has integer weights (0–4) for importance, uncertainty and cheapness. Choose a baseline, at least two benchmark families and shared development seeds. Every policy gets the same budget and tasks.');
 editor.append(desc);
 const example=el('button','Load teaching example');example.dataset.guideTarget='strategy-example';editor.append(example);
 const e=el('textarea');e.rows=18;e.value=strategyDraft;e.setAttribute('aria-label','Strategy pool JSON');editor.append(e);
 const outcome=el('div');editor.append(outcome);
 const validate=el('button','Validate frozen pool');validate.dataset.guideTarget='strategy-validate';editor.append(validate);
 const download=el('button','Download pool');download.dataset.guideTarget='strategy-download';download.disabled=true;editor.append(download);
 const run=el('button','Run bounded development comparison');run.dataset.guideTarget='strategy-run';run.disabled=true;editor.append(run);
 let checked=null;
 function reset(){strategyDraft=e.value;checked=null;strategyReport=null;download.disabled=true;run.disabled=true;outcome.replaceChildren();guideInvalidated('strategy-validate','strategy-download','strategy-run');}
 e.oninput=reset;
 example.onclick=async()=>{if(e.value&&!confirm('Replace the unsaved strategy draft?'))return;try{const p=await api('strategy_pool_example');if(!e.isConnected)return;e.value=JSON.stringify(p,null,2);reset();guideCompleted('strategy-example')}catch(err){note.textContent=err.message}};
 validate.onclick=async()=>{const source=e.value;try{const p=JSON.parse(source);const v=await api('strategy_pool_validate',{pool:p});if(!e.isConnected||e.value!==source)return;checked=v;download.disabled=false;run.disabled=false;outcome.replaceChildren(el('p','Frozen pool '+v.id.slice(0,12)+' · at most '+v.trials+' matched trials'));guideCompleted('strategy-validate')}catch(err){note.textContent=err.message}};
 download.onclick=()=>{if(checked){saveJSON('strategy-pool.json',checked.pool);guideCompleted('strategy-download')}};
 const metrics=panel('2 · Interpret metrics and search');metrics.dataset.guideArea='strategy-metrics';
 metrics.append(el('p','Gain = synthetic discoveries / 24 tasks; coverage = visited groups / 4; efficiency = discoveries / spent units; budget_used = spent / allowed (lower is better). Weights define the scalar objective; the Pareto front retains trade-offs. Compare paired deltas against your baseline for each benchmark, not only aggregate ranking.'));
 metrics.append(el('p','Grid search samples distinct weight ratios; genetic search selects from four leading candidates, crosses their weights and mutates one bounded integer. Both use development results. PSO, gradient ascent and ACO require additional typed encodings and are not implemented.'));
 const report=panel('3 · Compare results');report.dataset.guideArea='strategy-results';report.dataset.guideTarget='strategy-results';
 function show(){report.replaceChildren(el('h2','3 · Compare results'));if(!strategyReport){report.append(el('p','Validate and run a pool to see results.'));return}
  const v=strategyReport;report.append(el('p',v.warning),el('p','Pareto front: '+v.pareto.join(', ')));
  const table=el('table'),head=el('tr');for(const t of ['Candidate','Objective','Gain','Coverage','Efficiency','Budget used'])head.append(el('th',t));table.append(head);
  for(const x of v.leaderboard){const row=el('tr');for(const t of [x.candidate.name,x.objective,...['gain','coverage','efficiency','budget_used'].map(k=>x.metrics[k])])row.append(el('td',typeof t==='number'?t.toFixed(3):t));table.append(row)}report.append(table);
  raw(report,'Paired differences by benchmark',v.paired);raw(report,'Search lineage',v.lineage);
  const save=el('button','Download full result and traces');save.onclick=()=>saveJSON('strategy-pool-result.json',v);report.append(save);
 }
 run.onclick=async()=>{if(!checked)return;const source=e.value;run.disabled=true;try{const v=await api('strategy_pool_run',{pool:checked.pool,id:checked.id});if(!e.isConnected||e.value!==source)return;strategyReport=v;show();guideCompleted('strategy-run')}catch(err){note.textContent=err.message}finally{run.disabled=!checked}};
 const cli=panel('4 · Longer research process');cli.dataset.guideArea='strategy-cli';cli.dataset.guideTarget='strategy-cli';
 cli.append(el('p','For a durable pre-execution ledger, save the pool and run this separate CLI with a fresh output directory. The current finite synthetic suite is deliberately cheap, not an all-night native campaign.'),el('pre','python -m workbench.strategy_pool strategy-pool.json ../strategy-pool-01'),el('p','After comparing development strategies, freeze a new independent validation campaign. Do not optimise on it or treat synthetic winners as validated native policies.'));
 show();
}
