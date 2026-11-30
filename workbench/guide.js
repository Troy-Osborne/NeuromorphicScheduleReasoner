/* Guided mode highlights existing controls and never submits actions on its own. */
const guidedWorkflows = {
 optimiser_tournament: {
  title:'Advanced · Compare and validate optimisers',
  steps:[
   {tab:'strategy_pool',target:'tournament-example',title:'Build a matched optimiser tournament',hint:'Use a validated pool or the teaching default. All optimisers start from identical human policies and get the same number of additional evaluations.'},
   {tab:'strategy_pool',target:'tournament-validate',title:'Separate search from evaluation',hint:'Set search_seeds, evaluations and disjoint evaluation_seeds. The search selects every winner before evaluation starts. Reused evaluation seeds are not proven fresh.'},
   {tab:'strategy_pool',target:'tournament-save',title:'Freeze the design',hint:'Download the study. For persistent intents and outcomes, use the tournament session CLI rather than the browser. Resume reuses completed evaluations, and Verify independently recomputes them.'},
   {tab:'strategy_pool',target:'tournament-run',title:'Compare algorithms under equal budgets',hint:'Random is the baseline. Combinatorial traverses legal ratios; genetic crosses and mutates; quantised PSO tracks particle and global best. Duplicate proposals fall back to distinct random and are counted.'},
   {tab:'strategy_pool',target:'tournament-results',title:'Compare development and evaluation',manual:true,hint:'Inspect seed-specific paired differences, fallback counts and the gap between development and evaluation. The evaluation tasks are shared, not independent across search replicates.'}
  ],finish:'Retain the study, selected policies and traces. Do not deploy synthetic winners to native scheduling.'
 },
 strategy_metrics: {
  title:'Advanced · Design objectives and metrics',
  steps:[
   {tab:'strategy_pool',target:'strategy-example',title:'Load a reference pool',hint:'Use a fixed baseline and a competing policy; all candidates have the same synthetic tasks and budget.'},
   {tab:'strategy_pool',target:'strategy-validate',title:'Choose the objective before observing results',hint:'Increase gain for discovering useful tasks, coverage for diversity, efficiency for gain per compute unit, or budget_used to penalise spending. Set search.method to none for a clean policy comparison.'},
   {tab:'strategy_pool',target:'strategy-run',title:'Evaluate the fixed objectives',hint:'Compare policies without changing the objective or seeds during the evaluation.'},
   {tab:'strategy_pool',target:'strategy-results',title:'Inspect conflicts between metrics',manual:true,hint:'A scalar winner may be dominated on a particular benchmark. Inspect all paired metric deltas and the Pareto set. If you change the objective now, it becomes a new development experiment.'}
  ],finish:'Freeze a separate validation plan before interpreting an optimised result as an improvement.'
 },
 strategy_overnight: {
  title:'Advanced · Prepare a native overnight session',
  steps:[
   {tab:'strategy_pool',target:'strategy-cli',title:'Separate the native run from policy learning',manual:true,hint:'The strategy pool CLI performs cheap synthetic experiments. The resumable G0/G1 overnight session (fixed, diversity or adaptive policy) runs the physical development agenda only after preflight. Do not run both against a competing native worker.'},
   {tab:'strategy_pool',target:'strategy-cli',title:'Review the compute envelope',manual:true,hint:'Choose a fresh output directory, clean LF checkout, tested dependencies and an explicit budget. Admission control is not a hard process-tree shutdown. Test local recovery before unattended work. A resume uses an explicit new time budget, checks completed receipts and stops at recorded failures.'},
   {tab:'strategy_pool',target:'strategy-cli',title:'Plan your morning review',manual:true,hint:'Retain the ledger, summary, native manifests, raw results and receipts. Unknown and failed outcomes are not passes. Holdouts are not available for optimisation.'}
  ],finish:'The guide does not launch native jobs. Use the reviewed native CLI only after local readiness checks.'
 },
 strategy_pool: {
  title:'Advanced · Design a strategy pool',
  steps:[
   {tab:'strategy_pool',target:'strategy-example',title:'Declare competing policies',hint:'Load the example. Importance, uncertainty and cheapness are three policy weights; name the baseline and change a single factor at first.'},
   {tab:'strategy_pool',target:'strategy-validate',title:'Preregister a fair comparison',hint:'Choose two or three task families, shared development seeds, fixed budget and metric weights. Validate the exact pool.'},
   {tab:'strategy_pool',target:'strategy-download',title:'Freeze the declaration',hint:'Download your validated pool before running it. Keep a copy of the objective and search budget.'},
   {tab:'strategy_pool',target:'strategy-run',title:'Run a matched development A/B comparison',hint:'Each candidate sees identical task instances and budget. This is synthetic development evidence only.'},
   {tab:'strategy_pool',target:'strategy-results',title:'Interpret trade-offs',manual:true,hint:'Compare within-seed differences by benchmark, and inspect the Pareto front rather than assuming the scalar winner is universally best.'},
   {tab:'strategy_pool',target:'strategy-cli',title:'Plan a durable run',manual:true,hint:'Use the CLI to journal intents and outcomes to disk. Freeze independent validation before testing a selected strategy.'}
  ],finish:'You have designed a reproducible strategy experiment. Do not deploy a winner to native research without independent validation.'
 },
 strategy_search: {
  title:'Advanced · Improve strategies with search',
  steps:[
   {tab:'strategy_pool',target:'strategy-example',title:'Start with human candidates',hint:'Load the teaching pool. Preserve the baseline; use distinct policies to make meaningful comparisons.'},
   {tab:'strategy_pool',target:'strategy-validate',title:'Choose a search encoding',hint:'Set search.method to grid or genetic, limit to a fixed candidate budget, and seed the optimiser. Grid explores discrete ratios; genetic crosses and mutates leading candidates. PSO, gradients and ACO are future adapters.'},
   {tab:'strategy_pool',target:'strategy-run',title:'Search within the development suite',hint:'Compare generated candidates using the same paired benchmark grid. No native experiments or held-out data are touched.'},
   {tab:'strategy_pool',target:'strategy-results',title:'Review lineage and selection bias',manual:true,hint:'Inspect parents, metrics and Pareto trade-offs. Compare equal-budget optimisers using fresh search seeds in a future study; a selected winner needs an independent validation suite.'}
  ],finish:'Export results and seed new candidate pools, retaining baseline and provenance.'
 },
 history: {
  title:'Find out what actually ran',
  steps:[
   {tab:'native',target:'run-history',title:'Read the last recorded state',manual:true,
    hint:'Queued means waiting. Running means the worker claimed the run. After a power outage this label can persist. Choose Inspect job receipts to see which jobs finished. Expand Latest log and Run event history for context.'},
   {tab:'native',target:'run-history',title:'Distinguish completion from an observation',manual:true,
    hint:'Look for a completion receipt for each job. An intent records a start. An unstable measurement can still have a complete receipt. A missing receipt leaves the outcome unknown.'},
   {tab:'preferences',target:'storage-active',title:'Locate the evidence',manual:true,
    hint:'Use the displayed batches folder to find job receipts and results. Archive packs and sprint reports using their save controls.'}
  ],finish:'Record the run ID and the last job with a receipt when reporting an interruption.'
 },
 design: {
  title:'Develop an object from candidate paths',
  steps:[
   {tab:'design',target:'design-declare',title:'Declare the behaviour',hint:'Try the carry detector as supplied, or name a new object and tick its desired output rows.'},
   {tab:'design',target:'design-save',title:'Propose a candidate path',hint:'Name the route and explain your prediction. Try full_adder_carry with A, B, N. Click Add component, then save.'},
   {tab:'design',target:'design-check',title:'Test the proposed construction',hint:'Run the generated experiment. Inspect mismatching inputs and the physical tests still owed.'},
   {tab:'design',target:'design-fork',title:'Compare an alternative',hint:'Choose a route as a starting point. For the carry example, replace the final stage with full_adder_sum, save separately and test. Inspect the input that separates the two.',manual:true}
  ],finish:'Your object, competing routes and symbolic receipts are stored together in Object design.'
 },
 quick: {
  title: 'Run a quick check',
  steps: [
   {tab:'packs', area:'pack-editor', target:'pack-example', title:'Load the quick-check pack',
    hint:'Use the bundled four-job pack to check your local runner and receipts.'},
   {tab:'packs', area:'pack-editor', target:'pack_preview', title:'Validate the plan',
    hint:'Check the pinned source files and plan blobs before queuing anything.'},
   {tab:'packs', area:'pack-editor', target:'pack_import', title:'Queue the pack',
    hint:'Import submits the four jobs to your local queue. You can exit here to leave the queue untouched.'},
   {tab:'packs', area:'pack-report', target:'pack_report', title:'Inspect the queue report',
    hint:'Download the current stage status and run history. Refresh later to see what the worker has completed.'}
  ],
  finish:'Follow the four jobs in the native queue. Use the pack report to inspect outcomes after the worker finishes.'
 },
 reduction: {
  title: 'Check a reduction pattern',
  steps: [
   {tab:'patterns', area:'patterns', target:'reduction-example', title:'Load a reduction example',
    hint:'The example combines OR, AND and majority levels in a single Boolean graph.'},
   {tab:'patterns', area:'patterns', target:'reduction_graph', title:'Compile the wiring',
    hint:'Inspect the connections and one-tick delays in the analysis.'},
   {tab:'patterns', area:'patterns', target:'reduction_probe', title:'Run the symbolic cut screen',
    hint:'Compare the live graph and its cut against the independent Boolean reference.'},
   {tab:'patterns', area:'patterns', target:'reduction-results', title:'Read the analysis',
    hint:'Expand Pattern analysis to see the tested input rows and each result.',
    manual:true}
  ],
  finish:'Download the analysis to keep a record of the tested Boolean rows.'
 },
 composite: {
  title: 'Inspect a Boolean composite',
  steps: [
   {tab:'composites', area:'boolean-library', target:'component_check', title:'Check the full-adder carry',
    hint:'Full-adder carry is selected by default. Run the check to see how its half-adders, NOT gates and NAND fit together.'},
   {tab:'composites', area:'boolean-library', target:'component-results', title:'Read the truth table and wiring',
    hint:'A and B are the operand bits. N is carry-in. The output is high when at least two inputs are high. Expand Instances and wiring to see the internal stages.',
    manual:true}
  ],
  finish:'Download the truth table and bindings, or select another gate from the library.'
 }
};

let guideOpen = false;
let walkthrough = null;
let guideIndex = 0;
let guidePack = null;
const guideActionsDone = new Set();

function guideIsOpen() { return guideOpen; }

function toggleGuide() {
 guideOpen = !guideOpen;
 renderGuide();
 const focus = guideOpen ? document.querySelector('#guide h2') : document.querySelector('#guide-toggle');
 focus.focus();
}

function guideCompleted(action, context) {
 if (!guideOpen || !walkthrough) return;
 if (action === 'pack_import') guidePack = context;
 if (action === 'pack_report' && guidePack && context !== guidePack) return;
 guideActionsDone.add(action);
 renderGuide();
}

function guideInvalidated(...actions) {
 if (!walkthrough) return;
 for (const action of actions) guideActionsDone.delete(action);
 renderGuide();
}

function startGuide(key) {
 walkthrough = guidedWorkflows[key];
 guideIndex = 0;
 guidePack = null;
 guideActionsDone.clear();
 if (key === 'composite') {
  componentSelection = 'full_adder_carry';
  componentReport = null;
 }
 active = walkthrough.steps[0].tab;
 render();
 document.querySelector('#guide h2').focus();
}

let hideGuideDistractions = false;

// Weights express interface priority. Confidence describes the stated effect,
// not the probability that a scientific hypothesis is true.
const impactRules = {
 strategy_pool:{
  'tournament-example':['destructive','Replace unsaved study','High','Known','Replaces the current tournament draft, not the saved pool.'],
  'tournament-run':['related','Consume bounded compute','High','Known','Runs synthetic comparisons, not native experiments.'],
  'strategy-remove':['destructive','Remove candidate','High','Known','Removes an unsaved non-baseline candidate; exported pools are unaffected.'],
  'strategy-add':['related','Extend pool','Medium','Known','Adds a candidate to the unsaved declaration.'],
  'strategy-example':['destructive','Replace unsaved pool','High','Known','Loads the teaching example over the current draft.'],
  'strategy-run':['related','Consume bounded compute','High','Known','Runs synthetic development comparisons only; does not queue native work.'],
  'strategy-download':['related','Preserve declaration','High','Known','Exports the validated pool without modifying it.']
 },
 design:{
  'design-add':['related','Build the draft','Medium','Known','Adds one wired component to the current proposal.'],
  'design-undo':['destructive','Remove draft work','High','Known','Removes the last unsaved component from this route.'],
  'design-fork':['related','Change starting point','Medium','Known','Loads saved wiring into the editor and replaces its draft.']
 },
 native:{
  'cancel-run':['destructive','Cancel queued work','High','Known','Prevents this queued run from starting.'],
  'retry-run':['related','Schedule another attempt','Medium','Known','Returns this run to the queue and can consume compute.']
 },
 packs:{
  'pack_import':['related','Queue work','Medium','Known','Creates eligible runs that the worker can claim.']
 },
 patterns:{
  'reduction-example':['related','Replace editor contents','Medium','Known','Loads the example over the current draft.']
 }
};
function clearGuideMarks(){
 for(const label of body.querySelectorAll('.guide-impact-note')){
  const owner=label.previousElementSibling;
  if(owner){
   owner.classList.remove('impact-primary','impact-related','impact-destructive');
   const ids=(owner.getAttribute('aria-describedby')||'').split(' ').filter(id=>id && id!==label.id);
   if(ids.length)owner.setAttribute('aria-describedby',ids.join(' '));else owner.removeAttribute('aria-describedby');
  }
  label.remove();
 }
 for(const node of body.querySelectorAll('.guide-hidden'))node.classList.remove('guide-hidden');
}
function markImpact(control,rule,index){
 const [kind,title,weight,confidence,reason]=rule;
 control.classList.add('impact-'+kind);
 const label=el('span');label.className='guide-impact-note impact-'+kind;label.id='guide-impact-'+index;
 label.append(el('strong',title),el('small','Priority '+weight+' · confidence '+confidence),el('span',reason));
 control.after(label);
 control.setAttribute('aria-describedby',[control.getAttribute('aria-describedby'),label.id].filter(Boolean).join(' '));
}
function renderGuide() {
 clearGuideMarks();
 const guide = document.querySelector('#guide');
 const toggle = document.querySelector('#guide-toggle');
 const focusId = guide.contains(document.activeElement) && document.activeElement.id;
 const wasFocused = guide.contains(document.activeElement);
 guide.hidden = !guideOpen;
 toggle.setAttribute('aria-expanded', String(guideOpen));
 for (const marked of document.querySelectorAll('.guide-quiet, .guide-current')) {
  marked.classList.remove('guide-quiet', 'guide-current');
 }
 if (!guideOpen) return;
 const heading = el('h2', walkthrough?.title || 'Choose a walkthrough');
 heading.tabIndex = -1;
 heading.id = 'guide-title';
 const header = el('div');
 header.className = 'guide-heading';
 header.append(heading, guideButton('Exit guide', 'guide-exit', toggleGuide));
 guide.replaceChildren(header);
 const actions = el('div');
 actions.className = 'guide-actions';
 if (!walkthrough) {
  guide.append(el('p', 'Follow highlighted controls and read tips as you go.'));
  for (const [key, flow] of Object.entries(guidedWorkflows)) {
   const choice=guideButton(flow.title, 'guide-' + key, () => startGuide(key));
   choice.disabled=!model;
   actions.append(choice);
  }
 } else {
  const step = walkthrough.steps[guideIndex];
  if (!step) {
   guide.append(el('p', walkthrough.finish));
   actions.append(guideButton('Done', 'guide-done', toggleGuide));
  } else {
   const progress = el('progress');
   progress.max = walkthrough.steps.length;
   progress.value = guideIndex + 1;
   progress.setAttribute('aria-label', 'Walkthrough step');
   const title = el('p', 'Step ' + (guideIndex + 1) + ' of ' + progress.max + ' · ' + step.title);
   title.className = 'guide-step';
   guide.append(progress, title, el('p', step.hint));
   if (active === step.tab) {
    const markedControls=[...body.querySelectorAll('button[data-guide-target]')];
    markedControls.forEach((control,i)=>{
     const id=control.dataset.guideTarget;
     const impact=control.dataset.replacesDraft==='yes'
      ? ['destructive','Replace unsaved route','High','Known','Replaces current draft wiring and rationale. Saved worlds remain available.']
      : impactRules[active]?.[id];
     if(impact?.[0]==='destructive')markImpact(control,impact,i);
     else if(id===step.target && (id!=='pack_report'||!guidePack||control.dataset.packId===guidePack))
      markImpact(control,['primary','Current step','High','Guide rule',step.title+(impact?' · '+impact[4]:'')],i);
     else if(impact)markImpact(control,impact,i);
    });
    const target = [...body.querySelectorAll('[data-guide-target]')].find(control =>
     control.dataset.guideTarget === step.target &&
     (step.target !== 'pack_report' || !guidePack || control.dataset.packId === guidePack));
    const area = target?.closest('[data-guide-area]');
    if (area) {
     for (const section of body.querySelectorAll(':scope > section')) {
      if(section!==area && !section.querySelector('.guide-impact-note')){
        section.classList.add(hideGuideDistractions?'guide-hidden':'guide-quiet');
      }
     }
     for (const control of area.querySelectorAll('button[data-guide-target]')) {
      if(control!==target && !control.nextElementSibling?.classList.contains('guide-impact-note'))control.classList.add('guide-quiet');
     }
     target.classList.add('guide-current');
     actions.append(guideButton('Go to highlighted area', 'guide-focus', () => {
      const focus = target.matches('button, input, select, textarea') ? target : (target.querySelector('summary') || target);
      (focus?.disabled ? area.querySelector('textarea') : focus)?.focus();
      target.scrollIntoView({block:'nearest', inline:'nearest'});
     }));
    }
   } else {
    actions.append(guideButton('Return to this step', 'guide-return', () => openTab(step.tab)));
   }
   const focusMode=guideButton(hideGuideDistractions?'Show other panels':'Hide distracting panels','guide-focus-mode',()=>{
    hideGuideDistractions=!hideGuideDistractions;renderGuide();
   });
   focusMode.setAttribute('aria-pressed',String(hideGuideDistractions));actions.append(focusMode);
   const next = guideButton('Continue', 'guide-next', () => moveGuide(1));
   next.className = 'primary';
   next.disabled = !step.manual && !guideActionsDone.has(step.target);
   actions.append(next);
  }
  if (guideIndex > 0) actions.append(guideButton('Back', 'guide-back', () => moveGuide(-1)));
  actions.append(guideButton('Choose another walkthrough', 'guide-choose', () => {
   walkthrough = null;
   renderGuide();
  }));
 }
 guide.append(actions);
 if (wasFocused) (document.getElementById(focusId) || heading).focus();
}

function guideButton(label, id, handler) {
 const button = el('button', label);
 button.id = id;
 button.type = 'button';
 button.onclick = handler;
 return button;
}

function moveGuide(direction) {
 guideIndex += direction;
 const step = walkthrough.steps[guideIndex];
 if (step && active !== step.tab) {
  active = step.tab;
  render();
 } else {
  renderGuide();
 }
 document.querySelector('#guide h2').focus();
}
