// Try a sample run: a guided walk through one real, recorded Glossary terms run on a small example workbook
// ("Ancient Scripts", section 2). Nothing is installed, sent or paid for: the app's own screens are used, and the
// run's answers come from app/ui/demo/. Loaded after desk.js; it stands in for the server only for run "demo".
'use strict';

const tour = window.tour = {
    on: false, i: 0, run: null, timer: null,
    sections: [{ number: '2', title: 'Section 2: Decipherment', lessons: { beginner: 1, intermediate: 0, advanced: 0 } }],
    file(p) {
        if (p.startsWith('rounds/')) return `demo/terms-${p.slice(7, 9)}.md`;
        if (p.endsWith('.patch')) return 'demo/terms.patch';
        return `demo/terms-0${Math.min(tour.run.rounds.length + 1, 2)}.md`;
    },
};
const WF = 'wb-glossary-terms';
const ASK = 'Where Britannica or Merriam-Webster has the word, use it instead of Wikipedia.';

// Each step: what the card says, the thing on screen to press (highlighted), and when the step is complete.
const TOUR = [
    { text: `<h3>A sample run</h3><p>You will walk through a real Glossary terms run, recorded on a small example workbook,
        <i>Ancient Scripts</i>. These are the app's real screens. Nothing is installed, nothing is sent anywhere and nothing costs money.</p>
        <p>Lessons and Figures work the same way: you start a run, the AI team works, you approve or send back each round, and you apply the result.</p>`,
      next: 'Start the tour' },
    { text: `<h3>1. Training material</h3><p>Each tab here is one AI role in this workflow. You give it examples of your own work
        (term lists you have used, definitions you like) so it learns your way. You can skip this for the sample.</p>`,
      target: '#wfMain .subTabs', next: 'Next' },
    { text: '<h3>2. Start a run</h3><p>Press <b>Start a run</b> on the left.</p>', target: '.navBtn[data-nav="start"]', until: () => view.nav === 'start' },
    { text: `<h3>3. Choose what to work on</h3><p>Pick the section. You can add directions in your own words; every AI on the team reads them.
        Then press <b>Start</b>.</p>`, target: '#startForm button', until: () => !!tour.run },
    { text: `<h3>4. The team works</h3><p>One AI finds the words a learner needs and writes one to three definitions for each, with sources.
        A second AI checks every source. A real run takes 3 to 5 minutes; the sample skips ahead.</p>
        <p class="small">The steps of the run appear on the left as it goes.</p>`, until: () => tour.run?.status === 'paused' },
    { text: `<h3>5. Your turn</h3><p>Read the proposed terms. ★ marks the definition the team recommends.</p>
        <p>Say you would rather have dictionary sources than Wikipedia. We typed that in the box for you, in plain words.
        Press <b>Ask for changes</b>.</p>`, target: '[data-act="reject"]', until: () => tour.run?.rounds.length >= 1,
      enter: () => { if (show('now')) return; const t = $('#decideText'); if (t && !t.value) t.value = ASK; } },
    { text: '<h3>6. The team revises</h3><p>The team reads your note and redoes the work…</p>', until: () => tour.run?.status === 'paused' },
    { text: `<h3>7. Round two</h3><p>The sources changed as you asked, and the summary at the top says what changed and why
        (one person has no dictionary entry, so she stays on Wikipedia).</p>
        <p>Your first round is saved on the left (<b>round 1 ↺</b>): you can reopen any round later.</p>
        <p>Press <b>Approve and continue</b>.</p>`, target: '[data-act="approve"]', until: () => tour.run?.rounds.length >= 2, enter: () => show('now') },
    { text: '<h3>8. Finishing</h3><p>The team writes the approved terms into your workbook\'s files…</p>', until: () => tour.run?.status === 'completed' },
    { text: `<h3>9. Apply</h3><p><b>See the exact changes</b> shows every line that will be added. Nothing touches your workbook until you press
        <b>Apply to my workbook</b>.</p>`, target: '[data-act="apply"]', until: () => tour.run?.applied, enter: () => show('changes') },
    { text: `<h3>That is the whole cycle</h3><p>In a real run the result is saved in your workbook as a change you can undo.</p>
        <p>Ready to do it with your own work? <b>Get started</b> walks you through setting up, step by step.</p>`,
      buttons: '<button type="button" data-tour-end="setup">Get started</button> <button type="button" class="secondary" data-tour-end>Close</button>' },
];

// Bring the sample run's step forward (once per step of the guide), whatever else the page was doing.
function show(step) {
    if (show.done === tour.i) return false;
    show.done = tour.i;
    if (view.run === 'demo' && view.step === step) return false;
    go({ tab: WF, nav: 'run', run: 'demo', step }); return true;
}

function record() {
    const r = tour.run;
    return { id: 'demo', workflow: WF, title: 'Glossary terms', inputs: r.inputs, started: r.started, status: r.status,
        checkout: '', base: 'sample', cost: null, applied: r.applied, rounds: r.rounds,
        review: r.status === 'paused' || r.rounds.length ? 'termsReview.md' : null, stages: { 'termsReview.md': 'Glossary terms' },
        patch: r.status === 'completed' ? 'glossaryTerms.patch' : null };
}
function later(ms, fn) { clearTimeout(tour.timer); tour.timer = setTimeout(() => { if (tour.on && tour.run) { fn(); loadRuns().then(() => go({})); } }, ms); }

// Stand in for the server for the sample run only.
const serverApi = api;
api = async function (name, body = {}) {
    if (!tour.on) return serverApi(name, body);
    if (name === 'runs') { const real = runs.filter(r => r.id !== 'demo'); return { runs: tour.run ? [record(), ...real] : real }; }  // no slow server call during the sample
    if (name === 'start' && body.workflow === WF) {
        tour.run = { inputs: { section: body.section || '2', notes: body.notes || '' }, started: Date.now() / 1000, status: 'running', rounds: [], applied: false };
        later(5000, () => { tour.run.status = 'paused'; });
        sync(); return { run: 'demo' };
    }
    if (name === 'start') { toast('The sample run is Glossary terms.', true); throw new Error('sample'); }
    if (body.id !== 'demo') return serverApi(name, body);
    const r = tour.run;
    if (name === 'run') return record();
    if (name === 'decide') {
        const n = r.rounds.length + 1;
        r.rounds.push({ n, file: `0${n}-termsReview.md`, stage: 'Glossary terms', decision: body.decision, text: body.text || 'Approved.', at: Date.now() / 1000 });
        r.status = 'running'; sync();
        if (body.decision === 'reject') later(4500, () => { r.status = 'paused'; });
        else later(3500, () => { r.status = 'completed'; });
        return { ok: true };
    }
    if (name === 'apply') { r.applied = true; setTimeout(sync, 50); return { files: ['glossaryTerms/section2.md', 'glossaryTerms/section2.csv'] }; }
    if (name === 'finish' || name === 'cancel') { end(); return { ok: true }; }
    return { ok: true };
};

function begin() {
    tour.on = true; tour.i = 0; tour.run = null; show.done = null;
    go({ tab: WF, nav: 'train', run: null, step: null });
    sync();
}
function end(where) {
    clearTimeout(tour.timer);
    tour.on = false; tour.run = null; $('#tourCard').hidden = true;
    document.querySelectorAll('.tourTarget').forEach(x => x.classList.remove('tourTarget'));
    loadRuns().catch(() => {});
    if (where === 'setup') go({ tab: 'workbook', wbTab: 'start' }); else go({ nav: 'train', run: null, step: null });
}

// Move on when a step is complete, then show the card and highlight what to press.
function sync() {
    if (!tour.on) return;
    while (TOUR[tour.i]?.until?.()) tour.i++;
    const s = TOUR[tour.i], card = $('#tourCard');
    card.hidden = false;
    card.innerHTML = `<p class="tourStep small">Sample run · ${tour.i + 1} of ${TOUR.length}</p>${s.text}
        <p class="tourBtns">${s.buttons || (s.next ? `<button type="button" data-tour-next>${s.next}</button>` : '')}
        <button type="button" class="linkish" data-tour-end>Leave the sample</button></p>`;
    mark();
}
function mark() {
    if (!tour.on) return;
    const s = TOUR[tour.i];
    document.querySelectorAll('.tourTarget').forEach(x => x.classList.remove('tourTarget'));
    const t = s.target && $(s.target);
    if (t) { t.classList.add('tourTarget'); if (!mark.seen?.has(t)) { (mark.seen ||= new WeakSet()).add(t); t.scrollIntoView({ block: 'center', behavior: 'smooth' }); } }
    s.enter?.();
}
new MutationObserver(() => { if (tour.on) { if (TOUR[tour.i]?.until?.()) sync(); else mark(); } })
    .observe(document.body, { childList: true, subtree: true });

document.addEventListener('click', e => {
    const b = e.target.closest('[data-tour], [data-tour-next], [data-tour-end]'); if (!b) return;
    if ('tour' in b.dataset) begin();
    else if ('tourNext' in b.dataset) { tour.i++; sync(); }
    else end(b.dataset.tourEnd);
});
