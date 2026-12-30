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
full = guide.strip() + '\n\n## Open tasks\n\n' + '\n'.join(f"- **{t['name']}** (`{t['id']}`). {t['kind']}. {t['detail']} Start: {t['start_url']}" for t in tasks)
full += '\n\n## Ids already in the atlas\n\n' + '\n'.join(f"- {k}: " + ', '.join(r['id'] for r in data[k]) for k in ('orgs', 'people', 'campaigns', 'gaps', 'grants')) + '\n'
esc = lambda s: html.escape(str(s))
task_rows = ''.join(f'<tr><td data-l="Task"><strong>{esc(t["name"])}</strong></td><td data-l="Type">{esc(t["kind"])}</td><td data-l="Details"><span>{esc(t["detail"])} <a href="{esc(t["start_url"])}">Start here</a></span></td></tr>' for t in tasks)
page = (R / 'tools/page.html').read_text(encoding='utf-8')
safe = lambda o: json.dumps(o, ensure_ascii=False, separators=(',', ':')).replace('<', '\\u003c')
agents, people = re.match(r'(?s)(.*?)(## The five rules.*)', guide[guide.index('## If you are an AI'):]).groups()
page = page.replace('/*AGENT_HTML*/', md(agents)).replace('/*TASK_ROWS*/', task_rows).replace('/*GUIDE_HTML*/', md(people)).replace('"/*GUIDE_TEXT*/"', safe(full)).replace('"/*DATA*/"', safe(data))
S = R / 'site'; S.mkdir(exist_ok=True)
(S / 'index.html').write_text(page, encoding='utf-8')
(S / 'data.json').write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding='utf-8')
(S / 'contribute.md').write_text(full, encoding='utf-8')
(S / 'llms.txt').write_text('''# Fish and shrimp atlas

> Who works on fish and shrimp welfare, who funds them, what they tried, and what is missing. Every fact has a source.

- [Contribute](contribute.md): rules, steps, templates, and open tasks. Written for people and for AI agents whose person wants them to help.
- [All records](data.json): every organization, person, grant, campaign, gap, and task as JSON.

Facts marked "seen": "search" are not confirmed. Say so if you repeat them.
''', encoding='utf-8')
print(f'Built site/index.html ({len(page) // 1024} KB)')
