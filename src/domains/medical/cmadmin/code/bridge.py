"""CM Admin side of the "Dış bağlantılar" tab (codemap.py export_map -> data['BR']['ad']): rows(db, ctx) -> list of rows.

Row: [key, section, name, 'file:line', mode, chips[], db, provider, host]
  TABLE 'TABLE KLINIK_ADM.T_DHG_DRUG_LISTING' / 'TABLE KLINIK.FACILITIES'   W/R  the tables CM Admin's EF entities and SQL reach, spelled SCHEMA.TABLE
        as its EF mapping does (ToTable("T", "SCHEMA")); they are CM's own tables, so web/core/bridge.js fills the CM side from the CM graph
  PROC  'PROC KLINIK.PROC_DOCTOR_PERFORMANS_NEW'                       C    procedures it calls (BEGIN X(..); END;)
  SVC   'SVC <servis>'                                                 C    services outside DHG; names from domains/medical/cm/code/bridge.py EXTSVC (r[7] provider, r[8] host)
  JOB   none: CM Admin has no scheduled work (no hosted / background service, Hangfire, Quartz, timer; the HekimKarne queue table is
        processed inside the request, 30.10.2026)
chips: the CM Admin screens a code point is reached from (list page / dialog titles), else its API actions; at most 5.
Outbound addresses of CM Admin today are all DHG ones (Core Token.API, Elastic 10.x) and are not rows. Read only: the graph db and the
source files; no network, nothing written."""
import os, re
from collections import defaultdict, deque

AD_REPOS = ('CmWebAdminPresentation', 'WebApi')
SKIP = re.compile(r'(?i)[\\/](bin|obj|packages|node_modules|dist|\.git|\.vs|\.vscode|\.angular|\.claude|TestResults)[\\/]')
URLRE = re.compile(r'(?i)https?://([a-z0-9.\-]+)')


def extsvc(ctx):
    """domains/medical/cm/code/bridge.py's EXTSVC (host or suffix, provider, service name), so a service meets the same row in every application."""
    try:
        from domains.medical.cm.code.bridge import EXTSVC
        return list(EXTSVC)
    except Exception: return []


def rows(db, ctx):
    files = {i: (os.path.basename(r), r, p) for i, r, p in db.execute('SELECT id, repo, path FROM files')}
    if not any(b in AD_REPOS for b, _, _ in files.values()): return []
    kind = {i: (k, n, f or '', l or 0) for i, k, n, f, l in db.execute('SELECT id, kind, name, file, line FROM nodes')}
    up = defaultdict(list)
    for s, d, t in db.execute('SELECT src, dst, type FROM edges'):
        if s != d: up[d].append((s, t))
    ad = lambda i: kind[i][2].startswith(tuple(r + '/' for r in AD_REPOS))
    short = lambda n: re.sub(r'^[\w.]+:', '', n)
    # screen titles: the template's first heading (list page <h1> = menu title, dialog header), else the class name
    tpl, head = {}, {}
    for f, cls, ex in db.execute("SELECT f.path, d.name, d.extra FROM defs d JOIN files f ON f.id=d.fid WHERE d.kind='ng' AND d.proj=?", (AD_REPOS[0],)):
        tpl[cls] = ex.split('\x1f')[1] if '\x1f' in ex else ''
    for sk, sn, a, ln in db.execute("SELECT skind, sname, a, line FROM refs WHERE rtype='nghead' AND sproj=? ORDER BY line DESC", (AD_REPOS[0],)):
        if not re.search(r'[{}]', a): head[sn] = a
    title = lambda c: head.get(tpl.get(c)) or head.get(c) or c
    memo = {}
    def chips(i):
        """CM Admin screens a code point is reached from (Angular components, by title), else its API actions; at most 5."""
        if i is None: return []
        if i in memo: return memo[i]
        seen, q, scr, api = {i}, deque([i]), set(), set()
        while q and len(seen) < 800:
            x = q.popleft()
            k, n, _, _ = kind[x]
            if k == 'ng': scr.add(title(n)); continue
            if k == 'api': api.add(short(n))
            for s, t in up[x]:
                if s not in seen and t in ('calls', 'ajax') and ad(s): seen.add(s); q.append(s)
        memo[i] = r = (sorted(scr, key=lambda s: (s.endswith(('Ekleme / Düzenleme', 'Düzenleme', 'Ekleme')), s)) or sorted(api))[:5]
        return r
    section = lambda f: f.split('/')[1] if f.count('/') > 1 else f.split('/')[0]
    name = lambda i: 'CM Admin · ' + short(kind[i][1])            # the other apps' tabs show this on their right side
    out, seen = [], set()
    def add(r):
        k = (r[0], r[2], r[4])
        if k not in seen: seen.add(k); out.append(r)
    # --- 1. tables: EF entities (ToTable("T", "SCHEMA")), DbSet properties and raw SQL of the WebApi code
    ef = {}                                        # bare table -> SCHEMA.TABLE as the EF mapping spells it
    for ex, in db.execute("SELECT d.extra FROM defs d JOIN files f ON f.id=d.fid WHERE d.kind='adtable' AND f.repo LIKE '%WebApi'"):
        full = ex.split('|')[0]; ef.setdefault(full.split('.', 1)[1], full)
    tschema = dict(db.execute("SELECT name, proj FROM defs WHERE kind='table'"))
    byk = defaultdict(list)
    for s, d, t, f, ln in db.execute("SELECT src, dst, type, file, line FROM edges WHERE type IN ('reads','writes')"):
        if kind[d][0] != 'table' or not ad(s): continue
        n = kind[d][1]
        full = n if '.' in n else ef.get(n) or f'{tschema.get(n, "KLINIK")}.{n}'
        byk[f'TABLE {full}'].append((s, 'W' if t == 'writes' else 'R', f'{f}:{ln}'))
    for key in sorted(byk):
        us = sorted(byk[key], key=lambda x: (x[1] != 'W', kind[x[0]][1]))
        w = [x for x in us if x[1] == 'W'][:8]
        for s, mode, at in w + [x for x in us if x[1] == 'R'][:4]:
            add([key, section(at), name(s), at, mode, chips(s) or ['CM Admin kodu'], 0])
    # --- 2. procedures it calls: "BEGIN KLINIK.PROC_DOCTOR_PERFORMANS_NEW(..); END;"
    byname = {kind[i][1]: i for i in kind if ad(i)}
    for fid, sp, sc, sn, a, ln in db.execute("SELECT fid, sproj, scls, sname, a, line FROM refs WHERE rtype='adproc'"):
        if fid not in files: continue
        at = f'{files[fid][0]}/{files[fid][2]}:{ln}'
        i = byname.get(f'{sp}:{sc}.{sn}')
        add([f'PROC {a}', section(at), name(i) if i else f'CM Admin · {sc}.{sn}', at, 'C', chips(i) or ['CM Admin kodu'], 0])
    # --- 3. services outside DHG: an address in the code or settings whose host is on domains/medical/cm/code/bridge.py's list (none today)
    svc = extsvc(ctx)
    base = ctx['meta'](db, 'base') or ''
    meth = defaultdict(list)
    for i, (k, n, f, l) in kind.items():
        if ad(i) and k in ('api', 'util', 'dal', 'cs', 'ngsvc', 'ng'): meth[f].append((l, i))
    for v in meth.values(): v.sort()
    for repo in AD_REPOS:
        root = os.path.join(base, repo)
        for dp, dn, fs in os.walk(root):
            dn.sort(); fs.sort()   # same order on Windows and Linux
            if SKIP.search(dp + os.sep): dn[:] = []; continue
            for fn in fs:
                if not fn.endswith(('.cs', '.json', '.config', '.ts', '.html')) or fn in ('package.json', 'package-lock.json'): continue
                p = os.path.join(dp, fn)
                try: text = ctx['read_text'](p)
                except OSError: continue
                if 'http' not in text: continue
                rel = f'{repo}/' + os.path.relpath(p, root).replace('\\', '/')
                for m in URLRE.finditer(text):
                    host = m.group(1).lower().strip('.')
                    hit = next((s for s in svc if host == s[0] or host.endswith('.' + s[0])), None)
                    if not hit: continue
                    before = text[text.rfind('\n', 0, m.start()) + 1:m.start()]
                    if re.search(r'(//|^\s*\*|<!--)', before.replace('://', '')): continue          # a comment line
                    ln = text.count('\n', 0, m.start()) + 1
                    i = max((x for x in meth.get(rel, []) if x[0] <= ln), default=(0, None))[1]
                    add([f'SVC {hit[2]}', section(rel), name(i) if i else fn, f'{rel}:{ln}', 'C', chips(i) or (['ayar dosyası'] if fn.endswith('.json') else []), 0, hit[1], host])
    return out


def main(argv=None):                # quick look: python -I codemap.py bridge-ad
    import sqlite3, sys
    from core.config import DB_PATH, REPOS
    from core.db import meta
    from core.text import read_text
    r = rows(sqlite3.connect(DB_PATH), {'read_text': read_text, 'REPOS': REPOS, 'meta': meta})
    from collections import Counter
    sys.stdout.reconfigure(encoding='utf-8')
    print(len(r), Counter(x[0].split()[0] + ' ' + x[4] for x in r))
    for x in r: print(x)
