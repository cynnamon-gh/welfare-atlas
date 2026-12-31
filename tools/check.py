#!/usr/bin/env python3
"""Checks every record. Run before you submit:  python3 tools/check.py
Add --quotes to also open each source and confirm the quote is really there
(add record ids after it to check only those, e.g. --quotes shrimp-welfare-project)."""
import json, sys, re, html, urllib.request, datetime, unicodedata, zipfile, subprocess
import xml.etree.ElementTree as ET
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
ROOT = Path(__file__).resolve().parent.parent / 'data'
KINDS = ['orgs', 'people', 'grants', 'campaigns', 'gaps', 'tasks']
OUTCOMES = {'worked', 'partly worked', 'did not work', 'too early to say'}
JUDGES = {'the organization itself', 'an independent evaluator', 'the funder', 'our reading'}
ANIMALS = {'fish', 'shrimp', 'crab and lobster', 'octopus', 'chicken', 'turkey and duck', 'pig', 'cow', 'sheep and goat', 'insect', 'other farmed animals', 'wild animals'}
TOPICS = ['Chickens', 'Pigs, cows, and other farmed animals', 'Wild animals', 'Funders and money', 'People and connections', 'Whole-field questions', 'Fish, shrimp, and other aquatic animals']
WORK = {'corporate', 'farmer support', 'research', 'certification', 'policy', 'coalition', 'incubation', 'funding', 'public education', 'legal', 'alternative proteins'}
ROLES = {'charity', 'funder', 'incubator', 'university'}
GAPS = {'solution', 'organization', 'funding', 'person'}
NEED = {
 'orgs': 'name summary role animals countries work facts links unknown', 'people': 'name links facts',
 'grants': 'funder recipient amount_usd date purpose source',
 'campaigns': 'name org animals countries summary outcome judged_by why facts links unknown',
 'gaps': 'name kind animals countries summary reasoning would_fill facts links', 'tasks': 'name topic kind detail start_url status order'}
errors, recs, quotes, unconfirmed, missing = [], {}, [], [], {}
for kind in KINDS:
    for p in sorted((ROOT / kind).glob('*.json')):
        try: r = json.loads(p.read_text(encoding='utf-8'))
        except ValueError as e: errors.append(f'{kind}/{p.name}: not valid JSON ({e})'); continue
        if r.get('id') != p.stem: errors.append(f'{kind}/{p.name}: id must match the file name')
        if not re.fullmatch(r'[a-z0-9]+(-[a-z0-9]+)*', p.stem): errors.append(f'{kind}/{p.name}: use lowercase letters, digits, and hyphens')
        if p.stem in recs: errors.append(f'{p.stem}: two records share this id')
        recs[p.stem] = (kind, r)
def source(where, s):
    if not isinstance(s, dict): errors.append(f'{where}: has no source'); return
    if not str(s.get('url', '')).startswith('https://'): errors.append(f'{where}: source needs an https link')
    if not s.get('title'): errors.append(f'{where}: source needs a title')
    if s.get('seen') not in ('page', 'search', 'file'): errors.append(f'{where}: "seen" must be "page", "search", or "file"')
    if s.get('seen') in ('page', 'file') and not s.get('quote'): errors.append(f'{where}: a page or file you opened needs an exact quote')
    if len(s.get('quote') or '') > 350: errors.append(f'{where}: quote is too long (350 characters at most)')
    try:
        if datetime.date.fromisoformat(s.get('checked', '')) > datetime.date.today() + datetime.timedelta(1): errors.append(f'{where}: checked date is in the future')
    except (ValueError, TypeError): errors.append(f'{where}: checked date must look like 2026-12-30')
    if s.get('archived') and not re.match(r'https://web\.archive\.org/web/\d+/', s['archived']): errors.append(f'{where}: "archived" must be a dated link such as https://web.archive.org/web/20261230120000/https://example.org/')
    if s.get('seen') == 'search': unconfirmed.append(where)
    if s.get('seen') == 'page' and s.get('quote'): quotes.append((where, s['url'], s['quote']))
    if s.get('seen') == 'file':
        p = ROOT.parent / 'sources' / Path(str(s.get('file'))).name
        if not s.get('file'): errors.append(f'{where}: "file" must name a file in sources/')
        elif not p.is_file(): missing.setdefault(p.name, []).append(where)
        elif s.get('quote'): quotes.append((where, 'file:' + p.name, s['quote']))
def ref(where, i, kinds):
    if i not in recs: errors.append(f'{where}: no record called "{i}"')
    elif recs[i][0] not in kinds: errors.append(f'{where}: "{i}" is in {recs[i][0]}, expected {" or ".join(kinds)}')
for i, (kind, r) in recs.items():
    for k in NEED[kind].split():
        if k not in r: errors.append(f'{i}: missing "{k}"')
    if kind == 'grants':
        source(i, r.get('source')); ref(i, r.get('funder'), ['orgs']); ref(i, r.get('recipient'), ['orgs'])
        if r.get('campaign'):
            ref(i, r['campaign'], ['campaigns'])
            c = recs.get(r['campaign'], (0, {}))[1]
            if r.get('recipient') not in [c.get('org')] + [a.get('to') for a in c.get('also_run_by', [])]: errors.append(f'{i}: the campaign is not run by the grant recipient')
        if not isinstance(r.get('amount_usd'), (int, float)) or r['amount_usd'] <= 0: errors.append(f'{i}: amount_usd must be a number')
        if not re.fullmatch(r'\d{4}(-(0[1-9]|1[0-2])| Q[1-4])?', str(r.get('date'))): errors.append(f'{i}: date must look like 2023-05, 2023 Q2, or 2023')
        elif int(r['date'][:4]) > datetime.date.today().year: errors.append(f'{i}: date is in the future')
        if r.get('outcome'): source(f'{i}, outcome', r['outcome'].get('source'))
    for f in r.get('facts', []): 
        if not f.get('value'): errors.append(f'{i}: a fact has no value')
        source(f'{i}, {f.get("label")}', f.get('source'))
    for l in r.get('links', []):
        ref(i, l.get('to'), ['orgs', 'campaigns'])
        if kind != 'gaps': source(f'{i}, link to {l.get("to")}', l.get('source'))
    for a in r.get('animals', []):
        if a not in ANIMALS: errors.append(f'{i}: unknown animal "{a}" (use {", ".join(sorted(ANIMALS))})')
    if kind == 'orgs':
        if r.get('budget'):
            b = r['budget']; source(f'{i}, budget', b.get('source'))
            if abs(sum(p['amount_usd'] for p in b['parts']) - b['listed_usd']) > len(b['parts']): errors.append(f'{i}: budget parts do not add up to listed_usd')
            for p in b['parts']:
                if p.get('campaign'): ref(f'{i}, budget', p['campaign'], ['campaigns'])
        if r.get('role') not in ROLES: errors.append(f'{i}: unknown role')
        for w in r.get('work', []):
            if w not in WORK: errors.append(f'{i}: unknown work type "{w}" (use {", ".join(sorted(WORK))})')
    if kind == 'tasks' and r.get('topic') not in TOPICS: errors.append(f'{i}: topic must be one of {TOPICS}')
    if kind == 'people' and not r.get('links'): errors.append(f'{i}: a person needs a public role at an organization')
    if kind == 'campaigns':
        for s in r.get('spending', []):
            source(f'{i}, spending', s.get('source'))
            if not isinstance(s.get('amount_usd'), (int, float)) or not s.get('period') or not s.get('reported_by'): errors.append(f'{i}: spending needs amount_usd, period, and reported_by')
        ref(i, r.get('org'), ['orgs'])
        for a in r.get('also_run_by', []): ref(i, a.get('to'), ['orgs']); source(f'{i}, also run by {a.get("to")}', a.get('source'))
        if r.get('outcome') not in OUTCOMES: errors.append(f'{i}: outcome must be one of {sorted(OUTCOMES)}')
        if r.get('judged_by') not in JUDGES: errors.append(f'{i}: judged_by must be one of {sorted(JUDGES)}')
    if kind == 'gaps' and (r.get('kind') not in GAPS or not r.get('facts')): errors.append(f'{i}: a gap needs a known kind and at least one piece of evidence')
    if re.search(r'[\w.+-]+@[\w-]+\.\w+', json.dumps(r)): errors.append(f'{i}: remove the email address')
squash = lambda t: re.sub(r'\s+', '', unicodedata.normalize('NFKC', t)).replace('’', "'").replace('‘', "'").replace('“', '"').replace('”', '"').replace('\u200b', '').lower()
def read_xlsx(p):
    # Each row's cells joined in order, with numbers rounded to whole ones.
    N = '{http://schemas.openxmlformats.org/spreadsheetml/2006/main}'
    with zipfile.ZipFile(p) as z:
        shared = [''.join(t.text or '' for t in si.iter(N + 't')) for si in ET.fromstring(z.read('xl/sharedStrings.xml'))]
        out = []
        for name in sorted(n for n in z.namelist() if n.startswith('xl/worksheets/sheet')):
            for c in ET.fromstring(z.read(name)).iter(N + 'c'):
                v = c.findtext(N + 'v')
                if v is None: continue
                if c.get('t') == 's': out.append(shared[int(v)])
                else:
                    try: out.append(str(round(float(v))))
                    except ValueError: out.append(v)
    return ' '.join(out)
def fetch(u):
    if u.startswith('file:'):
        p = ROOT.parent / 'sources' / u[5:]
        try: return u, squash(read_xlsx(p) if p.suffix == '.xlsx' else html.unescape(re.sub(r'<[^>]+>', '', p.read_text(encoding='utf-8'))) if p.suffix == '.html' else p.read_text(encoding='utf-8'))
        except Exception as e: return u, e
    # Google Sheets pages are drawn by script, so read the plain view of the same sheet.
    m = re.match(r'(https://docs\.google\.com/spreadsheets/d/[\w-]+)/edit\?gid=(\d+)$', u)
    link = f'{m[1]}/htmlview/sheet?headers=true&gid={m[2]}' if m else u
    try:
        with urllib.request.urlopen(urllib.request.Request(link, headers={'User-Agent': 'Mozilla/5.0 (compatible; atlas-quote-checker)'}), timeout=40) as res:
            raw, is_html = res.read(), 'html' in res.headers.get('Content-Type', '')
        # PDFs need the pdftotext program (part of poppler-utils).
        t = subprocess.run(['pdftotext', '-', '-'], input=raw, capture_output=True, check=True).stdout.decode('utf-8', 'ignore') if raw[:5] == b'%PDF-' else raw.decode('utf-8', 'ignore')
        if is_html: t = html.unescape(re.sub(r'<[^>]+>', '', re.sub(r'(?s)<(script|style)\b.*?</\1>', '', t)))
        return u, squash(t)
    except Exception as e: return u, e
bad = 0
if '--quotes' in sys.argv:
    only = set(sys.argv[sys.argv.index('--quotes') + 1:])
    errors += [f'--quotes: no record called "{o}"' for o in only if o not in recs]
    todo = [q for q in quotes if not only or q[0].split(',')[0] in only]
    with ThreadPoolExecutor(6) as ex: pages = dict(ex.map(fetch, {u for _, u, _ in todo}))
    for w, u, q in todo:
        if not isinstance(pages[u], str): errors.append(f'{w}: could not open {u} ({pages[u]}). Try again later. If the site blocks scripts, ask a person to check the quote'); bad += 1
        elif squash(q) not in pages[u]: errors.append(f'{w}: the quote is not on the page: "{q[:70]}"')
    for w in unconfirmed:
        if not only or w.split(',')[0] in only: print('NOT CONFIRMED (seen in search only) ', w)
    print(f'Quotes: {len(todo)} looked up across {len(pages)} pages, {bad} could not be opened.')
for n, w in missing.items(): print(f'NOTE  {n} is not in sources/, so {len(w)} quotes from it were not checked. See sources/README.md')
for e in errors: print('PROBLEM ', e)
if '--quotes' in sys.argv: print('This confirms the words are on the page. You still have to judge whether they support the fact.')
print(f'{len(recs)} records, {len(errors)} problems.'); sys.exit(bool(errors))
