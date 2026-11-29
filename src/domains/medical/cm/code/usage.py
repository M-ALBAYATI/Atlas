"""CM usage: the data of the CM "En çok kullanılan ekranlar" tab (domains/medical/cm/web/data/cm_usage.js).

python codemap.py cm-usage fetch [--env uat|preprod]   reads, through Merkez (read-only, aggregates only: counts and durations, no row data):
                                                       KLINIK.T_CALL_LOG per procedure (calls, avg / p95 / max ms, days), KLINIK.T_LOGS
                                                       errors per procedure (last 90 days) and the row counts of the big CM tables
                                                       into data/cm_usage_<env>.json.
python codemap.py cm-usage build [--env uat|preprod]  writes web/data/cm_usage.js from that snapshot and the graph: the size of every
                                                       view / JS file and the ajax calls made inside a loop (N+1 like).
python codemap.py cm-usage sql                         prints the same aggregate SQL for production (run it there by hand / canli_sql_hazirla).
The per-screen join (procedure -> action -> screen), the static weight and the priority are computed in the page (cm.js)."""
import json, os, re, sqlite3, sys, time

from core.config import data_file, web_file, DB_PATH, REPOS_ROOT

OUT = web_file('cm', 'data', 'cm_usage.js')
SNAP = lambda env: data_file('cm', f'cm_usage_{env}.json')

SQL_CALL = """select upper(procedure_name) p, count(*) n, round(avg(duration)) av, round(percentile_cont(0.95) within group (order by duration)) p95,
 max(duration) mx, count(distinct trunc(create_date)) d from klinik.t_call_log where procedure_name is not null group by upper(procedure_name)"""
SQL_SPAN = "select count(*) n, to_char(min(create_date),'YYYY-MM-DD') a, to_char(max(create_date),'YYYY-MM-DD') b, count(distinct trunc(create_date)) d from klinik.t_call_log"
SQL_ERR = """select page_id p, count(*) n from klinik.t_logs where creation_date > sysdate - 90 and page_id like 'Execute%StoredProcedure%' group by page_id"""
SQL_BIG = """select table_name t, num_rows n from all_tables where owner in ('KLINIK','KLINIK_ADM','KLINIK_AMH') and num_rows >= 1000000"""


def _pages(k, q, order):
    out, off = [], 0
    while True:
        r = k.sql(f'select * from (select x.*, row_number() over(order by {order}) rn__ from ({q}) x) where rn__ > {off} and rn__ <= {off + 500}')
        out += [row[:-1] for row in r]; off += 500
        if len(r) < 500: return out


def fetch(env):
    from core.tools.merkez import Merkez
    k, t0 = Merkez(env), time.time()
    n = lambda x: int(float(x)) if x not in ('', None) else 0
    sp = k.sql(SQL_SPAN)[0]
    P = {r[0]: [n(r[1]), n(r[2]), n(r[3]), n(r[4]), n(r[5])] for r in _pages(k, SQL_CALL, 'p')}
    E = {}
    for p, c in _pages(k, SQL_ERR, 'p'):
        m = re.sub(r'^Execute\w*?StoredProcedure', '', p).upper()
        E[m] = E.get(m, 0) + n(c)
    B = {t: n(c) for t, c in _pages(k, SQL_BIG, 't')}
    snap = {'env': env, 'date': time.strftime('%Y-%m-%d'), 'span': {'n': n(sp[0]), 'from': sp[1], 'to': sp[2], 'days': n(sp[3])}, 'P': P, 'E': E, 'B': B}
    os.makedirs(os.path.dirname(SNAP(env)), exist_ok=True)
    with open(SNAP(env), 'w', encoding='utf-8', newline='\n') as f: json.dump(snap, f, ensure_ascii=False, indent=0)
    print(f'{env}: {len(P)} prosedür, {sp[0]} çağrı ({sp[1]} – {sp[2]}), {len(E)} hatalı prosedür, {len(B)} büyük tablo; {time.time() - t0:.0f} sn')
    return 0


LOOP = re.compile(r'\bfor\s*\(|\.each\s*\(|\.forEach\s*\(|\.map\s*\(|\bwhile\s*\(')
def in_loop(lines, i):
    """is line i (0-based) inside a loop body opened at most 12 lines above (brace depth from the loop line still open)"""
    for j in range(i, max(-1, i - 13), -1):
        if LOOP.search(lines[j]):
            seg = ''.join(lines[j:i])
            seg = seg[LOOP.search(seg).end():] if LOOP.search(seg) else seg
            if seg.count('{') > seg.count('}'): return True
            return False
    return False


def build(env):
    snap = json.load(open(SNAP(env), encoding='utf-8')) if os.path.exists(SNAP(env)) else None
    db = sqlite3.connect(DB_PATH)
    F = {}
    for name, f in db.execute("SELECT name, file FROM nodes WHERE kind IN ('view','js')"):
        p = os.path.join(REPOS_ROOT, f or '')
        if f and os.path.isfile(p): F[name] = round(os.path.getsize(p) / 1024)
    kind = {i: (k, n, f) for i, k, n, f in db.execute('SELECT id, kind, name, file FROM nodes')}
    L, cache = set(), {}
    for s, d, f, ln in db.execute("SELECT src, dst, file, line FROM edges WHERE type='ajax'"):
        if not f or not ln or kind[d][0] != 'web': continue
        if f not in cache:
            try: cache[f] = open(os.path.join(REPOS_ROOT, f), encoding='utf-8', errors='replace').read().splitlines()
            except OSError: cache[f] = []
        ls = cache[f]
        if 0 < ln <= len(ls) and in_loop(ls, ln - 1): L.add((kind[s][1], kind[d][1]))
    d = {'F': F, 'L': sorted(L)}
    if snap: d.update({k: snap[k] for k in ('env', 'date', 'span', 'P', 'E', 'B')})
    with open(OUT, 'w', encoding='utf-8', newline='\n') as f:
        f.write('// generated by python codemap.py cm-usage build — do not edit\nconst CMU=' + json.dumps(d, ensure_ascii=False, separators=(',', ':')) + ';\n')
    print(f'{OUT}: {len(F)} dosya boyutu, {len(L)} döngüde çağrı' + (f", {len(snap['P'])} prosedür ({snap['env']})" if snap else ', kullanım verisi yok'))
    return 0


def main(argv):
    if hasattr(sys.stdout, 'reconfigure'): sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    if not argv or argv[0] not in ('fetch', 'build', 'sql'):
        print(__doc__); return 1
    if argv[0] == 'sql':
        print('\n\n'.join(s.strip() + ';' for s in (SQL_SPAN, SQL_CALL, SQL_ERR, SQL_BIG))); return 0
    env = argv[argv.index('--env') + 1] if '--env' in argv else 'uat'
    return fetch(env) if argv[0] == 'fetch' else build(env)
