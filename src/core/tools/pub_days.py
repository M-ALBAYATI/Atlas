"""Publish days for the Jira > Yönetim summary: per day, what went to live in CM, from the same source as the Publish tab's view days
(CM master_2.0, first parent, the local clone's origin/master_2.0): the Razor views (.cshtml) changed that day and the Jira keys named in
those commits. DevOps releases (PUB in jira_pub.js) mark the days a project was released; both together are the publish days in the page.

  python -I codemap.py pub-days [since=2026-01-01]   ->  shared/jira/data/jira_pubdays.js  JIRA_PD = {"2026-10-19": {v: [views], k: [keys], c: commits}}
"""
import datetime, json, os, re, sqlite3, subprocess, sys

from core.config import DB_PATH, REPOS_ROOT, web_file
from core.tools.jira import mask

OUT = web_file('jira', 'data', 'jira_pubdays.js')
TR_ENV = {**os.environ, 'TZ': 'TRT-3'}     # git prints commit times in Turkish time (UTC+3 all year) with --date=format-local, on any machine


def day6(dh):
    """'2026-11-04 03' (or '2026-11-04 03:20') -> the day it counts for: before 06:00 it is the previous day's work (a night publish / view is not a day of its own)"""
    d, _, h = dh.partition(' ')
    if h and int(h[:2]) < 6: d = (datetime.date.fromisoformat(d) - datetime.timedelta(days=1)).isoformat()
    return d


def main(argv):
    if hasattr(sys.stdout, 'reconfigure'): sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    since = argv[0] if argv else '2026-01-01'
    miss = missing()
    if miss: print('Publish günleri okunmadı, dosya değişmedi; şu dallar bu kopyada yok: ' + ', '.join(miss)); return 1
    repo = os.path.join(REPOS_ROOT, 'CM')
    git = lambda *a: subprocess.run(['git', '-C', repo, *a], env=TR_ENV, capture_output=True, text=True, encoding='utf-8', errors='replace').stdout
    out = git('log', 'origin/master_2.0', '--first-parent', '-m', '--since=' + since, '--date=format-local:%Y-%m-%d %H:%M', '--format=@@%H%x09%P%x09%cd%x09%cn%x09%s%x09%s %b', '--name-only')
    D = {}
    for blk in out.split('@@')[1:]:
        head, _, files = blk.partition('\n')
        h, par, day, who, subj, msg = (head.split('\t', 5) + ['', '', '', '', '', ''])[:6]     # who: the committer, who put it on the branch
        when, day = day, day6(day)
        mrg = len(par.split()) > 1
        if mrg: msg += ' ' + git('log', '--format=%s %b', f'{h}^1..{h}')     # a merge: the keys are in the commits it brought in
        o = D.setdefault(day, {'v': set(), 'k': set(), 'c': 0, 'u': set(), 'm': [], 't': []})
        o['c'] += 1; o['u'].add(who); o['t'].append(when)
        ks = [k.upper() for k in re.findall(r'DEMO-\d+', msg, re.I)]
        o['k'].update(ks)
        if not ks:     # no item named: the commit's own title says what it was (a merge: the titles of the commits it brought in); masked as Jira text is
            for s in (git('log', '--no-merges', '--format=%s', f'{h}^1..{h}').splitlines()[:5] if mrg else [subj]):
                s = mask(s.strip())
                if s and s not in o['m'] and len(o['m']) < 20: o['m'].append(s)
        o['v'].update(f.strip() for f in files.splitlines() if f.strip().lower().endswith('.cshtml'))
    J = {d: {'v': sorted(re.sub(r'^.*?(?=Views/)', '', f) for f in o['v']),     # Views/... as the map knows them (screen titles in the page)
           'k': sorted(o['k']), 'c': o['c'], 'u': sorted(o['u']), **({'m': o['m']} if o['m'] else {}),
           **({'t': [min(o['t'])[11:], max(o['t'])[11:]]} if o['t'] else {})} for d, o in sorted(D.items())}     # t: the first and the last commit of the day, HH:MM
    # a partial has no screen title of its own: the views that place it (Html.Partial, up to 4 levels), so the page names the screen it is part of
    P = {}
    if os.path.exists(DB_PATH):
        db = sqlite3.connect(DB_PATH)
        ids = {n: i for i, n in db.execute("SELECT id, name FROM nodes WHERE kind='view'")}
        name = {i: n for n, i in ids.items()}
        up = {}
        for a, b in db.execute("SELECT src, dst FROM edges WHERE type='partial'"): up.setdefault(b, set()).add(a)
        for v in {v for o in J.values() for v in o['v']}:
            if v not in ids or ids[v] not in up: continue
            seen, fr = set(), {ids[v]}
            for _ in range(4):
                fr = {u for x in fr for u in up.get(x, ())} - seen
                seen |= fr
            P[v] = sorted(name[x] for x in seen if x in name)
    A = apps(since)
    open(OUT, 'w', encoding='utf-8', newline='\n').write(
        '// CM master_2.0 days (core/tools/pub_days.py, first parent, commit date (before 06:00 counts for the day before), since ' + since + '): v views (.cshtml, from Views/) changed, k Jira keys in the commits, c commits, u committers (git user names), m titles of the commits that name no item, t first and last commit time (Turkish time)\n'
        'const JIRA_PD=' + json.dumps(J, ensure_ascii=False, separators=(',', ':')) + ';\n'
        '// partial view -> the views that place it (code graph, Html.Partial, up to 4 levels)\n'
        'const JIRA_PDP=' + json.dumps(P, ensure_ascii=False, separators=(',', ':')) + ';\n'
        '// MM, E-Nabız, CM Admin days (APPS below): d[day] = {k keys, c commits, f screen files changed: f[item key or ''] = {screen file: the files that hold it (code graph)}}\n'
        'const JIRA_PDA=' + json.dumps(A, ensure_ascii=False, separators=(',', ':')) + ';\n')
    print(f'{len(J)} gün, {sum(len(o["v"]) for o in J.values())} view, {sum(len(o["k"]) for o in J.values())} madde: {OUT}')
    for a, d in A.items(): print(f'  {a}: {len(d)} gün, {sum(len(o["f"]) for o in d.values())} ekran dosyası, {sum(len(o["k"]) for o in d.values())} madde')


# the other projects' repos: (repo, branch, files count as screens). The screen side is the web / Angular repo; a backend repo only adds item
# keys (its commits change services, not screens). MM backend services are published from per-service branches, so only its keys are read.
APPS = {'mm': [('DEMO.MM.CP.2.0.WEB', 'origin/master_core', True), ('DEMO.MM.CP.2.0', 'origin/development_core', False)],
        'en': [('ENabizFrontend', 'origin/master', True), ('ENabizV3', 'origin/master', False)],
        'ad': [('CmWebAdminPresentation', 'origin/master', True), ('WebApi', 'origin/master', False)]}
SCREEN_EXT = ('.cshtml', '.js', '.ts', '.html')


def missing():
    """the branches the days are read from that a repo here does not have (a single-branch copy, as on the server): git log would return
    nothing for it and the file would lose that project's days, so nothing is written then"""
    R = [('CM', 'origin/master_2.0')] + [(r, ref) for L in APPS.values() for r, ref, _ in L]
    has = lambda p, ref: subprocess.run(['git', '-C', p, 'rev-parse', '--verify', '--quiet', ref], capture_output=True, text=True).stdout.strip()
    return [f'{r} {ref}' for r, ref in R if os.path.isdir(os.path.join(REPOS_ROOT, r)) and not has(os.path.join(REPOS_ROOT, r), ref)]


def is_screen(f):
    """a changed file that can be a screen (or a part of one)"""
    return f.lower().endswith(SCREEN_EXT) and '/assets/' not in f and not f.endswith(('.spec.ts', '.module.ts', '-routing.module.ts'))


def screen_holders():
    """-> holders('<repo>/<file>') = the views / components that hold that screen file, itself first (code graph: partial / includes, up to 4
    levels; the page titles the first one the UI map knows), None for a file the graph does not know. Without a graph: None"""
    if not os.path.exists(DB_PATH): return None
    db = sqlite3.connect(DB_PATH)
    node = {f: (i, k, n) for i, k, n, f in db.execute("SELECT id, kind, name, file FROM nodes WHERE kind IN ('view','js','ng')")}
    key = {i: (n if k == 'view' else f) for f, (i, k, n) in node.items()}      # how the UI map names it: a view by name, a component by file
    up = {}
    for a, b in db.execute("SELECT src, dst FROM edges WHERE type IN ('partial','includes')"): up.setdefault(b, set()).add(a)
    def holders(f):
        f = re.sub(r'\.component\.(html|scss|css|spec\.ts)$', '.component.ts', f)     # a component's template -> the component
        if f not in node: return None
        i = node[f][0]; seen, fr, L = {i}, {i}, [key[i]]
        for _ in range(4):
            fr = {u for x in fr for u in up.get(x, ())} - seen
            seen |= fr; L += sorted(key[x] for x in fr if x in key)
        return L[:40]
    return holders


def apps(since):
    """per project, per commit day: item keys and the screen files changed, each file with the views / components that hold it (the page
    takes the first one the UI map titles)"""
    holders = screen_holders()
    if not holders: return {}
    out = {}
    for app, repos in APPS.items():
        D = {}
        for repo, ref, scr in repos:
            path = os.path.join(REPOS_ROOT, repo)
            if not os.path.isdir(path): continue
            git = lambda *a: subprocess.run(['git', '-C', path, *a], env=TR_ENV, capture_output=True, text=True, encoding='utf-8', errors='replace').stdout
            log = git('log', ref, '--first-parent', '-m', '--since=' + since, '--date=format-local:%Y-%m-%d %H:%M', '--format=@@%H%x09%P%x09%cd%x09%cn%x09%s %b', '--name-only')
            for blk in log.split('@@')[1:]:
                head, _, files = blk.partition('\n')
                h, par, day, who, msg = (head.split('\t', 4) + ['', '', '', '', ''])[:5]     # who: the committer, who put it on the branch
                day = day6(day)
                if len(par.split()) > 1: msg += ' ' + git('log', '--format=%s %b', f'{h}^1..{h}')
                o = D.setdefault(day, {'k': set(), 'c': 0, 'f': {}, 'kf': {}, 'u': set()})
                o['c'] += 1; o['u'].add(who)
                o['k'].update(k.upper() for k in re.findall(r'DEMO-\d+', msg, re.I))
                if not scr: continue
                for f in files.splitlines():
                    f = f.strip()
                    if not is_screen(f): continue
                    L = holders(f'{repo}/{f}')
                    if not L: continue
                    ks = sorted({k.upper() for k in re.findall(r'DEMO-\d+', msg, re.I)})
                    for k in ks or ['']: o['kf'].setdefault(k, {})[L[0]] = L     # per item key; '' = commits naming no item (refactors)
        out[app] = {d: {'k': sorted(o['k']), 'c': o['c'], 'f': o['kf'], 'u': sorted(o['u'])} for d, o in sorted(D.items())}
    return out
