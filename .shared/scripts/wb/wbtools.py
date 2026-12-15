#!/usr/bin/env python3
"""Deterministic helpers for the workbook workflows: lessons, glossary, figures and assessment.

Reads the checkout, writes only inside the run's artifacts directory. No network, no model.

  extract       section text with paragraph ids, lessons, glossary carriers, existing questions
  gloss-check   validate a glossary chart against the real glossary engine and the section text
  gloss-stage   build a reviewable git patch (HTML marks + registry entries) and re-verify it
  items-check   lint proposed questions (shape, XP, spelling, duplicates, anchors)
  blind         strip answers from items for the independent solver
  solve-compare compare the solver's answers to the answer key
  items-stage   build a reviewable git patch for the question registries and re-verify it
  lessons-check check drafted lessons (plan coverage, claim tags vs evidence, removed sentences, prose audit)
  integrate-check prove an HTML integration touched only planned lessons; write lessons.patch
  render        write the author review page (review.md)
"""
import time, argparse, difflib, hashlib, html, json, os, re, shutil, subprocess, sys, tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
HTML_NAME = 'new moon workbook.html'
GLOSSARY = 'workbook/glossary/glossary.js'
FUSE = 'shared/vendor/fuse.min.js'
CARD = 'workbook/prompts/card/cardRegistry.js'
STATIC = 'workbook/prompts/static/staticRegistry.js'
LEVELS = ('beginner', 'intermediate', 'advanced', 'spiritual')
XP_HOUSE = {'beginner': 10, 'intermediate': 20, 'advanced': 40, 'spiritual': 30}
TYPES = {
    'multipleChoice': ('choices',), 'trueFalse': ('answer',), 'fillBlank': ('blankAnswers',),
    'openAnswer': ('answer', 'keywords'), 'matching': ('pairs',), 'categorize': ('categories', 'chips'),
    'ranking': ('items',), 'spiritualJournal': ('answer', 'keywords'), 'spiritualConcept': ('answer', 'keywords'),
}
GLOSS_CATEGORIES = ('astronomyCalendars', 'academicVocabulary', 'publication', 'person', 'religiousConcept',
                    'historicalContext', 'placeCivilization', 'originalLanguage', 'historicalSource', 'researchMethod',
                    'languageScript', 'institutionArchive', 'scripturePassage', 'artifactManuscript', 'religiousText')
CITED_CATEGORIES = ('scripturePassage', 'historicalSource', 'primarySource', 'religiousText', 'artifactManuscript', 'publication')
ENCYCLOPEDIA_CATEGORIES = ('person', 'placeCivilization', 'institutionArchive')
S3_PER_WORKBOOK = 3
BLOCK_TAGS = ('p', 'li', 'figcaption', 'h2', 'h3', 'h4', 'h5', 'summary', 'blockquote', 'td', 'dd', 'dt')


def die(msg):
    print(f'wbtools: {msg}', file=sys.stderr)
    sys.exit(2)


def read(p):
    return Path(p).read_text(encoding='utf-8')


def dump(obj, path):
    Path(path).write_text(json.dumps(obj, indent=2, ensure_ascii=False) + '\n', encoding='utf-8')


def sha(text):
    return hashlib.sha256(text.encode('utf-8')).hexdigest()


def plain(fragment):
    fragment = re.sub(r'<(script|style|svg)\b.*?</\1>', ' ', fragment, flags=re.S | re.I)
    return ' '.join(html.unescape(re.sub(r'<[^>]+>', ' ', fragment)).split())


def visible(doc):
    """Text a reader sees, ignoring markup boundaries (used to prove marking changed no words)."""
    doc = re.sub(r'<(script|style|svg)\b.*?</\1>', '', doc, flags=re.S | re.I)
    return ' '.join(html.unescape(re.sub(r'<[^>]+>', '', doc)).split())


def match_close(doc, start, tag):
    """Index just past the element that opens at doc[start] (same-tag depth matching)."""
    depth, pat = 0, re.compile(rf'<(/?){tag}\b[^>]*?(/?)>', re.I)
    for m in pat.finditer(doc, start):
        if m.group(2):
            continue
        depth += -1 if m.group(1) else 1
        if depth == 0:
            return m.end()
    return len(doc)


# ---------------------------------------------------------------- sections

def section_spans(doc):
    starts = [(m.start(), re.search(r'id="([^"]+)"', m.group(0)).group(1))
              for m in re.finditer(r'<section\b[^>]*class="[^"]*\bworkbookSection\b[^"]*"[^>]*>', doc)]
    return [(sid, a, starts[i + 1][0] if i + 1 < len(starts) else len(doc)) for i, (a, sid) in enumerate(starts)]


def norm_section(arg):
    a = str(arg).strip().lower().replace('section', '').strip()
    return a if a in ('welcome', 'introduction', 'n') else a.replace(' ', '')


def find_section(doc, arg):
    want = norm_section(arg)
    for sid, a, b in section_spans(doc):
        if sid.lower() in (want, f'section{want}'):
            return sid, a, b
    die(f'section {arg!r} not found; have {[s for s, _, _ in section_spans(doc)]}')


def lessons_in(doc, a, b):
    out = []
    for m in re.finditer(r'<(\w+)\b[^>]*data-adaptive-lesson-level="(\w+)"[^>]*>', doc[a:b]):
        s = a + m.start()
        e = match_close(doc, s, m.group(1))
        t = (re.search(r'class="adaptiveLessonTitle"[^>]*>(.*?)</', doc[s:e], re.S)
             or re.search(r'class="periodSubsection_name"[^>]*>(.*?)</', doc[s:e], re.S)
             or re.search(r'<h[2-5]\b[^>]*>(.*?)</h[2-5]>', doc[s:e], re.S))
        cid = re.search(r'data-content-id="([^"]+)"', doc[s:e])
        out.append({'level': m.group(2), 'title': plain(t.group(1)) if t else '', 'contentId': cid.group(1) if cid else '',
                    'start': s, 'end': e})
    for i, l in enumerate(out):
        l['lessonId'] = f"L{i + 1:02d}"
    return out


def blocks_in(doc, a, b, lessons):
    seg = doc[a:b]
    skip = [(m.start() + a, m.end() + a) for m in re.finditer(r'<(script|style|svg)\b.*?</\1>', seg, re.S | re.I)]
    out, n = [], 0
    for m in re.finditer(rf'<({"|".join(BLOCK_TAGS)})\b[^>]*>', seg, re.I):
        s = a + m.start()
        if any(x <= s < y for x, y in skip):
            continue
        e = match_close(doc, s, m.group(1).lower())
        inner = doc[s:e]
        if re.search(rf'<({"|".join(BLOCK_TAGS)})\b', inner[len(m.group(0)):], re.I):
            continue  # keep only innermost text blocks
        text = plain(inner)
        if len(text) < 2:
            continue
        n += 1
        les = [l for l in lessons if l['start'] <= s < l['end']]
        lesson = les[-1] if les else None
        out.append({'pid': f'P{n:03d}', 'tag': m.group(1).lower(), 'lessonId': lesson['lessonId'] if lesson else '',
                    'level': lesson['level'] if lesson else 'core', 'text': text, 'start': s, 'end': e})
    return out


CARRIER = re.compile(r'<(dfn|abbr|span|strong)\b([^>]*\bdata-gloss="([^"]*)"[^>]*)>(.*?)</\1>', re.S)


def carriers_in(doc, a, b, blocks, section_id):
    out = []
    for m in CARRIER.finditer(doc, a, b):
        s = m.start()
        blk = next((x for x in blocks if x['start'] <= s < x['end']), None)
        out.append({'section': section_id, 'tag': m.group(1), 'stage': m.group(3), 'text': plain(m.group(4)),
                    'pid': blk['pid'] if blk else '', 'lessonId': blk['lessonId'] if blk else '', 'start': s})
    return out


def probe(root, carriers, glossary_path=None):
    if not carriers:
        return []
    g = glossary_path or str(Path(root) / GLOSSARY)
    fuse = Path(root) / FUSE
    r = subprocess.run(['node', str(HERE / 'glossaryProbe.js'), g, str(fuse) if fuse.exists() else '-'],
                       input=json.dumps(carriers), capture_output=True, text=True)
    if r.returncode:
        die('glossary probe failed: ' + r.stderr[-800:])
    return json.loads(r.stdout)['carriers']


def load_registries(root, card=None, static=None):
    js = r"""
const fs=require('fs'),vm=require('vm');const ctx={console:{log(){},warn(){},info(){}}};ctx.window=ctx;vm.createContext(ctx);
for(const f of process.argv.slice(1)) vm.runInContext(fs.readFileSync(f,'utf8').replace(/^\s*(const|let)\s+(\w+)\s*=/gm,'var $2 ='),ctx,{filename:f});
process.stdout.write(JSON.stringify({card:ctx.quizRegistry||{},static:ctx.staticRegistry||{}}));"""
    r = subprocess.run(['node', '-e', js, card or str(Path(root) / CARD), static or str(Path(root) / STATIC)],
                       capture_output=True, text=True)
    if r.returncode:
        die('registry load failed: ' + r.stderr[-800:])
    return json.loads(r.stdout)


def spelling(texts, known=(), any_case=False):
    if not shutil.which('aspell'):
        return {'available': False, 'words': []}
    text = re.sub(r'&[A-Za-z]+;|&#\d+;|<[^>]+>|\[C\d+(?:\s*,\s*C\d+)*\]', ' ', '\n'.join(texts))  # entities, tags, claim tags
    r = subprocess.run(['aspell', 'list', '--lang=en_US'], input=text, capture_output=True, text=True)
    known = {k.lower() for k in known}
    words = sorted({w for w in r.stdout.split() if w.isascii() and len(w) > 3 and w.lower() not in known
                    and (any_case or w.islower())})
    return {'available': True, 'words': words}


# ---------------------------------------------------------------- extract

def cmd_extract(a):
    root, out = Path(a.root), Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    doc = read(root / HTML_NAME)
    regs = load_registries(root)
    secs = [find_section(doc, s) for s in a.sections]
    spans = section_spans(doc)
    order = [s for s, _, _ in spans]
    every = []
    for sid, sa, sb in spans:
        les = lessons_in(doc, sa, sb)
        every += carriers_in(doc, sa, sb, blocks_in(doc, sa, sb, les), sid)
    resolved = probe(root, [{k: c[k] for k in ('section', 'tag', 'stage', 'text', 'pid', 'lessonId')} for c in every])
    first_seen = {}
    for c in resolved:
        first_seen.setdefault(c['key'], c['section'])
    result = {'htmlSha256': sha(doc), 'sections': []}
    md = []
    for sid, sa, sb in secs:
        les = lessons_in(doc, sa, sb)
        blocks = blocks_in(doc, sa, sb, les)
        mine = [c for c in resolved if c['section'] == sid]
        from collections import Counter
        per_lesson = Counter((c['lessonId'], c['key']) for c in mine)
        problems = []
        for c in mine:
            if c['how'] in ('fuzzy', 'none'):
                problems.append({'kind': 'wrong-or-missing-definition', 'text': c['text'], 'pid': c['pid'],
                                 'detail': f"resolves by {c['how']} match to {c['label']!r}" if c['label'] else 'no registry entry'})
            if c['tag'] == 'strong':
                problems.append({'kind': 'strong-carrier', 'text': c['text'], 'pid': c['pid'], 'detail': '<strong> must not carry data-gloss'})
            if c['stage'] == 's1' and order.index(first_seen.get(c['key'], sid)) < order.index(sid):
                problems.append({'kind': 's1-not-first', 'text': c['text'], 'pid': c['pid'],
                                 'detail': f"already introduced in {first_seen[c['key']]}"})
        for (lid, key), n in per_lesson.items():
            if n > 2:
                problems.append({'kind': 'over-marked', 'text': key, 'pid': '', 'detail': f'{n} marks in {lid or "section body"}'})
        pools = sorted(set(re.findall(r'data-pool="([^"]+)"', doc[sa:sb])))
        num = re.sub(r'^section', '', sid)
        mine_pools = {k: v for r in ('card', 'static') for k, v in regs[r].items()
                      if k in pools or re.search(rf'_(s{num}|{sid})(_|$)', k)}
        existing = [{'pool': k, 'id': q.get('id'), 'difficulty': q.get('difficulty'), 'type': q.get('type'),
                     'question': q.get('question', '')} for k, v in mine_pools.items() for q in v.get('questions', [])]
        sp = spelling([b['text'] for b in blocks], known=())
        result['sections'].append({
            'sectionId': sid, 'words': sum(len(b['text'].split()) for b in blocks),
            'lessons': [{k: l[k] for k in ('lessonId', 'level', 'title', 'contentId')} for l in les],
            'paragraphs': [{k: b[k] for k in ('pid', 'tag', 'lessonId', 'level', 'text')} for b in blocks],
            'glossCarriers': [{k: c[k] for k in ('pid', 'lessonId', 'stage', 'tag', 'text', 'key', 'how', 'label')} for c in mine],
            'glossProblems': problems, 'quizTriggerPools': pools, 'existingQuestions': existing,
            'possibleMisspellings': sp['words'],
        })
        md.append(f'# {sid}\n')
        cur = None
        titles = {l['lessonId']: f"{l['level'].title()} — {l['title']}" for l in les}
        for b in blocks:
            if b['lessonId'] != cur:
                cur = b['lessonId']
                md.append(f"\n## {cur}: {titles.get(cur, 'Section body')}\n" if cur else '\n## Section body\n')
            md.append(f"[{b['pid']}] {b['text']}\n")
    result['introducedTerms'] = sorted({(c['key'], c['label'] or c['text'], c['section']) for c in resolved
                                        if order.index(c['section']) < order.index(secs[0][0])})
    result['registryKeys'] = len(set(c['resolved'] for c in resolved if c['resolved']))
    result['workbookS3'] = sorted({c['text'] for c in resolved if c['stage'] == 's3'})
    dump(result, out / 'section.json')
    (out / 'sectionText.md').write_text('\n'.join(md), encoding='utf-8')
    s = result['sections']
    print(json.dumps({'sections': [x['sectionId'] for x in s], 'paragraphs': sum(len(x['paragraphs']) for x in s),
                      'lessons': sum(len(x['lessons']) for x in s), 'glossProblems': sum(len(x['glossProblems']) for x in s),
                      'existingQuestions': sum(len(x['existingQuestions']) for x in s), 'htmlSha256': result['htmlSha256']}))


# ---------------------------------------------------------------- glossary

def para_index(section_json):
    return {p['pid']: (s['sectionId'], p) for s in section_json['sections'] for p in s['paragraphs']}


def cmd_gloss_check(a):
    global CATEGORIES
    CATEGORIES = tuple((load_config().get('glossaryCategories') or GLOSS_CATEGORIES))
    root = Path(a.root)
    sec = json.loads(read(a.section))
    chart = json.loads(read(a.chart))
    paras = para_index(sec)
    rows = chart.get('rows', [])
    keys = probe(root, [{'text': r.get('surface', ''), 'section': '', 'pid': r.get('pid', '')} for r in rows])
    findings = []
    seen = {}
    for r, k in zip(rows, keys):
        rid, surf, act = r.get('rowId', '?'), r.get('surface', ''), r.get('action')
        def bad(msg, sev='error'):
            findings.append({'rowId': rid, 'severity': sev, 'surface': surf, 'issue': msg})
        if act not in ('mark', 'unmark', 'restage', 'fix-definition', 'exclude'):
            bad(f'unknown action {act!r}')
        if act == 'exclude':
            continue
        p = paras.get(r.get('pid'))
        if not p:
            bad(f"paragraph {r.get('pid')!r} does not exist")
        elif surf not in p[1]['text']:
            bad('surface text is not verbatim in that paragraph')
        st = r.get('stage')
        if act in ('mark', 'restage') and st not in ('s1', 's2', 's3', 'base'):
            bad(f'stage {st!r} invalid')
        if st == 's3':
            if not r.get('quizPoolId'):
                bad('s3 requires quizPoolId')
            q = r.get('quiz') or {}
            qs = q.get('questions') or []
            if act == 'mark' and not (1 <= len(qs) <= 3):
                bad('s3 needs quiz.questions: one to three multiple-choice questions')
            for qq in qs:
                if qq.get('type', 'multipleChoice') != 'multipleChoice' or qq.get('answer') not in (qq.get('choices') or {}):
                    bad(f"quiz question {qq.get('id')!r}: multipleChoice with an answer that is one of its choices")
        cat = r.get('category')
        if act == 'mark' and cat not in CATEGORIES:
            bad(f'category {cat!r} is not one of the glossary categories')
        if act == 'mark' and (r.get('registry') or {}).get('mode') == 'new' and cat in CITED_CATEGORIES and not r.get('citation'):
            bad(f'{cat} terms need a citation (exact reference or source locator)')
        reg = r.get('registry') or {}
        mode = reg.get('mode')
        if act in ('mark', 'fix-definition') or (act == 'restage' and r.get('registry')):
            if mode not in ('existing', 'alias', 'new'):
                bad('registry.mode must be existing, alias or new')
            if mode == 'existing' and k['how'] not in ('exact', 'alias'):
                bad(f"says existing entry, but the engine resolves it by {k['how']} to {k['label']!r}")
            if mode == 'alias' and not reg.get('target'):
                bad('alias needs registry.target (existing key)')
            if mode == 'new':
                e = reg.get('entry') or {}
                if k['how'] == 'exact':
                    bad(f"key {k['key']!r} already exists; use existing")
                for f in ('termLabel', 'definition', 'difficulty'):
                    if not e.get(f):
                        bad(f'new entry missing {f}')
                d = e.get('definition', '')
                if len(d.split()) > 60:
                    bad(f'definition is {len(d.split())} words; keep under 60 for a tooltip', 'warn')
                if e.get('difficulty') and e['difficulty'] not in ('beginner', 'intermediate', 'advanced'):
                    bad('difficulty must be beginner, intermediate or advanced')
        r['computedKey'] = k['key']
        r['engineResolves'] = {'how': k['how'], 'label': k['label']}
        if act == 'mark':
            lk = (r.get('pid'), k['key'])
            seen[lk] = seen.get(lk, 0) + 1
            if seen[lk] > 1:
                bad('same term marked twice in one paragraph', 'warn')
    s3_rows = [r for r in rows if r.get('action') == 'mark' and r.get('stage') == 's3']
    s3_total = len(sec.get('workbookS3', [])) + len(s3_rows)
    if len(s3_rows) > 1:
        findings.append({'rowId': '*', 'severity': 'error', 'surface': '', 'issue': f'{len(s3_rows)} quiz-rung (s3) terms; at most one per section'})
    if s3_total > S3_PER_WORKBOOK:
        findings.append({'rowId': '*', 'severity': 'warn', 'surface': '',
                         'issue': f'workbook would have {s3_total} s3 terms (guide: {S3_PER_WORKBOOK}); existing: {", ".join(sec.get("workbookS3", []))}'})
    # Simulate the page edits exactly as staging will make them.
    doc = read(root / HTML_NAME)
    sid = sec['sections'][0]['sectionId']
    _, sa, sb = find_section(doc, sid)
    blocks = {b['pid']: b for b in blocks_in(doc, sa, sb, lessons_in(doc, sa, sb))}
    spans = []
    for r in rows:
        if r.get('action') not in ('mark', 'unmark', 'restage'):
            continue
        b = blocks.get(r.get('pid'))
        if not b:
            continue
        got = locate_edit(doc[b['start']:b['end']], r)
        if isinstance(got, str):
            findings.append({'rowId': r.get('rowId', '?'), 'severity': 'error', 'surface': r.get('surface', ''), 'issue': got})
        else:
            spans.append((b['start'] + got[0], b['start'] + got[1], r.get('rowId', '?'), r.get('surface', '')))
    spans.sort()
    for x, y in zip(spans, spans[1:]):
        if y[0] < x[1]:
            findings.append({'rowId': y[2], 'severity': 'error', 'surface': y[3],
                             'issue': f'changes the same words as row {x[2]}; keep one row per occurrence'})
    covered = {r.get('surface', '').lower() for r in rows}
    for sct in sec['sections']:
        for gp in sct['glossProblems']:
            if gp['kind'] != 'over-marked' and gp['text'].lower() not in covered:
                findings.append({'rowId': '*', 'severity': 'warn', 'surface': gp['text'],
                                 'issue': f"known problem not addressed: {gp['kind']} ({gp['detail']})"})
    defs = [((r.get('registry') or {}).get('entry') or {}).get('definition', '') for r in rows]
    # Words the lesson itself uses (and the terms) are the author's vocabulary, not misspellings.
    own = {w for sct in sec['sections'] for p in sct['paragraphs'] for w in re.findall(r"[A-Za-z]+", p.get('text', ''))}
    own |= {w for r in rows for w in re.findall(r"[A-Za-z]+", r.get('surface', ''))}
    sp = spelling(defs, known=own)
    if sp['words']:
        findings.append({'rowId': '*', 'severity': 'warn', 'surface': '', 'issue': 'possible misspellings in definitions: ' + ', '.join(sp['words'])})
    res = {'rows': rows, 'findings': findings, 'errors': sum(f['severity'] == 'error' for f in findings)}
    dump(res, a.out)
    print(json.dumps({'rows': len(rows), 'errors': res['errors'], 'warnings': len(findings) - res['errors']}))


def js_str(s):
    return "'" + s.replace('\\', '\\\\').replace("'", "\\'") + "'"


def carrier_tag(r):
    """dfn for a term's first definition; span for encyclopedia entries (people, places) and later stages; abbr for abbreviations."""
    surf = r.get('surface', '')
    if re.fullmatch(r'[A-Z][A-Z0-9.&]{1,7}', surf):
        return 'abbr'
    if r.get('stage') == 's1' and r.get('category') not in ENCYCLOPEDIA_CATEGORIES:
        return 'dfn'
    return 'span'


def section_block_end(g, num):
    """Index just before the header that follows this section's '// ---- SECTION N ...' block(s), or None."""
    heads = list(re.finditer(r'^\s*// ---- (.+?) ----\s*$', g, re.M))
    mine = [i for i, h in enumerate(heads) if re.match(rf'SECTION {re.escape(num)}\b', h.group(1), re.I)]
    if not mine:
        return None
    for h in heads[mine[-1] + 1:]:
        if not re.match(rf'(END )?SECTION {re.escape(num)}\b', h.group(1), re.I):
            return h.start()
    return None


def locate_edit(seg, r):
    """Where a chart row changes one paragraph's HTML: (start, end, replacement), or the reason it cannot."""
    act, surf = r.get('action'), r.get('surface', '')
    esc_surf = re.escape(html.escape(surf, quote=False))
    if act == 'mark':
        for m in re.finditer(esc_surf, seg):
            if seg.rfind('<', 0, m.start()) > seg.rfind('>', 0, m.start()):
                continue  # inside a tag
            if re.search(r'data-gloss="[^"]*"[^>]*>[^<]*$', seg[:m.start()]):
                continue  # inside an existing mark
            if seg[:m.start()].count('<a ') + seg[:m.start()].count('<a>') > seg[:m.start()].count('</a>'):
                continue  # inside a link
            a0, a1 = m.start(), m.end()
            if seg[:a0].endswith('<strong>') and seg[a1:].startswith('</strong>'):
                a0, a1 = a0 - len('<strong>'), a1 + len('</strong>')  # glossary stages carry their own bold
            tag = carrier_tag(r)
            return a0, a1, f'<{tag} data-gloss="{r["stage"]}">{m.group(0)}</{tag}>'
        if re.search(esc_surf, seg):
            return 'surface only appears inside a link, a tag or an existing mark; choose a plain-text occurrence or a different surface'
        return 'surface is split by markup in this paragraph (for example part of it is already marked); mark a plain-text phrase instead'
    if act in ('unmark', 'restage'):
        pat = re.compile(r'<(dfn|abbr|span|strong)\b[^>]*data-gloss="[^"]*"[^>]*>((?:<[^>]+>)*' + esc_surf + r'(?:</[^>]+>)*)</\1>')
        m = pat.search(seg)
        if not m:
            return 'existing mark not found in this paragraph'
        new = m.group(2) if act == 'unmark' else re.sub(r'data-gloss="[^"]*"', f'data-gloss="{r["stage"]}"', m.group(0), 1)
        return m.start(), m.end(), new
    return f'action {act!r} does not edit the page'


def js_key(k):
    """A registry key as an object-literal key: bare when it is a valid identifier, quoted otherwise."""
    return k if re.fullmatch(r'[A-Za-z_$][\w$]*', k) else js_str(k)


def key_pat(k):
    return rf"""(?:{re.escape(k)}|'{re.escape(k)}'|"{re.escape(k)}")"""


def cmd_gloss_stage(a):
    root, out = Path(a.root), Path(a.out)
    sec = json.loads(read(a.section))
    chart = json.loads(read(a.chart))
    work = Path(tempfile.mkdtemp(prefix='wbGloss'))
    for rel in (HTML_NAME, GLOSSARY):
        (work / rel).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(root / rel, work / rel)
    doc = read(work / HTML_NAME)
    if sha(doc) != sec['htmlSha256']:
        die('workbook HTML changed since extract; rerun the workflow')
    before_text = visible(doc)
    sid = sec['sections'][0]['sectionId']
    rows = chart.get('rows', [])
    for r, k in zip(rows, probe(root, [{'text': r.get('surface', '')} for r in rows])):
        r['computedKey'] = k['key']
    _, sa, sb = find_section(doc, sid)
    blocks = {b['pid']: b for b in blocks_in(doc, sa, sb, lessons_in(doc, sa, sb))}
    edits, manual = [], []
    for r in chart.get('rows', []):
        b = blocks.get(r.get('pid'))
        if r.get('action') in ('exclude', 'fix-definition') or not b:
            continue
        got = locate_edit(doc[b['start']:b['end']], r)
        if isinstance(got, str):
            manual.append({'rowId': r.get('rowId'), 'why': got})
            continue
        a0, a1, new = got
        edits.append((b['start'] + a0, b['start'] + a1, new, r.get('rowId')))
    edits.sort(key=lambda e: e[0])
    kept = []
    for e in edits:
        if kept and e[0] < kept[-1][1]:
            prev = kept[-1]
            if (e[0], e[1], e[2]) == prev[:3]:
                continue  # two rows asking for the same edit
            manual.append({'rowId': e[3], 'why': f'overlaps row {prev[3]} on the same words; staged {prev[3]} only'})
            continue
        kept.append(e)
    edits = kept
    for s, e, new, _ in reversed(edits):
        doc = doc[:s] + new + doc[e:]
    (work / HTML_NAME).write_text(doc, encoding='utf-8')
    if visible(doc) != before_text:
        die('visible text changed while marking; refusing to stage')
    # registry
    g = read(work / GLOSSARY)
    head = g.find('const glossaryRegistry = {')
    close = re.compile(r'^};', re.M).search(g, head)
    if head < 0 or not close:
        die('glossaryRegistry block not found')
    new_entries, alias_adds, fixes = [], {}, []
    num = re.sub(r'^section', '', sid)
    for r in chart.get('rows', []):
        reg = r.get('registry') or {}
        if r.get('action') not in ('mark', 'restage', 'fix-definition'):
            continue
        if reg.get('mode') == 'new':
            e = reg['entry']
            lines = [f"    {js_key(r['computedKey'])}: {{",
                     f"        termLabel:      {js_str(e['termLabel'])},",
                     f"        elementType:    {js_str(carrier_tag(r))},",
                     f"        definition:     {js_str(e['definition'])},",
                     f"        section:        {js_str(e.get('section') or f"{load_config().get('idPrefix', 'workbook')}_s{num}")},",
                     f"        difficulty:     {js_str(e['difficulty'])},",
                     f"        XP:             {int(e.get('XP', 10))},",
                     f"        category:       {js_str(r.get('category', ''))},"]
            if r.get('citation'):
                lines.append(f"        citation:       {js_str(r['citation'])},")
            if r.get('stage') == 's3':
                lines += ["        popQuiz:        true,", f"        quizPoolId:     {js_str(r['quizPoolId'])},"]
            else:
                lines.append("        popQuiz:        false,")
            new_entries.append('\n'.join(lines + ['    },']))
        else:
            if reg.get('mode') == 'alias' and reg.get('target') and r['computedKey'] != reg['target']:
                alias_adds.setdefault(reg['target'], set()).add(r['computedKey'])
            if r.get('action') == 'fix-definition' and (reg.get('entry') or {}).get('definition'):
                fixes.append((r, reg['target'] if reg.get('mode') == 'alias' and reg.get('target') else r['computedKey']))
    if new_entries:
        at = section_block_end(g, num)
        head = '' if at is not None or re.search(rf'^\s*// ---- SECTION {re.escape(num)} TERMS', g, re.M) else f'\n    // ---- SECTION {num} TERMS ----\n'
        block = head + '\n' + '\n\n'.join(new_entries) + '\n\n'
        if at is None:
            at = re.compile(r'^};', re.M).search(g, g.find('const glossaryRegistry = {')).start()
        g = g[:at] + block + g[at:]
    # Definition fixes and aliases run after new entries exist, so either may point at an entry this chart creates.
    for r, key in fixes:
        m = re.search(rf'^\s{{4}}{key_pat(key)}: \{{.*?^\s{{8}}definition:\s*(([\'"]).*?(?<!\\)\2),', g, re.S | re.M)
        if not m:
            manual.append({'rowId': r.get('rowId'), 'why': f'definition of {key} not found for replacement'})
            continue
        g = g[:m.start(1)] + js_str(r['registry']['entry']['definition']) + g[m.end(1):]
    for target, keys in alias_adds.items():
        m = re.search(rf'^(\s{{4}}){key_pat(target)}: \{{\n', g, re.M)
        if not m:
            manual.append({'rowId': target, 'why': 'alias target entry not found'})
            continue
        body_end = g.find('\n    },', m.end())
        lk = re.search(r'^(\s{8}lookupKeys:\s*\[)(.*?)(\])', g[m.end():body_end], re.M | re.S)
        if lk:
            have = set(re.findall(r"['\"]([^'\"]+)['\"]", lk.group(2)))
            merged = ', '.join(js_str(k) for k in sorted(have | keys))
            a0 = m.end() + lk.start(2)
            g = g[:a0] + merged + g[m.end() + lk.end(2):]
        else:
            g = g[:m.end()] + f"        lookupKeys:     [{', '.join(js_str(k) for k in sorted(keys))}],\n" + g[m.end():]
    (work / GLOSSARY).write_text(g, encoding='utf-8')
    chk = subprocess.run(['node', '--check', str(work / GLOSSARY)], capture_output=True, text=True)
    if chk.returncode:
        die('patched glossary.js fails node --check: ' + chk.stderr[-600:])
    pools = 0
    for r in chart.get('rows', []):
        if r.get('action') == 'mark' and r.get('stage') == 's3' and (r.get('quiz') or {}).get('questions'):
            if not (work / CARD).exists():
                (work / CARD).parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(root / CARD, work / CARD)
            pool = {'poolId': r['quizPoolId'], 'sectionId': f's{num}', 'glossaryQuiz': True,
                    'triggerLabel': r['quiz'].get('triggerLabel') or f"Term Check — {r.get('surface')}",
                    'questions': [dict(q, type='multipleChoice', XP=int(q.get('XP', 10))) for q in r['quiz']['questions']]}
            src = registry_insert(read(work / CARD), 'quizRegistry', pool)
            if src is None:
                manual.append({'rowId': r.get('rowId'), 'why': f"quiz pool {r['quizPoolId']} already exists"})
                continue
            (work / CARD).write_text(src, encoding='utf-8')
            pools += 1
    if pools:
        chk = subprocess.run(['node', '--check', str(work / CARD)], capture_output=True, text=True)
        if chk.returncode:
            die('patched question registry fails node --check: ' + chk.stderr[-600:])
    # re-verify every carrier in the section against the patched engine
    _, sa, sb = find_section(doc, sid)
    les = lessons_in(doc, sa, sb)
    after = probe(root, [{k: c[k] for k in ('section', 'tag', 'stage', 'text', 'pid', 'lessonId')}
                         for c in carriers_in(doc, sa, sb, blocks_in(doc, sa, sb, les), sid)], str(work / GLOSSARY))
    unresolved = sorted({(c['text'], c['how'], c['label']) for c in after if c['how'] in ('fuzzy', 'none')})
    out.mkdir(parents=True, exist_ok=True)
    patch = []
    for rel in (HTML_NAME, GLOSSARY, CARD):
        if (work / rel).exists():
            patch += difflib.unified_diff(read(root / rel).splitlines(True), read(work / rel).splitlines(True),
                                          f'a/{rel}', f'b/{rel}')
    (out / 'glossary.patch').write_text(''.join(patch), encoding='utf-8')
    res = {'htmlEdits': len(edits), 'newEntries': len(new_entries), 'quizPools': pools, 'aliases': sum(len(v) for v in alias_adds.values()),
           'manual': manual, 'stillFuzzyOrMissing': [{'text': t, 'how': h, 'label': l} for t, h, l in unresolved],
           'visibleTextUnchanged': True, 'nodeCheck': 'pass', 'patch': str(out / 'glossary.patch')}
    dump(res, out / 'glossaryStage.json')
    shutil.rmtree(work, ignore_errors=True)
    print(json.dumps({k: (len(v) if isinstance(v, list) else v) for k, v in res.items()}))


# ---------------------------------------------------------------- figures

FIG_HOSTS = ('upload.wikimedia.org', 'commons.wikimedia.org', 'tile.loc.gov', 'www.loc.gov', 'archive.org',
             'ia800', 'gallica.bnf.fr', 'images.metmuseum.org', 'collections.louvre.fr', 'www.sefaria.org',
             'media.nga.gov', 'digi.vatlib.it', 'iiif.bodleian.ox.ac.uk', 'cudl.lib.cam.ac.uk', 'images.nasa.gov',
             'svs.gsfc.nasa.gov')
FIG_FAMILIES = ('documentary', 'chart', 'diagram', 'timeline', 'map', 'comparison', 'teachingTool')
FIGNUM = re.compile(r'^Fig\. ([A-Z]+)-(?:(GL|FF|TT)-)?([0-9WI]+(?:\.[0-9]+)*)\.([a-z])$')


def figures_in(doc, a, b, lessons):
    out = []
    for m in re.finditer(r'<figure\b[^>]*>', doc[a:b]):
        start = a + m.start()
        end = match_close(doc, start, 'figure')
        frag = doc[start:end]
        num = re.search(r'<span class="figNum">([^<]+)</span>', frag)
        cap = re.search(r'<figcaption[^>]*>(.*?)</figcaption>', frag, re.S)
        cite = re.search(r'href="#(citation-[^"]+)"', frag)
        les = [l for l in lessons if l['start'] <= start < l['end']]
        les = min(les, key=lambda l: l['end'] - l['start']) if les else None
        out.append({'figNum': num.group(1).strip() if num else '', 'class': re.search(r'class="([^"]*)"', m.group(0)).group(1) if 'class=' in m.group(0) else '',
                    'lessonId': les['lessonId'] if les else '', 'lessonTitle': les['title'] if les else '',
                    'caption': plain(cap.group(1)) if cap else '', 'alt': [plain(x) for x in re.findall(r'alt="([^"]*)"', frag)],
                    'src': re.findall(r'src="([^"]+)"', frag), 'citationId': cite.group(1) if cite else ''})
    return out


def cmd_figures_extract(a):
    doc = read(Path(HTML_NAME))
    sid, sa, sb = find_section(doc, a.section)
    les = lessons_in(doc, sa, sb)
    figs = figures_in(doc, sa, sb, les)
    allnums = re.findall(r'<span class="figNum">([^<]+)</span>', doc)
    css = ''.join(read(p) for p in Path('.').glob('**/*.css') if 'node_modules' not in p.parts)[:400000]
    palette = sorted(set(re.findall(r'(--[A-Za-z0-9_-]+)\s*:\s*(#[0-9a-fA-F]{3,8})\b', css)))[:60]
    known = [m.group(1) for m in (FIGNUM.match(n.strip()) for n in allnums) if m]
    prefix = load_config().get('figurePrefix') or (max(set(known), key=known.count) if known else 'FIG')
    res = {'sectionId': sid, 'figurePrefix': prefix, 'figures': figs, 'allFigureNumbers': [n.strip() for n in allnums],
           'imageDir': f"images/{sid}", 'palette': [{'var': v, 'hex': h} for v, h in palette]}
    dump(res, Path(a.out) / 'figures.inventory.json')
    print(json.dumps({'sectionFigures': len(figs), 'workbookFigures': len(allnums), 'paletteColors': len(palette)}))


def cmd_fig_fetch(a):
    """Download each documentary figure's sourceFile (allow-listed archive hosts) into <dir>/figures/."""
    import urllib.request, urllib.parse
    d = Path(a.dir)
    spec = json.loads(read(d / 'figures.json'))
    (d / 'figures').mkdir(exist_ok=True)
    report = []
    for f in spec.get('figures', []):
        url = f.get('sourceFile') or ''
        if f.get('family') not in ('documentary', 'map', 'comparison'):
            continue
        have = [p for p in ([d / f['file']] if f.get('file') else []) + sorted((d / 'figures').glob(f"{f.get('id')}.*")) if p.is_file()]
        if have:
            # The maker already downloaded (and perhaps cropped or annotated) the image: keep it.
            data = have[0].read_bytes()
            info = subprocess.run(['file', '-b', str(have[0])], capture_output=True, text=True).stdout.strip()
            report.append({'id': f.get('id'), 'ok': 'image' in info.lower() or have[0].suffix == '.svg',
                           'file': str(have[0].relative_to(d)), 'bytes': len(data), 'sha256': hashlib.sha256(data).hexdigest(),
                           'info': info[:160], 'kept': True})
            continue
        if not url.startswith('http'):
            continue
        host = urllib.parse.urlparse(url).hostname or ''
        if not any(host == h or host.startswith(h) for h in FIG_HOSTS):
            report.append({'id': f.get('id'), 'ok': False, 'why': f'host {host} is not on the archive allow-list'})
            continue
        name = f"{f.get('id')}{Path(urllib.parse.urlparse(url).path).suffix.lower() or '.jpg'}"
        err = None
        for attempt in range(3):
            try:
                req = urllib.request.Request(url, headers={'User-Agent': 'workbook-workflows/1.0 (educational figure fetch)'})
                with urllib.request.urlopen(req, timeout=90) as r:
                    ctype, data = r.headers.get('Content-Type', ''), r.read(25_000_001)
                err = None
                break
            except Exception as e:
                err = e
                time.sleep(5 * (attempt + 1))
        if err:
            report.append({'id': f.get('id'), 'ok': False, 'why': f'download failed after 3 tries: {err}'})
            continue
        if not ctype.startswith('image/') or len(data) > 25_000_000:
            report.append({'id': f.get('id'), 'ok': False, 'why': f'not an image under 25 MB ({ctype}, {len(data)} bytes)'})
            continue
        (d / 'figures' / name).write_bytes(data)
        info = subprocess.run(['file', '-b', str(d / 'figures' / name)], capture_output=True, text=True).stdout.strip()
        report.append({'id': f.get('id'), 'ok': True, 'file': f'figures/{name}', 'bytes': len(data),
                       'sha256': hashlib.sha256(data).hexdigest(), 'info': info[:160]})
    dump({'fetched': report}, d / 'figFetch.json')
    print(json.dumps({'fetched': sum(r['ok'] for r in report), 'failed': sum(not r['ok'] for r in report)}))


def svg_problems(path):
    import xml.etree.ElementTree as ET
    probs = []
    try:
        root = ET.parse(path).getroot()
    except ET.ParseError as e:
        return [f'SVG does not parse: {e}']
    tag = lambda el: el.tag.split('}')[-1]
    if tag(root) != 'svg':
        probs.append('root element is not <svg>')
    if not root.get('viewBox'):
        probs.append('SVG needs a viewBox so it scales on phones')
    kids = [tag(k) for k in root]
    if 'title' not in kids:
        probs.append('SVG needs a <title> as its first child for screen readers')
    for el in root.iter():
        t = tag(el)
        if t in ('script', 'foreignObject', 'iframe'):
            probs.append(f'SVG must not contain <{t}>')
        for k, v in el.attrib.items():
            if k.split('}')[-1] == 'href' and v.startswith('http'):
                probs.append('SVG must not load external resources')
            if k.startswith('on'):
                probs.append('SVG must not have event handlers')
        fs = el.get('font-size') or (re.search(r'font-size:\s*([\d.]+)', el.get('style', '')) or [None, None])[1]
        if fs and re.fullmatch(r'[\d.]+(px)?', str(fs)) and float(str(fs).rstrip('px')) < 10:
            probs.append(f'text smaller than 10 units ({fs}) will be unreadable on phones')
    return sorted(set(probs))


def cmd_fig_check(a):
    d = Path(a.dir)
    spec = json.loads(read(d / 'figures.json'))
    inv = json.loads(read(d / 'figures.inventory.json'))
    sec = json.loads(read(d / 'section.json'))['sections'][0]
    paras = {p['pid']: p for p in sec['paragraphs']}
    fetched = {r['id']: r for r in (json.loads(read(d / 'figFetch.json')).get('fetched', []) if (d / 'figFetch.json').exists() else [])}
    existing = set(inv['allFigureNumbers'])
    findings, seen_nums, seen_cites = [], set(), set()
    for f in spec.get('figures', []):
        fid = f.get('id', '?')
        def bad(msg, sev='error'):
            findings.append({'id': fid, 'severity': sev, 'issue': msg})
        fam = f.get('family')
        if fam not in FIG_FAMILIES:
            bad(f'family {fam!r} must be one of {", ".join(FIG_FAMILIES)}')
        n = f.get('figNum', '')
        if not FIGNUM.match(n):
            bad(f'figure number {n!r} must look like "Fig. {inv.get("figurePrefix", "FIG")}-4.2.a" (optionally with GL-, FF- or TT- after the prefix)')
        if n in existing or n in seen_nums:
            bad(f'figure number {n} is already used')
        seen_nums.add(n)
        if f.get('afterPid') not in paras:
            bad(f"placement paragraph {f.get('afterPid')!r} does not exist in this section")
        cap = f.get('caption', '')
        if not cap:
            bad('caption is required')
        elif len(cap.split()) > 45:
            bad(f'caption is {len(cap.split())} words; keep it light and move sources to the lesson-foot citation', 'warn')
        alt = f.get('alt', '')
        if not (40 <= len(alt) <= 300):
            bad(f'alt text should describe what the image shows in 40-300 characters (has {len(alt)})')
        if alt and cap and alt.strip().lower() == cap.strip().lower():
            bad('alt text repeats the caption; describe what is visible instead')
        cit = f.get('citation') or {}
        if fam in ('documentary', 'map', 'comparison'):
            for k in ('sourcePage', 'license', 'credit'):
                if not cit.get(k):
                    bad(f'documentary figures need citation.{k}')
            if cit.get('license') and not re.search(r'public domain|CC0|CC BY|PD|no known copyright|open access', cit['license'], re.I):
                bad(f"license {cit['license']!r} may not allow reuse; use public-domain or openly licensed images")
            r = fetched.get(fid)
            if not r or not r.get('ok'):
                bad('image was not fetched: ' + (r or {}).get('why', 'no sourceFile'))
        else:
            file = d / f.get('file', '')
            if not f.get('file') or not file.exists():
                bad(f"drawn figure file {f.get('file')!r} is missing")
            elif file.suffix == '.svg':
                for pr in svg_problems(file):
                    bad(pr)
        cid = cit.get('id', '')
        if cit.get('footNote'):
            want = 'citation-' + re.sub(r'^fig\. ', '', n.lower()).replace('.', '-')
            if cid != want:
                bad(f'citation id should be {want!r} (derived from the figure number)')
            if cid in seen_cites:
                bad(f'citation id {cid} used twice')
            seen_cites.add(cid)
    dump({'findings': findings, 'errors': sum(f['severity'] == 'error' for f in findings)}, d / 'figCheck.json')
    print(json.dumps({'figures': len(spec.get('figures', [])), 'errors': sum(f['severity'] == 'error' for f in findings),
                      'warnings': sum(f['severity'] != 'error' for f in findings)}))


def render_figures(d, L):
    spec = json.loads(read(d / 'figures.json'))
    chk = json.loads(read(d / 'figCheck.json')) if (d / 'figCheck.json').exists() else {}
    fetched = {r['id']: r for r in (json.loads(read(d / 'figFetch.json')).get('fetched', []) if (d / 'figFetch.json').exists() else [])}
    L += [f"# Figures for review — {spec.get('sectionId', '')}", '', spec.get('summary', ''), '']
    for f in spec.get('figures', []):
        file = f.get('file') or (fetched.get(f.get('id')) or {}).get('file', '')
        cit = f.get('citation') or {}
        L += ['---', '', f"## {f.get('figNum')} · {f.get('family')} · after {f.get('afterPid')} ({f.get('lessonId', '')})", '']
        if file:
            L += [f"![{f.get('alt', '')}]({file})", '']
        L += [f"**Caption:** {f.get('caption', '')}", '', f"**Alt text:** {f.get('alt', '')}", '',
              f"**Teaching job:** {f.get('learningJob', '')}", '']
        if cit:
            L += [f"**Citation:** {cit.get('credit', '')} · {cit.get('license', '')} · {cit.get('sourcePage', '')}"
                  + (f" — lesson-foot note: {cit.get('footNote')}" if cit.get('footNote') else ''), '']
    if spec.get('reviewDispositions'):
        L += ['## What the independent reviewer said, and what changed', '']
        L += [f"- **{x.get('verdict', '')}** {x.get('finding', '')} — {x.get('response', '')}" for x in spec['reviewDispositions']]
    if chk.get('findings'):
        L += ['', '## Automatic checks', ''] + [f"- **{x['severity']}** {x['id']}: {x['issue']}" for x in chk['findings']]


# ---------------------------------------------------------------- assessment

def norm_q(s):
    return ' '.join(re.sub(r'[^a-z0-9 ]', ' ', (s or '').lower()).split())


def iter_items(items):
    for pool in items.get('pools', []):
        for q in pool.get('questions', []):
            yield pool, q


def answer_of(q):
    t = q.get('type')
    if t == 'multipleChoice':
        return q.get('answers') or q.get('answer')
    if t == 'fillBlank':
        return q.get('blankAnswers')
    if t == 'matching':
        return q.get('pairs')
    if t == 'categorize':
        return [(c.get('text'), c.get('correct')) for c in q.get('chips', [])]
    if t == 'ranking':
        return q.get('items')
    return q.get('answer')


def cmd_items_check(a):
    sec = json.loads(read(a.section))
    items = json.loads(read(a.items))
    paras = para_index(sec)
    existing = {norm_q(q['question']): q['pool'] for s in sec['sections'] for q in s['existingQuestions']}
    regs = load_registries(Path(a.root))
    taken_ids = {q.get('id') for r in regs.values() for p in r.values() for q in p.get('questions', [])}
    findings, ids, positions, texts = [], set(), {}, []
    lessons_covered = {}
    for pool, q in iter_items(items):
        qid = q.get('id', '?')
        def bad(msg, sev='error'):
            findings.append({'id': qid, 'pool': pool.get('poolId'), 'severity': sev, 'issue': msg})
        t = q.get('type')
        if t not in TYPES:
            bad(f'type {t!r} is not in the existing engine fleet')
            continue
        for f in ('id', 'difficulty', 'question', 'XP') + TYPES[t]:
            if f not in q and not (t == 'multipleChoice' and f == 'choices'):
                bad(f'missing {f}')
        if t == 'multipleChoice':
            ch = q.get('choices') or {}
            ans = q.get('answers') or ([q['answer']] if q.get('answer') else [])
            if len(ch) < 3:
                bad('multiple choice needs at least 3 choices')
            if not ans or any(x not in ch for x in ans):
                bad('answer letter not among the choices')
            if any(re.search(r'\b(all|none|both) of the above\b', str(v), re.I) for v in ch.values()):
                bad('"all/none of the above" choice', 'warn')
            if len(ans) > 1 and 'select all' not in q.get('question', '').lower():
                bad('several correct answers but the question does not say "Select all that apply"')
            if len(ans) == 1:
                positions[ans[0]] = positions.get(ans[0], 0) + 1
            lens = sorted(len(str(v)) for v in ch.values())
            if ans and len(ans) == 1 and lens and len(str(ch.get(ans[0], ''))) == lens[-1] and lens[-1] > 1.6 * lens[len(lens) // 2]:
                bad('correct choice is conspicuously the longest', 'warn')
        if t == 'trueFalse' and str(q.get('answer')).lower() not in ('true', 'false'):
            bad('trueFalse answer must be "true" or "false"')
        if t == 'fillBlank' and q.get('question', '').count('___') != len(q.get('blankAnswers') or []):
            bad('number of ___ blanks differs from blankAnswers')
        if t == 'categorize':
            n = len(q.get('categories') or [])
            if any(not isinstance(c.get('correct'), int) or not 0 <= c['correct'] < n for c in q.get('chips', [])):
                bad('chip.correct must index a category')
        if q.get('difficulty') not in LEVELS:
            bad(f"difficulty {q.get('difficulty')!r} not one of {LEVELS}")
        elif q.get('XP') != XP_HOUSE[q['difficulty']] and q['difficulty'] != 'spiritual':
            bad(f"XP {q.get('XP')} differs from house value {XP_HOUSE[q['difficulty']]} for {q['difficulty']}", 'warn')
        if qid in ids or qid in taken_ids:
            bad('id already used')
        ids.add(qid)
        dup = existing.get(norm_q(q.get('question')))
        if dup:
            bad(f'duplicates an existing question in {dup}')
        near = difflib.get_close_matches(norm_q(q.get('question')), list(existing), n=1, cutoff=0.85)
        if near and not dup:
            bad(f'nearly duplicates an existing question in {existing[near[0]]}', 'warn')
        meta = q.get('_meta') or {}
        pids = meta.get('paragraphIds') or []
        if q.get('difficulty') != 'spiritual':
            if not pids:
                bad('_meta.paragraphIds missing: every item must point at the text that teaches it')
            for p in pids:
                if p not in paras:
                    bad(f'paragraph {p} does not exist')
                else:
                    lessons_covered.setdefault(paras[p][1]['lessonId'] or 'body', 0)
                    lessons_covered[paras[p][1]['lessonId'] or 'body'] += 1
        if not q.get('feedback'):
            bad('no feedback: students learn most from the explanation after answering', 'warn')
        texts.append(' '.join([q.get('question', ''), q.get('feedback', ''), json.dumps(answer_of(q)), json.dumps(q.get('choices', ''))]))
    known = {w.lower() for s in sec['sections'] for p in s['paragraphs'] for w in re.findall(r"[A-Za-z']+", p['text'])}
    sp = spelling(texts, known, any_case=True)
    if sp['words']:
        findings.append({'id': '*', 'pool': '', 'severity': 'error', 'issue': 'misspelled or unknown words: ' + ', '.join(sp['words'])})
    if len(positions) and sum(positions.values()) >= 6 and max(positions.values()) > 0.5 * sum(positions.values()):
        findings.append({'id': '*', 'pool': '', 'severity': 'warn', 'issue': f'answer letters are bunched: {positions}'})
    all_lessons = [(s['sectionId'], l['lessonId'], l['level'], l['title']) for s in sec['sections'] for l in s['lessons']]
    uncovered = [f'{s}/{l} {lv} — {t}' for s, l, lv, t in all_lessons if l not in lessons_covered]
    if uncovered and items.get('mode') in ('test', 'quiz'):
        findings.append({'id': '*', 'pool': '', 'severity': 'warn', 'issue': 'lessons with no question: ' + '; '.join(uncovered)})
    res = {'findings': findings, 'errors': sum(f['severity'] == 'error' for f in findings), 'lessonsCovered': lessons_covered,
           'uncoveredLessons': uncovered}
    dump(res, a.out)
    print(json.dumps({'items': len(ids), 'errors': res['errors'], 'warnings': len(findings) - res['errors'], 'uncoveredLessons': len(uncovered)}))


ANSWER_FIELDS = ('answer', 'answers', 'blankAnswers', 'keywords', 'feedback', '_meta')


def cmd_blind(a):
    items = json.loads(read(a.items))
    out = []
    for pool, q in iter_items(items):
        b = {k: v for k, v in q.items() if k not in ANSWER_FIELDS}
        if q.get('type') == 'categorize':
            b['chips'] = [c.get('text') for c in q.get('chips', [])]
        if q.get('type') == 'matching':
            import random
            rights = [p['right'] for p in q.get('pairs', [])]
            random.Random(qhash := q.get('id', '')).shuffle(rights)
            b['pairs'] = {'left': [p['left'] for p in q.get('pairs', [])], 'right': rights}
        if q.get('type') == 'ranking':
            import random
            its = list(q.get('items', []))
            random.Random(q.get('id', '')).shuffle(its)
            b['items'] = its
        out.append(b)
    dump({'questions': out}, a.out)
    print(json.dumps({'questions': len(out)}))


def cmd_solve_compare(a):
    items = json.loads(read(a.items))
    solved = {s['id']: s for s in json.loads(read(a.solved)).get('answers', [])}
    rows = []
    for pool, q in iter_items(items):
        s = solved.get(q.get('id'))
        if not s:
            rows.append({'id': q.get('id'), 'verdict': 'unanswered'})
            continue
        key = answer_of(q)
        got = s.get('answer')
        t = q.get('type')
        if t == 'multipleChoice':
            k = sorted(key if isinstance(key, list) else [key])
            g = sorted(got if isinstance(got, list) else [got])
            agree = k == g
        elif t == 'trueFalse':
            agree = str(got).lower() == str(key).lower()
        elif t == 'fillBlank':
            g = got if isinstance(got, list) else [got]
            agree = len(g) == len(key) and all(norm_q(str(x)) in [norm_q(y) for y in ks] for x, ks in zip(g, key))
        elif t == 'matching':
            agree = {p['left']: p['right'] for p in key} == (got if isinstance(got, dict) else {})
        elif t == 'categorize':
            agree = {t_: c for t_, c in key} == (got if isinstance(got, dict) else {})
        elif t == 'ranking':
            agree = key == got
        else:
            agree = None  # open/spiritual: judged by the solver's notes
        verdict = 'agree' if agree else ('open' if agree is None else 'disagree')
        if s.get('guessableWithoutText'):
            verdict += '+guessable'
        if s.get('ambiguous'):
            verdict += '+ambiguous'
        rows.append({'id': q.get('id'), 'verdict': verdict, 'key': key, 'solver': got, 'notes': s.get('notes', '')})
    from collections import Counter
    res = {'rows': rows, 'summary': dict(Counter(r['verdict'] for r in rows))}
    dump(res, a.out)
    print(json.dumps(res['summary']))


def registry_insert(src, registry_var, pool):
    """Append a new pool (or questions into an existing pool) inside `const <registry_var> = {...};`."""
    head = src.find(f'const {registry_var} = {{')
    if head < 0:
        die(f'{registry_var} not found')
    close = re.compile(r'^};', re.M).search(src, head)
    pid = pool['poolId']
    qs = [{k: v for k, v in q.items() if k != '_meta'} for q in pool['questions']]
    body = json.dumps(qs, indent=4, ensure_ascii=False)
    body = '\n'.join('        ' + l if i else l for i, l in enumerate(body.splitlines()))
    existing = re.search(rf"^\s{{4}}['\"]?{re.escape(pid)}['\"]?\s*:\s*\{{", src[head:close.start()], re.M)
    if existing:
        return None
    meta = {k: pool[k] for k in ('sectionId', 'triggerLabel', 'sectionAccessGate', 'glossaryQuiz') if k in pool}
    lines = [f"\n    // ---- {pid} (workbook workflows) ----", f"    {pid}: {{", f"        poolId: {json.dumps(pid)},"]
    lines += [f"        {k}: {json.dumps(v, ensure_ascii=False)}," for k, v in meta.items()]
    if pool.get('multipleChoiceFallbacks'):
        fb = json.dumps(pool['multipleChoiceFallbacks'], indent=4, ensure_ascii=False)
        lines.append('        multipleChoiceFallbacks: ' + '\n'.join('        ' + l if i else l for i, l in enumerate(fb.splitlines())) + ',')
    lines.append(f"        questions: {body},")
    lines.append('    },\n')
    return src[:close.start()] + '\n'.join(lines) + src[close.start():]


def cmd_items_stage(a):
    root, out = Path(a.root), Path(a.out)
    items = json.loads(read(a.items))
    work = Path(tempfile.mkdtemp(prefix='wbItems'))
    for rel in (CARD, STATIC):
        (work / rel).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(root / rel, work / rel)
    manual = []
    for pool in items.get('pools', []):
        rel, var = (CARD, 'quizRegistry') if pool.get('engine') == 'card' else (STATIC, 'staticRegistry')
        src = read(work / rel)
        new = registry_insert(src, var, pool)
        if new is None:
            manual.append({'pool': pool['poolId'], 'why': 'pool already exists; merge these questions by hand or choose a new poolId'})
            continue
        (work / rel).write_text(new, encoding='utf-8')
    for rel in (CARD, STATIC):
        chk = subprocess.run(['node', '--check', str(work / rel)], capture_output=True, text=True)
        if chk.returncode:
            die(f'patched {rel} fails node --check: ' + chk.stderr[-600:])
    regs = load_registries(work, str(work / CARD), str(work / STATIC))
    loaded = {p['poolId']: len(regs['card' if p.get('engine') == 'card' else 'static'].get(p['poolId'], {}).get('questions', []))
              for p in items.get('pools', [])}
    out.mkdir(parents=True, exist_ok=True)
    patch = []
    for rel in (CARD, STATIC):
        patch += difflib.unified_diff(read(root / rel).splitlines(True), read(work / rel).splitlines(True), f'a/{rel}', f'b/{rel}')
    (out / 'assessment.patch').write_text(''.join(patch), encoding='utf-8')
    doc = read(root / HTML_NAME)
    triggers = [{'poolId': p['poolId'], 'placeAfter': p.get('placeAfter', ''),
                 'html': f'<button class="quizTriggerBtn" type="button" data-pool="{p["poolId"]}">{html.escape(p.get("triggerLabel", "Check your understanding"))}</button>'}
                for p in items.get('pools', []) if p.get('engine') == 'card' and f'data-pool="{p["poolId"]}"' not in doc]
    res = {'poolsLoaded': loaded, 'manual': manual, 'triggersToPlace': triggers, 'patch': str(out / 'assessment.patch')}
    dump(res, out / 'assessmentStage.json')
    shutil.rmtree(work, ignore_errors=True)
    print(json.dumps({'pools': loaded, 'manual': len(manual), 'triggersToPlace': len(triggers)}))


# ---------------------------------------------------------------- review page

def cmd_render(a):
    d = Path(a.dir)
    L = []
    if a.kind == 'glossary':
        chart = json.loads(read(d / 'glossaryChart.json'))
        chk = json.loads(read(d / 'glossCheck.json')) if (d / 'glossCheck.json').exists() else {'findings': []}
        rows = chart.get('rows', [])
        L += [f"# Glossary review — {chart.get('sectionId', '')}", '', chart.get('summary', ''), '']
        counts = {}
        for r in rows:
            counts[r.get('action')] = counts.get(r.get('action'), 0) + 1
        L += ['**Rows:** ' + ', '.join(f'{v} {k}' for k, v in counts.items()), '',
              '| # | Action | Term (as written) | Para | Stage | Category | Definition the student will see | Ladder / why |',
              '|---|---|---|---|---|---|---|---|']
        for r in rows:
            if r.get('action') == 'exclude':
                continue
            reg = r.get('registry') or {}
            d_ = (reg.get('entry') or {}).get('definition') or f"(uses existing: {(r.get('engineResolves') or {}).get('label') or reg.get('target', '')})"
            if r.get('citation'):
                d_ += f" *Cites:* {r['citation']}"
            why = ' '.join(x for x in (r.get('ladder', ''), r.get('reason', '')) if x)
            stage = r.get('stage', '') + (' ★quiz' if r.get('stage') == 's3' else '')
            L.append(f"| {r.get('rowId')} | {r.get('action')} | {r.get('surface')} | {r.get('pid')} | {stage} | {r.get('category', '')} | "
                     f"{d_.replace('|', '/')} | {why.replace('|', '/')} |")
        for r in rows:
            if r.get('stage') == 's3' and r.get('quiz'):
                L += ['', f"## Quiz rung: {r.get('surface')} ({r.get('quizPoolId')})", '']
                for q in r['quiz'].get('questions', []):
                    L += [f"- {q.get('question')}"] + [f"  - {k}) {v}{'  ✔' if k == q.get('answer') else ''}" for k, v in (q.get('choices') or {}).items()]
        ex = [r for r in rows if r.get('action') == 'exclude']
        if ex:
            L += ['', '## Considered and left out', ''] + [f"- {r.get('surface')}: {r.get('reason', '')}" for r in ex]
        if chart.get('textConcerns'):
            L += ['', '## Possible problems in the lesson text', ''] + [f"- {c.get('pid')}: {c.get('concern')}" for c in chart['textConcerns']]
        if chart.get('reviewDispositions'):
            L += ['', '## What the independent reviewer said, and what changed', '']
            L += [f"- **{x.get('verdict', '')}** {x.get('finding', '')} — {x.get('response', '')}" for x in chart['reviewDispositions']]
        if chk.get('findings'):
            L += ['', '## Automatic checks', ''] + [f"- **{f['severity']}** {f['rowId']}: {f['issue']}" for f in chk['findings']]
    elif a.kind == 'plan':
        render_plan(d, L)
    elif a.kind == 'lessons':
        render_lessons(d, L)
    elif a.kind == 'ideas':
        render_ideas(d, L)
    elif a.kind == 'figures':
        render_figures(d, L)
    else:
        items = json.loads(read(d / 'items.json'))
        chk = json.loads(read(d / 'itemsCheck.json')) if (d / 'itemsCheck.json').exists() else {'findings': []}
        sol = json.loads(read(d / 'solverReport.json')) if (d / 'solverReport.json').exists() else {'rows': []}
        sv = {r['id']: r for r in sol.get('rows', [])}
        L += [f"# {items.get('mode', '').title()} review — {', '.join(items.get('sections', []))}", '', items.get('summary', ''), '']
        for pool, q in iter_items(items):
            m = q.get('_meta') or {}
            L += [f"### {q.get('id')} · {q.get('difficulty')} · {q.get('type')} · {pool.get('poolId')}", '', q.get('question', ''), '']
            if q.get('choices'):
                L += [f"- {k}) {v}" for k, v in q['choices'].items()] + ['']
            L += [f"**Answer:** `{json.dumps(answer_of(q), ensure_ascii=False)}`  ",
                  f"**Feedback:** {q.get('feedback', '')}  ",
                  f"**Tests:** {m.get('objective', '')} ({m.get('operation', '')}) — text {', '.join(m.get('paragraphIds', []))}  ",
                  f"**Blind solver:** {sv.get(q.get('id'), {}).get('verdict', 'n/a')} {sv.get(q.get('id'), {}).get('notes', '')}", '']
        if chk.get('findings'):
            L += ['## Checks still open', ''] + [f"- **{f['severity']}** {f['id']}: {f['issue']}" for f in chk['findings']]
    (d / a.as_name).write_text('\n'.join(L) + '\n', encoding='utf-8')
    print(str(d / a.as_name))


# ---------------------------------------------------------------- lessons (content workflow)

LESSON_HEAD = re.compile(r'^##\s+(R\d+)\s*[·:\-–—]\s*(.+?)\s*$', re.M)
CLAIM_TAG = re.compile(r'\[((?:C\d+)(?:\s*,\s*C\d+)*)\]')
FK_LIMIT = {'beginner': 10, 'intermediate': 13, 'advanced': 16, 'spiritual': 12}
WRITE_ROWS = ('new', 'refine')


def norm_title(s):
    return re.sub(r'[^a-z0-9]+', ' ', html.unescape(s).lower()).strip()


def parse_lessons(md):
    heads = list(LESSON_HEAD.finditer(md))
    out = {}
    for i, h in enumerate(heads):
        body = md[h.end():heads[i + 1].start() if i + 1 < len(heads) else len(md)]
        body = re.sub(r'<!--.*?-->', '', body, flags=re.S).strip()
        out[h.group(1)] = {'title': h.group(2), 'body': body}
    return out


def prose_audit(text):
    """prose-rich audit_all through the workbook's .archon/mcp/prose.json; {} if the server is unavailable."""
    cfg = Path('.archon/mcp/prose.json').resolve()
    if not cfg.exists():
        return {}
    r = subprocess.run([sys.executable, '-I', str(HERE / 'mcpCall.py'), str(cfg), 'wb-prose', 'audit_all',
                        json.dumps({'text': text})], capture_output=True, text=True, timeout=180,
                       env=dict(os.environ, MAXOUT='200000'))
    try:
        res = json.loads(r.stdout)
        return json.loads(res['content'][0]['text'])
    except Exception:
        return {}


def sentences(text):
    return [s for s in re.split(r'(?<=[.!?])\s+(?=[A-Z“"‘(])', ' '.join(text.split())) if s]


def style_flags(text):
    """Cheap signals for the writing standard's Anti-LLM Style Gate (§29). Advisory, for the editor and the author."""
    words = max(1, len(text.split()))
    flags = []
    dashes = text.count('—')
    if dashes * 1000 / words > 4:
        flags.append(f'{dashes} em dashes in {words} words (author averages about 1.4 per 1,000)')
    anti = re.findall(r"\b(?:not|isn't|wasn't|aren't|weren't)\b[^.;:!?]{1,60}?,\s*but\b", text, re.I)
    if len(anti) >= 2:
        flags.append(f'{len(anti)} "not X, but Y" constructions')
    run, worst = 0, 0
    for s in sentences(text):
        run = run + 1 if len(s.split()) < 8 else 0
        worst = max(worst, run)
    if worst >= 3:
        flags.append(f'{worst} short punchy sentences in a row')
    fillers = re.findall(r'\b(framework|lens|tapestry|delve|robust|meaningful|navigat\w+|landscape|crucial|pivotal|'
                         r'underscore\w*|testament to|it is important to note)\b', text, re.I)
    if fillers:
        flags.append('filler words: ' + ', '.join(sorted({f.lower() for f in fillers})))
    return flags


def cmd_lessons_check(a):
    d = Path(a.dir)
    plan = json.loads(read(d / 'plan.json'))
    ev = json.loads(read(d / 'evidence.json')) if (d / 'evidence.json').exists() else {'claims': []}
    sec = json.loads(read(d / 'section.json'))['sections'][0]
    md = read(Path(a.lessons) if a.lessons else d / 'lessons.md')
    got = parse_lessons(md)
    claims = {c['claimId']: c for c in ev.get('claims', [])}
    rows = {r['rowId']: r for r in plan.get('rows', [])}
    errors, warnings, report = [], [], []
    want = [r for r in plan.get('rows', []) if r.get('action') in WRITE_ROWS]
    for r in want:
        if r['rowId'] not in got:
            errors.append({'row': r['rowId'], 'issue': f"planned lesson missing: ## {r['rowId']} · {r.get('title')}"})
        elif norm_title(got[r['rowId']]['title']) != norm_title(r.get('title', '')):
            errors.append({'row': r['rowId'], 'issue': f"title {got[r['rowId']]['title']!r} differs from approved plan title {r.get('title')!r}"})
    for rid in got:
        if rid not in rows or rows[rid].get('action') not in WRITE_ROWS:
            errors.append({'row': rid, 'issue': 'lesson is not a new/refine row of the approved plan'})
    for c in claims.values():
        if c.get('status') == 'verified' and not any(s.get('passageOpened') for s in c.get('sources', [])):
            errors.append({'claim': c['claimId'], 'issue': 'marked verified but no source passage was opened'})
        if not any((s.get('url') or s.get('citation')) and s.get('locator') for s in c.get('sources', [])):
            warnings.append({'claim': c['claimId'], 'issue': 'no source with both a citation/url and an exact locator'})
    known = {w.lower() for p in sec['paragraphs'] for w in re.findall(r"[A-Za-z’']+", p['text'])}
    known |= {w.lower() for c in claims.values() for s in c.get('sources', []) for w in re.findall(r"[A-Za-z’']+", json.dumps(s))}
    originals = {}
    for p in sec['paragraphs']:
        originals.setdefault(p['lessonId'], []).append(p['text'])
    for rid, les in got.items():
        row = rows.get(rid, {})
        text = CLAIM_TAG.sub('', les['body'])
        tags = [t.strip() for m in CLAIM_TAG.finditer(les['body']) for t in m.group(1).split(',')]
        for t in sorted(set(tags)):
            if t not in claims:
                errors.append({'row': rid, 'issue': f'claim tag [{t}] has no entry in evidence.json'})
            elif claims[t].get('status') == 'unverified':
                errors.append({'row': rid, 'issue': f'[{t}] is unverified and may not appear in learner text: {claims[t].get("claim", "")[:120]}'})
        for para in [x for x in les['body'].split('\n\n') if x.strip()]:
            if not CLAIM_TAG.search(para) and re.search(r'\b\d{3,4}\s*(?:BCE|CE|BC|AD)\b|\b(?:Mishnah|Talmud|Tosefta|Maimonides|Josephus|Philo)\b', para):
                warnings.append({'row': rid, 'issue': 'paragraph names a source or date but cites no claim: ' + ' '.join(para.split())[:110]})
        audit = prose_audit(text)
        tools = audit.get('tools', {})
        fk = ((tools.get('textstat') or {}).get('stats') or {}).get('flesch_kincaid_grade')
        level = row.get('level', 'intermediate')
        if fk and fk > FK_LIMIT.get(level, 14):
            warnings.append({'row': rid, 'issue': f'reading grade {fk:.1f} is high for {level} (aim ≤ {FK_LIMIT.get(level)})'})
        tells = [f.get('match') for f in (tools.get('ai_tells') or {}).get('findings', [])]
        if tells:
            warnings.append({'row': rid, 'issue': 'AI-tell phrases: ' + ', '.join(sorted(set(tells)))})
        for f in style_flags(text):
            warnings.append({'row': rid, 'issue': 'style gate: ' + f})
        sp = spelling([text], known=known, any_case=True)
        if sp['words']:
            warnings.append({'row': rid, 'issue': 'check spelling: ' + ', '.join(sp['words'][:25])})
        entry = {'row': rid, 'title': les['title'], 'action': row.get('action'), 'level': level, 'words': len(text.split()),
                 'readingGrade': round(fk, 1) if fk else None, 'claimsCited': len(set(tags))}
        if row.get('action') == 'refine':
            old = ' '.join(originals.get(row.get('lessonId', ''), []))
            if not old:
                errors.append({'row': rid, 'issue': f"refine row names lessonId {row.get('lessonId')!r}, which has no text in this section"})
            else:
                sm = difflib.SequenceMatcher(None, old.split(), text.split(), autojunk=False)
                entry['changedPercent'] = round(100 * (1 - sm.ratio()))
                new_s = sentences(text)
                gone = [s for s in sentences(old) if len(s.split()) > 5 and
                        max((difflib.SequenceMatcher(None, s, n).ratio() for n in new_s), default=0) < 0.6]
                entry['removedSentences'] = gone
        report.append(entry)
    out = {'errors': errors, 'warnings': warnings, 'lessons': report}
    dump(out, Path(a.report) if a.report else d / 'lessonsCheck.json')
    print(json.dumps({'errors': len(errors), 'warnings': len(warnings), 'lessons': len(report)}))


def tag_balance(fragment):
    from html.parser import HTMLParser
    void = {'area', 'base', 'br', 'col', 'embed', 'hr', 'img', 'input', 'link', 'meta', 'source', 'track', 'wbr', 'path',
            'circle', 'rect', 'line', 'polyline', 'polygon', 'ellipse', 'use', 'stop'}
    stack, problems = [], []

    class P(HTMLParser):
        def handle_starttag(self, tag, attrs):
            if tag not in void:
                stack.append((tag, self.getpos()[0]))

        def handle_startendtag(self, tag, attrs):
            pass

        def handle_endtag(self, tag):
            if tag in void:
                return
            if stack and stack[-1][0] == tag:
                stack.pop()
            elif any(t == tag for t, _ in stack):
                while stack and stack[-1][0] != tag:
                    t, ln = stack.pop()
                    if t not in ('p', 'li', 'td', 'tr', 'dd', 'dt', 'option'):
                        problems.append(f'<{t}> opened on line {ln} is never closed')
                stack.pop()
            else:
                problems.append(f'stray </{tag}> on line {self.getpos()[0]}')
    P(convert_charrefs=True).feed(fragment)
    problems += [f'<{t}> opened on line {ln} is never closed' for t, ln in stack if t not in ('p', 'li', 'td', 'tr', 'dd', 'dt', 'option')]
    return problems


def strip_figures(html_text):
    html_text = re.sub(r'<figure\b.*?</figure>', ' ', html_text, flags=re.S)
    html_text = re.sub(r'<details class="citationDisclosure">.*?</details>', ' ', html_text, flags=re.S)
    return re.sub(r'<p\s+class="contentSource".*?</p>', ' ', html_text, flags=re.S)


def cmd_integrate_check(a):
    if a.kind == 'figures':
        return integrate_check_figures(a)
    root, d = Path(a.root), Path(a.dir)
    plan = json.loads(read(d / 'plan.json'))
    changed = subprocess.run(['git', '-C', str(root), 'diff', '--name-only'], capture_output=True, text=True).stdout.split('\n')
    changed = [c for c in changed if c]
    untracked = subprocess.run(['git', '-C', str(root), 'ls-files', '-o', '--exclude-standard'], capture_output=True, text=True).stdout.split()
    errors = [{'issue': f'only the workbook HTML may change; also changed: {c}'} for c in changed + untracked if c != HTML_NAME]
    before = subprocess.run(['git', '-C', str(root), 'show', f'HEAD:{HTML_NAME}'], capture_output=True, text=True).stdout
    after = read(root / HTML_NAME)
    target = plan['sectionId']
    sb = {s: (x, y) for s, x, y in section_spans(before)}
    sa = {s: (x, y) for s, x, y in section_spans(after)}
    if list(sb) != list(sa):
        errors.append({'issue': f'section list changed: {list(sb)} -> {list(sa)}'})
    for s in sb:
        if s != target and s in sa and visible(before[slice(*sb[s])]) != visible(after[slice(*sa[s])]):
            errors.append({'issue': f'text outside {target} changed, in {s}'})
    if visible(before[:min(x for x, _ in sb.values())]) != visible(after[:min(x for x, _ in sa.values())]):
        errors.append({'issue': 'text before the first section changed'})
    touched = {r.get('lessonId') for r in plan.get('rows', []) if r.get('action') in ('refine', 'move')}
    if target in sb and target in sa:
        lb, la = lessons_in(before, *sb[target]), lessons_in(after, *sa[target])
        leaf = lambda ls: [l for l in ls if not any(o is not l and l['start'] < o['start'] < l['end'] for o in ls)]
        after_by_cid = {l['contentId']: l for l in leaf(la) if l['contentId']}
        for l in leaf(lb):
            if l['lessonId'] in touched or not l['contentId']:
                continue
            n = after_by_cid.get(l['contentId'])
            if not n:
                errors.append({'issue': f"existing lesson {l['lessonId']} {l['title']!r} ({l['contentId']}) is missing after integration"})
            elif visible(before[l['start']:l['end']]) != visible(after[n['start']:n['end']]):
                errors.append({'issue': f"existing lesson {l['lessonId']} {l['title']!r} changed, but the plan does not refine it"})
        titles = {norm_title(l['title']) for l in la}
        for l in la:
            if norm_title(l['title']) in {norm_title(r.get('title', '')) for r in plan.get('rows', []) if r.get('action') in WRITE_ROWS} \
                    and 'citationDisclosure' not in after[l['start']:l['end']] and l['contentId'] not in {x['contentId'] for x in lb}:
                errors.append({'issue': f"new lesson {l['title']!r} has no Citations disclosure with its sources"})
        for r in plan.get('rows', []):
            if r.get('action') in WRITE_ROWS and norm_title(r.get('title', '')) not in titles:
                errors.append({'issue': f"approved lesson {r['rowId']} {r.get('title')!r} not found as a lesson title in {target}"})
        errors += [{'issue': 'markup: ' + p} for p in tag_balance(after[slice(*sa[target])])]
    for attr in ('id', 'data-content-id'):
        vals = re.findall(rf'\s{attr}="([^"]+)"', after)
        dup_after = {v for v in vals if vals.count(v) > 1}
        old = re.findall(rf'\s{attr}="([^"]+)"', before)
        dup_new = sorted(v for v in dup_after if old.count(v) < vals.count(v))
        if dup_new:
            errors.append({'issue': f'duplicate {attr} values introduced: {dup_new[:10]}'})
    patch = subprocess.run(['git', '-C', str(root), 'diff', '--', HTML_NAME], capture_output=True, text=True).stdout
    (d / 'lessons.patch').write_text(patch, encoding='utf-8')
    out = {'errors': errors, 'patchLines': patch.count('\n'), 'htmlSha256Before': sha(before), 'htmlSha256After': sha(after)}
    dump(out, d / 'integrateCheck.json')
    if a.restore:
        subprocess.run(['git', '-C', str(root), 'checkout', '--', '.'], check=True)
        for u in untracked:
            Path(root, u).unlink(missing_ok=True)
    print(json.dumps({'errors': len(errors), 'patchLines': out['patchLines']}))
    sys.exit(1 if errors and a.strict else 0)


def integrate_check_figures(a):
    """Figures were put into the HTML and their images into the section's image folder: check, patch, restore."""
    root, d = Path(a.root), Path(a.dir)
    spec = json.loads(read(d / 'figures.json'))
    inv = json.loads(read(d / 'figures.inventory.json'))
    imgdir = inv['imageDir'].rstrip('/') + '/'
    changed = [c for c in subprocess.run(['git', '-C', str(root), 'diff', '--name-only'], capture_output=True, text=True).stdout.split('\n') if c]
    untracked = subprocess.run(['git', '-C', str(root), 'ls-files', '-o', '--exclude-standard'], capture_output=True, text=True).stdout.split()
    errors = [{'issue': f'only the workbook HTML may change; also changed: {c}'} for c in changed if c != HTML_NAME]
    errors += [{'issue': f'new file outside {imgdir}: {u}'} for u in untracked if not u.startswith(imgdir)]
    before = subprocess.run(['git', '-C', str(root), 'show', f'HEAD:{HTML_NAME}'], capture_output=True, text=True).stdout
    after = read(root / HTML_NAME)
    target = spec['sectionId']
    sb = {s_: (x, y) for s_, x, y in section_spans(before)}
    sa = {s_: (x, y) for s_, x, y in section_spans(after)}
    for s_ in sb:
        if s_ != target and s_ in sa and visible(before[slice(*sb[s_])]) != visible(after[slice(*sa[s_])]):
            errors.append({'issue': f'text outside {target} changed, in {s_}'})
    if target in sb and target in sa:
        if visible(strip_figures(before[slice(*sb[target])])) != visible(strip_figures(after[slice(*sa[target])])):
            errors.append({'issue': f'lesson text in {target} changed; figures may only add figures and citation notes'})
        errors += [{'issue': 'markup: ' + p} for p in tag_balance(after[slice(*sa[target])])]
    for f in spec.get('figures', []):
        if f'<span class="figNum">{f.get("figNum")}</span>' not in after:
            errors.append({'issue': f"{f.get('figNum')} is not in the HTML"})
        cid = (f.get('citation') or {}).get('id')
        if (f.get('citation') or {}).get('footNote') and f'id="{cid}"' not in after:
            errors.append({'issue': f'citation note {cid} is not in the HTML'})
    for src in set(re.findall(r'src="([^"]+)"', after)) - set(re.findall(r'src="([^"]+)"', before)):
        if not src.startswith('http') and not (root / src).exists():
            errors.append({'issue': f'image {src} does not exist in the checkout'})
    for attr in ('id',):
        vals = re.findall(rf'\s{attr}="([^"]+)"', after)
        old = re.findall(rf'\s{attr}="([^"]+)"', before)
        dup = sorted({v for v in vals if vals.count(v) > 1 and old.count(v) < vals.count(v)})
        if dup:
            errors.append({'issue': f'duplicate id values introduced: {dup[:10]}'})
    new_imgs = [u for u in untracked if u.startswith(imgdir)]
    if new_imgs:
        subprocess.run(['git', '-C', str(root), 'add', '-N', '--', *new_imgs], check=True)
    patch = subprocess.run(['git', '-C', str(root), 'diff', '--binary', '--', HTML_NAME, *new_imgs], capture_output=True, text=True).stdout
    (d / 'figures.patch').write_text(patch, encoding='utf-8')
    out = {'errors': errors, 'newImages': new_imgs, 'patchLines': patch.count('\n')}
    dump(out, d / 'integrateCheck.json')
    if a.restore:
        if new_imgs:
            subprocess.run(['git', '-C', str(root), 'reset', '-q', '--', *new_imgs], check=True)
        subprocess.run(['git', '-C', str(root), 'checkout', '--', '.'], check=True)
        for u in untracked:
            Path(root, u).unlink(missing_ok=True)
    print(json.dumps({'errors': len(errors), 'newImages': len(new_imgs), 'patchLines': out['patchLines']}))
    sys.exit(1 if errors and a.strict else 0)


def source_line(s):
    """Citation, then its locator unless the citation already ends with it, then the link."""
    cit, loc, url = (s.get('citation') or '').strip(), (s.get('locator') or '').strip(), (s.get('url') or '').strip()
    if loc and cit.split(',')[-1].strip().endswith(loc.split(' (')[0].split(';')[0].strip()):
        loc = loc[len(loc.split(' (')[0]):].strip() if ' (' in loc else ''
    link = f'[source]({url})' if url.startswith('http') else url
    return ' '.join(x for x in (cit, loc, link) if x)


def render_plan(d, L):
    plan = json.loads(read(d / 'plan.json'))
    rev = json.loads(read(d / 'planReview.json')) if (d / 'planReview.json').exists() else {}
    L += [f"# Lesson plan — {plan.get('sectionId', '')}", '', plan.get('summary', ''), '',
          '| Learner level | Lesson | Title | Description |', '| --- | --- | --- | --- |']
    for r in plan.get('rows', []):
        leads = '; '.join(f"{x.get('source', '')} ({x.get('status', 'lead')})" for x in r.get('leads', []))
        desc = (f"**{r.get('action', '').title()}** · {r.get('placement', '')}. {r.get('description', '')} "
                f"*New knowledge:* {r.get('newKnowledge', '')} " + (f"*Sources:* {leads}" if leads else ''))
        L.append(f"| {r.get('level', '').title()} | {r.get('rowId')}{' (' + r['lessonId'] + ')' if r.get('lessonId') else ''} | "
                 f"{r.get('title', '')} | {desc.replace('|', '/')} |")
    if plan.get('openQuestions'):
        L += ['', '## Questions for you', ''] + [f'- {q}' for q in plan['openQuestions']]
    disp = plan.get('reviewDispositions') or []
    if disp:
        L += ['', '## What the independent reviewer said, and what changed', '']
        L += [f"- **{x.get('verdict', '')}** {x.get('finding', '')} — {x.get('response', '')}" for x in disp]
    elif rev.get('findings'):
        L += ['', '## Independent reviewer findings', ''] + [f"- **{f.get('severity', '')}** {f.get('rowId', '')}: {f.get('issue', '')}" for f in rev['findings']]


def render_ideas(d, L):
    ideas = json.loads(read(d / 'ideas.json'))
    rec = set(ideas.get('recommendedSet', []))
    L += [f"# Lesson ideas — {ideas.get('sectionId', '')}", '', ideas.get('summary', ''), '',
          '★ = recommended. Reply with the ideas you want (for example "I2, I5, and I7 but shorter"), '
          'or reject with what to change.', '']
    for level in ('intermediate', 'advanced', 'spiritual', 'beginner'):
        opts = [o for o in ideas.get('options', []) if o.get('level') == level]
        if not opts:
            continue
        L += [f"## {level.title()}", '', '| | Idea | Title | What the learner gains | Grows from | From |', '|---|---|---|---|---|---|']
        for o in opts:
            srcs = '; '.join(f"{x.get('source', '')} ({x.get('status', 'lead')})" for x in o.get('sources', []))
            gain = f"{o.get('teachingJob', '')} *New:* {o.get('newKnowledge', '')}" + (f" *Sources:* {srcs}" if srcs else '')
            if o.get('risks'):
                gain += f" *Watch:* {o['risks']}"
            L.append(f"| {'★' if o.get('optionId') in rec else ''} | {o.get('optionId')} | {o.get('title', '').replace('|', '/')} | "
                     f"{gain.replace('|', '/')} | {o.get('builtOn', '').replace('|', '/')} | {o.get('origin', '')} |")
        L.append('')
    if ideas.get('why'):
        L += ['## Why this recommended set', '', ideas['why'], '']
    if ideas.get('notes'):
        L += ['## Notes', ''] + [f'- {n}' for n in ideas['notes']]


def render_lessons(d, L):
    plan = json.loads(read(d / 'plan.json'))
    ev = json.loads(read(d / 'evidence.json')) if (d / 'evidence.json').exists() else {'claims': []}
    chk = json.loads(read(d / 'lessonsCheck.json')) if (d / 'lessonsCheck.json').exists() else {}
    log = json.loads(read(d / 'editLog.json')) if (d / 'editLog.json').exists() else {}
    got = parse_lessons(read(d / 'lessons.md'))
    claims = {c['claimId']: c for c in ev.get('claims', [])}
    L += [f"# Lessons for review — {plan.get('sectionId', '')}", '', log.get('summary', '') or (json.loads(read(d / 'synthesis.json')).get('summary', '') if (d / 'synthesis.json').exists() else ''), '',
          '| Row | Title | Action | Level | Words | Reading grade | Claims | Changed |', '|---|---|---|---|---|---|---|---|']
    for e in chk.get('lessons', []):
        L.append(f"| {e['row']} | {e['title']} | {e.get('action')} | {e.get('level')} | {e['words']} | {e.get('readingGrade') or ''} | "
                 f"{e.get('claimsCited')} | {str(e['changedPercent']) + '%' if 'changedPercent' in e else ''} |")
    if chk.get('errors'):
        L += ['', '## Must fix before approval', ''] + [f"- {x.get('row') or x.get('claim', '')}: {x['issue']}" for x in chk['errors']]
    unv = [c for c in claims.values() if c.get('status') in ('qualified', 'unverified')]
    if unv:
        L += ['', '## Claims with limits', ''] + [f"- [{c['claimId']}] **{c.get('status')}** — {c.get('claim', '')} *Limit:* {c.get('limits', '')}" for c in unv]
    syn = json.loads(read(d / 'synthesis.json')) if (d / 'synthesis.json').exists() else {}
    if syn.get('rows'):
        L += ['', '## How the four drafts were combined', '', '| Row | Based on | Taken from the others | Why |', '|---|---|---|---|']
        L += [f"| {r.get('rowId')} | {r.get('base', '')} | {r.get('borrowed', '').replace('|', '/')} | {r.get('why', '').replace('|', '/')} |" for r in syn['rows']]
    if syn.get('openIssues'):
        L += ['', '## Left for you to decide', ''] + [f'- {x}' for x in syn['openIssues']]
    if log.get('findings'):
        L += ['', '## Editor findings and what the writer did', '']
        L += [f"- **{f.get('severity', '')}** {f.get('row', '')}: {f.get('issue', '')} → *{f.get('disposition', '')}* {f.get('note', '')}" for f in log['findings']]
    for rid, les in got.items():
        e = next((x for x in chk.get('lessons', []) if x['row'] == rid), {})
        L += ['', '---', '', f"## {rid} · {les['title']}", '', les['body'], '']
        used = sorted({t.strip() for m in CLAIM_TAG.finditer(les['body']) for t in m.group(1).split(',')})
        if used:
            L += ['**Sources for this lesson**', '']
            for t in used:
                c = claims.get(t, {})
                src = '; '.join(source_line(s) for s in c.get('sources', []))
                L.append(f"- [{t}] {c.get('status', 'missing')}: {src}")
        if e.get('removedSentences'):
            L += ['', '**Sentences from the current lesson that are no longer there** (confirm each is meant to go):', '']
            L += [f'- {s}' for s in e['removedSentences']]
        notes = [x['issue'] for x in chk.get('warnings', []) if x.get('row') == rid]
        if notes:
            L += ['', '**Automatic checks (advisory):** ' + ' · '.join(notes)]


def load_config():
    """Per-workbook settings from <checkout>/.archon/workbook.json; missing keys fall back to the defaults above."""
    global HTML_NAME, GLOSSARY, FUSE, CARD, STATIC
    p = Path('.archon/workbook.json')
    cfg = json.loads(p.read_text(encoding='utf-8')) if p.exists() else {}
    HTML_NAME = cfg.get('html', HTML_NAME)
    GLOSSARY = cfg.get('glossary', GLOSSARY)
    FUSE = cfg.get('fuse', FUSE)
    CARD = cfg.get('quizRegistry', CARD)
    STATIC = cfg.get('staticRegistry', STATIC)
    return cfg


def cmd_brief(a):
    """Copy the documents every role reads into <out>/brief/, with an index saying what each is for."""
    cfg = load_config()
    out = Path(a.out) / 'brief'
    out.mkdir(parents=True, exist_ok=True)
    n = norm_section(a.section)
    sid = f'section{n}' if n.isdigit() else n
    lines = [f"# Brief for {cfg.get('title', 'the workbook')}, {sid}", '',
             'Read these in this order. They are the authority for every role in this run.', '']
    missing = []
    for item in cfg.get('brief', []):
        src = Path(item['file'].replace('{section}', sid))
        if not src.exists():
            if not item.get('optional'):
                missing.append(str(src))
            continue
        if src.is_dir():
            shutil.copytree(src, out / item['as'], dirs_exist_ok=True)
            if not any((out / item['as']).iterdir()):
                continue
        else:
            shutil.copyfile(src, out / item['as'])
        lines.append(f"- brief/{item['as']}: {item['use']} (from {src})")
    if missing:
        die('workbook.json brief files missing from this checkout: ' + ', '.join(missing))
    run = str(Path(a.out).resolve())
    (out / 'index.md').write_text('\n'.join(lines).replace('- brief/', f'- {run}/brief/') + '\n', encoding='utf-8')
    tasks = Path(a.out) / 'tasks'
    tasks.mkdir(exist_ok=True)
    for t in sorted((HERE / 'tasks').glob('*.md')):
        (tasks / t.name).write_text(t.read_text(encoding='utf-8').replace('$ARTIFACTS_DIR', run), encoding='utf-8')
    print(json.dumps({'brief': [l[2:] for l in lines if l.startswith('- ')], 'tasks': len(list(tasks.glob('*.md')))}))


def cmd_guard(a):
    """Stop if the checkout differs from its commit: runs must see committed workbook files only."""
    r = subprocess.run(['git', 'status', '--porcelain', '--untracked-files=no'], capture_output=True, text=True)
    if r.returncode != 0:
        die('not a git checkout')
    if r.stdout.strip():
        die('this checkout has uncommitted changes, so the run would not see the committed workbook:\n' + r.stdout[:800])
    print('checkout clean at ' + subprocess.run(['git', 'rev-parse', '--short', 'HEAD'], capture_output=True, text=True).stdout.strip())


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest='cmd', required=True)
    x = sub.add_parser('brief'); x.add_argument('--out', required=True); x.add_argument('--section', required=True)
    x = sub.add_parser('guard')
    x = sub.add_parser('figures-extract'); x.add_argument('--out', required=True); x.add_argument('section')
    x = sub.add_parser('fig-fetch'); x.add_argument('--dir', required=True)
    x = sub.add_parser('fig-check'); x.add_argument('--dir', required=True)
    x = sub.add_parser('extract'); x.add_argument('--root', default='.'); x.add_argument('--out', required=True); x.add_argument('sections', nargs='+')
    x = sub.add_parser('gloss-check'); x.add_argument('--root', default='.'); x.add_argument('--section', required=True); x.add_argument('--chart', required=True); x.add_argument('--out', required=True)
    x = sub.add_parser('gloss-stage'); x.add_argument('--root', default='.'); x.add_argument('--section', required=True); x.add_argument('--chart', required=True); x.add_argument('--out', required=True)
    x = sub.add_parser('items-check'); x.add_argument('--root', default='.'); x.add_argument('--section', required=True); x.add_argument('--items', required=True); x.add_argument('--out', required=True)
    x = sub.add_parser('blind'); x.add_argument('--items', required=True); x.add_argument('--out', required=True)
    x = sub.add_parser('solve-compare'); x.add_argument('--items', required=True); x.add_argument('--solved', required=True); x.add_argument('--out', required=True)
    x = sub.add_parser('items-stage'); x.add_argument('--root', default='.'); x.add_argument('--items', required=True); x.add_argument('--out', required=True)
    x = sub.add_parser('render'); x.add_argument('--kind', choices=('glossary', 'items', 'plan', 'lessons', 'ideas', 'figures'), required=True); x.add_argument('--dir', required=True); x.add_argument('--as', dest='as_name', default='review.md')
    x = sub.add_parser('lessons-check'); x.add_argument('--dir', required=True); x.add_argument('--lessons'); x.add_argument('--report')
    x = sub.add_parser('integrate-check'); x.add_argument('--root', default='.'); x.add_argument('--dir', required=True); x.add_argument('--kind', choices=('lessons', 'figures'), default='lessons')
    x.add_argument('--restore', action='store_true'); x.add_argument('--strict', action='store_true')
    a = p.parse_args()
    load_config()
    {'brief': cmd_brief, 'guard': cmd_guard, 'figures-extract': cmd_figures_extract, 'fig-fetch': cmd_fig_fetch, 'fig-check': cmd_fig_check, 'extract': cmd_extract, 'gloss-check': cmd_gloss_check, 'gloss-stage': cmd_gloss_stage, 'items-check': cmd_items_check,
     'blind': cmd_blind, 'solve-compare': cmd_solve_compare, 'items-stage': cmd_items_stage, 'render': cmd_render,
     'lessons-check': cmd_lessons_check, 'integrate-check': cmd_integrate_check}[a.cmd](a)


if __name__ == '__main__':
    main()
