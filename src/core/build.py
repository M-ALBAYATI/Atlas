"""Build: list each repo's files, parse the changed ones (in parallel), store their facts and resolve them into nodes / edges."""
import os, re, subprocess, time, zlib
from concurrent.futures import ProcessPoolExecutor

from core.config import CODE_EXT, DB_EXT, DB_PATH, MAX_JS, MM_REPOS, PARSER_VERSION, SKIP_RE
from core.db import connect, meta
from core.parse import parse_file
from core.resolve import resolve
from core.text import MM_SKIP


def list_files(repo):
    try:
        # tracked + untracked-but-not-ignored files (new files count before they are committed); read-only git call
        out = subprocess.run(['git', '-c', 'core.fsmonitor=false', '-C', repo, 'ls-files', '-z', '--cached', '--others',
                              '--exclude-standard'], capture_output=True, check=True).stdout.decode('utf-8')
        files = sorted(set(f for f in out.split('\0') if f))
    except Exception:
        files = [os.path.relpath(os.path.join(d, f), repo).replace('\\', '/') for d, _, fs in os.walk(repo) for f in fs]
    mmr = os.path.basename(os.path.normpath(repo)) in MM_REPOS
    if mmr:          # MM web lists one controller under two spellings (demo.mm.web/..)
        low = {}
        for f in files: low.setdefault(f.lower(), f)
        files = sorted(low.values())
    res = []
    ng = os.path.isfile(os.path.join(repo, 'angular.json'))     # Angular front end (E-Nabız): only its src/app .ts / .html
    for f in files:
        ext = os.path.splitext(f)[1].lower()
        if mmr:          # MM: C# / Razor / JS and the DDL / package scripts (.sql) kept beside the code
            if (ext in CODE_EXT or ext == '.sql') and not SKIP_RE.search(f) and not MM_SKIP.search(f): res.append(f)
        elif ng:
            if ext in ('.ts', '.html') and f.startswith('src/app/') and not f.endswith('.spec.ts') and not SKIP_RE.search(f): res.append(f)
        elif ext in DB_EXT or (ext in CODE_EXT and not SKIP_RE.search(f)): res.append(f)
    return res

def build(repos, full=False, quiet=False):
    t0 = time.time()
    db = connect()
    if meta(db, 'parser') != PARSER_VERSION: full = True
    if full: db.executescript('DELETE FROM files; DELETE FROM defs; DELETE FROM refs;')
    jobs_all = {}
    for repo in repos:
        repo = os.path.abspath(repo)
        for rel in list_files(repo): jobs_all[(repo, rel)] = None
    # names known from DB file names (needed while parsing PL/SQL bodies)
    pk, sa, tb, sc = set(), set(), set(), set()
    for (_, rel) in jobs_all:
        p = os.path.basename(rel).split('.')
        if len(p) < 3: continue
        e = p[-1].lower()
        if '.' + e in DB_EXT: sc.add(p[0].upper())
        if e == 'pkb': pk.add(p[1].upper())
        elif e in ('prc', 'fnc'): sa.add(p[1].upper())
        elif e in ('tbl', 'vw', 'mvw'): tb.add(p[1].upper())
    known = (frozenset(pk), frozenset(sa), frozenset(tb), frozenset(sc))
    ksig = str(zlib.crc32('|'.join(sorted(pk) + ['#'] + sorted(sa) + ['#'] + sorted(tb)).encode()))
    force_sql = meta(db, 'known_sig') != ksig
    cur = {(r, p): (i, mt, sz) for i, r, p, mt, sz in db.execute('SELECT id, repo, path, mtime, size FROM files')}
    todo, gone = [], [v[0] for k, v in cur.items() if k not in jobs_all]
    for (repo, rel) in jobs_all:
        full_path = os.path.join(repo, rel)
        try: st = os.stat(full_path)
        except OSError: continue
        old = cur.get((repo, rel))
        sqlf = os.path.splitext(rel)[1].lower() in DB_EXT
        if os.path.splitext(rel)[1].lower() == '.js' and st.st_size > MAX_JS:   # too big (bundles): drop if it grew past the limit
            if old: gone.append(old[0])
        elif not old or old[1] != st.st_mtime or old[2] != st.st_size or (sqlf and force_sql):
            todo.append((repo, rel, st.st_mtime, st.st_size, old[0] if old else None))
    for fid in gone + [t[4] for t in todo if t[4]]:
        db.execute('DELETE FROM defs WHERE fid=?', (fid,)); db.execute('DELETE FROM refs WHERE fid=?', (fid,))
    for fid in gone: db.execute('DELETE FROM files WHERE id=?', (fid,))
    jobs = [(repo, rel, known) for repo, rel, *_ in todo]
    if len(jobs) > 300:
        with ProcessPoolExecutor(max_workers=max(2, (os.cpu_count() or 4) - 1)) as ex:
            results = list(ex.map(parse_file, jobs, chunksize=40))
    else: results = [parse_file(j) for j in jobs]
    for (repo, rel, mt, sz, fid), (_, (defs, refs)) in zip(todo, results):
        if fid is None: fid = db.execute('INSERT INTO files(repo,path,mtime,size) VALUES(?,?,?,?)', (repo, rel, mt, sz)).lastrowid
        else: db.execute('UPDATE files SET mtime=?, size=? WHERE id=?', (mt, sz, fid))
        db.executemany('INSERT INTO defs VALUES(?,?,?,?,?,?,?)', [(fid,) + tuple(d) for d in defs])
        db.executemany('INSERT INTO refs VALUES(?,?,?,?,?,?,?,?,?,?)', [(fid,) + tuple(r) for r in refs])
    t1 = time.time()
    load_resx(db, repos)
    st = resolve(db)
    meta(db, 'parser', PARSER_VERSION); meta(db, 'known_sig', ksig)
    meta(db, 'repos', ';'.join(os.path.abspath(r) for r in repos))
    meta(db, 'built', time.strftime('%Y-%m-%d %H:%M:%S'))
    st['build'] = f'{len(jobs_all)} files, {len(todo)} parsed, {len(gone)} removed; parse {t1 - t0:.1f}s, resolve {time.time() - t1:.1f}s'
    for k, v in st.items(): meta(db, 'stat_' + k, v)
    db.commit()
    if not quiet: print_stats(db)

RESX = 'AtlasPlus.Localization/Properties/Resources.resx'    # default (Turkish) UI texts
def load_resx(db, repos):
    """UI texts for the screen map: resource key -> Turkish text (only re-read when the .resx changes)."""
    import xml.etree.ElementTree as ET
    db.execute('CREATE TABLE IF NOT EXISTS res(k TEXT PRIMARY KEY, v TEXT)')
    for repo in repos:
        p = os.path.join(os.path.abspath(repo), RESX)
        if not os.path.isfile(p): continue
        sig = f'{os.path.getmtime(p)}:{os.path.getsize(p)}'
        if meta(db, 'res_sig') == sig: return
        rows = [(d.get('name').lower(), re.sub(r'\s+', ' ', d.findtext('value') or '').strip()[:200])
                for d in ET.parse(p).getroot().iter('data') if d.get('name') and d.get('type') is None]
        db.execute('DELETE FROM res'); db.executemany('INSERT OR REPLACE INTO res VALUES(?,?)', rows)
        meta(db, 'res_sig', sig); return

def print_stats(db):
    print(f'db: {DB_PATH}   built: {meta(db, "built")}   paths relative to: {meta(db, "base")}')
    print('build: ' + (meta(db, 'stat_build') or '-'))
    print('nodes: ' + ', '.join(f'{k}={n}' for k, n in db.execute('SELECT kind, count(*) FROM nodes GROUP BY kind ORDER BY 2 DESC')))
    print('edges: ' + ', '.join(f'{t}={n}({x} exact)' for t, n, x in
                                db.execute('SELECT type, count(*), sum(exact) FROM edges GROUP BY type ORDER BY 2 DESC')))
    g = lambda k: int(meta(db, 'stat_' + k) or 0)
    pct = lambda a, b: f'{100 * a / b:.1f}%' if b else '-'
    print(f'DAL Execute*(proc) calls: {g("exec_total")}, name resolved {g("exec_named")} ({pct(g("exec_named"), g("exec_total"))}), '
          f'found in DB repo {g("exec_in_db")} ({pct(g("exec_in_db"), g("exec_total"))})')
    print(f'Web->API helper calls: {g("api_total")}, resolved to API action {g("api_ok")} ({pct(g("api_ok"), g("api_total"))})')
    print(f'JS/Razor urls to known controllers: {g("url_total")}, action found {g("url_ok")} ({pct(g("url_ok"), g("url_total"))}); '
          f'View() calls: {g("view_total")}, view file found {g("view_ok")} ({pct(g("view_ok"), g("view_total"))})')
    if g('mm_api_total'):
        print(f'MM: web -> API route calls {g("mm_api_total")}, API action found {g("mm_api_ok")} ({pct(g("mm_api_ok"), g("mm_api_total"))}), outside MM {g("mm_api_extern")}; '
              f'EF DbSet/entity uses {g("mm_ef_total")}, table found {g("mm_ef_ok")} ({pct(g("mm_ef_ok"), g("mm_ef_total"))}); SQL tables {g("mm_sql_tab")} with schema, '
              f'{g("mm_sql_bare")} without ({g("mm_sql_bare_ok")} matched); proc calls {g("mm_proc")}')
    if g('ad_api_total'):
        print(f'CM Admin: Angular -> API calls {g("ad_api_total")}, API action found {g("ad_api_ok")} ({pct(g("ad_api_ok"), g("ad_api_total"))}); '
              f'EF entity / DbSet uses {g("ad_ef_total")}, table found {g("ad_ef_ok")} ({pct(g("ad_ef_ok"), g("ad_ef_total"))}); SQL tables {g("ad_sql")}; proc calls {g("ad_proc")}')
    err = db.execute("SELECT count(*) FROM defs WHERE kind='error'").fetchone()[0]
    if err: print(f'files that failed to parse: {err}')
