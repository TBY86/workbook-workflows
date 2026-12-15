#!/usr/bin/env python3
"""Teacher's Desk: a small local web app in front of the workbook workflows.

    python3 app/desk.py            then open http://127.0.0.1:3091

Standard library only. It listens on 127.0.0.1, keeps its settings in state/desk.json, and drives the
`archon` command line: every run gets its own throwaway checkout of the workbook, so the teacher's own
files change only when they press "Apply to my workbook".
"""
import base64, html, json, os, re, shutil, subprocess, sys, time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse, parse_qs

PACK = Path(__file__).resolve().parent.parent
UI = PACK / 'app' / 'ui'
STATE = PACK / 'state'
SETTINGS = STATE / 'desk.json'
RUNS = STATE / 'runs'
STARTER = PACK / 'starter'
PORT = int(os.environ.get('DESK_PORT', '3091'))

WORKFLOWS = [
    {'id': 'wb-content', 'title': 'Write intermediate and advanced lessons',
     'about': 'Reads your beginner lessons and offers ideas for deeper lessons. You pick; four writer and editor '
              'pairs write them in your voice; a final editor combines the best. You approve before anything is placed.',
     'inputs': [{'name': 'pathways', 'label': 'Writing teams', 'choices': [['4', 'Four (Claude and Codex)'], ['2', 'Two (Claude only)']]}],
     'patch': 'lessons.patch'},
    {'id': 'wb-glossary', 'title': 'Build the glossary',
     'about': 'Finds every word a learner needs defined, marks it in the page, writes the definition into the '
              'glossary, plans each word\'s ladder of reminders, and suggests the rare gold quiz word.',
     'inputs': [{'name': 'reviewer', 'label': 'Second opinion from', 'choices': [['codex', 'Codex'], ['claude', 'Claude']]}],
     'patch': 'glossary.patch'},
    {'id': 'wb-figures', 'title': 'Add helper figures',
     'about': 'Chooses which lessons need a picture, chart, timeline, locator map or interactive teaching tool; '
              'finds real images in open archives or draws them in your colours; builds and browser-tests the tools; '
              'numbers, captions and cites everything like your existing figures.',
     'inputs': [{'name': 'reviewer', 'label': 'Second opinion from', 'choices': [['codex', 'Codex'], ['claude', 'Claude']]}],
     'patch': 'figures.patch'},
]
WORKFLOWS = [w for w in WORKFLOWS if (PACK / w['id'].removeprefix('wb-')).is_dir()]  # editions ship different sets
REVIEW_FILES = ['ideasReview.md', 'lessonsReview.md', 'glossaryReview.md', 'figureChoices.md', 'figuresReview.md',
                'toolsReview.md']
AUTHOR_FILES = {'rules': 'rules.md', 'lenses': 'lenses.md', 'mission': 'mission.md', 'style': 'style.md', 'evidence': 'evidence.md'}


def settings():
    return json.loads(SETTINGS.read_text()) if SETTINGS.exists() else {}


def save_settings(s):
    STATE.mkdir(exist_ok=True)
    SETTINGS.write_text(json.dumps(s, indent=2))


def sh(args, cwd=None, timeout=120):
    r = subprocess.run(args, cwd=cwd, capture_output=True, text=True, timeout=timeout)
    return r.returncode, (r.stdout + r.stderr).strip()


def git(wb, *args):
    return sh(['git', '-C', str(wb), *args])


def commit(wb, msg, paths):
    git(wb, 'add', '--', *paths)
    code, out = sh(['git', '-C', str(wb), '-c', 'user.name=Teacher\'s Desk', '-c', 'user.email=desk@localhost',
                    'commit', '-q', '-m', msg, '--', *paths])
    return code == 0 or 'nothing to commit' in out


def base_ref():
    return os.environ.get('BASE') or settings().get('base', 'HEAD')


def wb_file(wb, rel):
    """A workbook file from the branch runs start from (the teacher's checkout may be on another branch)."""
    code, out = sh(['git', '-C', str(wb), 'show', f'{base_ref()}:{rel}'])
    if code == 0:
        return out
    return (wb / rel).read_text(encoding='utf-8') if (wb / rel).exists() else None


def workbook():
    p = os.environ.get('WORKBOOK') or settings().get('workbook')
    return Path(p) if p and Path(p).is_dir() and wb_file(Path(p), '.archon/workbook.json') else None


def wb_config(wb):
    return json.loads(wb_file(wb, '.archon/workbook.json'))


def safe_name(name, default='file'):
    stem = re.sub(r'[^A-Za-z0-9._-]+', '-', Path(name).name).strip('.-')[:80]
    return stem or default


def sections(wb):
    doc = wb_file(wb, wb_config(wb)['html']) or ''
    starts = [(m.start(), re.search(r'id="([^"]+)"', m.group(0)).group(1))
              for m in re.finditer(r'<section\b[^>]*class="[^"]*\bworkbookSection\b[^"]*"[^>]*>', doc)]
    out = []
    for i, (a, sid) in enumerate(starts):
        b = starts[i + 1][0] if i + 1 < len(starts) else len(doc)
        part = doc[a:b]
        title = re.search(r'<h2\b[^>]*>(.*?)</h2>', part, re.S)
        levels = re.findall(r'data-adaptive-lesson-level="(\w+)"', part)
        out.append({'id': sid, 'number': sid.replace('section', ''),
                    'title': re.sub(r'<[^>]+>', '', title.group(1)).strip() if title else sid,
                    'lessons': {lv: levels.count(lv) for lv in ('beginner', 'intermediate', 'advanced')}})
    return out


def archon_json(args, cwd):
    code, out = sh(['archon', *args, '--json'], cwd=cwd, timeout=60)
    start = out.find('{')
    try:
        return json.loads(out[start:]) if start >= 0 else {}
    except json.JSONDecodeError:
        return {}


def dev_tree():
    """Link the pack's workflow folders and scripts into the layout `--workflow-source` reads."""
    dev = PACK / '.dev' / 'tree'
    shutil.rmtree(dev, ignore_errors=True)
    (dev / '.archon' / 'workflows').mkdir(parents=True)
    for y in PACK.glob('*/wb-*.yaml'):
        (dev / '.archon' / 'workflows' / y.parent.name).symlink_to(y.parent)
    (dev / '.archon' / 'scripts').symlink_to(PACK / '.shared' / 'scripts')
    return dev


def run_record(run_id):
    p = RUNS / f'{run_id}.json'
    return json.loads(p.read_text()) if p.exists() else None


def artifacts_dir(info):
    return Path(info.get('output_root', '')) / 'artifacts' / 'runs' / info.get('id', '')


# ------------------------------------------------------------------ actions

def act_state(_):
    wb = workbook()
    s = settings()
    voice = sorted(p.name for p in (PACK / 'voice' / 'corpus').glob('*.txt')) if (PACK / 'voice' / 'corpus').exists() else []
    out = {'workbook': str(wb) if wb else s.get('workbook', ''), 'ready': bool(wb), 'base': s.get('base', 'HEAD'),
           'workflows': WORKFLOWS, 'voice': voice,
           'toolsBuilt': (PACK / 'venv' / 'bin' / 'write-like-me-mcp').exists(),
           'archon': shutil.which('archon') is not None}
    if wb:
        cfg = wb_config(wb)
        ex = wb / '.archon' / 'author' / 'figureExamples'
        out.update({'title': cfg.get('title', ''), 'sections': sections(wb),
                    'figureExamples': sorted(p.name for p in ex.iterdir()) if ex.exists() else [],
                    'mcpReady': (wb / '.archon' / 'mcp' / 'research.json').exists(),
                    'author': {k: (wb / '.archon' / 'author' / f).read_text() if (wb / '.archon' / 'author' / f).exists() else ''
                               for k, f in AUTHOR_FILES.items()}})
    return out


def act_open_workbook(body):
    p = Path(os.path.expanduser(body.get('path', ''))).resolve()
    s = settings(); old = dict(s)
    s['workbook'] = str(p); s['base'] = body.get('base') or 'HEAD'; save_settings(s)
    if not workbook():
        save_settings(old)
        return {'error': f"No .archon/workbook.json in {p} (on {s['base']}). Choose a workbook folder, or create a new workbook."}
    return act_state(None)


def act_new_workbook(body):
    p = Path(os.path.expanduser(body.get('path', ''))).resolve()
    title = (body.get('title') or 'My Workbook').strip()
    if p.exists() and any(p.iterdir()):
        return {'error': f'{p} already exists and is not empty.'}
    shutil.copytree(STARTER, p, dirs_exist_ok=True)
    cfg = json.loads((p / '.archon' / 'workbook.json').read_text()); cfg['title'] = title
    (p / '.archon' / 'workbook.json').write_text(json.dumps(cfg, indent=2) + '\n')
    page = (p / 'workbook.html').read_text().replace('My Workbook', html.escape(title))
    (p / 'workbook.html').write_text(page)
    sh(['git', 'init', '-q'], cwd=p)
    commit(p, f'Start {title}', ['.'])
    s = settings(); s['workbook'] = str(p); s['base'] = 'HEAD'; save_settings(s)
    return act_state(None)


def act_setup(_):
    wb = workbook()
    code, out = sh(['bash', str(PACK / 'bin' / 'setup.sh'), *([str(wb)] if wb else [])], cwd=PACK, timeout=1800)
    on_base = wb and (base_ref() == 'HEAD' or git(wb, 'rev-parse', '--abbrev-ref', 'HEAD')[1] == base_ref())
    if code == 0 and on_base:
        commit(wb, 'Connect the workbook to the workflow tools', ['.archon/mcp'])  # browser-launched runs read them from git
    return {'ok': code == 0, 'log': out[-4000:], **act_state(None)}


def act_voice_add(body):
    d = PACK / 'voice' / 'corpus'; d.mkdir(parents=True, exist_ok=True)
    text = body.get('text', '')
    if len(text.split()) < 50:
        return {'error': 'A voice sample needs at least 50 words of your own writing.'}
    name = safe_name(Path(body.get('name', 'sample')).stem, 'sample') + '.txt'
    (d / name).write_text(text, encoding='utf-8')
    if (PACK / 'venv').exists():
        sh(['bash', str(PACK / 'bin' / 'setup.sh')], cwd=PACK, timeout=600)
    return act_state(None)


def act_voice_remove(body):
    f = PACK / 'voice' / 'corpus' / safe_name(body.get('name', ''))
    if f.exists() and f.suffix == '.txt':
        f.unlink()
    return act_state(None)


def act_author_save(body):
    wb = workbook()
    key = body.get('key')
    if key in AUTHOR_FILES:
        rel = f".archon/author/{AUTHOR_FILES[key]}"
    elif re.fullmatch(r'section\w+', key or ''):
        rel = f'.archon/author/sections/{key}.md'
    else:
        return {'error': 'unknown file'}
    (wb / rel).parent.mkdir(parents=True, exist_ok=True)
    (wb / rel).write_text(body.get('text', ''), encoding='utf-8')
    commit(wb, f'Update {rel}', [rel])
    return act_state(None)


def act_figure_example(body):
    wb = workbook()
    name = safe_name(body.get('name', 'example'))
    if Path(name).suffix.lower() not in ('.png', '.jpg', '.jpeg', '.svg', '.webp', '.gif'):
        return {'error': 'Upload an image: PNG, JPG, SVG, WEBP or GIF.'}
    data = base64.b64decode(body.get('data', ''))
    if len(data) > 15_000_000:
        return {'error': 'Images must be under 15 MB.'}
    d = wb / '.archon' / 'author' / 'figureExamples'; d.mkdir(parents=True, exist_ok=True)
    (d / name).write_bytes(data)
    if body.get('note'):
        notes = d / 'README.md'
        notes.write_text((notes.read_text() if notes.exists() else '# Example figures\n\n') + f"- {name}: {body['note'].strip()}\n")
    commit(wb, f'Add figure example {name}', ['.archon/author/figureExamples'])
    return act_state(None)


def lesson_html(sid, i, title, text, level='beginner'):
    paras = [p.strip() for p in re.split(r'\n\s*\n', text.strip()) if p.strip()]
    body = '\n'.join(f'                <p>&emsp;{html.escape(" ".join(p.split()))}</p>' for p in paras)
    cid = f"{sid}-{level}-{re.sub(r'[^a-z0-9]+', '-', title.lower()).strip('-')[:40] or i}"
    return (f'            <article class="adaptiveLesson" data-adaptive-lesson-level="{level}" data-content-id="{cid}">\n'
            f'                <h3 class="adaptiveLessonTitle">{html.escape(title)}</h3>\n{body}\n'
            f'                <details class="citationDisclosure">\n                    <summary>Citations</summary>\n'
            f'                </details>\n            </article>\n')


def act_add_lessons(body):
    wb = workbook()
    cfg = wb_config(wb)
    num = re.sub(r'\D', '', str(body.get('section', '')))
    lessons = [l for l in body.get('lessons', []) if l.get('title', '').strip() and l.get('text', '').strip()]
    if not num or not lessons:
        return {'error': 'Give a section number and at least one lesson with a title and text.'}
    sid = f'section{num}'
    page = wb / cfg['html']
    doc = page.read_text(encoding='utf-8')
    new = ''.join(lesson_html(sid, i, l['title'].strip(), l['text']) for i, l in enumerate(lessons))
    m = re.search(rf'<section\b[^>]*class="[^"]*\bworkbookSection\b[^"]*"[^>]*\bid="{sid}"[^>]*>', doc) or \
        re.search(rf'<section\b[^>]*\bid="{sid}"[^>]*class="[^"]*\bworkbookSection\b[^"]*"[^>]*>', doc)
    if m:
        depth, i = 0, m.start()
        for t in re.finditer(r'<(/?)section\b[^>]*>', doc[m.start():]):
            depth += -1 if t.group(1) else 1
            if depth == 0:
                i = m.start() + t.start(); break
        doc = doc[:i] + new + '        ' + doc[i:]
    else:
        title = html.escape((body.get('sectionTitle') or f'Section {num}').strip())
        block = (f'        <section class="workbookSection" id="{sid}">\n            <h2 class="sectionTitle">{title}</h2>\n'
                 f'{new}        </section>\n')
        end = doc.rfind('</main>')
        if end < 0:
            return {'error': 'Could not find </main> in the workbook page to add a new section.'}
        doc = doc[:end] + block + '    ' + doc[end:]
    page.write_text(doc, encoding='utf-8')
    if body.get('brief', '').strip():
        rel = f'.archon/author/sections/{sid}.md'
        (wb / rel).parent.mkdir(parents=True, exist_ok=True)
        (wb / rel).write_text(body['brief'].strip() + '\n')
        commit(wb, f'Brief for {sid}', [rel])
    ok = commit(wb, f'Add beginner lessons to {sid}', [cfg['html']])
    return {'ok': ok, **act_state(None)}


def act_start(body):
    wb = workbook()
    wf = next((w for w in WORKFLOWS if w['id'] == body.get('workflow')), None)
    if not wb or not wf:
        return {'error': 'Choose a workbook and a workflow first.'}
    if not (wb / '.archon' / 'mcp' / 'research.json').exists() and not wb_file(wb, '.archon/mcp/research.json'):
        return {'error': 'Set up the tools first (Setup page).'}
    inputs = {'section': str(body.get('section', '')).strip(), 'notes': body.get('notes', '')}
    for spec in wf['inputs']:
        if body.get(spec['name']):
            inputs[spec['name']] = str(body[spec['name']])
    if not inputs['section']:
        return {'error': 'Choose a section.'}
    base = base_ref()
    code, commit_id = git(wb, 'rev-parse', '--verify', f'{base}^{{commit}}')
    if code:
        return {'error': f'Cannot find {base} in the workbook: {commit_id}'}
    RUNS.mkdir(parents=True, exist_ok=True)
    checkout = RUNS / f"{wf['id']}-{time.strftime('%Y%m%d-%H%M%S')}"
    code, out = git(wb, 'worktree', 'add', '--quiet', '--detach', str(checkout), commit_id)
    if code:
        return {'error': out}
    mcp = wb / '.archon' / 'mcp'
    if mcp.exists():
        shutil.copytree(mcp, checkout / '.archon' / 'mcp', dirs_exist_ok=True)
    args = ['archon', 'workflow', 'run', '--workflow-source', str(dev_tree()), wf['id'], '--no-worktree', '--detach']
    for k, v in inputs.items():
        args += ['--input', f'{k}={v}']
    code, out = sh(args, cwd=checkout, timeout=180)
    m = re.search(r'Run id: (\w+)', out)
    if not m:
        git(wb, 'worktree', 'remove', '--force', str(checkout))
        return {'error': 'Archon did not start the run:\n' + out[-1500:]}
    rec = {'id': m.group(1), 'workflow': wf['id'], 'title': wf['title'], 'inputs': inputs, 'checkout': str(checkout),
           'base': commit_id, 'started': time.time(), 'applied': False}
    (RUNS / f"{rec['id']}.json").write_text(json.dumps(rec, indent=2))
    return {'run': rec['id']}


def act_runs(_):
    out = []
    for p in sorted(RUNS.glob('*.json'), key=lambda p: -p.stat().st_mtime) if RUNS.exists() else []:
        rec = json.loads(p.read_text())
        info = archon_json(['workflow', 'get', rec['id']], rec['checkout']) if Path(rec['checkout']).exists() else {}
        rec['status'] = info.get('status', 'unknown')
        rec['cost'] = (info.get('metadata') or {}).get('total_cost_usd')
        out.append(rec)
    return {'runs': out}


def act_run(body):
    rec = run_record(body.get('id', ''))
    if not rec:
        return {'error': 'unknown run'}
    info = archon_json(['workflow', 'get', rec['id']], rec['checkout'])
    art = artifacts_dir(info)
    reviews = sorted((f for f in REVIEW_FILES if (art / f).exists()), key=lambda f: (art / f).stat().st_mtime)
    wf = next(w for w in WORKFLOWS if w['id'] == rec['workflow'])
    patch = art / wf['patch']
    nodes = [{'id': n.get('node_id') or n.get('id'), 'status': n.get('status')} for n in (info.get('nodes') or [])]
    meta = info.get('metadata') or {}
    return {**rec, 'status': info.get('status'), 'pause': meta.get('pause_cause'), 'cost': meta.get('total_cost_usd'),
            'nodes': nodes, 'review': reviews[-1] if reviews else None, 'reviews': reviews,
            'patch': wf['patch'] if patch.exists() else None,
            'feedback': (art / 'authorFeedback.md').read_text() if (art / 'authorFeedback.md').exists() else ''}


def act_decide(body):
    rec = run_record(body.get('id', ''))
    decision = body.get('decision')
    if not rec or decision not in ('approve', 'reject'):
        return {'error': 'unknown run or decision'}
    text = (body.get('text') or ('Approved.' if decision == 'approve' else '')).strip()
    if decision == 'reject' and not text:
        return {'error': 'Say what should change.'}
    log = open(RUNS / f"{rec['id']}.log", 'a')
    subprocess.Popen(['archon', 'workflow', decision, rec['id'], text], cwd=rec['checkout'],
                     stdout=log, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, start_new_session=True)
    return {'ok': True}


def act_cancel(body):
    rec = run_record(body.get('id', ''))
    if not rec:
        return {'error': 'unknown run'}
    code, out = sh(['archon', 'workflow', 'cancel', rec['id']], cwd=rec['checkout'])
    return {'ok': code == 0, 'log': out[-800:]}


def act_apply(body):
    rec = run_record(body.get('id', ''))
    wb = workbook()
    if not rec or not wb:
        return {'error': 'unknown run'}
    info = archon_json(['workflow', 'get', rec['id']], rec['checkout'])
    wf = next(w for w in WORKFLOWS if w['id'] == rec['workflow'])
    patch = artifacts_dir(info) / wf['patch']
    if info.get('status') != 'completed' or not patch.exists():
        return {'error': 'This run has not finished with a patch yet.'}
    files = sorted(set(re.findall(r'^\+\+\+ b/(.+)$', patch.read_text(errors='replace'), re.M)))
    base = base_ref()
    current = git(wb, 'rev-parse', '--abbrev-ref', 'HEAD')[1]
    if base not in ('HEAD', current):
        # Runs start from another branch: commit there in a temporary checkout; the teacher's files stay as they are.
        tmp = RUNS / f"apply-{rec['id'][:8]}"
        code, out = git(wb, 'worktree', 'add', '--quiet', str(tmp), base)
        if code:
            return {'error': f'Could not open {base} to apply the changes: {out}'}
        try:
            code, out = git(tmp, 'apply', '--check', str(patch))
            if code:
                return {'error': f'The patch no longer fits {base}:\n' + out[-1200:]}
            git(tmp, 'apply', str(patch))
            commit(tmp, f"{wf['title']}: section {rec['inputs'].get('section')} (run {rec['id'][:8]})", files)
        finally:
            git(wb, 'worktree', 'remove', '--force', str(tmp))
        rec['applied'] = True
        (RUNS / f"{rec['id']}.json").write_text(json.dumps(rec, indent=2))
        return {'ok': True, 'files': files, 'branch': base}
    dirty = [f for f in files if git(wb, 'status', '--porcelain', '--', f)[1]]
    if dirty:
        return {'error': 'These files have unsaved changes in your workbook; commit or undo them first: ' + ', '.join(dirty)}
    code, out = git(wb, 'apply', '--check', str(patch))
    if code:
        return {'error': 'The patch no longer fits your workbook (it changed since the run started):\n' + out[-1200:]}
    git(wb, 'apply', str(patch))
    commit(wb, f"{wf['title']}: section {rec['inputs'].get('section')} (run {rec['id'][:8]})", files)
    rec['applied'] = True
    (RUNS / f"{rec['id']}.json").write_text(json.dumps(rec, indent=2))
    return {'ok': True, 'files': files}


def act_finish(body):
    """Remove a finished run's throwaway checkout (its artifacts stay in Archon)."""
    rec = run_record(body.get('id', ''))
    wb = workbook()
    if rec and wb and Path(rec['checkout']).exists():
        git(wb, 'worktree', 'remove', '--force', rec['checkout'])
    if rec:
        (RUNS / f"{rec['id']}.json").unlink(missing_ok=True)
    return act_runs(None)


ACTIONS = {'state': act_state, 'open': act_open_workbook, 'new': act_new_workbook, 'setup': act_setup,
           'voice-add': act_voice_add, 'voice-remove': act_voice_remove, 'author': act_author_save,
           'figure-example': act_figure_example, 'lessons': act_add_lessons, 'start': act_start, 'runs': act_runs,
           'run': act_run, 'decide': act_decide, 'cancel': act_cancel, 'apply': act_apply, 'finish': act_finish}
TYPES = {'.html': 'text/html; charset=utf-8', '.js': 'text/javascript', '.css': 'text/css', '.md': 'text/plain; charset=utf-8',
         '.json': 'application/json', '.png': 'image/png', '.jpg': 'image/jpeg', '.jpeg': 'image/jpeg', '.gif': 'image/gif',
         '.svg': 'image/svg+xml', '.webp': 'image/webp', '.patch': 'text/plain; charset=utf-8'}


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def send(self, code, data, ctype='application/json'):
        body = data if isinstance(data, bytes) else json.dumps(data).encode()
        self.send_response(code)
        self.send_header('Content-Type', ctype)
        self.send_header('Content-Length', str(len(body)))
        self.send_header('X-Content-Type-Options', 'nosniff')
        self.send_header('Cache-Control', 'no-store')
        if ctype.startswith('image/svg'):
            self.send_header('Content-Security-Policy', "default-src 'none'; style-src 'unsafe-inline'")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        u = urlparse(self.path)
        if u.path == '/api/file':
            q = parse_qs(u.query)
            rec = run_record(q.get('run', [''])[0])
            if not rec:
                return self.send(404, {'error': 'unknown run'})
            info = archon_json(['workflow', 'get', rec['id']], rec['checkout'])
            base = artifacts_dir(info).resolve()
            f = (base / q.get('path', [''])[0]).resolve()
            if base not in f.parents or not f.is_file():
                return self.send(404, {'error': 'not found'})
            return self.send(200, f.read_bytes(), TYPES.get(f.suffix.lower(), 'application/octet-stream'))
        name = 'index.html' if u.path in ('/', '') else u.path.lstrip('/')
        f = (UI / name).resolve()
        if UI.resolve() not in f.parents or not f.is_file():
            return self.send(404, {'error': 'not found'})
        self.send(200, f.read_bytes(), TYPES.get(f.suffix, 'application/octet-stream'))

    def do_POST(self):
        # A custom header cannot be sent cross-site without a CORS preflight, which this server never grants.
        if self.headers.get('X-Desk') != '1':
            return self.send(403, {'error': 'forbidden'})
        name = urlparse(self.path).path.removeprefix('/api/')
        act = ACTIONS.get(name)
        if not act:
            return self.send(404, {'error': 'unknown action'})
        n = int(self.headers.get('Content-Length') or 0)
        try:
            body = json.loads(self.rfile.read(n) or b'{}')
            self.send(200, act(body))
        except Exception as e:  # report, do not crash the server
            self.send(500, {'error': f'{type(e).__name__}: {e}'})


def cli(argv):
    """desk.py start <workflow> [name=value ...]   |   desk.py clean   |   desk.py runs"""
    if argv[0] == 'start' and len(argv) > 1:
        body = {'workflow': argv[1], **dict(a.split('=', 1) for a in argv[2:])}
        r = act_start(body)
        print(r.get('error') or f"started {r['run']}  (see it in the Teacher's Desk, or: archon workflow get {r['run']})")
        return 1 if 'error' in r else 0
    if argv[0] == 'runs':
        for r in act_runs(None)['runs']:
            print(f"{r['id']}  {r['status']:<10} {r['workflow']:<12} section {r['inputs'].get('section')}  {r['checkout']}")
        return 0
    if argv[0] == 'clean':
        for r in act_runs(None)['runs']:
            if r['status'] not in ('running', 'paused', 'pending'):
                act_finish({'id': r['id']}); print(f"removed ({r['status']}): {r['checkout']}")
        if workbook():
            git(workbook(), 'worktree', 'prune')
        return 0
    print(cli.__doc__); return 2


def main():
    if len(sys.argv) > 1:
        sys.exit(cli(sys.argv[1:]))
    if not shutil.which('archon'):
        print('Archon is not installed: see https://archon.diy', file=sys.stderr)
    srv = ThreadingHTTPServer(('127.0.0.1', PORT), Handler)
    print(f"Teacher's Desk: http://127.0.0.1:{PORT}")
    srv.serve_forever()


if __name__ == '__main__':
    main()
