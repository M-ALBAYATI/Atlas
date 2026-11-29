"""An item's map from its commits, with no hand work: the commits that name the item's key in the watched repos, and what they changed
(screens, code, procedures, tables). The page shows it for an item that has no hand-made map (jira.js; a hand-made or Merkez map wins).

  python -I codemap.py jira-map            # -> shared/jira/data/jira_auto.js

How: one `git log --all --grep=DEMO-` per repo lists the commits; each new commit's diff is read once (`git show -U0`) and kept in a cache
beside the graph database, so a later run only reads the commits it has not seen. A changed .cs or PL/SQL file is parsed as it was in that
commit (the project's own parsers), so a changed line is tied to the method or procedure it sits in. Rows:
  screens  a changed view / js / Angular component ("yeni" / "değişti"): [name, state, path, above]; above = the views that load a script, or
           the views a view is placed in or opened from (the page names a screen with no title of its own by them)
  aff      the other screens that call a changed action, method or procedure: [name, path, above], the first MAX_AFF; affn is how many there are.
           A script that calls it is replaced by the views that load it (a tester opens a screen, not a script)
  commits  [repo, hash, date, author, subject, [[state, kind, what]]]: what the commit did (yeni / değişti / silindi; Ekran, Web, API, Utility,
           DAL, Kod, Model, Metin, Servis, Prosedür, Tablo)
  code     [layer, "Class: Method, Method"]: Web, API, Utility, DAL, Kod, Model, Resources, Servis
  procs    [SCHEMA.PACKAGE.PROC, "yeni" | "değişti", ""]; a procedure whose name constant the item added or changed in the DAL ("çağrılır")
  tables   a changed table / view file ("yeni" | "değişti"); the tables the changed procedures write ("yazılır") or read ("okunur")
JIRA_AUTO_T, in the same file: {view path: the title the view shows} (its popup / page heading, else ViewBag.Title), read from the file for
the views named above; the page uses it for a view the UI map does not reach (another role's screen).
A commit that touches very many files (a branch merge squashed into one commit) is listed but not mapped. A file that takes seconds to parse
(a few very large generated .cs files) is remembered and shown by its name only.
"""
import json, os, re, subprocess, sys, time

from core.config import AD_REPOS, DB_PATH, DOMAIN, REPOS, _D, web_file
from core.db import connect, meta
from core.parsers.csharp import parse_cs
from core.parsers.plsql import parse_sql
from core.parsers.razor_js import ui_text
from core.queries import screens_of
from core.text import read_text
from core.tools.jira_difficulty import items
from core.views.screen import Screen
from domains.medical.cmadmin.code.parse import ad_parse_cs

OUT = web_file('jira', 'data', 'jira_auto.js')
CACHE = os.path.join(os.path.dirname(DB_PATH), DOMAIN + '-jiramap.json')
VER = 2                                   # cache layout: a change here reads every commit again
LABELS = getattr(_D, 'REPO_LABELS', {})   # repo folder -> the short name the page shows on a commit
PROC_EXT, TABLE_EXT = ('.pkb', '.prc', '.fnc', '.trg'), ('.tbl', '.vw', '.mvw')
SPEC = ['--', ':(icase)*.cs', ':(icase)*.cshtml', ':(icase)*.js', ':(icase)*.ts', ':(icase)*.html', ':(icase)*.resx', ':(exclude,icase)*.min.js',
        *(f':(icase)*{e}' for e in PROC_EXT + TABLE_EXT)]
KINDS = {'web', 'api', 'util', 'dal', 'cs', 'proc', 'trigger', 'pconst'}
LAYER = {'web': 'Web', 'api': 'API', 'util': 'Utility', 'dal': 'DAL', 'cs': 'Kod'}
BIG, MAX_ROWS, MAX_UP, MAX_COMMITS, MAX_AFF, MAX_CH, MAX_HOST = 150, 25, 8, 30, 80, 14, 6
short = lambda f: re.sub(r'^.*?/(?=(?:Views|Scripts|src/app)/)', '', f.split('/', 1)[-1])      # a graph file without its repo and project folder
NO_KNOWN = (frozenset(), frozenset(), frozenset(), frozenset())


def git(repo, *a):
    r = subprocess.run(['git', '-C', repo, '-c', 'core.quotepath=off', *a], capture_output=True)
    return r.stdout.decode('utf-8', 'replace') if r.returncode == 0 else ''


def text_of(b):
    for enc in ('utf-8-sig', 'cp1254'):
        try: return b.decode(enc)
        except UnicodeDecodeError: pass
    return b.decode('utf-8', 'replace')


class Blobs:
    """file contents as of a commit, through one `git cat-file --batch` process per repo"""
    def __init__(self, repo): self.p = subprocess.Popen(['git', '-C', repo, 'cat-file', '--batch'], stdin=subprocess.PIPE, stdout=subprocess.PIPE)
    def get(self, h, path):
        self.p.stdin.write(f'{h}:{path}\n'.encode('utf-8')); self.p.stdin.flush()
        head = self.p.stdout.readline().split()
        if len(head) < 3 or head[1] != b'blob': return None
        data = self.p.stdout.read(int(head[2])); self.p.stdout.read(1)
        return data
    def close(self):
        self.p.stdin.close(); self.p.wait()


def parse_show(out):
    """`git show -U0 --format=%x01%H` of several commits -> {hash: [[status, path, [(first, last) changed lines of the new file]]]}"""
    res, cur, f = {}, None, None
    for l in out.split('\n'):
        if l.startswith('\x01'): cur, f = res.setdefault(l[1:].strip(), []), None
        elif cur is None: continue
        elif l.startswith('diff --git '):
            m = re.match(r'diff --git a/.* b/(.*)$', l)
            f = ['M', m.group(1) if m else '', []]; cur.append(f)
        elif f is None: continue
        elif l.startswith('new file mode'): f[0] = 'A'
        elif l.startswith('deleted file mode'): f[0] = 'D'
        elif l.startswith('rename to '): f[1] = l[10:]
        elif l.startswith('+++ b/') and not f[2]: f[1] = l[6:]
        elif l.startswith('@@ '):
            m = re.match(r'@@ -\d+(?:,\d+)? \+(\d+)(?:,(\d+))? @@', l)
            if m: f[2].append((int(m.group(1)), int(m.group(1)) + max(int(m.group(2) or 1), 1) - 1))
    return res


def defs_of(repo, rel, text):
    """[(line, kind, class, name)] of a .cs or PL/SQL file, in line order"""
    try: d = ((ad_parse_cs if repo in AD_REPOS else parse_cs)(rel, text) if rel.lower().endswith('.cs') else parse_sql(rel, text, NO_KNOWN))[0]
    except Exception: return []
    return sorted({(x[4], x[0], x[2], x[5] if x[0] == 'pconst' else x[3]) for x in d if x[0] in KINDS and x[4]})   # a name constant: the procedure it names


def changed(defs, hunks, new):
    """the definitions a commit's changed lines fall in: a definition runs up to the line before the next one"""
    if new: return [list(d[1:]) for d in defs]
    out = []
    for i, d in enumerate(defs):
        a, b = d[0], defs[i + 1][0] - 1 if i + 1 < len(defs) else 10 ** 9
        if any(s <= b and e >= a for s, e in hunks): out.append(list(d[1:]))
    return out


def read_commits(repo, name, hashes, slow):
    """{hash: [[status, path, [[kind, class, name]]]] | {'big': n}} for commits not in the cache yet"""
    out, blobs = {}, Blobs(repo)
    try:
        for i in range(0, len(hashes), 100):
            for h, files in parse_show(git(repo, 'show', '--no-color', '--no-ext-diff', '-U0', '-M', '--format=%x01%H', *hashes[i:i + 100], *SPEC)).items():
                if len(files) > BIG: out[h] = {'big': len(files)}; continue
                rows = []
                for st, path, hunks in files:
                    ds = []
                    if st != 'D' and path.lower().endswith(('.cs',) + PROC_EXT) and f'{name}/{path}' not in slow:
                        b, t0 = blobs.get(h, path), time.time()
                        if b is not None and len(b) < 4_000_000: ds = changed(defs_of(name, path, text_of(b)), hunks, st == 'A')
                        if time.time() - t0 > 3: slow.add(f'{name}/{path}')
                    rows.append([st, path, ds])
                out[h] = rows
            for h in hashes[i:i + 100]: out.setdefault(h, [])       # a commit with no file of interest
    finally: blobs.close()
    return out


def log_of(repo, keys):
    """[(hash, date, author, subject, {keys})] of the commits that name an item, newest first; a cherry-pick of a commit already seen
    (same author, author time and subject) is left out"""
    out, seen = [], set()
    for c in git(repo, 'log', '--all', '--no-merges', '-i', '--grep=DEMO-', '--since=24.months', '--format=%x01%H%x02%aI%x02%an%x02%s%x02%b').split('\x01')[1:]:
        h, ad, an, s, b = (c.split('\x02') + [''] * 5)[:5]
        ks = {k.upper() for k in re.findall(r'DEMO-\d+', s + ' ' + b, re.I)} & keys
        if not ks or (an, ad, s) in seen: continue
        seen.add((an, ad, s)); out.append((h.strip(), ad[:10], an, s.strip(), ks))
    return out


class Graph:
    """the graph's nodes by file and by name, read once (the nodes table has no index on file)"""
    def __init__(self, db):
        self.db, self.by_file, self.file_of, self.proc, self.hosts, self.seen, self.par = db, {}, {}, {}, {}, set(), None      # seen: the views the rows name
        for i, k, n, f in db.execute('SELECT id, kind, name, file FROM nodes'):
            if f: self.by_file.setdefault(f, []).append((i, k, n))
            self.file_of[(k, n)] = f
            if k == 'proc': self.proc[n.lower()] = (i, f)
        for js, v in db.execute("SELECT d.file, s.file FROM edges e JOIN nodes s ON s.id=e.src JOIN nodes d ON d.id=e.dst "
                                "WHERE e.type='includes' AND s.kind='view' AND d.kind='js'"):
            if js and v: self.hosts.setdefault(js, set()).add(v)
    def views(self, js):
        """the views that load a script; none when so many do that the script is common code"""
        h = self.hosts.get(js, ())
        return sorted(h) if 0 < len(h) <= MAX_HOST else []
    def above(self, v):
        """the views a view is placed in (partial) or opened from (a link or ajax call to the action that renders it; a script that opens it
        counts as the views that load it); none when so many do that it says nothing"""
        if self.par is None:
            self.par, rend = {}, {}
            for a, f in self.db.execute("SELECT e.src, d.file FROM edges e JOIN nodes d ON d.id=e.dst WHERE e.type='renders' AND d.kind='view'"):
                rend.setdefault(a, set()).add(f)
            for s, d, t, i in self.db.execute("SELECT s.file, d.file, e.type, e.dst FROM edges e JOIN nodes s ON s.id=e.src JOIN nodes d ON d.id=e.dst "
                                              "WHERE e.type IN ('partial','ajax','action') AND s.kind IN ('view','js')"):
                for f in ([d] if t == 'partial' else rend.get(i, ())):
                    if s and f and s != f: self.par.setdefault(f, set()).add(s)
        h = set()
        for s in self.par.get(v, ()): h.update(self.views(s) if s.endswith('.js') else [s])
        h.discard(v)
        return sorted(h) if 0 < len(h) <= MAX_HOST else []
    def node(self, file, kind, test): return next((i for i, k, n in self.by_file.get(file, ()) if k == kind and test(n)), None)


def rows_of(g, commits, up):
    """the item's map rows from its commits' facts: (screens, code, procs, tables)"""
    db, scr, code, procs, tabs, nodes, called = g.db, {}, {}, {}, {}, [], []
    for name, facts in commits:
        if isinstance(facts, dict): continue
        for st, path, ds in facts:
            if st == 'D': continue
            low, base, full = path.lower(), os.path.basename(path), f'{name}/{path}'
            new = 'yeni' if st == 'A' else 'değişti'
            if low.endswith(('.cshtml', '.js', '.component.ts', '.component.html')):
                nf = full[:-4] + 'ts' if low.endswith('.component.html') else full
                if st == 'A' or any(k in ('view', 'js', 'ng') for _, k, _ in g.by_file.get(nf, ())):
                    old = scr.get(nf)
                    scr[nf] = [re.sub(r'^_|\.component\.(ts|html)$|\.(cshtml|js)$', '', base), 'yeni' if new == 'yeni' or (old and old[1] == 'yeni') else new,
                               re.sub(r'^.*?/(?=(?:Views|Scripts|src/app)/)', '', path)]
                    ab = g.views(nf) if low.endswith('.js') else g.above(nf) if low.endswith('.cshtml') else []
                    if ab: scr[nf].append([short(v) for v in ab])
                    g.seen.update(ab + ([nf] if low.endswith('.cshtml') else []))
            elif low.endswith('.designer.cs'): continue
            elif low.endswith('.cs'):
                if not ds:
                    code.setdefault(('Model' if re.search(r'model|dto|entit', low) else 'Kod', base), set()); continue
                for kind, cls, n in ds:
                    if kind == 'pconst':
                        if n: called.append(n.upper())
                        continue
                    if n != cls: code.setdefault((LAYER.get(kind, 'Kod'), cls or base), set()).add(n)
                    else: code.setdefault((LAYER.get(kind, 'Kod'), cls or base), set())
                    r = g.node(full, kind, lambda x: x == n or x.endswith(f'{cls}.{n}' if cls else n))
                    if r: nodes.append(r)
            elif low.endswith('.resx'): code.setdefault(('Resources', re.sub(r'\.[a-z]{2}(-[a-z]{2})?\.resx$', '.resx', base, flags=re.I)), set())
            elif low.endswith('.ts') and not low.endswith(('.spec.ts', '.module.ts', '.d.ts')): code.setdefault(('Servis', base), set())
            elif low.endswith(PROC_EXT):
                p = base.split('.')
                schema = p[0].upper()
                if not ds and len(p) > 2: procs.setdefault(f'{schema}.{p[1].upper()}', new)
                for kind, cls, n in ds:
                    procs[f'{schema}.{n}'] = 'yeni' if new == 'yeni' else procs.get(f'{schema}.{n}', new)
                    r = g.node(full, kind, lambda x: x == n)
                    if r: nodes.append(r)
            elif low.endswith(TABLE_EXT) and base.count('.') >= 2:
                p = base.split('.')
                tabs[f'{p[0].upper()}.{p[1].upper()}'] = [new, '']
    nodes, tnodes = list(dict.fromkeys(nodes)), []
    for n in dict.fromkeys(called):                    # a procedure the item's DAL started to call (or renamed): shown, and its tables too
        r = g.proc.get(n.lower())
        full = (os.path.basename(r[1]).split('.')[0].upper() + '.' if r and r[1] else '') + n
        if not any(k == full or k.endswith('.' + n) for k in procs): procs[full] = 'çağrılır'
        if r: tnodes.append(r[0])
    # the tables the changed procedures touch (written ones first), unless the item changed so many that the list says nothing
    if 0 < len(procs) <= MAX_UP:
        seen = {t.split('.')[-1] for t in tabs}
        for typ, state in (('writes', 'yazılır'), ('reads', 'okunur')):
            for i in nodes + tnodes:
                for (t,) in db.execute("SELECT n.name FROM edges e JOIN nodes n ON n.id=e.dst WHERE e.src=? AND e.type=? AND n.kind='table'", (i, typ)):
                    if t.split('.')[-1] not in seen and len(tabs) < 12 and not t.upper().startswith('DUAL'): seen.add(t.split('.')[-1]); tabs[t] = [state, '']
    # the other screens that call a changed action / method / procedure
    hit = {}
    for i in nodes:
        if i not in up:
            h = screens_of(db, i)
            up[i] = [(k, n) for k in ('view', 'js', 'ng') for n in h.get(k, ())]
        for k, n in up[i]: hit[(k, n)] = 1
    aff = []
    for k, n in hit:
        f = g.file_of.get((k, n))
        if f: aff.extend((g.views(f) if k == 'js' else []) or [f])
    aff = sorted(set(aff) - set(scr))
    affected = []
    for f in aff[:MAX_AFF]:
        ab = g.above(f) if f.endswith('.cshtml') else []
        g.seen.update(ab + ([f] if f.endswith('.cshtml') else []))
        affected.append([re.sub(r'^_|\.component\.ts$|\.(cshtml|js)$', '', os.path.basename(f)), short(f)] + ([[short(v) for v in ab]] if ab else []))
    crow = lambda k, v: [k[0], k[1] + (': ' + ', '.join(sorted(v)[:6]) + (f' +{len(v) - 6}' if len(v) > 6 else '') if v else '')]
    return (list(scr.values())[:MAX_ROWS], [crow(k, v) for k, v in sorted(code.items())][:MAX_ROWS],
            [[k, v, ''] for k, v in sorted(procs.items())][:MAX_ROWS], [[k, *v] for k, v in tabs.items()][:MAX_ROWS], affected, len(aff))


TITLE_RE = re.compile(r'<(\w+)[^>]*\bclass\s*=\s*"[^"]*\b(?:modal-title\w*|page-title|caption-subject|panel-title)\b[^"]*"[^>]*>(.*?)</\1\s*>', re.I | re.S)


def view_titles(db, files):
    """{short path: the title the view shows}: its popup / page heading, else ViewBag.Title; resource keys are turned into their text"""
    base, sc, out = meta(db, 'base'), {}, {}
    for f in sorted(files):
        app = 'mm' if '/DepoPlus.Web/' in f else None
        if app not in sc: sc[app] = Screen(db, app)
        try: t = '\n'.join(read_text(os.path.join(base, f)).splitlines()[:400])
        except OSError: continue
        t, s = re.sub(r'(?is)<script\b.*?</script\s*>|<style\b.*?</style\s*>|@\*.*?\*@|<!--.*?-->', ' ', t), ''
        for m in TITLE_RE.finditer(t):
            s = sc[app].text(ui_text(m.group(2)))
            if len(s) >= 3 and '{R:' not in s and not re.search(r'[@(){}]', s): break
            s = ''
        if not s:
            m = re.search(r'ViewBag\.Title\s*=\s*(?:"([^"@]{3,})"|@?(?:\w+\.)*Resources\.(\w+))', t)
            s = ((m.group(1) or sc[app].res.get(m.group(2).lower(), '')) if m else '').strip()
        # not a title: an unresolved resource key, a file or class name left in ViewBag.Title, the scaffold's "View"
        if s and not re.fullmatch(r'[A-Z0-9_]{6,}|_\w+|View|_?(?:[A-Z][a-z0-9]+){2,}\w*', s): out.setdefault(short(f), s[:60])
    return out


def changes_of(facts):
    """what one commit did, for the line under it: [[state, kind, what]] (state yeni / değişti / silindi)"""
    if isinstance(facts, dict): return [['', '', f"{facts.get('big', 0)} dosya (toplu commit)"]]
    rows = {}
    for st, path, ds in facts:
        low, base = path.lower(), os.path.basename(path)
        state = {'A': 'yeni', 'D': 'silindi'}.get(st, 'değişti')
        add = lambda kind, what: rows.setdefault((state, kind), []).append(what)
        if low.endswith(('.cshtml', '.js', '.component.ts', '.component.html')): add('Ekran', base)
        elif low.endswith('.designer.cs'): continue
        elif low.endswith('.cs'):
            real = [d for d in ds if d[0] != 'pconst']
            if not real:
                if not ds: add('Model' if re.search(r'model|dto|entit', low) else 'Kod', base[:-3])
                continue
            by = {}
            for kind, cls, n in real: by.setdefault((LAYER.get(kind, 'Kod'), cls or base[:-3]), []).append(n)
            for (layer, cls), ns in by.items():
                ns = [n for n in dict.fromkeys(ns) if n != cls]
                add(layer, cls + (': ' + ', '.join(ns[:5]) + (f' +{len(ns) - 5}' if len(ns) > 5 else '') if ns else ''))
        elif low.endswith('.resx'): add('Metin', re.sub(r'(\.[a-z]{2}(-[a-z]{2})?)?\.resx$', '', base, flags=re.I))
        elif low.endswith('.ts') and not low.endswith(('.spec.ts', '.module.ts', '.d.ts')): add('Servis', base[:-3])
        elif low.endswith(PROC_EXT):
            p = base.split('.')
            for n in ([d[2] for d in ds] or p[1:2]): add('Prosedür', f'{p[0].upper()}.{n.upper()}')
        elif low.endswith(TABLE_EXT) and base.count('.') >= 2: add('Tablo', '.'.join(base.split('.')[:2]).upper())
    order = ['Ekran', 'Web', 'API', 'Servis', 'Utility', 'DAL', 'Kod', 'Model', 'Metin', 'Prosedür', 'Tablo']
    out = [[s, k, ', '.join(dict.fromkeys(v))] for (s, k), v in sorted(rows.items(), key=lambda r: (order.index(r[0][1]), r[0][0]))]
    return out[:MAX_CH] + ([['', '', f'+{len(out) - MAX_CH} değişiklik']] if len(out) > MAX_CH else [])


def main(argv):
    if hasattr(sys.stdout, 'reconfigure'): sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    keys = {x['k'] for x in items() if x['k']}
    try: cache = json.load(open(CACHE, encoding='utf-8'))
    except (OSError, ValueError): cache = {}
    if cache.get('ver') != VER: cache = {'ver': VER}
    slow = set(cache.get('slow', []))
    def save():
        cache['slow'] = sorted(slow); os.makedirs(os.path.dirname(CACHE), exist_ok=True)
        json.dump(cache, open(CACHE, 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
    per, fresh = {}, 0                                   # key -> [(date, label, hash, author, subject, repo name)]
    for repo in REPOS:
        name = os.path.basename(os.path.normpath(repo))
        if not os.path.isdir(os.path.join(repo, '.git')): continue
        log = log_of(repo, keys)
        new = [h for h, *_ in log if f'{name}:{h}' not in cache]
        if new:
            for i in range(0, len(new), 200):            # saved as it goes: a run that is stopped keeps what it read
                for h, facts in read_commits(repo, name, new[i:i + 200], slow).items(): cache[f'{name}:{h}'] = facts
                save()
            fresh += len(new)
        for h, d, an, s, ks in log:
            for k in ks: per.setdefault(k, []).append((d, LABELS.get(name, name), h, an, s, name))
    g, up, out = Graph(connect()), {}, {}
    for k in sorted(per, key=lambda x: int(x.split('-')[1])):
        cs = sorted(per[k], reverse=True)
        s, c, p, t, aff, affn = rows_of(g, [(n, cache.get(f'{n}:{h}', [])) for _, _, h, _, _, n in cs], up)
        out[k] = {'commits': [[lb, h[:9], d, an, sj[:160], changes_of(cache.get(f'{n}:{h}', []))] for d, lb, h, an, sj, n in cs[:MAX_COMMITS]],
                  'screens': s, 'code': c, 'procs': p, 'tables': t, 'aff': aff, 'affn': affn}
    txt = ('// An item\'s map from its commits (core/tools/jira_map.py): commits [repo, hash, date, author, subject, [[state, kind, what]]], screens\n'
           '// [name, state, path, above], code [layer, what], procs / tables [name, state, note], aff [name, path, above] (other screens that call the changed code;\n'
           '// affn = how many; above = the views that load the script, place the view or open it). The map is used for an item with no hand-made map. Generated; not edited by hand.\n'
           'const JIRA_AUTO={\n' + ',\n'.join(f'{json.dumps(k)}:{json.dumps(v, ensure_ascii=False, separators=(",", ":"))}' for k, v in out.items()) + '\n};\n'
           '// the title a view shows (popup / page heading), for a view the UI map has no name for\n'
           'const JIRA_AUTO_T=' + json.dumps(view_titles(g.db, g.seen), ensure_ascii=False, separators=(',', ':')) + ';\n')
    try: old = open(OUT, encoding='utf-8').read()
    except OSError: old = ''
    if txt != old: open(OUT, 'w', encoding='utf-8', newline='\n').write(txt)
    print(f'jira-map: {len(out)} maddenin commit\'i bulundu ({sum(len(v["commits"]) for v in out.values())} commit, {fresh} yeni okundu)'
          f'{"" if txt != old else "; değişiklik yok"}')
