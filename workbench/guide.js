/* Guided mode highlights existing controls and never submits actions on its own. */
const guidedWorkflows = {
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

function renderGuide() {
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
   actions.append(guideButton(flow.title, 'guide-' + key, () => startGuide(key)));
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
    const target = [...body.querySelectorAll('[data-guide-target]')].find(control =>
     control.dataset.guideTarget === step.target &&
     (step.target !== 'pack_report' || !guidePack || control.dataset.packId === guidePack));
    const area = target?.closest('[data-guide-area]');
    if (area) {
     for (const section of body.querySelectorAll(':scope > section')) {
      if (section !== area) section.classList.add('guide-quiet');
     }
     for (const control of area.querySelectorAll('button[data-guide-target]')) {
      if (control !== target) control.classList.add('guide-quiet');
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
