// Teacher's Desk front end: plain JavaScript, no build step.
'use strict';
const $ = (s, el = document) => el.querySelector(s);
const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
let state = {}, currentRun = null, currentReview = null, authorKey = 'rules';

async function api(name, body = {}) {
    const r = await fetch('/api/' + name, { method: 'POST', headers: { 'Content-Type': 'application/json', 'X-Desk': '1' }, body: JSON.stringify(body) });
    const data = await r.json().catch(() => ({ error: 'The desk server did not answer.' }));
    if (data.error) { toast(data.error, true); throw new Error(data.error); }
    return data;
}
function toast(msg, err) {
    const t = $('#toast'); t.textContent = msg; t.className = 'toast' + (err ? ' err' : ''); t.hidden = false;
    clearTimeout(toast.t); toast.t = setTimeout(() => (t.hidden = true), err ? 9000 : 3500);
}
async function busy(btn, fn) {
    btn.disabled = true;
    try { return await fn(); } finally { btn.disabled = false; }
}

// ---- tabs
function showTab(name) {
    document.querySelectorAll('.tabs button').forEach(b => b.setAttribute('aria-selected', b.dataset.tab === name));
    document.querySelectorAll('.tab').forEach(s => (s.hidden = s.id !== 'tab-' + name));
    location.hash = name;
    if (name === 'review') loadRuns();
}
document.querySelectorAll('.tabs button').forEach(b => b.addEventListener('click', () => showTab(b.dataset.tab)));

// ---- state
function render(s) {
    state = s;
    $('#wbName').textContent = s.ready ? `${s.title} — ${s.workbook}` : 'No workbook open';
    $('#openForm').path.value ||= s.workbook || '';
    $('#openForm').base.value ||= s.base || 'HEAD';
    const steps = [];
    steps.push(s.archon ? 'Archon is installed.' : 'Archon is not installed: install it from archon.diy first.');
    steps.push(s.toolsBuilt ? 'Writing tools are built.' : 'Writing tools are not built yet.');
    if (s.ready) steps.push(s.mcpReady ? 'This workbook is connected to the tools.' : 'This workbook is not connected to the tools yet.');
    $('#toolStatus').textContent = steps.join(' ') + ((!s.toolsBuilt || (s.ready && !s.mcpReady)) ? ' Press "Set up the tools" (the first time takes a few minutes).' : '');
    $('#voiceList').innerHTML = s.voice.length ? s.voice.map(v => `<li>${esc(v)}<button class="secondary" data-voice="${esc(v)}">Remove</button></li>`).join('') : '<li class="hint">No samples yet.</li>';
    $('#authorTabs').innerHTML = ['rules', 'lenses', 'mission', 'style', 'evidence'].map(k => `<button type="button" data-k="${k}" class="${k === authorKey ? 'on' : ''}">${k[0].toUpperCase() + k.slice(1)}</button>`).join('');
    if (s.author && document.activeElement !== $('#authorText')) $('#authorText').value = s.author[authorKey] || '';
    $('#sectionRows').innerHTML = (s.sections || []).map(x => `<tr><td>${esc(x.number)} · ${esc(x.title)}</td><td>${x.lessons.beginner}</td><td>${x.lessons.intermediate}</td><td>${x.lessons.advanced}</td></tr>`).join('') || '<tr><td colspan="4" class="hint">Open a workbook first.</td></tr>';
    $('#figList').innerHTML = (s.figureExamples || []).filter(f => !f.endsWith('.md')).map(f => `<figure>${esc(f)}</figure>`).join('');
    renderWorkflows();
}
async function refresh() { render(await api('state')); }

$('#openForm').addEventListener('submit', e => { e.preventDefault(); busy(e.submitter, async () => { render(await api('open', { path: e.target.path.value, base: e.target.base.value })); toast('Workbook opened.'); }); });
$('#newForm').addEventListener('submit', e => { e.preventDefault(); busy(e.submitter, async () => { render(await api('new', { path: e.target.path.value, title: e.target.title.value })); toast('New workbook created. Next: set up the tools.'); }); });
$('#setupBtn').addEventListener('click', e => busy(e.target, async () => {
    toast('Setting up the tools; this can take a few minutes the first time.');
    const r = await api('setup'); render(r);
    $('#setupLog').hidden = false; $('#setupLog').textContent = r.log;
    toast(r.ok ? 'Tools are ready.' : 'Setup reported a problem; see the log.', !r.ok);
}));

// ---- voice
$('#voiceFiles').addEventListener('change', async e => {
    for (const f of e.target.files) {
        let text = await f.text();
        if (/\.html?$/i.test(f.name)) text = new DOMParser().parseFromString(text, 'text/html').body.innerText;
        try { render(await api('voice-add', { name: f.name, text })); toast(`Added ${f.name}.`); } catch (_) { }
    }
    e.target.value = '';
});
$('#voiceList').addEventListener('click', async e => { if (e.target.dataset.voice) render(await api('voice-remove', { name: e.target.dataset.voice })); });
$('#authorTabs').addEventListener('click', e => { if (e.target.dataset.k) { authorKey = e.target.dataset.k; render(state); $('#authorText').value = state.author?.[authorKey] || ''; } });
$('#authorSave').addEventListener('click', e => busy(e.target, async () => {
    render(await api('author', { key: authorKey, text: $('#authorText').value }));
    $('#authorSaved').hidden = false; setTimeout(() => ($('#authorSaved').hidden = true), 2500);
}));

// ---- lessons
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
    const f = e.target;
    const lessons = [...$('#lessonInputs').children].map(d => ({ title: $('[data-f=title]', d).value, text: $('[data-f=text]', d).value }));
    busy(e.submitter, async () => {
        render(await api('lessons', { section: f.section.value, sectionTitle: f.sectionTitle.value, brief: f.brief.value, lessons }));
        $('#lessonInputs').innerHTML = ''; addLessonBox(); f.reset();
        toast('Lessons added and saved.');
    });
});

// ---- figure examples
$('#figForm').addEventListener('submit', e => {
    e.preventDefault();
    const file = e.target.file.files[0]; if (!file) return;
    busy(e.submitter, async () => {
        const data = await new Promise(ok => { const r = new FileReader(); r.onload = () => ok(r.result.split(',')[1]); r.readAsDataURL(file); });
        render(await api('figure-example', { name: file.name, data, note: e.target.note.value }));
        e.target.reset(); toast('Example saved.');
    });
});

// ---- workflows
function renderWorkflows() {
    const secs = state.sections || [];
    $('#wfCards').innerHTML = (state.workflows || []).map(w => `
        <form class="card wf" data-wf="${w.id}">
            <h3>${esc(w.title)}</h3><p>${esc(w.about)}</p>
            <label>Section <select name="section" required>${secs.map(s => `<option value="${esc(s.number)}">${esc(/\d/.test(s.title) ? s.title : `${s.number} · ${s.title}`)}</option>`).join('')}</select></label>
            ${w.inputs.map(i => `<label>${esc(i.label)} <select name="${i.name}">${i.choices.map(([v, t]) => `<option value="${esc(v)}">${esc(t)}</option>`).join('')}</select></label>`).join('')}
            <label>Notes for this run (optional) <textarea name="notes" rows="3" placeholder="Anything the team should know or focus on"></textarea></label>
            <button ${state.ready ? '' : 'disabled'}>Start</button>
        </form>`).join('');
}
$('#wfCards').addEventListener('submit', e => {
    e.preventDefault();
    const f = e.target, body = { workflow: f.dataset.wf };
    new FormData(f).forEach((v, k) => (body[k] = v));
    busy(e.submitter, async () => {
        const r = await api('start', body);
        toast('Started. It will appear under Review when it needs you.');
        currentRun = r.run; showTab('review');
    });
});

// ---- review
const statusLabel = { paused: 'needs you', running: 'working', completed: 'finished', failed: 'failed', cancelled: 'cancelled', unknown: '?' };
async function loadRuns() {
    if (!$('#runList').children.length) $('#runList').innerHTML = '<li class="hint">Loading…</li>';
    const { runs } = await api('runs');
    if (!currentRun && runs.length) currentRun = (runs.find(r => r.status === 'paused') || runs[0]).id;
    const waiting = runs.filter(r => r.status === 'paused').length;
    $('#waitBadge').hidden = !waiting; $('#waitBadge').textContent = waiting;
    $('#runList').innerHTML = runs.map(r => `<li data-id="${r.id}" class="${r.id === currentRun ? 'on' : ''}">
        <strong>${esc(r.title)}</strong> <span class="status ${esc(r.status)}">${esc(statusLabel[r.status] || r.status)}</span>
        <small>Section ${esc(r.inputs.section)} · ${new Date(r.started * 1000).toLocaleString()}${r.applied ? ' · applied' : ''}</small></li>`).join('') || '<li class="hint">No runs yet.</li>';
    if (currentRun) openRun(currentRun, true);
}
$('#runList').addEventListener('click', e => { const li = e.target.closest('li[data-id]'); if (li) { currentRun = li.dataset.id; currentReview = null; loadRuns(); } });

function md(src, run) {
    // Small Markdown renderer for the review pages: headings, lists, tables, emphasis, images, rules, quotes.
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
        } else if (/^#{1,6} /.test(l)) { const n = l.match(/^#+/)[0].length; out.push(`<h${n + 1}>${inline(l.slice(n + 1))}</h${n + 1}>`); }
        else if (/^\s*[-*] /.test(l)) {
            const items = []; while (i < lines.length && /^\s*[-*] /.test(lines[i])) items.push(lines[i++]); i--;
            out.push('<ul>' + items.map(x => `<li style="margin-left:${(x.match(/^\s*/)[0].length) * .6}em">${inline(x.replace(/^\s*[-*] /, ''))}</li>`).join('') + '</ul>');
        } else if (/^---+\s*$/.test(l)) out.push('<hr>');
        else if (/^> /.test(l)) out.push(`<blockquote>${inline(l.slice(2))}</blockquote>`);
        else if (l.trim()) out.push(`<p>${inline(l)}</p>`);
    }
    return out.join('\n');
}

async function openRun(id, quiet) {
    const r = await api('run', { id });
    const v = $('#runView');
    let html = `<h3>${esc(r.title)} · section ${esc(r.inputs.section)} <span class="status ${esc(r.status)}">${esc(statusLabel[r.status] || r.status)}</span></h3>`;
    if (r.cost) html += `<p class="hint">Model cost so far: about $${Number(r.cost).toFixed(2)}</p>`;
    if (r.reviews.length) {
        currentReview = r.reviews.includes(currentReview) ? currentReview : r.review;
        html += `<div class="reviewPick">${r.reviews.map(f => `<button type="button" data-review="${esc(f)}" class="${f === currentReview ? 'on' : ''}">${esc(f.replace('.md', ''))}</button>`).join('')}</div>`;
        const text = await (await fetch(`/api/file?run=${id}&path=${encodeURIComponent(currentReview)}`)).text();
        html += `<div class="doc">${md(text, id)}</div>`;
    } else if (r.status === 'running') html += '<p class="hint">The team is working. This page refreshes on its own; the first review usually appears within 10 to 30 minutes.</p>';
    if (r.status === 'paused') html += `
        <div class="decide"><label>Your decision, in your words (required to ask for changes)
        <textarea id="decideText" rows="2" placeholder="For example: Write I2 and I5. Keep each lesson about 800 words."></textarea></label>
        <button class="approve" data-act="approve">Approve and continue</button> <button class="danger" data-act="reject">Ask for changes</button></div>`;
    if (r.status === 'completed' && r.patch && !r.applied) html += `<div class="decide"><p>The finished changes are ready (<a href="/api/file?run=${id}&path=${encodeURIComponent(r.patch)}" target="_blank">see the exact changes</a>).</p>
        <button class="approve" data-act="apply">Apply to my workbook</button></div>`;
    if (r.applied) html += '<p class="ok">Applied to your workbook and saved as a commit.</p>';
    if (r.status === 'failed') html += '<p class="hint">This run stopped with an error. Start it again, or look at the run in the Archon web UI for details.</p>';
    html += `<p>${['running', 'paused'].includes(r.status) ? '<button class="secondary" data-act="cancel">Stop this run</button>' : '<button class="secondary" data-act="finish">Remove from list</button>'}</p>`;
    if (r.feedback) html += `<details><summary>Your decisions so far</summary><div class="doc">${md(r.feedback, id)}</div></details>`;
    const keep = $('#decideText')?.value;
    if (!quiet || !v.dataset.html || v.dataset.html !== html) { v.innerHTML = html; v.dataset.html = html; if (keep && $('#decideText')) $('#decideText').value = keep; }
}
$('#runView').addEventListener('click', async e => {
    const b = e.target.closest('button'); if (!b) return;
    if (b.dataset.review) { currentReview = b.dataset.review; return openRun(currentRun); }
    const act = b.dataset.act; if (!act) return;
    await busy(b, async () => {
        if (act === 'approve' || act === 'reject') {
            await api('decide', { id: currentRun, decision: act, text: $('#decideText').value });
            toast(act === 'approve' ? 'Approved. The team continues.' : 'Sent back with your notes.');
            $('#decideText').value = ''; $('#runView').dataset.html = '';
        } else if (act === 'apply') { const r = await api('apply', { id: currentRun }); toast('Applied: ' + r.files.join(', ')); refresh(); }
        else if (act === 'cancel') { await api('cancel', { id: currentRun }); toast('Stopped.'); }
        else if (act === 'finish') { await api('finish', { id: currentRun }); currentRun = null; $('#runView').innerHTML = '<p class="hint">Choose a run.</p>'; }
        setTimeout(loadRuns, 1500);
    });
});
setInterval(() => { if (!$('#tab-review').hidden && !document.activeElement?.matches('textarea')) loadRuns(); }, 20000);

refresh().then(() => showTab(location.hash.slice(1) || (state.ready ? 'run' : 'start')));
