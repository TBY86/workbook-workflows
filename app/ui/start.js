// Get started: one page that takes a new teacher from nothing to a first run. Every step checks itself on this
// computer, says exactly what to press or paste, opens outside pages in a new tab, and shows a small picture of
// what they will see. Loaded after desk.js (uses its state, api, esc, go, busy, toast).
'use strict';

let checks = null, checking = false, openStep = null;
const OS = () => (checks?.platform || state.platform || 'linux');

// ---------------------------------------------------------------- small pictures (drawn, so they never go stale
// against the commands shown beside them)
const term = (lines, title = 'Terminal') => `<figure class="mock term" aria-label="Picture of a terminal window">
    <div class="mockBar"><i></i><i></i><i></i><span>${esc(title)}</span></div>
    <pre>${lines.map(l => l.startsWith('$ ') ? `<b>$</b> <kbd>${esc(l.slice(2))}</kbd>`
        : l.startsWith('! ') ? `<mark>${esc(l.slice(2))}</mark>` : `<span>${esc(l)}</span>`).join('\n')}</pre></figure>`;
const web = (url, body) => `<figure class="mock web" aria-label="Picture of a web page">
    <div class="mockBar"><i></i><i></i><i></i><span class="url">${esc(url)}</span></div><div class="mockBody">${body}</div></figure>`;
const btn = (t, hl, up) => `<span class="mockBtn${hl ? ' hl' : ''}">${esc(t)}</span>${hl ? `<span class="arrow" aria-hidden="true">${up ? '▲' : '◀'} press this</span>` : ''}`;
const plan = (name, price, button, hl) => `<div class="mockPlan${hl ? ' hl' : ''}"><strong>${esc(name)}</strong><small>${esc(price)}</small>${btn(button, hl, true)}</div>`;

const link = (href, text) => `<a class="ext" href="${href}" target="_blank" rel="noopener">${esc(text)} ↗</a>`;
const cmd = c => `<div class="cmd"><code>${esc(c)}</code><button type="button" class="secondary copy" data-copy="${esc(c)}">Copy</button></div>`;
const paste = () => OS() === 'mac' ? 'press ⌘ Command + V' : 'press Ctrl + Shift + V';
const ol = items => `<ol class="how">${items.map(i => `<li>${i}</li>`).join('')}</ol>`;
const newTerminal = 'Close the terminal window and open a new one (new tools are found only in new windows).';
const checkAgain = '<button type="button" class="secondary" data-recheck>Check again</button>';

// ---------------------------------------------------------------- the steps
const STEPS = [
    {
        id: 'accounts', title: 'Say which AI accounts you have', done: () => !!state.engines,
        body: () => `
            <p>The workflows are run by AI writers and editors. Choose what you have (or will sign up for). You can change this later.</p>
            <div class="engineChoice" role="radiogroup" aria-label="Your AI accounts">
                <label class="choice"><input type="radio" name="engines" value="claude" ${state.engines === 'claude' ? 'checked' : ''}>
                    <span><strong>I have only Claude</strong><br>You get the Claude-only version: Claude writes, edits and checks everything.</span></label>
                <label class="choice"><input type="radio" name="engines" value="both" ${state.engines === 'both' ? 'checked' : ''}>
                    <span><strong>I have both Claude and OpenAI (ChatGPT), and I want to use both</strong><br>You get the version that uses both together.
                    <span class="gray">Why two is better: Claude and OpenAI's Codex are trained differently, so they make different mistakes
                    and notice different things. In Lessons, Codex plans half of the lesson ideas, writes two of the four drafts and edits
                    Claude's two, and the final editor keeps the best of all four. In Figures and Glossary terms, Codex gives an
                    independent second check of everything Claude made. Each catches what the other misses. It uses both accounts' allowances.</span></span></label>
            </div>
            <p class="hint small">No account yet? Choose "only Claude"; the next steps show how to get one.</p>`,
    },
    {
        id: 'terminal', title: 'Learn the one trick the next steps use: pasting into a terminal', done: () => !!localStorage.terminalSeen,
        body: () => `
            <p>A terminal is a window where you type commands. Several steps below give you a command with a <b>Copy</b> button. You copy it,
            paste it into the terminal and press Return. That is all.</p>
            ${ol([OS() === 'mac' ? 'Press <kbd>⌘ Command</kbd> + <kbd>Space</kbd>, type <kbd>Terminal</kbd> and press <kbd>Return</kbd>.'
                : 'Press <kbd>Ctrl</kbd> + <kbd>Alt</kbd> + <kbd>T</kbd>. (Or open your apps menu and choose <b>Terminal</b>.)',
                `To paste a command, click in the terminal window and ${paste()}. Then press <kbd>Return</kbd>.`,
                'Some commands ask for your computer password. Type it and press Return: <b>nothing shows while you type</b>; that is normal.',
                'Keep this page open beside the terminal.'])}
            ${term(['$ echo hello', 'hello', '$ '])}
            <button type="button" data-terminal-ok>I can open a terminal</button>`,
    },
    {
        id: 'basics', title: 'Install Python 3.12 and git', done: c => c.python.ok && c.git.ok,
        detail: c => [c.python.version && `Python ${c.python.version}`, c.git.version && `git ${c.git.version}`].filter(Boolean).join(', '),
        body: () => OS() === 'mac' ? `
            <p>Python runs this app's tools; git keeps every change to your workbook so you can undo it. On a Mac, Homebrew installs both.</p>
            ${ol([`Install Homebrew (skip if you have it). Paste this into the terminal: ${cmd('/bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)"')}
                  It asks for your Mac password, then to press Return. It takes a few minutes. More about Homebrew: ${link('https://brew.sh', 'brew.sh')}`,
                  'When it finishes, it prints <b>Next steps</b> with one or two commands. Copy those from the terminal, paste them and press Return.',
                  `Then paste: ${cmd('brew install python@3.12 git')}`, newTerminal])}
            ${term(['$ brew install python@3.12 git', '==> Downloading …', '! 🍺  python@3.12 … was successfully installed'])}`
            : `
            <p>Python runs this app's tools; git keeps every change to your workbook so you can undo it.</p>
            ${ol([`On Ubuntu or Debian, paste this into the terminal and enter your password when asked: ${cmd('sudo apt update && sudo apt install -y git python3.12 python3.12-venv')}`,
                  `Other Linux: install Python 3.12 from ${link('https://www.python.org/downloads/latest/python3.12/', 'python.org')} and git from ${link('https://git-scm.com/downloads', 'git-scm.com')}.`])}
            ${term(['$ sudo apt install -y git python3.12 python3.12-venv', '[sudo] password for you:', '! Setting up python3.12 …'])}`,
    },
    {
        id: 'node', title: 'Install Node.js (version 20 or newer)', done: c => c.node.ok, detail: c => c.node.version && `Node ${c.node.version}`,
        body: () => `
            <p>Node runs the writing checks and the browser tests of teaching tools.</p>
            ${OS() === 'mac' ? ol([`Paste: ${cmd('brew install node')}`, newTerminal])
                : ol([`Open ${link('https://nodejs.org/en/download', 'the Node.js download page')} (it opens in a new tab).`,
                      'Leave the choices at the <b>LTS</b> version and <b>Linux</b>, then copy the commands it shows, one box at a time, into the terminal.',
                      newTerminal])}
            ${OS() === 'mac' ? term(['$ brew install node', '! 🍺  node … was successfully installed'])
                : web('nodejs.org/en/download', `<p>Get Node.js® <span class="mockSel">v… (LTS)</span> for <span class="mockSel">Linux</span> using <span class="mockSel">nvm</span></p>
                    <pre class="mockCode"># Download and install nvm:\ncurl -o- https://… | bash</pre><span class="arrow">◀ copy these into the terminal</span>`)}`,
    },
    {
        id: 'bun', title: 'Install Bun', done: c => c.bun.ok, detail: c => c.bun.version && `Bun ${c.bun.version}`,
        body: () => `<p>Bun runs the small scripts between the AI steps.</p>
            ${ol([`Paste: ${cmd('curl -fsSL https://bun.sh/install | bash')}`, newTerminal])}
            ${term(['$ curl -fsSL https://bun.sh/install | bash', '######################################## 100.0%', '! bun was installed successfully'])}`,
    },
    {
        id: 'claudePlan', title: 'Get a Claude plan that includes Claude Code', done: c => c.claudeAuth.ok,
        body: () => `
            <p>Claude Code (the Claude that runs these workflows) comes with the paid Claude plans: <b>Pro</b> is enough to start, <b>Max</b> gives more room
            for long runs. The free plan does not include it.</p>
            ${ol([`Open ${link('https://claude.com/pricing', 'Claude plans')} (a new tab).`,
                  'Under <b>Pro</b>, press <b>Try Claude</b>, then sign up or sign in and pay.',
                  'Already pay for Pro or Max? Nothing to do here; go to the next step.'])}
            ${web('claude.com/pricing', `<div class="mockPlans">${plan('Free', '$0', 'Try Claude')}${plan('Pro', '$20 a month', 'Try Claude', true)}${plan('Max', 'from $100 a month', 'Try Claude')}</div>`)}
            <details class="small"><summary>Prefer to pay per use instead of a plan?</summary>
                <p>An Anthropic Console account also works: you pay for what each run uses (about $2 to $14 a run). Sign up at
                ${link('https://console.anthropic.com', 'console.anthropic.com')}, add credit, and in the next step choose the Console account when Claude Code asks how to sign in.</p></details>`,
    },
    {
        id: 'claude', title: 'Install Claude Code', done: c => c.claude.ok, detail: c => c.claude.version && `Claude Code ${c.claude.version}`,
        body: () => `${ol([`Paste: ${cmd('curl -fsSL https://claude.ai/install.sh | bash')}`, newTerminal])}
            ${term(['$ curl -fsSL https://claude.ai/install.sh | bash', 'Installing Claude Code…', '! ✔ Claude Code successfully installed!'])}
            <p class="hint small">Instructions from Anthropic: ${link('https://code.claude.com/docs/en/setup', 'Claude Code setup')}</p>`,
    },
    {
        id: 'claudeAuth', title: 'Sign Claude Code in to your Claude account', done: c => c.claudeAuth.ok,
        body: () => `${ol([`In the terminal, paste: ${cmd('claude')}`,
                  'If it asks you to pick colours or whether you trust this folder, press <kbd>Return</kbd> to accept.',
                  'When it asks how to sign in, use the arrow keys to choose your <b>Claude account with a subscription</b> (or the <b>Console</b> account if you chose pay-per-use) and press Return.',
                  'Your web browser opens a Claude page. Sign in if asked, and press the button that allows Claude Code to connect.',
                  'Back in the terminal you see <b>Login successful</b>. Press <kbd>Return</kbd>, then type <kbd>/exit</kbd> and press Return.'])}
            ${term(['$ claude', 'Select login method:', '! ❯ Claude account with subscription', '  Anthropic Console account', '…', '! Login successful. Press Enter to continue'])}
            ${web('claude.ai', `<p><b>Claude Code</b> would like to connect to your Claude account.</p>${btn('Allow / Authorize', true)}`)}
            <p class="hint small">The exact words on these screens may differ a little; choose the option that means your Claude account.</p>`,
    },
    {
        id: 'chatgptPlan', title: 'Get a ChatGPT plan that includes Codex', both: true, done: c => c.codexAuth.ok,
        body: () => `${ol([`Open ${link('https://chatgpt.com/pricing', 'ChatGPT plans')} (a new tab).`,
                  'Under <b>Plus</b>, press <b>Get Plus</b>, then sign up or sign in and pay. (Pro also works and gives more room.)',
                  'Already have Plus or Pro? Go to the next step.'])}
            ${web('chatgpt.com/pricing', `<div class="mockPlans">${plan('Go', '$8 a month', 'Get Go')}${plan('Plus', '$20 a month', 'Get Plus', true)}${plan('Pro', 'from $100 a month', 'Get Pro')}</div>`)}`,
    },
    {
        id: 'codex', title: 'Install Codex', both: true, done: c => c.codex.ok, detail: c => c.codex.version && `Codex ${c.codex.version}`,
        body: () => `${ol([`Paste: ${cmd('curl -fsSL https://chatgpt.com/codex/install.sh | sh')}`, newTerminal])}
            ${term(['$ curl -fsSL https://chatgpt.com/codex/install.sh | sh', '! Codex installed'])}
            <p class="hint small">Instructions from OpenAI: ${link('https://developers.openai.com/codex/cli', 'Codex CLI')}</p>`,
    },
    {
        id: 'codexAuth', title: 'Sign Codex in to your ChatGPT account', both: true, done: c => c.codexAuth.ok,
        body: () => `${ol([`Paste: ${cmd('codex login')}`,
                  'Your web browser opens a ChatGPT sign-in page. Sign in with the account that has your plan, and allow Codex.',
                  'When the page says you are signed in, close that tab and come back here.'])}
            ${web('auth.openai.com', `<p>Sign in to continue to <b>Codex</b></p>${btn('Continue', true)}`)}
            <p>To see that it worked, paste ${cmd('codex login status')}</p>
            ${term(['$ codex login status', '! Logged in using ChatGPT'])}`,
    },
    {
        id: 'archon', title: 'Install Archon (it runs the workflows)', done: c => c.archon.ok && c.archonClaude.ok && (state.engines !== 'both' || c.archonCodex.ok),
        detail: c => c.archon.version && `Archon ${c.archon.version}${c.archonClaude.ok ? ', Claude connected' : ''}${c.archonCodex.ok ? ', Codex connected' : ''}`,
        body: c => `${ol([`Paste: ${cmd('curl -fsSL https://archon.diy/install | bash')}`,
                  `When it asks which AI to add, choose <b>Claude</b>${state.engines === 'both' ? ' <b>and Codex</b>' : ''}.`,
                  newTerminal,
                  `Already installed, but not connected? Paste: ${cmd(state.engines === 'both' ? 'archon provider add claude codex' : 'archon provider add claude')}`])}
            ${term(['$ archon doctor', '✓ Config files: valid', `! ✓ Installed providers: claude${state.engines === 'both' ? ', codex' : ''}`, '…', 'All checks passed.'])}
            <p class="hint small">More about Archon: ${link('https://archon.diy/getting-started/installation/', 'archon.diy')}</p>`,
    },
    {
        id: 'workbook', title: 'Make your workbook (or open one you have)', done: c => c.workbook.ok,
        detail: () => state.ready && state.title,
        body: () => `<p>A workbook is a folder holding your lesson page and everything the workflows add to it.</p>
            <div class="cards">
                <form class="card" data-gs="new"><h3>Start a new workbook</h3>
                    <label>Title <input name="title" placeholder="Introduction to Ancient Scripts" required></label>
                    <label>Folder to create <input name="path" value="${esc(suggestFolder())}" required></label>
                    <button>Create</button></form>
                <form class="card" data-gs="open"><h3>Open a workbook you have</h3>
                    <label>Its folder <input name="path" placeholder="/home/me/myWorkbook" required value="${esc(state.workbook || '')}"></label>
                    <button>Open</button></form>
            </div>`,
    },
    {
        id: 'tools', title: 'Set up the writing and research tools', done: c => c.tools.ok,
        body: () => `<p>This builds the voice and writing-check tools inside this app's folder and connects your workbook to them. The first time takes a few minutes; you can watch here.</p>
            <button type="button" data-gs-setup ${state.ready ? '' : 'disabled'}>Set up the tools</button>
            ${state.ready ? '' : '<p class="warn small">Make or open a workbook first (the step above).</p>'}
            <pre id="gsLog" class="log" hidden></pre>
            <p class="hint small">Research uses Exa and OpenAlex, which need no account.</p>`,
    },
];

function suggestFolder() {
    const home = (state.workbook || '').match(/^(\/(?:home|Users)\/[^/]+)/)?.[1];
    return home ? home + '/myWorkbook' : '';
}

const visible = () => STEPS.filter(s => !s.both || state.engines === 'both');

async function runChecks() {
    if (checking) return; checking = true; drawGetStarted();
    try { checks = await api('checks'); state.engines = checks.engines; }
    finally { checking = false; drawGetStarted(); }
}

function drawGetStarted() {
    const el = $('#getStarted'); if (!el) return;
    if (!checks && !checking) { runChecks(); }
    const c = checks?.checks, steps = visible();
    const isDone = s => s.id === 'accounts' || s.id === 'terminal' ? s.done() : !!(c && s.done(c));
    const doneN = steps.filter(isDone).length, first = steps.find(s => !isDone(s));
    if (!openStep || !steps.find(s => s.id === openStep)) openStep = first?.id;
    el.innerHTML = `
        <div class="gsHead">
            <div><h2>Get started</h2>
            <p class="hint">Go down the list. Each step checks itself on this computer; press <b>Check again</b> after you finish one. Links open in a new tab, so this page stays here.
            The first time takes about ${state.engines === 'both' ? '45' : '30'} minutes, mostly waiting for installs.
            The small pictures are simplified: the real screens may word things a little differently.</p></div>
            <div class="tryBox"><strong>Want to see it work first?</strong><p class="small">Try a sample run: nothing to install, no account, no cost. About 3 minutes.</p>
                <button type="button" data-tour>Try a sample run</button></div>
        </div>
        ${OS() === 'windows' ? '<p class="warn">On Windows, install Ubuntu from the Microsoft Store (it is called WSL), start this app from the Ubuntu window, and follow the Linux steps. A Windows installer is coming.</p>' : ''}
        <div class="progress" aria-label="${doneN} of ${steps.length} steps done"><span style="width:${100 * doneN / steps.length}%"></span></div>
        <p class="small">${doneN} of ${steps.length} done${checking ? ' · checking…' : ''} ${checks ? checkAgain : ''}</p>
        <ol class="gsSteps">${steps.map((s, i) => {
            const ok = isDone(s), open = s.id === openStep;
            return `<li class="${ok ? 'done' : ''} ${open ? 'open' : ''}">
                <button type="button" class="gsTitle" data-step-open="${s.id}" aria-expanded="${open}">
                    <span class="tick" aria-hidden="true">${ok ? '✓' : i + 1}</span>${esc(s.title)}
                    <small>${ok ? esc((c && s.detail?.(c)) || 'done') : ''}</small></button>
                ${open ? `<div class="gsBody">${s.body(c)}${!['accounts', 'terminal', 'workbook', 'tools'].includes(s.id) ? `<p>${ok ? '<span class="ok">Done.</span>' : 'When you have done this:'} ${checkAgain}</p>` : ''}</div>` : ''}
            </li>`;
        }).join('')}</ol>
        ${first ? '' : `<div class="card allDone"><h3>All set.</h3><p>Start with Glossary terms: it is the quickest and cheapest run (a few minutes, about $2 on pay-per-use).</p>
            <button type="button" data-gs-first>Go to Glossary terms</button></div>`}`;
}

$('#getStarted').addEventListener('click', async e => {
    const b = e.target.closest('button, a'); if (!b) return;
    if (b.dataset.stepOpen) { openStep = openStep === b.dataset.stepOpen ? '' : b.dataset.stepOpen; return drawGetStarted(); }
    if ('recheck' in b.dataset) { openStep = null; return runChecks(); }
    if (b.dataset.copy) { await navigator.clipboard.writeText(b.dataset.copy).catch(() => {}); b.textContent = 'Copied'; setTimeout(() => (b.textContent = 'Copy'), 1500); return; }
    if ('terminalOk' in b.dataset) { localStorage.terminalSeen = '1'; openStep = null; return drawGetStarted(); }
    if ('gsFirst' in b.dataset) return go({ tab: 'wb-glossary-terms', nav: 'start' });
    if ('gsSetup' in b.dataset) return busy(b, async () => {
        const log = $('#gsLog'); log.hidden = false; log.textContent = 'Setting up… (the first time takes a few minutes)';
        const r = await api('setup'); state = r; header();
        log.textContent = r.log; toast(r.ok ? 'Tools are ready.' : 'Setup reported a problem; see the log.', !r.ok);
        if (r.ok) { openStep = null; runChecks(); }
    });
});
$('#getStarted').addEventListener('change', async e => {
    if (e.target.name !== 'engines') return;
    state = await api('engines', { engines: e.target.value }); header();
    openStep = null; drawGetStarted();
});
$('#getStarted').addEventListener('submit', e => {
    const f = e.target.closest('form[data-gs]'); if (!f) return; e.preventDefault();
    busy(e.submitter, async () => {
        state = f.dataset.gs === 'new' ? await api('new', { path: f.path.value, title: f.title.value })
            : await api('open', { path: f.path.value, base: 'HEAD' });
        header(); toast(f.dataset.gs === 'new' ? 'Workbook created.' : 'Workbook opened.'); openStep = null; runChecks();
    });
});
