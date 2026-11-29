"""Difficulty score (1, 2, 3, 5, 8, 13: Fibonacci, as in story points) per Jira item: how hard the work the item really asked for is. Claude scores it in two steps:
1. the item: title, description, comments, the map's note -> what was asked (kept in mind);
2. the code: the item's commits in the local repos (git log --grep=<KEY>, all branches, no merges) -> files touched with +/- lines and the
   commit subjects -> what the work really was in the end. The item text can miss things; the final code fills them in.
Revision and fix commits are part of the item's work (not counted as the developer's mistake): the score is for the whole job they add up to;
only work that was reverted is left out. Line counts and how complex the code came out are not scored.
This tool only prepares the input and stores the answers in domains/medical/shared/jira/data/jira_difficulty.js (JIRA_ZOR, read by jira.js:
badge on the card, "Sıra: performans").

python -I codemap.py jira-zor todo ["Aralık 2026"|""] [out.jsonl] [--st UAT,PRELIVE,Done]   items of the scope ("" = all; Declined left out) with no score yet, or whose
        title, description or commits changed since they were scored; one JSON line each: k, a, m, t, d, c, n (item) + kod (code summary)
python -I codemap.py jira-zor merge scores.json                     {"DEMO-8941": [3, "one-sentence reason"], ...} -> stored with the item's hash
Scale 1 2 3 5 8 13 (gaps grow with size, like story points): see domains/medical/shared/jira/zorluk.md for the table and the calibration items.
Scores from the old 1-5 scale were doubled once (7.11.2026) and their hash cleared, so todo lists them for a real rescoring.
On 8.11.2026 the 1-10 scores were mapped to Fibonacci (1,2->same, 3-4->3, 5-6->5, 7-8->8, 9-10->13), hashes kept.
"""
import hashlib, json, os, re, subprocess, sys

from core.config import REPOS_ROOT, web_file

ITEMS = web_file('jira', 'data', 'jira_items.js')
OUT = web_file('jira', 'data', 'jira_difficulty.js')
HEAD = ('// Jira item difficulty: KEY: [score 1 2 3 5 8 13 (Fibonacci), reason, hash of title + description + commits when scored]. Written by core/tools/jira_difficulty.py\n'
        '// (python -I codemap.py jira-zor todo | merge); a scored item is scored again only when its title, description or commits change.\n')
S = r'''("(?:[^"\\]|\\.)*"|'(?:[^'\\]|\\.)*')'''
# the item repos (CM, MM, E-Nabız, CM Admin; code + DB), short names for the summary
GIT = {'CM': 'CM', 'KLN_DB': 'DB', 'DEMO.MM.CP.2.0': 'MM', 'DEMO.MM.CP.2.0.WEB': 'MMWEB', 'ENabizV3': 'EN', 'ENabizFrontend': 'ENFE',
       'CmWebAdminPresentation': 'AD', 'WebApi': 'ADAPI'}
NOISE = re.compile(r'(?i)(\.designer\.cs|\.resx|\.csproj|\.sln|package(-lock)?\.json|\.min\.(js|css)|\.map|\.(png|jpg|gif|svg|ico|dll|pdb))$')


def _s(m):
    if not m: return ''
    v = m.group(1)
    return json.loads(v) if v[0] == '"' else v[1:-1].replace("\\'", "'").replace('\\n', '\n')


def items():
    txt = open(ITEMS, encoding='utf-8-sig').read()
    for blk in re.split(r'\n(?=\{app:)', txt)[1:]:
        f = lambda k: _s(re.search(r'[{,\s]' + k + ':' + S, blk))
        cm = re.search(r'cmt:(\[\[.*?\]\]),log:', blk)
        try: cmt = ' | '.join(c[2] for c in json.loads(cm.group(1))) if cm else ''
        except ValueError: cmt = ''
        yield {'k': f('key'), 'a': f('app'), 'st': f('status'), 'pub': f('publish'), 'm': f('module'), 't': f('title'), 'd': f('desc'), 'c': cmt, 'n': f('note')}


_CODE = None


def code():
    """{KEY: {'c': [(repo, hash, subject)], 'f': {repo:path: [added, deleted]}}} from every item repo found under REPOS_ROOT (one git log each)"""
    global _CODE
    if _CODE is not None: return _CODE
    _CODE = {}
    for repo, short in GIT.items():
        p = os.path.join(REPOS_ROOT, repo)
        if not os.path.isdir(os.path.join(p, '.git')): continue
        out = subprocess.run(['git', '-C', p, 'log', '--all', '--no-merges', '-i', '--grep=DEMO-[0-9]', '--numstat', '--format=@@%h%x09%s%x09%b%x1e'],
                             capture_output=True, text=True, encoding='utf-8', errors='replace').stdout
        seen = set()
        for blk in out.split('@@')[1:]:
            head, _, rest = blk.partition('\x1e')
            h, _, msg = head.partition('\t')
            subj = msg.split('\t')[0].strip()
            keys = sorted(set(k.upper() for k in re.findall(r'(?i)DEMO-\d+', msg)))
            files = []
            for ln in rest.strip().splitlines():
                a = ln.split('\t')
                if len(a) == 3 and not NOISE.search(a[2]): files.append((a[2], int(a[0]) if a[0].isdigit() else 0, int(a[1]) if a[1].isdigit() else 0))
            sig = (subj, tuple(files))
            if sig in seen: continue      # the same commit cherry-picked to another branch
            seen.add(sig)
            for k in keys:
                o = _CODE.setdefault(k, {'c': [], 'f': {}})
                o['c'].append((short, h, subj))
                for f, ad, de in files:
                    t = o['f'].setdefault(short + ':' + f, [0, 0]); t[0] += ad; t[1] += de
    return _CODE


def code_txt(k):
    """one line for the scorer: commit count per repo, the files (largest first, short path, +added/-deleted), the commit subjects"""
    o = code().get(k)
    if not o: return ''
    per = {}
    for r, _, _ in o['c']: per[r] = per.get(r, 0) + 1
    fs = sorted(o['f'].items(), key=lambda kv: -(kv[1][0] + kv[1][1]))
    short = lambda p: p.split(':', 1)[0] + ':' + '/'.join(p.split(':', 1)[1].split('/')[-2:])
    subj = list(dict.fromkeys(re.sub(r'(?i)^\s*DEMO-\d+\s*[-:]?\s*', '', s)[:90] for _, _, s in o['c']))
    return (f"{len(o['c'])} commit ({', '.join(f'{r} {n}' for r, n in per.items())}); {len(fs)} dosya: "
            + ', '.join(f'{short(p)} +{a}/-{d}' for p, (a, d) in fs[:14]) + (f' (+{len(fs) - 14} dosya daha)' if len(fs) > 14 else '')
            + ('; commitler: ' + ' | '.join(s for s in subj[:6] if s) if subj else ''))


def hsh(x):
    cs = ','.join(sorted(h for _, h, _ in code().get(x['k'], {'c': []})['c']))
    return hashlib.md5((x['t'] + '\n' + x['d'] + '\n' + cs).encode('utf-8')).hexdigest()[:10]


def load():
    try: txt = open(OUT, encoding='utf-8').read()
    except FileNotFoundError: return {}
    return {m.group(1): json.loads(m.group(2)) for m in re.finditer(r'^"(DEMO-\d+)":(\[.*\]),?$', txt, re.M)}


def save(z):
    kn = lambda k: int(re.sub(r'\D', '', k) or 0)
    body = ',\n'.join(f'"{k}":{json.dumps(z[k], ensure_ascii=False)}' for k in sorted(z, key=kn))
    open(OUT, 'w', encoding='utf-8', newline='\n').write(HEAD + 'const JIRA_ZOR={\n' + body + '\n};\n')


def cut(s, n):
    s = re.sub(r'\s+', ' ', s or '').strip()
    return s[:n] + '…' if len(s) > n else s


def cur_scope():
    """the current release scope, as written in jira_items.js (JIRA.scope)"""
    m = re.search(r"const JIRA=\{scope:'([^']*)'", open(ITEMS, encoding='utf-8-sig').read())
    return m.group(1) if m else ''


def stages(argv):
    """takes "--st UAT,PRELIVE,Done" out of argv: a todo list then holds only the items in these Jira stages (the server's end-of-day run,
    settings.json ClaudeStages). None = every stage"""
    if '--st' not in argv[:-1]: return None
    i = argv.index('--st'); st = {s.strip().lower() for s in argv[i + 1].split(',') if s.strip()}; del argv[i:i + 2]
    return st or None


def todo(scope=None, out=None, st=None):
    scope = cur_scope() if scope is None else scope
    z, L = load(), []
    for x in items():
        if x['st'] == 'Declined' or (scope and x['pub'] != scope) or (st and x['st'].lower() not in st): continue
        if x['k'] in z and z[x['k']][2] == hsh(x): continue
        n = '' if x['n'].startswith('Haritası henüz') else x['n']
        L.append(json.dumps({'k': x['k'], 'a': x['a'], 'm': x['m'], 't': cut(x['t'], 200), 'd': cut(x['d'], 450), 'c': cut(x['c'], 300), 'n': cut(n, 300),
                             'kod': code_txt(x['k'])}, ensure_ascii=False))
    if out: open(out, 'w', encoding='utf-8').write('\n'.join(L))
    else: print('\n'.join(L))
    print(f'{len(L)} madde puan bekliyor', file=sys.stderr)


def merge(path, force=False):
    z, H, new = load(), {x['k']: hsh(x) for x in items()}, json.load(open(path, encoding='utf-8'))
    bad = [k for k, v in new.items() if k not in H or not (isinstance(v, list) and v and v[0] in (1, 2, 3, 5, 8, 13))]
    # zorluk.md: a scored item is not scored again while it has not changed (same hash); --force writes over it
    kept = [] if force else [k for k in new if k not in bad and k in z and z[k][2] == H[k]]
    for k, v in new.items():
        if k not in bad and k not in kept: z[k] = [v[0], str(v[1] if len(v) > 1 else ''), H[k]]
    save(z)
    print(f'{len(new) - len(bad) - len(kept)} puan yazıldı, toplam {len(z)}' + (f'; atlanan: {", ".join(bad)}' if bad else '')
          + (f'; puanlı ve değişmediği için dokunulmayan: {", ".join(kept)} (üzerine yazmak için --force)' if kept else ''))


def main(argv):
    sys.stdout.reconfigure(encoding='utf-8'); sys.stderr.reconfigure(encoding='utf-8')
    if argv[:1] == ['merge'] and len(argv) > 1: merge(argv[1], '--force' in argv)
    elif argv[:1] == ['todo']: st = stages(argv); todo(*argv[1:3], st=st)
    else: print(__doc__)
