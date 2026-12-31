#!/usr/bin/env python3
"""Turns data/ and CONTRIBUTE.md into site/. Run:  python3 tools/build.py"""
import json, re, html, subprocess, sys
from pathlib import Path
R = Path(__file__).resolve().parent.parent
if subprocess.run([sys.executable, R / 'tools/check.py']).returncode: sys.exit('Not built: fix the problems above first.')
data = {d.name: [json.loads(p.read_text(encoding='utf-8')) for p in sorted(d.glob('*.json'))] for d in sorted((R / 'data').iterdir()) if d.is_dir()}
def inline(t):
    t = html.escape(t, quote=False)
    t = re.sub(r'`([^`]+)`', r'<code>\1</code>', t)
    return re.sub(r'\*\*([^*]+)\*\*', r'<strong>\1</strong>', t)
def md(text):
    out = []
    for b in re.split(r'\n\n(?=(?:[^`]|```[^`]*```|`[^`\n]*`)*$)', text.strip()):
        L = b.split('\n')
        if b.startswith('```'): out.append(f'<pre tabindex="0"><code>{html.escape(chr(10).join(L[1:-1]))}</code></pre>')
        elif b.startswith('# '): continue
        elif b.startswith('## '): out.append(f'<h2>{inline(b[3:])}</h2>')
        elif b.startswith('- '): out.append('<ul>' + ''.join(f'<li>{inline(x[2:])}</li>' for x in L) + '</ul>')
        elif re.match(r'\d+\. ', b): out.append('<ol>' + ''.join('<li>' + inline(x.split('. ', 1)[1]) + '</li>' for x in L) + '</ol>')
        elif b.startswith('|'):
            rows = [[inline(c.strip()) for c in x.strip('|').split('|')] for x in L if not x.startswith('|--')]
            out.append('<div class="scroll"><table><thead><tr>' + ''.join(f'<th>{c}</th>' for c in rows[0]) + '</tr></thead><tbody>' + ''.join('<tr>' + ''.join(f'<td>{c}</td>' for c in r) + '</tr>' for r in rows[1:]) + '</tbody></table></div>')
        else: out.append(f'<p>{inline(b)}</p>')
    return '\n'.join(out)
guide = (R / 'CONTRIBUTE.md').read_text(encoding='utf-8')
tasks = sorted((t for t in data['tasks'] if t['status'] == 'open'), key=lambda t: t['order'])
TOPICS = eval(re.search(r'^TOPICS = (.*)$', (R / 'tools/check.py').read_text(encoding='utf-8'), re.M)[1])
topics = [(k, [t for t in tasks if t['topic'] == k]) for k in TOPICS if any(t['topic'] == k for t in tasks)]
full = guide.strip() + '\n\n## Open tasks\n\n' + '\n\n'.join(f'### {k}\n\n' + '\n'.join(f"- **{t['name']}** (`{t['id']}`). {t['kind']}. {t['detail']} Start: {t['start_url']}" for t in ts) for k, ts in topics)
full += '\n\n## Ids already in the atlas\n\n' + '\n'.join(f"- {k}: " + ', '.join(r['id'] for r in data[k]) for k in ('orgs', 'people', 'campaigns', 'gaps', 'grants')) + '\n'
esc = lambda s: html.escape(str(s))
row = lambda t: f'<tr><td data-l="Task"><strong>{esc(t["name"])}</strong></td><td data-l="Type">{esc(t["kind"])}</td><td data-l="Details"><span>{esc(t["detail"])} <a href="{esc(t["start_url"])}">Start here</a></span></td></tr>'
task_rows = ''.join(f'<details{" open" if i == 0 else ""}><summary>{esc(k)} <small>{len(ts)} task{"" if len(ts) == 1 else "s"}</small></summary><table class="stack"><thead><tr><th>Task</th><th>Type</th><th>Details</th></tr></thead><tbody>{"".join(map(row, ts))}</tbody></table></details>' for i, (k, ts) in enumerate(topics))
page = (R / 'tools/page.html').read_text(encoding='utf-8')
safe = lambda o: json.dumps(o, ensure_ascii=False, separators=(',', ':')).replace('<', '\\u003c')
agents, people = re.match(r'(?s)(.*?)(## The five rules.*)', guide[guide.index('## If you are an AI'):]).groups()
page = page.replace('/*AGENT_HTML*/', md(agents)).replace('/*TASK_ROWS*/', task_rows).replace('/*GUIDE_HTML*/', md(people)).replace('"/*GUIDE_TEXT*/"', safe(full)).replace('"/*DATA*/"', safe(data))
S = R / 'site'; S.mkdir(exist_ok=True)
(S / 'index.html').write_text(page, encoding='utf-8')
(S / 'data.json').write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding='utf-8')
(S / 'contribute.md').write_text(full, encoding='utf-8')
(S / 'llms.txt').write_text('''# Welfare Atlas

> Who works on animal welfare, who funds them, what they tried, and what is missing. It began with fish and shrimp, has just started on chickens, and is growing to cover other animals. Every fact has a source.

- [Contribute](contribute.md): rules, steps, templates, and open tasks. Written for people and for AI agents whose person wants them to help.
- [All records](data.json): every organization, person, grant, campaign, gap, and task as JSON.

Facts marked "seen": "search" are not confirmed. Say so if you repeat them.
''', encoding='utf-8')
# SOURCES.md: the same list as the site's Sources page, for people reading on GitHub.
found = {}
def walk(o, name):
    if isinstance(o, dict):
        if o.get('seen'):
            x = found.setdefault(o['url'], {'title': o['title'], 'checked': '', 'seen': 'search', 'archived': '', 'used': []})
            x['checked'] = max(x['checked'], o['checked']); x['archived'] = o.get('archived') or x['archived']
            if o['seen'] != 'search': x['seen'] = o['seen']
            if name not in x['used']: x['used'].append(name)
        else:
            for v in o.values(): walk(v, name)
    elif isinstance(o, list):
        for v in o: walk(v, name)
names = {r['id']: r['name'] for r in data['orgs']}
for k in data:
    if k != 'tasks':
        for r in data[k]: walk(r, names[r['recipient']] if k == 'grants' else r['name'])
SEEN = {'page': 'Opened the page', 'file': 'Read a downloaded copy', 'search': '**Not yet confirmed**'}
cell = lambda t: t.replace('|', '\\|')
lines = [f"| [{cell(x['title'])}](<{u}>) | {x['checked']} | [{'Saved copy' if x['archived'] else 'Look for one'}](<{x['archived'] or 'https://web.archive.org/web/' + x['checked'].replace('-', '') + '/' + u}>) | {SEEN[x['seen']]} | {cell(', '.join(x['used']))} |" for u, x in sorted(found.items(), key=lambda i: i[1]['title'].lower())]
(R / 'SOURCES.md').write_text('# Sources\n\nEvery page and file the atlas relies on, and when it was last looked at. `tools/build.py` writes this list from `data/`, so don\'t edit it by hand.\n\nPages change, so each fact in `data/` keeps the exact words it relies on. Full copies are not stored here, because the pages belong to other people. "Look for one" opens the Wayback Machine, which may not have a copy.\n\n| Source | Last checked | Saved copy | How we saw it | Used for |\n|---|---|---|---|---|\n' + '\n'.join(lines) + '\n', encoding='utf-8')
print(f'Built site/index.html ({len(page) // 1024} KB)')
