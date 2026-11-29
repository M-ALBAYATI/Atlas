"""Geçişler: what has to be entered, in which order, when a new hospital (şube) joins, per project.

  python codemap.py gecis build            <app>/data/gecis.json + the project's column data -> <app>/web/data/<x>_gecis.js
  python codemap.py gecis state [--env E]  row counts per hospital of those tables (Merkez, default PREPROD) -> <x>_gecis_state.js

The list: the tables written in gecis.json, and every table of the project's column data that has a hospital column (SUBEKODU,
FACILITY_ID …) and no patient column, minus log / copy / work tables and the json's "disari" list. A table not placed by the json
gets its stage from its name. The page orders a stage by the schema's foreign keys (a parent table first).
gecis.json (hand written; shape in its "_" field):
  asama  [[key, title]]                      the stages in order (default ASAMA)
  yeni   hospital code the page opens with   (else the viewer's choice)
  tablo  {OWNER.TABLE: {a: stage, veri: what is entered, giris: where (screen with its menu path, or Script), sikinti: [text],
          k: hospital column for the count ("" = not counted), z: 1 = without a row a process breaks, zn: what breaks,
          kaynak: file:line (not shown)}}
  disari [OWNER.TABLE]                       candidates that are not set up per hospital (transactions, copies)
  ekle   [{a: stage, baslik, metin, z, kaynak}]  what has to be added outside the tables (code, view, configuration)
  sabit  {object or file: what it does}       text for a hospital list written into the code (build finds the lists: _fixed)
A table no reader / writer of the code graph (build) and no database object (state: ALL_DEPENDENCIES, triggers left out) uses goes to the
end of its stage on the page, under its own heading.
The count also sweeps the dictionary (OWN): a table of the project's schemas with a hospital column, no patient column and in no list
is counted as well (x), so the page shows what the list misses.
The count reads only SELECT <hospital column>, COUNT(*) … GROUP BY <hospital column> and the hospital list (code, name, active):
no row data, no person data. A closed database (the DBA opens PREPROD) leaves the last read on the page."""
import datetime, json, os, re, sys

from core.config import APPS, REPOS_ROOT, data_file, web_file

# per project: its column data file and variable, the shape of a table row, the data group and file prefix of the output
SRC = {'cm': ('cm_columns.js', 'CMCOL', 'cm', 'cm'), 'enabiz': ('enabiz_cols.js', 'ENCOL', 'en', 'enabiz'),
       'mm': ('mm_columns.js', 'MMCOL', 'mm', 'mm'), 'cmadmin': ('ad_columns.js', 'ADCOL', 'ad', 'ad')}
ASAMA = [['kurum', 'Kurum / şube'], ['birim', 'Servis / birim'], ['kullanici', 'Kullanıcı / yetki'], ['tanim', 'Tanım / parametre'],
         ['entegrasyon', 'Entegrasyon']]
FAC = ('SUBEKODU', 'FACILITY_CODE', 'FACILITY_ID', 'FACILITY_CODE')
PAT = {'HASTANO', 'PATIENT_NO', 'HASTA_ID', 'HASTA_NO', 'RF_GELIS', 'GELISNO', 'EPISODE_NO', 'GELIS_ID', 'PROTOKOLNO', 'ADMISSION_ID',
       'SQ_SIPARIS_NO', 'SIPARIS_NO', 'REPORT_NO', 'RAPORNO', 'SIKAYETNO', 'VISIT_NO'}
SKIP = re.compile(r'(^|\.)(MLOG\$|RUPD\$|LOG_|ERR_)|_LOG$|_LOGS?_|LOG\$|TMP|TEMP|_BCK|BACKUP|_BAK|_OLD|_HIST|ARSIV|_ARC$|_\d{4,}$|_EA$|'
                  r'TRANSACTION|REQUEST|ORDER|QUEUE|KUYRUK|NOTIFICATION|DAILY|END_OF_DAY|_RUN$|APPOINTMENT|RANDEVU_KAYIT|_COUNT')
STAGE = [('kurum', r'SUBE|FACILITY|KURUM|TESIS|COMPANY'),
         ('entegrasyon', r'ERP|E_?NABIZ|MIRTH|IIS|SGK|MEDULA|\bITS\b|UTS|PASS|TOKEN|CREDENTIAL|INTEGRAT|ENT_'),
         ('kullanici', r'USER|KULLANICI|YETKI|ROLE|PROFIL|PERMISSION|PERSONEL|DOKTOR|HEKIM'),
         ('birim', r'SERVIS|SERVICE|HIZMET|UNIT|BIRIM|DEPO|WAREHOUSE|LOCATION|KONUM|YATAK|BED|ODA|ROOM|CLINIC|KLINIK|TERMINAL|PRINTER')]
CLOSED = re.compile(r'kapalı ya da erişilemiyor|ORA-(01033|01034|01089|01090|12514|12528|12541|12543|27101)\b')
HOSP = 'select subekodu, subeadi, aktif from KLINIK.FACILITIES order by subekodu'
# the dictionary sweep: every table of a project's schemas with a hospital column and no patient column that no list names (nor its disari)
OWN = {'cm': ('KLINIK', 'KLINIK_AMH', 'CORE', 'CEKIRDEK_KULLANICI', 'CEKIRDEK_PROFIL'), 'cmadmin': ('KLINIK_ADM',),
       'mm': ('STK_DEPO', 'STK_MAGAZA', 'STK_KALEM', 'STK_SATINALMA', 'STK_TEDARIK'), 'enabiz': ('ENABIZ',)}
BIG = 3_000_000         # more rows than this in the dictionary statistics: a transaction table, not counted

def _sweep_sql():
    q = lambda xs: ', '.join(f"'{x}'" for x in xs)
    own = sorted({o for v in OWN.values() for o in v})
    return (f'select c.owner, c.table_name, c.column_name, t.num_rows from all_tab_columns c join all_tables t on t.owner = c.owner '
            f'and t.table_name = c.table_name where c.column_name in ({q(FAC)}) and c.owner in ({q(own)}) and not exists (select 1 '
            f'from all_tab_columns p where p.owner = c.owner and p.table_name = c.table_name and p.column_name in ({q(sorted(PAT))})) '
            'order by c.owner, c.table_name')


def _js(path, var):
    if not os.path.isfile(path): return None
    s = open(path, encoding='utf-8').read()
    m = re.search(r'(?:const|var)\s+' + re.escape(var) + r'\s*=\s*', s)
    if not m: return None
    body = s[m.end():].rstrip()
    return json.loads(body[:body.rindex('}') + 1])

def _tables(app):
    """{OWNER.TABLE: (comment, [(column, meaning)])} of a project's column data"""
    f, var, _, _ = SRC[app]
    d = _js(web_file(app, 'data', f), var) or {}
    out = {}
    for t in d.get('T') or []:
        if app == 'enabiz': out[t[0]] = (t[3] or t[1] or '', [(c[0], c[2] or '') for c in t[5]])
        else: out[t[0]] = (t[1] or '', [(c[0], c[4] or '') for c in t[2]])
    return out

def _json(app):
    p = data_file(app, 'gecis.json')
    if not os.path.isfile(p): return {}
    with open(p, encoding='utf-8-sig') as f: return json.load(f)

def _out(app, kind):
    return web_file(app, 'data', f'{SRC[app][3]}_gecis{kind}.js')

def _stage(name):
    n = name.split('.')[-1]
    for k, rx in STAGE:
        if re.search(rx, n): return k
    return 'tanim'

def _plain(s):
    s = re.sub(r'\s+', ' ', s or '').strip()
    return '' if re.match(r'anlamı bulunamadı', s, re.I) else s

def lists(app):
    """the project's list: [[table, stage, veri, giris, [sikinti], hospital column, 1 = from the json, table meaning, 1 = required, what breaks]]"""
    J, T = _json(app), _tables(app)
    every = {}
    for a in APPS:
        for k, v in (T if a == app else _tables(a)).items(): every.setdefault(k, v)
    out_ = set(J.get('disari') or [])
    keys = [a[0] for a in (J.get('asama') or ASAMA)]
    rows, seen = [], set()
    def fac_col(cols): return next((c for c in FAC if c in {x for x, _ in cols}), '')
    for t, o in (J.get('tablo') or {}).items():
        com, cols = every.get(t, ('', []))
        k = o['k'] if 'k' in o else fac_col(cols)
        a = o.get('a') or _stage(t)
        rows.append([t, a if a in keys else keys[-1], o.get('veri', ''), o.get('giris', ''), list(o.get('sikinti') or []), k, 1, _plain(com),
                     1 if o.get('z') else 0, o.get('zn', '')])
        seen.add(t)
    for t, (com, cols) in sorted(T.items()):
        if t in seen or t in out_ or SKIP.search(t): continue
        names = {c for c, _ in cols}
        k = fac_col(cols)
        if not k or names & PAT: continue
        a = _stage(t)
        rows.append([t, a if a in keys else keys[-1], '', '', [], k, 0, _plain(com), 0, ''])
    return rows

def _graph_use():
    """table name (OWNER.TABLE and bare) -> how many procs / triggers / repositories read or write it in the code graph; None: no graph"""
    try:
        from core.db import connect
        db = connect()
        rows = db.execute("SELECT n.name, COUNT(e.src) FROM nodes n JOIN edges e ON e.dst = n.id AND e.type IN ('reads', 'writes') "
                          "WHERE n.kind = 'table' GROUP BY n.name").fetchall()
    except Exception: return None
    if not rows: return None
    out = {}
    for name, c in rows:
        k = name.split('@')[0].upper()
        for key in (k, k.split('.')[-1]): out[key] = out.get(key, 0) + c
    return out

# hospital codes written into the code: a list or a chain of comparisons of a hospital column with fixed codes (SUBEKODU IN ('10', '20'),
# facilityId == "48"). The page keeps the lists that name most active hospitals: a new hospital has to be added to them.
SREPO = {'cm': ('CM', 'KLN_DB'), 'mm': ('DEMO.MM.CP.2.0', 'DEMO.MM.CP.2.0.WEB'), 'enabiz': ('ENabizV3', 'ENabizFrontend'),
         'cmadmin': ('CmWebAdminPresentation', 'WebApi')}
SEXT = ('.pkb', '.prc', '.fnc', '.trg', '.vw', '.pks', '.cs', '.cshtml', '.js', '.ts')
SSKIP = re.compile(r'[\\/](\.git|\.claude|bin|obj|node_modules|dist|docs|[^\\/]*UnitTest[^\\/]*|Controllers_old)([\\/]|$)|\.min\.js$', re.I)
SCOL = r'(?:[a-z_]*sube_?kodu|subekod\w*|[a-z_]*facility_?(?:id|code)|branch_?code)'
SIN = re.compile(SCOL + r'[a-z_\])\.]*\s*(not\s+)?in\s*\(([^()]*)\)', re.I | re.S)
SEQ = re.compile(SCOL + r'[a-z_\])\.]*\s*(?:==|!=|=|<>)\s*[\'"](\d{1,4})[\'"]', re.I)
SNOT = {'0', '00', '-1', '1', '999', '9999', '7777', '5555'}       # "all", "none", test and virtual (ERP) hospitals


def _fixed(app):
    out, seen = [], set()
    for rp in SREPO.get(app, ()):
        root = os.path.join(REPOS_ROOT, rp)
        for d, ds, fs in os.walk(root):
            if SSKIP.search(d + os.sep): ds[:] = []; continue
            for f in fs:
                if not f.lower().endswith(SEXT) or SSKIP.search(f): continue
                p = os.path.join(d, f)
                try: s = open(p, encoding='utf-8', errors='replace').read()
                except OSError: continue
                ln = lambda i: s.count('\n', 0, i) + 1
                def com(i):
                    pre = s[s.rfind('\n', 0, i) + 1:i]
                    return '--' in pre or '//' in pre or pre.strip().startswith(('/*', '*'))
                rel = os.path.relpath(p, root).replace(os.sep, '/')
                obj = re.sub(r'\.[A-Za-z]+$', '', f) if f.lower().endswith(SEXT[:6]) else rel
                hits = [(ln(m.start()), sorted(set(re.findall(r'[\'"](\d{1,4})[\'"]', m.group(2))) - SNOT)) for m in SIN.finditer(s) if not com(m.start())]
                grp = []
                for l, c in [(ln(m.start()), m.group(1)) for m in SEQ.finditer(s) if not com(m.start())] + [(10 ** 9, '')]:
                    if grp and l - grp[-1][0] > 60:
                        hits.append((grp[0][0], sorted({x for _, x in grp} - SNOT))); grp = []
                    grp.append((l, c))
                for l, cs in hits:
                    if len(cs) < 3 or (obj, tuple(cs)) in seen: continue
                    seen.add((obj, tuple(cs))); out.append([obj, f'{rp}/{rel}:{l}', cs])
    return out


def build():
    n, use, every = 0, _graph_use(), {}
    for a in APPS:
        if a in SRC:
            for k, v in _tables(a).items(): every.setdefault(k, v)
    for app in APPS:
        if app not in SRC: continue
        J, grp = _json(app), SRC[app][2]
        rows = lists(app)
        for r in rows:
            r.append(-1 if use is None else use.get(r[0].upper(), 0) or use.get(r[0].split('.')[-1].upper(), 0))
            r.append({c: _plain(m) for c, m in every.get(r[0], ('', []))[1] if _plain(m)})      # column meanings (Kolon anlamları)
        d = {'a': J.get('asama') or ASAMA, 'yeni': J.get('yeni', ''), 't': rows,
             'e': [[e.get('a', ''), e.get('baslik', ''), e.get('metin', ''), 1 if e.get('z') else 0] for e in (J.get('ekle') or [])],
             's': [r + [(J.get('sabit') or {}).get(r[0], '')] for r in _fixed(app)]}
        js = (f'// {os.path.relpath(_out(app, ""), os.getcwd()).replace(os.sep, "/")}: generated by core/tools/gecis.py build (do not edit). Geçişler tab:\n'
              '// a [[stage, title]], yeni = hospital code it opens with, t [[table, stage, veri, giris, [sikinti], hospital column, 1 written | 0 found, meaning,\n'
              '// 1 required, what breaks, readers and writers in the code graph (-1: no graph), {column: meaning}]], e [[stage, title, text, 1 required]] what has to\n'
              '// be added outside the tables, s [[object, repo/file:line, [hospital codes], what it does]] hospital lists written into the code.\n'
              f'const GEC_{grp}=' + json.dumps(d, ensure_ascii=False, separators=(',', ':')) + ';\n')
        p = _out(app, '')
        os.makedirs(os.path.dirname(p), exist_ok=True)
        open(p, 'w', encoding='utf-8', newline='\n').write(js)
        if not os.path.isfile(_out(app, '_state')): _state_write(app, {'env': '', 'date': '', 'h': [], 'n': {}, 'err': {}})
        print(f'{app}: {len(d["t"])} tablo ({sum(r[6] for r in d["t"])} elle), {len(d["e"])} ek adım, {len(d["s"])} sabit şube listesi')
        n += 1
    return 0 if n else 1

def _state_write(app, d):
    grp = SRC[app][2]
    js = (f'// generated by core/tools/gecis.py state (do not edit). Geçişler: row counts per hospital in {d.get("env") or "-"}; h [[code, name, active]],\n'
          '// n {table: {hospital code: rows}}, err {table: why it was not counted}, x {table: [hospital column, {code: rows}]}: tables of the\n'
          "// project's schemas the list does not name (dictionary sweep), u [tables a database object uses], c {table: [[column, type, nullable,\n"
          '// 1 primary key, 1 identity, comment]]} for the sample script, date = when it was read (Turkish time).\n'
          f'const GECS_{grp}=' + json.dumps(d, ensure_ascii=False, separators=(',', ':')) + ';\n')
    open(_out(app, '_state'), 'w', encoding='utf-8', newline='\n').write(js)

def state(env):
    from core.tools.merkez import Merkez
    E = env.upper()
    try:
        k = Merkez(env)
        hosp = [[c, n, 1 if a == 'T' else 0] for c, n, a in k.sql(HOSP)]
    except OSError as e: raise SystemExit(f"Merkez'a ulaşılamadı ({str(e)[:160]}); önceki okuma kaldı")
    except RuntimeError as e:
        if CLOSED.search(str(e)): print(f'{E} kapalı: geçiş sayımı okunmadı, önceki okuma kaldı'); return 0
        raise SystemExit(f'{E} okunamadı ({str(e)[:200]}); önceki okuma kaldı')
    now = datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=3))).strftime('%d.%m.%Y %H:%M')
    L = {app: lists(app) for app in APPS if app in SRC}
    known = {r[0] for v in L.values() for r in v} | {t for app in L for t in (_json(app).get('disari') or [])}
    try: dic = k.sql(_sweep_sql())
    except RuntimeError as e:
        if CLOSED.search(str(e)): print(f'{E} kapandı: geçiş sayımı okunmadı, önceki okuma kaldı'); return 0
        print(f'  sözlük taraması yapılamadı ({str(e)[:120]})', file=sys.stderr); dic = []
    cand = {}           # OWNER.TABLE -> (hospital column, rows in the dictionary statistics)
    for o, t, c, nr in dic:
        name = f'{o}.{t}'
        if name in known or SKIP.search(name) or c not in FAC: continue
        if name not in cand or FAC.index(c) < FAC.index(cand[name][0]): cand[name] = (c, int(nr) if str(nr).isdigit() else 0)
    # the CORE schemas' FACILITY_ID is CORE.CR_SUBE.ID, not the hospital code: its rows are counted under the code
    try: fid = {str(i): str(c) for i, c in k.sql('select id, facility_code from CORE.CR_SUBE', 2000) if c}
    except RuntimeError: fid = {}
    def count(t, col):
        if not re.fullmatch(r'[A-Z0-9_$#]+\.[A-Z0-9_$#]+', t) or not re.fullmatch(r'[A-Z0-9_]+', col): return None, 'Sayım alınamadı.'
        try: rows = k.sql(f'select {col} k, count(*) n from {t} group by {col}')
        except RuntimeError as e:
            if CLOSED.search(str(e)): raise
            return None, 'Tablo okunamadı.' if re.search(r'ORA-00942|ORA-00904|ORA-00980', str(e)) else 'Sayım alınamadı.'
        core = t.startswith('CORE') and col == 'FACILITY_ID'
        out = {}
        for c, x in rows:
            c = fid.get(str(c), '') if core else str(c)
            if c and str(x).isdigit(): out[c] = out.get(c, 0) + int(x)
        return out, ''
    # a table that cannot be read here (a synonym to a missing central copy, SS_) is counted from the same table or view of another schema
    def alt(t, col):
        o, n = t.split('.', 1)
        names = ', '.join(sorted({f"'{n}'", f"'{re.sub(r'^SS_', '', n)}'"}))
        try: return [f'{a}.{b}' for a, b in k.sql('select o.owner, o.object_name from all_objects o join all_tab_columns c on c.owner = o.owner '
                                                 f"and c.table_name = o.object_name where o.object_type in ('TABLE', 'VIEW') and c.column_name = '{col}' "
                                                 f"and o.object_name in ({names}) and not (o.owner = '{o}' and o.object_name = '{n}') "
                                                 "order by case o.object_type when 'TABLE' then 0 else 1 end, o.owner")]
        except RuntimeError as e:
            if CLOSED.search(str(e)): raise
            return []
    # the listed tables some database object uses (view, package, procedure, function, materialized view; a trigger is not counted:
    # the table's own log triggers would count it): dictionary only
    pairs = sorted({tuple(r[0].split('.', 1)) for v in L.values() for r in v if re.fullmatch(r'[A-Z0-9_$#]+\.[A-Z0-9_$#]+', r[0])})
    dep = set()
    for i in range(0, len(pairs), 300):
        part = ', '.join(f"('{o}', '{t}')" for o, t in pairs[i:i + 300])
        try: dep |= {f'{o}.{t}' for o, t in k.sql('select distinct referenced_owner, referenced_name from all_dependencies where referenced_type = '
                                                   f"'TABLE' and type <> 'TRIGGER' and (referenced_owner, referenced_name) in ({part})")}
        except RuntimeError as e:
            if CLOSED.search(str(e)): print(f'{E} kapandı: geçiş sayımı okunmadı, önceki okuma kaldı'); return 0
            print(f'  bağımlılıklar okunamadı ({str(e)[:120]})', file=sys.stderr)
    # the listed tables' columns for the page's sample script: name, type, nullable, primary key, identity, comment (dictionary only)
    cols, pk = {}, set()
    for i in range(0, len(pairs), 20):
        part = ', '.join(f"('{o}', '{t}')" for o, t in pairs[i:i + 20])
        try:
            for o, t, c, ty, nl, idn, cm in k.sql('select c.owner, c.table_name, c.column_name, c.data_type, c.nullable, c.identity_column, m.comments '
                                                 'from all_tab_columns c join all_tables t on t.owner = c.owner and t.table_name = c.table_name '
                                                 'left join all_col_comments m on m.owner = c.owner and m.table_name = c.table_name and m.column_name = c.column_name '
                                                 f'where (c.owner, c.table_name) in ({part}) order by c.owner, c.table_name, c.column_id'):
                cols.setdefault(f'{o}.{t}', []).append([c, ty, nl, 0, 1 if idn == 'YES' else 0, re.sub(r'\s+', ' ', cm or '').strip()[:200]])
            for o, t, c in k.sql('select cc.owner, cc.table_name, cc.column_name from all_constraints c join all_cons_columns cc on cc.owner = c.owner '
                                 f"and cc.constraint_name = c.constraint_name where c.constraint_type = 'P' and (c.owner, c.table_name) in ({part})"):
                pk.add((f'{o}.{t}', c))
        except RuntimeError as e:
            if CLOSED.search(str(e)): print(f'{E} kapandı: geçiş sayımı okunmadı, önceki okuma kaldı'); return 0
            print(f'  kolonlar okunamadı ({str(e)[:120]})', file=sys.stderr)
    for t, cs in cols.items():
        for c in cs: c[3] = 1 if (t, c[0]) in pk else 0
    for app, rows in L.items():
        n, err, x, al = {}, {}, {}, {}
        try:
            for r in rows:
                if not r[5]: continue
                c, e = count(r[0], r[5])
                if c is None and e == 'Tablo okunamadı.':
                    for t2 in alt(r[0], r[5]):
                        c, _ = count(t2, r[5])
                        if c is not None: al[r[0]] = t2; break
                if c is None: err[r[0]] = e
                else: n[r[0]] = c
            for t, (col, nr) in sorted(cand.items()):
                if t.split('.')[0] not in OWN.get(app, ()) or nr > BIG: continue
                c, _ = count(t, col)
                if c: x[t] = [col, c]
        except RuntimeError: print(f'{E} kapandı: geçiş sayımı yarım kaldı, önceki okuma kaldı'); return 0
        _state_write(app, {'env': E, 'date': now, 'h': hosp, 'n': n, 'err': err, 'x': x, 'a': al, 'u': sorted(r[0] for r in rows if r[0] in dep),
                           'c': {r[0]: cols[r[0]] for r in rows if r[0] in cols}})
        print(f'{app}: {len(n)} tablo sayıldı ({len(al)} başka şemadan), {len(err)} okunamadı, listede olmayan {len(x)} şube tablosu')
    return 0

def main(argv):
    if not argv or argv[0] not in ('build', 'state'):
        print(__doc__); return 1
    if hasattr(sys.stdout, 'reconfigure'): sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    if argv[0] == 'build': return build()
    return state(argv[argv.index('--env') + 1] if '--env' in argv else 'preprod')
