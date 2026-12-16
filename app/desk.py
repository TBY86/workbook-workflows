#!/usr/bin/env python3
"""Workbook Builder: a small local web app in front of the workbook workflows.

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
    {'id': 'wb-content', 'short': 'Lessons', 'order': 1, 'title': 'Write intermediate and advanced lessons',
     'about': 'Reads your beginner lessons and offers ideas for deeper lessons. You pick; four writer and editor '
              'pairs write them in your voice; a final editor combines the best. You approve before anything is placed.',
     'engine': {'name': 'pathways', 'claude': '2', 'both': '4'},  # four writing teams with Codex, two with Claude only
     'patch': 'lessons.patch'},
    {'id': 'wb-glossary-terms', 'short': 'Glossary terms', 'order': 3, 'title': 'Glossary terms',
     'about': 'Finds every word a learner needs defined in a section and offers one to three possible definitions '
              'for each, with sources, checked by a second model. You choose; the list is added to your workbook.',
     'engine': {'name': 'reviewer', 'claude': 'claude', 'both': 'codex'},
     'patch': 'glossaryTerms.patch'},
    {'id': 'wb-figures', 'short': 'Figures', 'order': 2, 'title': 'Add helper figures',
     'about': 'Chooses which lessons need a picture, chart, timeline, locator map or interactive teaching tool; '
              'finds real images in open archives or draws them in your colours; builds and browser-tests the tools; '
              'numbers, captions and cites everything like your existing figures.',
     'engine': {'name': 'reviewer', 'claude': 'claude', 'both': 'codex'},
     'patch': 'figures.patch'},
]


# Training material: what each tool or role learns from the teacher's own examples. Each entry is one tab.
# 'dir' is where the material is kept in the workbook (committed, so runs see it); 'guides' are the author's
# written instructions shown in the same tab; the voice tool's samples live with the app (voice/corpus).
TRAINING = {
    'wb-content': [
        {'id': 'voice', 'title': 'Write like me', 'kind': 'voice',
         'learns': 'how you sound. The voice tool studies everything here; every writer and the final editor check their drafts against it.',
         'ask': 'Upload as much of your own writing as you can: lessons, sermons, articles, letters. More is better; each piece should be at least 50 words and written by you.'},
        {'id': 'research', 'title': 'Researchers', 'kind': 'text', 'dir': '.archon/training/content/research', 'guides': ['evidence'],
         'learns': 'which sources you trust and how you cite them.',
         'ask': 'Add reading lists, bibliographies, or passages with citations done the way you want.'},
        {'id': 'ideas', 'title': 'Idea planners', 'kind': 'text', 'dir': '.archon/training/content/ideas', 'guides': ['lenses'],
         'learns': 'what a good deeper lesson looks like for your learners.',
         'ask': 'Add outlines or descriptions of intermediate and advanced lessons you consider strong.'},
        {'id': 'writers', 'title': 'Writers', 'kind': 'text', 'dir': '.archon/training/content/writers', 'guides': ['style'],
         'learns': 'the shape of your finished lessons: length, openings, examples, endings.',
         'ask': 'Add finished intermediate or advanced lessons you wrote. They show the target; the voice tool handles how you sound.'},
        {'id': 'editors', 'title': 'Editors', 'kind': 'text', 'dir': '.archon/training/content/editors',
         'learns': 'what you fix and what you leave alone.',
         'ask': 'Add your editing checklist, or before-and-after passages you edited yourself.'},
    ],
    'wb-figures': [
        {'id': 'planner', 'title': 'Figure planner', 'kind': 'text', 'dir': '.archon/training/figures/planner',
         'learns': 'where a figure earns its place and which kinds you use.',
         'ask': 'Describe or paste lesson passages that have a figure you like, and say why the figure helps there.'},
        {'id': 'maker', 'title': 'Figure maker', 'kind': 'image', 'dir': '.archon/author/figureExamples',
         'learns': 'the look of your figures: colours, lettering, line weight, layout.',
         'ask': 'Upload figures whose look new figures should copy, each with a note on what to copy.'},
        {'id': 'captions', 'title': 'Captions and credits', 'kind': 'text', 'dir': '.archon/training/figures/captions',
         'learns': 'how you number, caption and credit figures.',
         'ask': 'Paste captions and image credits written the way you want them.'},
        {'id': 'tools', 'title': 'Teaching-tool builder', 'kind': 'mixed', 'dir': '.archon/training/figures/tools',
         'learns': 'what your interactive teaching tools do and look like.',
         'ask': 'Upload screenshots of interactive tools you like, or describe them: what the student does, step by step.'},
    ],
    'wb-glossary-terms': [
        {'id': 'finder', 'title': 'Term finder', 'kind': 'text', 'dir': '.archon/training/glossaryTerms/finder',
         'learns': 'which words your learners need defined, and which they do not.',
         'ask': 'Add glossary term lists from your earlier material, or lists of words your students struggled with.'},
        {'id': 'definer', 'title': 'Definition writer', 'kind': 'text', 'dir': '.archon/training/glossaryTerms/definer',
         'learns': 'how you define a word: length, tone, examples, sources.',
         'ask': 'Paste definitions you wrote or like, and name the dictionaries and references you trust.'},
    ],
}
REVIEW_STAGES = {'ideasReview.md': 'Lesson ideas', 'lessonsReview.md': 'Lessons',
                 'termsReview.md': 'Glossary terms', 'figureChoices.md': 'Figure choices', 'figuresReview.md': 'Figures',
                 'toolsReview.md': 'Teaching tools'}
try:  # the complete edition adds its workflows; the open edition has no complete.py
    sys.path.insert(0, str(PACK / 'app'))
    import complete
    WORKFLOWS += complete.WORKFLOWS; TRAINING.update(complete.TRAINING); REVIEW_STAGES.update(complete.REVIEW_STAGES)
except ImportError:
    pass
WORKFLOWS = sorted((w for w in WORKFLOWS if (PACK / w['id'].removeprefix('wb-')).is_dir()), key=lambda w: w.get('order', 9))  # only workflows this copy has
TEXT_TYPES = ('.txt', '.md', '.markdown', '.html', '.htm', '.docx', '.pdf')
IMAGE_TYPES = ('.png', '.jpg', '.jpeg', '.svg', '.webp', '.gif')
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
    code, out = sh(['git', '-C', str(wb), '-c', 'user.name=Workbook Builder', '-c', 'user.email=desk@localhost',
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


# ------------------------------------------------------------------ getting started: accounts and installed tools

PLATFORM = {'darwin': 'mac', 'win32': 'windows'}.get(sys.platform, 'linux')
MIN_ARCHON = (0, 13, 2)


def refresh_path():
    """Installers put tools in folders a shell adds to PATH only in new terminals; look there too, so the app sees a
    tool the moment it is installed, and runs it starts can use it."""
    home = Path.home()
    extra = [home / '.local' / 'bin', home / '.bun' / 'bin', home / '.claude' / 'local', Path('/opt/homebrew/bin'),
             Path('/usr/local/bin')]
    nvm = sorted((home / '.nvm' / 'versions' / 'node').glob('v*/bin'),
                 key=lambda p: [int(x) for x in re.findall(r'\d+', p.parent.name)])
    extra += nvm[-1:]
    have = os.environ.get('PATH', '').split(os.pathsep)
    os.environ['PATH'] = os.pathsep.join(have + [str(d) for d in extra if d.is_dir() and str(d) not in have])


def engines_setting():
    """'claude' (only Claude) or 'both' (Claude and Codex). The complete edition starts on both."""
    e = settings().get('engines')
    if e in ('claude', 'both'):
        return e
    return 'both' if (PACK / 'app' / 'complete.py').exists() else None


def version_of(cmd, *args):
    if not shutil.which(cmd):
        return None
    try:
        code, out = sh([cmd, *args], timeout=30)
    except (OSError, subprocess.TimeoutExpired):
        return None
    m = re.search(r'(\d+)\.(\d+)(?:\.(\d+))?', out)
    return tuple(int(x or 0) for x in m.groups()) if code == 0 and m else None


def codex_signed_in():
    if not shutil.which('codex'):
        return False
    try:
        code, out = sh(['codex', 'login', 'status'], timeout=30)
    except (OSError, subprocess.TimeoutExpired):
        return False
    return code == 0 and 'logged in' in out.lower() and 'not logged in' not in out.lower()


def claude_signed_in():
    """Only whether Claude Code is signed in: the account itself (name, email) never leaves this function."""
    if not shutil.which('claude'):
        return False
    try:
        code, out = sh(['claude', 'auth', 'status'], timeout=30)
        return bool(json.loads(out[out.find('{'):]).get('loggedIn'))
    except (OSError, subprocess.TimeoutExpired, ValueError):
        return False


def act_checks(_):
    """Each step of Get started, checked on this computer. Only yes/no and version numbers are returned."""
    refresh_path()
    v = lambda t: '.'.join(map(str, t)) if t else None
    py = version_of('python3.12', '--version')
    node = version_of('node', '--version')
    archon = version_of('archon', '--version')
    providers = ''
    if archon:
        try:
            providers = next((l for l in sh(['archon', 'doctor'], timeout=90)[1].splitlines() if 'Installed providers' in l), '')
        except (OSError, subprocess.TimeoutExpired):
            pass
    wb = workbook()
    c = {
        'python': {'ok': bool(py), 'version': v(py)},
        'git': {'ok': bool(version_of('git', '--version')), 'version': v(version_of('git', '--version'))},
        'node': {'ok': bool(node and node[0] >= 20), 'version': v(node)},
        'bun': {'ok': bool(version_of('bun', '--version')), 'version': v(version_of('bun', '--version'))},
        'claude': {'ok': bool(shutil.which('claude')), 'version': v(version_of('claude', '--version'))},
        'claudeAuth': {'ok': claude_signed_in()},
        'codex': {'ok': bool(shutil.which('codex')), 'version': v(version_of('codex', '--version'))},
        'codexAuth': {'ok': codex_signed_in()},
        'archon': {'ok': bool(archon and archon >= MIN_ARCHON), 'version': v(archon)},
        'archonClaude': {'ok': 'claude' in providers},
        'archonCodex': {'ok': 'codex' in providers},
        'workbook': {'ok': bool(wb)},
        'tools': {'ok': (PACK / 'venv' / 'bin' / 'write-like-me-mcp').exists() and bool(wb)
                  and (wb / '.archon' / 'mcp' / 'research.json').exists()},
    }
    return {'checks': c, 'engines': engines_setting(), 'platform': PLATFORM}


def act_engines(body):
    e = body.get('engines')
    if e not in ('claude', 'both'):
        return {'error': 'Choose one of the two.'}
    s = settings(); s['engines'] = e; save_settings(s)
    return act_state(None)


# ------------------------------------------------------------------ actions

def act_state(_):
    wb = workbook()
    s = settings()
    voice = sorted(p.name for p in (PACK / 'voice' / 'corpus').glob('*.txt')) if (PACK / 'voice' / 'corpus').exists() else []
    out = {'workbook': str(wb) if wb else s.get('workbook', ''), 'ready': bool(wb), 'base': s.get('base', 'HEAD'),
           'workflows': WORKFLOWS, 'voice': voice,
           'toolsBuilt': (PACK / 'venv' / 'bin' / 'write-like-me-mcp').exists(),
           'archon': shutil.which('archon') is not None, 'training': training_state(wb), 'engines': engines_setting(),
           'platform': PLATFORM,
           'edition': 'complete' if (PACK / 'app' / 'complete.py').exists() else 'open'}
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


def extract_text(name, data):
    """Plain text from an uploaded document: text, Markdown, HTML, Word (.docx) or PDF (when pdftotext is installed)."""
    ext = Path(name).suffix.lower()
    if ext == '.docx':
        import zipfile, io
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            xml = z.read('word/document.xml').decode('utf-8', 'replace')
        xml = re.sub(r'</w:p>', '\n\n', xml)
        return html.unescape(re.sub(r'<[^>]+>', '', xml)).strip()
    if ext == '.pdf':
        if not shutil.which('pdftotext'):
            raise ValueError('Reading PDFs needs pdftotext (poppler-utils). Save the file as text or Word instead.')
        r = subprocess.run(['pdftotext', '-layout', '-', '-'], input=data, capture_output=True, timeout=120)
        return r.stdout.decode('utf-8', 'replace').strip()
    text = data.decode('utf-8', 'replace')
    if ext in ('.html', '.htm'):
        text = re.sub(r'(?is)<(script|style)\b.*?</\1>', '', text)
        text = html.unescape(re.sub(r'<[^>]+>', ' ', re.sub(r'(?i)</(p|h\d|li|div)>', '\n\n', text)))
        text = re.sub(r'[ \t]+', ' ', text)
    return text.strip()


def upload_bytes(body):
    if body.get('data'):
        data = base64.b64decode(body['data'])
    else:
        data = (body.get('text') or '').encode('utf-8')
    if len(data) > 25_000_000:
        raise ValueError('Files must be under 25 MB.')
    return data


def trainee(wf_id, tid):
    return next((t for t in TRAINING.get(wf_id, []) if t['id'] == tid), None)


def training_state(wb):
    out = {}
    for w in WORKFLOWS:
        tabs = []
        for t in TRAINING.get(w['id'], []):
            tab = {k: t[k] for k in ('id', 'title', 'kind', 'learns', 'ask')}
            if t['kind'] == 'voice':
                d = PACK / 'voice' / 'corpus'
                files = sorted(d.glob('*.txt')) if d.exists() else []
                tab['files'] = [{'name': f.name, 'words': len(f.read_text(errors='replace').split())} for f in files]
            else:
                d = wb / t['dir'] if wb else None
                files = sorted(f for f in d.iterdir() if f.is_file() and f.name not in ('README.md', 'notes.json')) if d and d.exists() else []
                tab['files'] = [{'name': f.name, 'words': len(f.read_text(errors='replace').split()) if f.suffix == '.md' else None}
                                for f in files]
            tab['guides'] = {g: (wb / '.archon' / 'author' / AUTHOR_FILES[g]).read_text()
                             if wb and (wb / '.archon' / 'author' / AUTHOR_FILES[g]).exists() else '' for g in t.get('guides', [])}
            tabs.append(tab)
        out[w['id']] = tabs
    return out


def write_training_readme(wb, t, wf_title):
    d = wb / t['dir']
    notes = d / 'notes.json'
    meta = json.loads(notes.read_text()) if notes.exists() else {}
    lines = [f"# Training material: {t['title']} ({wf_title})", '',
             f"The author added these examples of their own work for this role. What to learn from them: {t['learns']}",
             'Follow their pattern; they outrank general habits.', '']
    for f in sorted(p for p in d.iterdir() if p.is_file() and p.name not in ('README.md', 'notes.json')):
        lines.append(f"- {f.name}" + (f": {meta[f.name]}" if meta.get(f.name) else ''))
    (d / 'README.md').write_text('\n'.join(lines) + '\n', encoding='utf-8')


def act_training_add(body):
    wb = workbook()
    wf = next((w for w in WORKFLOWS if w['id'] == body.get('workflow')), None)
    t = trainee(body.get('workflow'), body.get('tab'))
    if not wf or not t:
        return {'error': 'unknown training tab'}
    name = body.get('name') or 'pasted.txt'
    ext = Path(name).suffix.lower()
    data = upload_bytes(body)
    if t['kind'] == 'voice':
        if ext not in TEXT_TYPES:
            return {'error': f'{name}: the voice tool reads text, Word or PDF files.'}
        text = extract_text(name, data)
        if len(text.split()) < 50:
            return {'error': f'{name}: a voice sample needs at least 50 words of your own writing.'}
        d = PACK / 'voice' / 'corpus'; d.mkdir(parents=True, exist_ok=True)
        (d / (safe_name(Path(name).stem, 'sample') + '.txt')).write_text(text, encoding='utf-8')
        return {'ok': True}
    if not wb:
        return {'error': 'Open a workbook first.'}
    d = wb / t['dir']; d.mkdir(parents=True, exist_ok=True)
    if ext in IMAGE_TYPES and t['kind'] in ('image', 'mixed'):
        out = d / safe_name(name)
        out.write_bytes(data)
    elif ext in TEXT_TYPES and t['kind'] in ('text', 'mixed'):
        text = extract_text(name, data)
        if not text.strip():
            return {'error': f'{name}: no text found in it.'}
        out = d / (safe_name(Path(name).stem, 'example') + '.md')
        out.write_text(text + '\n', encoding='utf-8')
    else:
        return {'error': f"{name}: this tab takes {'images' if t['kind'] == 'image' else 'text, Word or PDF files'}."}
    if body.get('note', '').strip():
        notes = d / 'notes.json'
        meta = json.loads(notes.read_text()) if notes.exists() else {}
        meta[out.name] = body['note'].strip(); notes.write_text(json.dumps(meta, indent=2))
    if t['dir'] == '.archon/author/figureExamples' and body.get('note', '').strip():
        r = d / 'README.md'  # the existing figure-example notes file the figures workflow reads
        r.write_text((r.read_text() if r.exists() else '# Example figures\n\n') + f"- {out.name}: {body['note'].strip()}\n")
    else:
        write_training_readme(wb, t, wf['title'])
    if not body.get('noCommit'):
        commit(wb, f"Training material for {wf['title']}: {t['title']}", [t['dir']])
    return {'ok': True}


def act_training_done(body):
    """After a batch of uploads: commit the workbook material once, and refresh the voice tool's profile."""
    wb = workbook()
    wf = next((w for w in WORKFLOWS if w['id'] == body.get('workflow')), None)
    t = trainee(body.get('workflow'), body.get('tab'))
    if t and t['kind'] == 'voice':
        sh(['bash', str(PACK / 'bin' / 'setup.sh'), '--voice-only'], cwd=PACK, timeout=900)
    elif t and wb and wf:
        commit(wb, f"Training material for {wf['title']}: {t['title']}", [t['dir']])
    return act_state(None)


def act_training_remove(body):
    wb = workbook()
    wf = next((w for w in WORKFLOWS if w['id'] == body.get('workflow')), None)
    t = trainee(body.get('workflow'), body.get('tab'))
    if not t:
        return {'error': 'unknown training tab'}
    d = PACK / 'voice' / 'corpus' if t['kind'] == 'voice' else wb / t['dir']
    f = d / safe_name(body.get('name', ''))
    if f.is_file() and f.name not in ('README.md', 'notes.json'):
        f.unlink()
        if t['kind'] == 'voice':
            sh(['bash', str(PACK / 'bin' / 'setup.sh'), '--voice-only'], cwd=PACK, timeout=900)
        else:
            write_training_readme(wb, t, wf['title']) if t['dir'] != '.archon/author/figureExamples' else None
            git(wb, 'add', '-A', '--', t['dir'])
            commit(wb, f"Remove training material {f.name}", [t['dir']])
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
    refresh_path()
    wb = workbook()
    wf = next((w for w in WORKFLOWS if w['id'] == body.get('workflow')), None)
    if not wb or not wf:
        return {'error': 'Choose a workbook and a workflow first.'}
    if not (wb / '.archon' / 'mcp' / 'research.json').exists() and not wb_file(wb, '.archon/mcp/research.json'):
        return {'error': 'Set up the tools first (Setup page).'}
    inputs = {'section': str(body.get('section', '')).strip(), 'notes': body.get('notes', '')}
    engines = engines_setting()
    if not engines:
        return {'error': 'First say which AI accounts you have (Workbook tab, Get started, step 1).'}
    if engines == 'both' and not codex_signed_in():
        return {'error': 'You chose Claude and Codex, but Codex is not signed in. See Get started (Workbook tab), or '
                         'choose "I have only Claude" there.'}
    if wf.get('engine'):
        inputs[wf['engine']['name']] = wf['engine'][engines]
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
    reviews = sorted((f for f in REVIEW_STAGES if (art / f).exists()), key=lambda f: (art / f).stat().st_mtime)
    wf = next(w for w in WORKFLOWS if w['id'] == rec['workflow'])
    patch = art / wf['patch']
    nodes = [{'id': n.get('node_id') or n.get('id'), 'status': n.get('status')} for n in (info.get('nodes') or [])]
    meta = info.get('metadata') or {}
    return {**rec, 'status': info.get('status'), 'pause': meta.get('pause_cause'), 'cost': meta.get('total_cost_usd'),
            'nodes': nodes, 'review': reviews[-1] if reviews else None, 'reviews': reviews,
            'stages': {f: REVIEW_STAGES[f] for f in reviews}, 'rounds': rec.get('rounds', []),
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
    # Keep this round: the review page as the teacher saw it, and what they decided (the left-hand steps).
    info = archon_json(['workflow', 'get', rec['id']], rec['checkout'])
    art = artifacts_dir(info)
    reviews = sorted((f for f in REVIEW_STAGES if (art / f).exists()), key=lambda f: (art / f).stat().st_mtime)
    rounds = rec.setdefault('rounds', [])
    if reviews:
        rd = RUNS / f"{rec['id']}.rounds"; rd.mkdir(exist_ok=True)
        n = len(rounds) + 1
        shutil.copyfile(art / reviews[-1], rd / f'{n:02d}-{reviews[-1]}')
        rounds.append({'n': n, 'file': f'{n:02d}-{reviews[-1]}', 'stage': REVIEW_STAGES[reviews[-1]],
                       'decision': decision, 'text': text, 'at': time.time()})
        (RUNS / f"{rec['id']}.json").write_text(json.dumps(rec, indent=2))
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
        shutil.rmtree(RUNS / f"{rec['id']}.rounds", ignore_errors=True)
    return act_runs(None)


ACTIONS = {'state': act_state, 'open': act_open_workbook, 'new': act_new_workbook, 'setup': act_setup,
           'voice-add': act_voice_add, 'voice-remove': act_voice_remove, 'author': act_author_save,
           'figure-example': act_figure_example, 'training-add': act_training_add,
           'training-done': act_training_done, 'training-remove': act_training_remove, 'lessons': act_add_lessons, 'start': act_start, 'runs': act_runs,
           'run': act_run, 'decide': act_decide, 'checks': act_checks, 'engines': act_engines, 'cancel': act_cancel, 'apply': act_apply, 'finish': act_finish}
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
            rel = q.get('path', [''])[0]
            if rel.startswith('rounds/'):
                base = (RUNS / f"{rec['id']}.rounds").resolve()
                f = (base / rel.removeprefix('rounds/')).resolve()
                if base in f.parents and f.is_file():
                    return self.send(200, f.read_bytes(), TYPES.get(f.suffix.lower(), 'application/octet-stream'))
            info = archon_json(['workflow', 'get', rec['id']], rec['checkout'])
            base = artifacts_dir(info).resolve()
            f = (base / rel).resolve()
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
        print(r.get('error') or f"started {r['run']}  (see it in the Workbook Builder, or: archon workflow get {r['run']})")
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
    refresh_path()
    if len(sys.argv) > 1:
        sys.exit(cli(sys.argv[1:]))
    if not shutil.which('archon'):
        print('Archon is not installed: see https://archon.diy', file=sys.stderr)
    srv = ThreadingHTTPServer(('127.0.0.1', PORT), Handler)
    print(f"Workbook Builder: http://127.0.0.1:{PORT}")
    srv.serve_forever()


if __name__ == '__main__':
    main()
