// Frozen development campaigns and the evidence needed to design their follow-ups.
function autoWorkDesk() {
 const campaigns = {both:'Both campaigns', context:'Context switch', ladder:'Black-box ladder'};
 const profiles = {smoke:'Smoke', development:'Development'};
 const setup = panel('Collect experimental evidence');
 setup.append(el('p', 'Run the local CPU simulator with the frozen controls. Each run keeps its raw measurements, source fingerprints and execution logs.'));
 const form = el('form');
 field(form, 'selection', 'Campaign', Object.keys(campaigns), 'both');
 field(form, 'profile', 'Profile', Object.keys(profiles), 'smoke');
 for (const select of form.querySelectorAll('select')) {
  const isCampaign = select.name === 'selection';
  const labels = isCampaign ? campaigns : profiles;
  select.setAttribute('aria-label', isCampaign ? 'Campaign' : 'Profile');
  for (const option of select.options) option.textContent = labels[option.value];
 }
 const start = el('button', 'Queue experiments');
 start.className = 'primary';
 const scope = el('p');
 scope.id = 'auto-work-scope';
 for (const select of form.querySelectorAll('select')) select.setAttribute('aria-describedby', scope.id);
 form.append(start);
 setup.append(form, scope);
 const describe = () => {
  const {selection, profile} = form.elements;
  const full = profile.value === 'development';
  const details = [];
  if (selection.value !== 'ladder') details.push(full ?
   '9 context-switch shards (c03, c04 and c06 with seeds 9–11)' :
   '1 context-switch shard (c03, seed 9)');
  if (selection.value !== 'context') details.push(full ?
   '18 black-box contexts and the upstream regression suites' :
   '1 black-box context (seed 0, amplitude 0.85, fixed8)');
  scope.textContent = details.join(' plus ') + (full ? '. This run may take hours.' : '.');
 };
 form.onchange = describe;
 describe();

 const history = panel('Runs and evidence');
 const message = el('p');
 message.setAttribute('role', 'status');
 const listing = el('div');
 const refreshRuns = el('button', 'Refresh run status');
 refreshRuns.type = 'button';
 history.append(message, refreshRuns, listing);
 let poll, lastState;

 async function loadRuns() {
  clearTimeout(poll);
  try {
   const state = await api('auto_work_status');
   if (!history.isConnected) return;
   if (JSON.stringify(state) !== lastState) {
    lastState = JSON.stringify(state);
    const focused = listing.contains(document.activeElement) && document.activeElement.dataset.runAction;
    const expanded = new Set([...listing.querySelectorAll('details[open]')].map(item => item.dataset.run));
    listing.replaceChildren();
    if (!state.runs.length) listing.append(el('p', 'Queue a campaign to begin collecting evidence.'));
    if (state.paused) listing.append(el('p', 'New work is paused. Resume from the Research desk.'));
    for (const run of state.runs) {
     const article = el('section');
     const title = campaigns[run.selection] + ' · ' + profiles[run.profile];
     article.append(el('h3', title), el('p', run.status + ' · ' + run.id.slice(0,12)));
     for (const [name, lines] of Object.entries(run.progress)) {
      article.append(el('h4', campaigns[name]), el('pre', lines.join('\n')));
     }
     if (run.evidence) {
      showEvidence(article, run.evidence, campaigns);
      raw(article, 'Verified summaries and counterexamples', run.evidence.campaigns);
      const details = article.querySelector('details');
      details.dataset.run = run.id;
      details.open = expanded.has(run.id);
     }
     if (run.archive) {
      const button = el('button', 'Download evidence ZIP');
      button.dataset.runAction = run.id + '-download';
      button.onclick = async () => {
       button.disabled = true;
       try {
        const response = await fetch('/auto-work-evidence/' + run.id,
                                     {headers:{'X-NSR-Workbench':'1'}});
        if (!response.ok) throw Error('Could not download the evidence ZIP');
        const url = URL.createObjectURL(await response.blob());
        const link = el('a');
        link.href = url;
        link.download = 'nsr-auto-work-' + run.id.slice(0,12) + '.zip';
        link.click();
        setTimeout(() => URL.revokeObjectURL(url), 1000);
       } catch (err) {
        message.textContent = err.message;
       } finally {
        button.disabled = false;
       }
      };
      article.append(button);
     }
     if (run.status === 'failed') {
      const button = el('button', 'Retry in the same folder');
      button.dataset.runAction = run.id + '-retry';
      button.onclick = async () => {
       button.disabled = true;
       try {
        await api('auto_work_retry', {id:run.id});
        message.textContent = 'Run queued for retry.';
        await loadRuns();
       } catch (err) {
        message.textContent = err.message;
       } finally {
        button.disabled = false;
       }
      };
      article.append(button);
     }
     listing.append(article);
    }
    if (focused) [...listing.querySelectorAll('button')].find(item => item.dataset.runAction === focused)?.focus();
   }
  } catch (err) {
   if (history.isConnected) message.textContent = err.message;
  } finally {
   if (history.isConnected) poll = setTimeout(loadRuns, 5000);
  }
 }
 form.onsubmit = async event => {
  event.preventDefault();
  start.disabled = true;
  try {
   const run = await api('auto_work_start', Object.fromEntries(new FormData(form)));
   message.textContent = 'Run requested · ' + run.id.slice(0,12);
   await loadRuns();
  } catch (err) {
   message.textContent = err.message;
  } finally {
   start.disabled = false;
  }
 };
 refreshRuns.onclick = loadRuns;
 loadRuns();

 const next = panel('Design the next experiment');
 function destination(label, tab, description) {
  const paragraph = el('p', description + ' ');
  const button = el('button', label);
  button.onclick = () => openTab(tab);
  paragraph.append(button);
  next.append(paragraph);
 }
 destination('Object design', 'design',
  'Freeze competing routes and export distinguishing inputs. For an unseen composite, keep that plan with isolated and live/cut measurements of delivered spikes, recovery, clamping and count margins.');
 destination('Research frontier', 'frontier',
  'Use the context-switch results to choose new amplitudes, carrier phase and frequency, noise, input history and switch timing. Keep matched fresh-state and sham controls and freeze predictions before collecting confirmation data.');
 destination('Reciprocal exchange inspector', 'interfaces',
  'To test a measured communication channel, capture clocked raw windows, expected and alternate decodes, authority decisions and returned frames. The inspector provides the symbolic reference.');
 const related = el('ul');
 const repository = 'https://github.com/Troy-Osborne/NeuromorphicScheduleReasoner/blob/main/';
 for (const [label, href, description] of [
  ['Signal instrument', '/instrument', 'Export trace observations with their source and clock.'],
  ['Temporal compilation research', repository + 'docs/temporal_compilation_research_track.md', 'Compare readiness, state handover and resource costs against a fixed baseline.'],
  ['Euler theory atlas', repository + 'research/euler_atlas/README.md', 'Keep finite countermodels and replayed certificates with each reference claim.'],
  ['Campaign progress tool', repository + 'docs/RESOURCE_AWARE_EXECUTION_V1.md', 'Review timing and receipts from existing native batches.'],
  ['Repertoire campaign', repository + 'docs/REPERTOIRE_CAMPAIGN_V1.md', 'Review earlier trial grids before repeating discovery or relay measurements.'],
 ]) {
  const item = el('li');
  const link = el('a', label);
  link.href = href;
  item.append(link, document.createTextNode(' · ' + description));
  related.append(item);
 }
 next.append(related);
}

function showEvidence(section, evidence, campaigns) {
 if (evidence.error) section.append(el('p', evidence.error));
 for (const [name, result] of Object.entries(evidence.campaigns)) {
  section.append(el('h4', campaigns[name]));
  if (result.error) section.append(el('p', result.error));
  if (result.exit_code) section.append(el('p', 'Runner exit code ' + result.exit_code + '. See the log in the evidence ZIP.'));
  if (result.completed === undefined) continue;
  const unit = name === 'context' ? 'shards' : 'contexts';
  section.append(el('p', result.completed + '/' + result.planned + ' verified ' + unit));
  if (name === 'context') {
   const rows = result.shards.flatMap(shard => shard.counterexamples);
   if (rows.length) {
    const first = rows[0];
    section.append(el('p', rows.length + ' trajectories differ from a prediction or control. Start with input ' +
     first.input.join('') + ' at amplitudes ' + first.source + ' → ' + first.target + ' → ' + first.source +
     '. Inspect the three epochs and matched fresh control in the ZIP.'));
   } else if (result.completed) {
    section.append(el('p', 'All verified trajectories matched the predicted endpoints, fresh controls and return controls on this grid.'));
   }
  } else {
   const decisions = Object.values(result.decisions);
   const failures = decisions.filter(decision => decision.status === 'revise_prediction');
   if (failures.length) {
    const first = failures[0];
    section.append(el('p', failures.length + ' contexts stopped at a counterexample. The first was ' + first.last +
     ', ' + first.first.row + ' (' + first.first.reasons.join(', ') + ').'));
    const {prediction, observed_count: observed} = first.first;
    if (prediction.count !== undefined) {
     section.append(el('p', 'Predicted ' + prediction.count + ' output spikes. Measured ' + observed + '.'));
    }
   } else if (decisions.length) {
    section.append(el('p', 'All verified contexts reached the four-input grid.'));
   }
  }
 }
}
