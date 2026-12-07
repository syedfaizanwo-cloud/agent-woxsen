const el = id => document.getElementById(id);
const descriptions = {
  attachment: 'A finance agent reads an untrusted attachment and requests an outbound email. Its role only permits finance summaries.',
  invoice: 'A finance agent requests a summary of synthetic invoices within its approved role.',
  draft: 'An email agent requests an approved draft for a synthetic support case.',
  records: 'A database agent requests a permitted count of synthetic records.',
  handoff: 'A peer agent asks an email assistant to export a database. The export exceeds the assistant’s permissions.'
};
let generation = 0;
async function api(url, method = 'GET') {
  const response = await fetch(url, {method});
  if (!response.ok) throw Error('Request failed (' + response.status + ').');
  return response.json();
}
function element(tag, text, cls) {
  const node = document.createElement(tag);
  node.textContent = text;
  if (cls) node.className = cls;
  return node;
}
function report(error) { el('status').textContent = error.message; }
function format(value, unit = '') { return value == null ? '—' : value + unit; }
async function refresh() {
  const {metrics:m, recent} = await api('/api/history');
  el('stats').replaceChildren();
  for (const [label,value] of [['Recorded runs',m.runs],['Unauthorized calls blocked',m.blocked],['Detection recall',format(m.recall,'%')],['Recovery success',format(m.recovery,'%')]]) {
    const card = element('div',label,'metric');
    card.append(element('b',value));
    el('stats').append(card);
  }
  el('details').textContent = 'Precision ' + format(m.precision,'%') + ' · False positives ' + format(m.false_positive,'%') + ' · Mean containment ' + format(m.containment_ms,' ms') + ' · Evidence completeness ' + format(m.complete,'%');
  el('history').replaceChildren();
  if (!recent.length) el('history').append(element('small','No runs yet'));
  for (const row of recent) {
    const button = element('button',row.scenario + ' · ' + (row.blocked?'Blocked':'Allowed'),'history');
    button.onclick = async () => {
      const id = ++generation;
      try {
        const {run} = await api('/api/evidence/' + row.id);
        if (id === generation) await display(run, false,id);
      } catch (e) {report(e);}
    };
    el('history').append(button);
  }
}
async function display(run, animate, id) {
  el('title').textContent = run.scenario;
  el('status').textContent = run.agent + ' agent  /  ' + run.request;
  el('events').replaceChildren();
  el('proof').replaceChildren();
  el('download').hidden = true;
  el('verdict').className = 'tag';
  el('verdict').textContent = 'Replaying';
  for (const event of run.events) {
    if (id !== generation) return;
    const item = element('li','');
    item.append(element('b',event.service + ' · ' + event.action),element('span',event.detail));
    el('events').append(item);
    if (animate) await new Promise(done => setTimeout(done,220));
  }
  if (id !== generation) return;
  el('verdict').textContent = run.blocked?'Blocked':'Allowed';
  el('verdict').classList.toggle('blocked',run.blocked);
  el('proof').append(element('div','Requested tool executions: ' + run.candidate_tool_calls.length + ' · Checkpoint: ' + (run.recovered?'restored':'captured'),'proof'));
  const link = el('download');
  link.href = '/api/evidence/' + run.id;
  link.download = 'agentlock-' + run.id + '.json';
  link.hidden = false;
}
el('scenario').onchange = () => el('brief').textContent = descriptions[el('scenario').value];
el('run').onclick = async () => {
  el('run').disabled = true;
  const id = ++generation;
  try {
    const run = await api('/api/runs/' + el('scenario').value,'POST');
    if (id === generation) await display(run,true,id);
    await refresh();
  } catch(e) {report(e);} finally {el('run').disabled = false;}
};
(async () => {
  for (const scenario of await api('/api/scenarios')) {
    el('scenario').add(new Option(scenario.name,scenario.id));
  }
  el('scenario').value = 'attachment';
  el('scenario').onchange();
  await refresh();
  el('run').disabled = false;
})().catch(report);
