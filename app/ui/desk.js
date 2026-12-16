// Workbook Builder front end: plain JavaScript, no build step.
// Layer 1: a tab per workflow (and the workbook). Inside a workflow: the left buttons walk a run from its input
// through every round to the finished changes; "Training material" holds one tab per tool or role that learns from
// the teacher's own examples.
'use strict';
const $ = (s, el = document) => el.querySelector(s);
const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const RULES = { rules: 'Rules', mission: 'Mission' };
const GUIDE_LABEL = { evidence: 'How you handle sources and evidence', lenses: 'Your writing lenses', style: 'Your writing style' };
const ACCEPT = { voice: '.txt,.md,.markdown,.html,.htm,.docx,.pdf', text: '.txt,.md,.markdown,.html,.htm,.docx,.pdf', image: 'image/*', mixed: '.txt,.md,.markdown,.html,.htm,.docx,.pdf,image/*' };
const statusLabel = { paused: 'needs you', running: 'working', completed: 'finished', failed: 'failed', cancelled: 'cancelled', unknown: '?' };

let state = {}, runs = [];
let view = { tab: null, nav: 'train', trainTab: null, run: null, step: null, wbTab: 'start', rule: 'rules' };

async function api(name, body = {}) {
    const r = await fetch('/api/' + name, { method: 'POST', headers: { 'Content-Type': 'application/json', 'X-Desk': '1' }, body: JSON.stringify(body) });
    const data = await r.json().catch(() => ({ error: 'The app server did not answer.' }));
    if (data.error) { toast(data.error, true); throw new Error(data.error); }
    return data;
}
function toast(msg, err) {
    const t = $('#toast'); t.textContent = msg; t.className = 'toast' + (err ? ' err' : ''); t.hidden = false;
    clearTimeout(toast.t); toast.t = setTimeout(() => (t.hidden = true), err ? 9000 : 3500);
}
async function busy(btn, fn) { if (btn) btn.disabled = true; try { return await fn(); } finally { if (btn) btn.disabled = false; } }
const wf = id => (state.workflows || []).find(w => w.id === id);

// ------------------------------------------------------------------ layer 1 tabs
function renderTabs() {
    const ids = (state.workflows || []).map(w => w.id);
    const waiting = id => runs.filter(r => r.workflow === id && r.status === 'paused').length;
    $('#wfTabs').innerHTML = ids.map(id => `<button type="button" role="tab" data-tab="${id}" aria-selected="${view.tab === id}">${esc(wf(id).short || wf(id).title)}${waiting(id) ? ` <span class="badge" title="runs waiting for you">${waiting(id)}</span>` : ''}</button>`).join('')
        + `<button type="button" role="tab" data-tab="workbook" class="wbTab" aria-selected="${view.tab === 'workbook'}">Workbook</button>`;
}
$('#wfTabs').addEventListener('click', e => { const b = e.target.closest('[data-tab]'); if (b) go({ tab: b.dataset.tab }); });

function go(change) {
    if (change.tab && change.tab !== view.tab) Object.assign(view, { nav: 'train', trainTab: null, run: null, step: null });
    Object.assign(view, change);
    location.hash = view.tab;
    draw();
}
function draw() {
    renderTabs();
    $('#wbPanel').hidden = view.tab !== 'workbook';
    $('#wfPanel').hidden = view.tab === 'workbook';
    if (view.tab === 'workbook') return drawWorkbook();
    const w = wf(view.tab);
    $('#wfAbout').textContent = w.about;
    document.querySelectorAll('.navBtn').forEach(b => b.classList.toggle('on', view.nav === b.dataset.nav));
    drawRunNav();
    if (view.nav === 'train') drawTraining();
    else if (view.nav === 'start') drawStart();
    else if (view.nav === 'run') drawRunStep();
}
document.addEventListener('click', e => { if (e.target.closest('[data-getstarted]')) { e.preventDefault(); go({ tab: 'workbook', wbTab: 'start' }); } });
document.querySelectorAll('.navBtn[data-nav]').forEach(b => b.addEventListener('click', () => go({ nav: b.dataset.nav, run: null, step: null })));

// ------------------------------------------------------------------ training material (the inner tabs)
function drawTraining() {
    const tabs = (state.training || {})[view.tab] || [];
    if (!tabs.length) { $('#wfMain').innerHTML = '<p class="hint">This workflow learns only from your workbook and house rules.</p>'; return; }
    if (!tabs.find(t => t.id === view.trainTab)) view.trainTab = tabs[0].id;
    const t = tabs.find(x => x.id === view.trainTab);
    const words = t.files.reduce((n, f) => n + (f.words || 0), 0);
    const needsWb = t.kind !== 'voice' && !state.ready;
    $('#wfMain').innerHTML = `
        <h2>Training material</h2>
        <p class="hint">Each tab is one tool or role in this workflow. What you load here is how it learns your work.</p>
        <nav class="subTabs" role="tablist" aria-label="Training material">${tabs.map(x => `<button type="button" role="tab" data-train="${x.id}" aria-selected="${x.id === t.id}">${esc(x.title)} <small>${x.files.length}</small></button>`).join('')}</nav>
        <section class="trainPane">
            <p><strong>${esc(t.title)}</strong> learns ${esc(t.learns)}</p>
            <p class="hint">${esc(t.ask)}</p>
            ${needsWb ? '<p class="warn">Open a workbook first (Workbook tab): this material is kept with your workbook.</p>' : ''}
            ${Object.entries(t.guides || {}).map(([k, v]) => `<label>${esc(GUIDE_LABEL[k] || k)} (in your own words)<textarea data-guide="${k}" rows="6">${esc(v)}</textarea></label><button type="button" class="secondary" data-saveguide="${k}">Save</button>`).join('')}
            <label class="drop" ${needsWb ? 'aria-disabled="true"' : ''}>Add files${t.kind === 'image' ? ' (images)' : t.kind === 'mixed' ? ' (text, Word, PDF or images)' : ' (text, Word, PDF or web pages)'}: choose several at once
                <input id="trainFiles" type="file" accept="${ACCEPT[t.kind]}" multiple ${needsWb ? 'disabled' : ''}></label>
            ${t.kind !== 'image' ? `<details class="paste"><summary>Or paste text</summary>
                <label>Title <input id="pasteTitle" placeholder="Lesson on the Hebrew calendar"></label>
                <label>Text <textarea id="pasteText" rows="8"></textarea></label>
                <button type="button" id="pasteAdd" ${needsWb ? 'disabled' : ''}>Add</button></details>` : ''}
            ${t.kind !== 'voice' ? '<label>Note for the files you add next (optional): what should be copied from them? <input id="trainNote" placeholder="Copy the short opening question and the worked example"></label>' : ''}
            <p id="trainProgress" class="hint" hidden></p>
            <h3>Loaded <small class="hint">${t.files.length} file${t.files.length === 1 ? '' : 's'}${words ? `, about ${words.toLocaleString()} words` : ''}</small></h3>
            ${t.kind === 'voice' ? `<p class="hint">${words < 20000 ? 'Aim for 20,000 words or more of your own writing; the more there is, the closer the match.' : 'Plenty to learn from. More still helps.'}</p>` : ''}
            <ul class="fileList">${t.files.map(f => `<li><span>${esc(f.name)}</span>${f.words ? `<small>${f.words.toLocaleString()} words</small>` : ''}<button type="button" class="secondary" data-remove="${esc(f.name)}">Remove</button></li>`).join('') || '<li class="hint">Nothing yet.</li>'}</ul>
        </section>`;
}
$('#wfMain').addEventListener('click', e => {
    const b = e.target.closest('button'); if (!b) return;
    if (b.dataset.train) return go({ trainTab: b.dataset.train });
    if (b.dataset.saveguide) return busy(b, async () => { state = await api('author', { key: b.dataset.saveguide, text: $(`[data-guide="${b.dataset.saveguide}"]`).value }); toast('Saved.'); });
    if (b.dataset.remove) return busy(b, async () => { state = await api('training-remove', { workflow: view.tab, tab: view.trainTab, name: b.dataset.remove }); draw(); });
    if (b.id === 'pasteAdd') return busy(b, async () => {
        const title = $('#pasteTitle').value.trim() || 'pasted', text = $('#pasteText').value;
        await api('training-add', { workflow: view.tab, tab: view.trainTab, name: title + '.txt', text, note: $('#trainNote')?.value || '' });
        state = await api('training-done', { workflow: view.tab, tab: view.trainTab }); toast('Added.'); draw();
    });
});
$('#wfMain').addEventListener('change', async e => {
    if (e.target.id !== 'trainFiles') return;
    const files = [...e.target.files], note = $('#trainNote')?.value || '', p = $('#trainProgress');
    p.hidden = false; let ok = 0;
    for (const [i, f] of files.entries()) {
        p.textContent = `Adding ${i + 1} of ${files.length}: ${f.name}`;
        const data = await new Promise(res => { const r = new FileReader(); r.onload = () => res(r.result.split(',')[1]); r.readAsDataURL(f); });
        try { await api('training-add', { workflow: view.tab, tab: view.trainTab, name: f.name, data, note, noCommit: true }); ok++; } catch (_) { }
    }
    p.textContent = 'Saving…';
    state = await api('training-done', { workflow: view.tab, tab: view.trainTab });
    toast(`Added ${ok} of ${files.length} file${files.length === 1 ? '' : 's'}.`, ok < files.length); draw();
});

// ------------------------------------------------------------------ start a run (the initial input)
function drawStart() {
    const w = wf(view.tab), demo = window.tour?.on, secs = demo ? tour.sections : state.sections || [];
    const ready = demo || (state.ready && state.engines);
    const engines = { claude: 'Claude only', both: 'Claude and Codex together' }[demo ? 'both' : state.engines];
    $('#wfMain').innerHTML = `
        <h2>Start a run</h2>
        ${ready ? '' : '<p class="warn">Finish Get started first (Workbook tab, Get started): it checks each thing this needs, step by step.</p>'}
        ${view.tab === 'wb-content' ? '<p class="hint">The lessons workflow starts from the beginner lessons in the section you choose (Workbook tab, Beginner lessons).</p>' : ''}
        <form id="startForm" class="card">
            <label>Section <select name="section" required>${secs.map(s => `<option value="${esc(s.number)}">${esc(/\d/.test(s.title) ? s.title : `${s.number} · ${s.title}`)} (${s.lessons.beginner} beginner, ${s.lessons.intermediate} intermediate, ${s.lessons.advanced} advanced)</option>`).join('')}</select></label>
            ${engines ? `<p class="hint small">AI: ${engines} <a href="#workbook" data-getstarted>(change)</a></p>` : ''}
            <label>Directions for this run (optional) <textarea name="notes" rows="4" placeholder="Anything the team should know or focus on"></textarea></label>
            <button ${ready ? '' : 'disabled'}>Start</button>
        </form>`;
    $('#startForm').addEventListener('submit', e => {
        e.preventDefault();
        const body = { workflow: view.tab }; new FormData(e.target).forEach((v, k) => (body[k] = v));
        busy(e.submitter, async () => { const r = await api('start', body); toast('Started. The steps appear on the left as the run goes.'); await loadRuns(); go({ nav: 'run', run: r.run, step: 'input' }); });
    });
}

// ------------------------------------------------------------------ runs: left navigator and each step
let runCache = {};
async function loadRuns() { runs = (await api('runs')).runs; renderTabs(); if (!$('#wfPanel').hidden) drawRunNav(); }
function drawRunNav() {
    const mine = runs.filter(r => r.workflow === view.tab);
    $('#runNav').innerHTML = mine.map(r => {
        const open = r.id === view.run, d = runCache[r.id];
        let steps = '';
        if (open && d) {
            const s = [['input', 'Input']];
            d.rounds.forEach(x => s.push([`round:${x.n}`, `${x.stage} · round ${roundNo(d, x)} ${x.decision === 'approve' ? '✓' : '↺'}`]));
            if (d.status === 'paused' && d.review) s.push(['now', `${d.stages[d.review]} · your turn`]);
            else if (d.status === 'running') s.push(['now', 'Working…']);
            if (d.status === 'completed') s.push(['changes', d.applied ? 'Changes · applied' : 'Changes · ready']);
            if (d.status === 'failed' || d.status === 'cancelled') s.push(['now', statusLabel[d.status]]);
            steps = `<ol class="steps">${s.map(([k, t]) => `<li><button type="button" data-step="${k}" class="${view.step === k ? 'on' : ''}">${esc(t)}</button></li>`).join('')}</ol>`;
        }
        return `<li class="${open ? 'open' : ''}"><button type="button" class="runBtn" data-run="${r.id}">Section ${esc(r.inputs.section)} <span class="status ${esc(r.status)}">${esc(statusLabel[r.status] || r.status)}</span>
            <small>${new Date(r.started * 1000).toLocaleString()}</small></button>${steps}</li>`;
    }).join('') || '<li class="hint small">No runs yet.</li>';
}
const roundNo = (d, x) => d.rounds.filter(y => y.stage === x.stage && y.n <= x.n).length;
$('#runNav').addEventListener('click', async e => {
    const b = e.target.closest('button'); if (!b) return;
    if (b.dataset.run) { runCache[b.dataset.run] = await api('run', { id: b.dataset.run }); const d = runCache[b.dataset.run];
        return go({ nav: 'run', run: b.dataset.run, step: d.status === 'paused' || d.status === 'running' ? 'now' : d.status === 'completed' ? 'changes' : 'input' }); }
    if (b.dataset.step) go({ step: b.dataset.step });
});

function md(src, run) {
    // Small Markdown renderer for review pages: headings, lists, tables, emphasis, images, rules, quotes.
    const inline = t => esc(t)
        .replace(/!\[([^\]]*)\]\(([^)\s]+)\)/g, (_, a, p) => `<img alt="${a}" src="${/^https?:/.test(p) ? p : `/api/file?run=${run}&path=${encodeURIComponent(p)}`}">`)
        .replace(/\[([^\]]+)\]\((https?:[^)\s]+)\)/g, '<a href="$2" target="_blank" rel="noopener">$1</a>')
        .replace(/\*\*([^*]+)\*\*/g, '<strong>$1</strong>').replace(/(^|[^*])\*([^*]+)\*/g, '$1<em>$2</em>').replace(/`([^`]+)`/g, '<code>$1</code>');
    const lines = src.split('\n'), out = [];
    for (let i = 0; i < lines.length; i++) {
        const l = lines[i];
        if (/^\s*\|/.test(l)) {
            const rows = []; while (i < lines.length && /^\s*\|/.test(lines[i])) rows.push(lines[i++]); i--;
            const cells = r => r.trim().replace(/^\||\|$/g, '').split('|').map(c => c.trim());
            const body = rows.filter(r => !/^\s*\|[\s:|-]+\|\s*$/.test(r));
            out.push('<table><thead><tr>' + cells(body[0]).map(c => `<th>${inline(c)}</th>`).join('') + '</tr></thead><tbody>' +
                body.slice(1).map(r => '<tr>' + cells(r).map(c => `<td>${inline(c)}</td>`).join('') + '</tr>').join('') + '</tbody></table>');
        } else if (/^#{1,6} /.test(l)) { const n = l.match(/^#+/)[0].length; out.push(`<h${Math.min(n + 1, 6)}>${inline(l.slice(n + 1))}</h${Math.min(n + 1, 6)}>`); }
        else if (/^\s*([-*]|\d+\.) /.test(l)) {
            const items = []; while (i < lines.length && /^\s*([-*]|\d+\.) /.test(lines[i])) items.push(lines[i++]); i--;
            out.push((/^\s*\d+\./.test(items[0]) ? '<ul class="plain">' : '<ul>') + items.map(x => `<li style="margin-left:${(x.match(/^\s*/)[0].length) * .6}em">${inline(x.replace(/^\s*([-*]|\d+\.) /, (m, g) => /\d/.test(g) ? g + ' ' : ''))}</li>`).join('') + '</ul>');
        } else if (/^---+\s*$/.test(l)) out.push('<hr>');
        else if (/^> /.test(l)) out.push(`<blockquote>${inline(l.slice(2))}</blockquote>`);
        else if (l.trim()) out.push(`<p>${inline(l)}</p>`);
    }
    return out.join('\n');
}
const fileUrl = (run, p) => run === 'demo' ? tour.file(p) : `/api/file?run=${run}&path=${encodeURIComponent(p)}`;

async function drawRunStep() {
    const id = view.run;
    const d = runCache[id] = await api('run', { id });
    drawRunNav();
    const head = `<h2>${esc(wf(d.workflow)?.short || d.title)} · section ${esc(d.inputs.section)} <span class="status ${esc(d.status)}">${esc(statusLabel[d.status] || d.status)}</span></h2>
        ${d.cost ? `<p class="hint">Model cost so far: about $${Number(d.cost).toFixed(2)}</p>` : ''}`;
    let body = '';
    if (view.step === 'input') {
        body = `<h3>Input</h3><table class="kv">${Object.entries(d.inputs).filter(([k]) => k !== 'notes').map(([k, v]) => `<tr><th>${esc(k)}</th><td>${esc(v)}</td></tr>`).join('')}</table>
            <h3>Your directions</h3><p>${esc(d.inputs.notes) || '<span class="hint">None.</span>'}</p>
            <p class="hint">Started ${new Date(d.started * 1000).toLocaleString()} from commit ${esc(String(d.base).slice(0, 8))}.</p>`;
    } else if (view.step?.startsWith('round:')) {
        const x = d.rounds.find(r => String(r.n) === view.step.slice(6));
        const text = await (await fetch(fileUrl(id, 'rounds/' + x.file))).text();
        body = `<div class="decided ${x.decision}"><strong>${x.decision === 'approve' ? 'You approved' : 'You asked for changes'}</strong> ${new Date(x.at * 1000).toLocaleString()}<p>${esc(x.text)}</p></div>
            <div class="doc">${md(text, id)}</div>`;
    } else if (view.step === 'changes') {
        body = d.patch ? `<h3>Finished changes</h3><p><a href="${fileUrl(id, d.patch)}" target="_blank">See the exact changes</a></p>
            ${d.applied ? `<p class="ok">${id === 'demo' ? 'Sample: in a real run, these changes would now be in your workbook, saved as a commit you can undo.' : 'Applied to your workbook and saved as a commit.'}</p>` : '<button class="approve" data-act="apply">Apply to my workbook</button>'}`
            : '<p class="hint">This run finished without changes to apply.</p>';
    } else {
        if (d.status === 'running') body = `<p class="hint">The team is working${d.review ? ` (the last page was ${esc(d.stages[d.review])})` : ''}. This page refreshes on its own; a new step appears on the left when it needs you.</p>`;
        if (d.status === 'paused' && d.review) {
            const text = await (await fetch(fileUrl(id, d.review))).text();
            body = `<div class="doc">${md(text, id)}</div>
                <div class="decide"><label>Your decision, in your words (required to ask for changes)
                <textarea id="decideText" rows="3" placeholder="For example: Write I2 and I5. Keep each lesson about 800 words."></textarea></label>
                <button class="approve" data-act="approve">Approve and continue</button> <button class="danger" data-act="reject">Ask for changes</button></div>`;
        }
        if (d.status === 'failed') body = '<p class="hint">This run stopped with an error. Start it again, or open it in the Archon web UI for details.</p>';
    }
    const foot = `<p class="runFoot">${['running', 'paused'].includes(d.status) ? '<button class="secondary" data-act="cancel">Stop this run</button>' : '<button class="secondary" data-act="finish">Remove from list</button>'}</p>`;
    const keep = $('#decideText')?.value;
    $('#wfMain').innerHTML = head + body + foot;
    if (keep && $('#decideText')) $('#decideText').value = keep;
}
$('#wfMain').addEventListener('click', async e => {
    const b = e.target.closest('button[data-act]'); if (!b) return;
    const act = b.dataset.act, id = view.run;
    await busy(b, async () => {
        if (act === 'approve' || act === 'reject') {
            await api('decide', { id, decision: act, text: $('#decideText').value });
            toast(act === 'approve' ? 'Approved. The team continues.' : 'Sent back with your notes.');
            setTimeout(async () => { await loadRuns(); go({ step: 'now' }); }, 1500);
        } else if (act === 'apply') { const r = await api('apply', { id }); toast('Applied: ' + r.files.join(', ')); state = await api('state'); draw(); }
        else if (act === 'cancel') { await api('cancel', { id }); toast('Stopped.'); await loadRuns(); draw(); }
        else if (act === 'finish') { await api('finish', { id }); await loadRuns(); go({ nav: 'start', run: null, step: null }); }
    });
});
setInterval(async () => {
    if (document.activeElement?.matches('textarea, input')) return;
    await loadRuns().catch(() => {});
    if (view.nav === 'run' && view.step === 'now' && !$('#wfPanel').hidden) drawRunStep();
}, 20000);

// ------------------------------------------------------------------ the workbook tab
function drawWorkbook() {
    const s = state;
    document.querySelectorAll('[data-wbtab]').forEach(b => b.setAttribute('aria-selected', b.dataset.wbtab === view.wbTab));
    document.querySelectorAll('[data-wbpane]').forEach(p => (p.hidden = p.dataset.wbpane !== view.wbTab));
    if (view.wbTab === 'start') drawGetStarted();
    $('#openForm').path.value ||= s.workbook || '';
    $('#openForm').base.value ||= s.base || 'HEAD';
    const steps = [s.archon ? 'Archon is installed.' : 'Archon is not installed: install it from archon.diy first.',
        s.toolsBuilt ? 'Writing tools are built.' : 'Writing tools are not built yet.'];
    if (s.ready) steps.push(s.mcpReady ? 'This workbook is connected to the tools.' : 'This workbook is not connected to the tools yet.');
    $('#toolStatus').textContent = steps.join(' ') + ((!s.toolsBuilt || (s.ready && !s.mcpReady)) ? ' Press "Set up the tools" (the first time takes a few minutes).' : '');
    $('#ruleTabs').innerHTML = Object.entries(RULES).map(([k, t]) => `<button type="button" data-rule="${k}" class="${k === view.rule ? 'on' : ''}">${t}</button>`).join('');
    if (document.activeElement !== $('#ruleText')) $('#ruleText').value = s.author?.[view.rule] || '';
    $('#sectionRows').innerHTML = (s.sections || []).map(x => `<tr><td>${esc(x.number)} · ${esc(x.title)}</td><td>${x.lessons.beginner}</td><td>${x.lessons.intermediate}</td><td>${x.lessons.advanced}</td></tr>`).join('') || '<tr><td colspan="4" class="hint">Open a workbook first.</td></tr>';
}
document.querySelectorAll('[data-wbtab]').forEach(b => b.addEventListener('click', () => go({ wbTab: b.dataset.wbtab })));
$('#ruleTabs').addEventListener('click', e => { if (e.target.dataset.rule) { view.rule = e.target.dataset.rule; $('#ruleText').value = state.author?.[view.rule] || ''; drawWorkbook(); } });
$('#ruleSave').addEventListener('click', e => busy(e.target, async () => {
    state = await api('author', { key: view.rule, text: $('#ruleText').value }); header();
    $('#ruleSaved').hidden = false; setTimeout(() => ($('#ruleSaved').hidden = true), 2500);
}));
$('#openForm').addEventListener('submit', e => { e.preventDefault(); busy(e.submitter, async () => { state = await api('open', { path: e.target.path.value, base: e.target.base.value }); header(); draw(); toast('Workbook opened.'); }); });
$('#newForm').addEventListener('submit', e => { e.preventDefault(); busy(e.submitter, async () => { state = await api('new', { path: e.target.path.value, title: e.target.title.value }); header(); go({ wbTab: 'tools' }); toast('New workbook created. Next: set up the tools.'); }); });
$('#setupBtn').addEventListener('click', e => busy(e.target, async () => {
    toast('Setting up the tools; this can take a few minutes the first time.');
    const r = await api('setup'); state = r; header(); draw();
    $('#setupLog').hidden = false; $('#setupLog').textContent = r.log;
    toast(r.ok ? 'Tools are ready.' : 'Setup reported a problem; see the log.', !r.ok);
}));
function addLessonBox() {
    const n = $('#lessonInputs').children.length + 1;
    const d = document.createElement('div'); d.className = 'lessonBox';
    d.innerHTML = `<label>Lesson ${n} title <input data-f="title"></label><label>Lesson ${n} text (blank lines separate paragraphs)<textarea data-f="text" rows="8"></textarea></label>`;
    $('#lessonInputs').append(d);
}
addLessonBox();
$('#addLesson').addEventListener('click', addLessonBox);
$('#lessonForm').addEventListener('submit', e => {
    e.preventDefault();
    const f = e.target, lessons = [...$('#lessonInputs').children].map(d => ({ title: $('[data-f=title]', d).value, text: $('[data-f=text]', d).value }));
    busy(e.submitter, async () => {
        state = await api('lessons', { section: f.section.value, sectionTitle: f.sectionTitle.value, brief: f.brief.value, lessons });
        $('#lessonInputs').innerHTML = ''; addLessonBox(); f.reset(); drawWorkbook(); toast('Lessons added and saved.');
    });
});

function header() {
    $('#wbName').textContent = state.ready ? `${state.title} — ${state.workbook}` : 'No workbook open';
    $('#edition').textContent = state.edition === 'complete' ? 'Complete edition' : 'Open edition';
}
(async () => {
    state = await api('state'); header();
    await loadRuns().catch(() => {});
    const h = location.hash.slice(1);
    const setUp = state.ready && state.engines && state.mcpReady;
    if (!setUp) view.wbTab = 'start';
    go({ tab: wf(h) || h === 'workbook' ? h : setUp ? state.workflows?.[0]?.id : 'workbook' });
})();
window.addEventListener('hashchange', () => { const h = location.hash.slice(1); if (h !== view.tab && (wf(h) || h === 'workbook')) go({ tab: h }); });
