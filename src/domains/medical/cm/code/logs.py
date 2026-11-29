"""CM logs: the data of the CM "Loglar" tab (domains/medical/cm/web/data/cm_logs.js, same card shape as MM's mm_logs.js).

python codemap.py cm-logs fetch [--env uat]   reads UAT through Merkez (read-only) into data/cm_logs_uat.json: every log / history table of the
                                              CM schemas (KLINIK, KLINIK_ADM, KLINIK_AMH) with its columns, row count and last record, the triggers
                                              and packages that write it (trigger facts are read from the trigger source; the source itself is
                                              not stored) and a validity check of each card's SQL.
python codemap.py cm-logs build               writes web/data/cm_logs.js from that snapshot, the graph (which screens reach the writers) and the
                                              hand-written texts in data/cm_logs_text.json (application logs outside the database, groups,
                                              wording per card).
python codemap.py cm-logs state [--env preprod]  reads from PREPROD (copy of live) which of the log triggers are on (TUM_TRIGGERS.DURUM) into
                                              web/data/cm_logs_state.js; the page shows it on each trigger log. Runs daily on the server
                                              (codemap_server.py preprod). PREPROD closed (the DBA opens and closes it): nothing is written,
                                              the last read stays.
No row data is read: only the dictionary, counts and MAX(date)."""
import datetime, json, os, re, sys, time
from collections import defaultdict

from core.config import data_file, web_file

SNAP = data_file('cm', 'cm_logs_uat.json')
TEXT = data_file('cm', 'cm_logs_text.json')
OUT = web_file('cm', 'data', 'cm_logs.js')
STATE = web_file('cm', 'data', 'cm_logs_state.js')
OWNERS = ('KLINIK', 'KLINIK_ADM', 'KLINIK_AMH')
OW = "('" + "','".join(OWNERS) + "')"
LOG_RE = 'LOG|HIST|AUDIT|TARIHCE'
DATE_PRI = ['LOG_TARIH', 'LOGTARIH', 'LOG_DATED', 'LOG_DATE', 'TRANSACTION_DATED', 'TRANSACTION_DATE', 'RECORD_DATED', 'CREATE_TARIH', 'CREATED_TARIH', 'CREATION_TARIH',
            'EKLE_TARIH', 'INS_DATE', 'ISTEM_TARIH', 'LOG_ZAMANI', 'TARIH', 'DATE_TIME']


# ---------------------------------------------------------------- fetch (UAT through Merkez)
def _pages(k, q, order):
    out, off = [], 0
    while True:
        r = k.sql(f'select * from (select x.*, row_number() over(order by {order}) rn__ from ({q}) x) where rn__ > {off} and rn__ <= {off + 500}')
        out += [row[:-1] for row in r]; off += 500
        if len(r) < 500: return out

def trigger_facts(src):
    """what a trigger does, read from its source: target tables per event branch, old / new values, operation codes, user source, guards"""
    m = re.sub(r'--[^\n]*', '', src); m = re.sub(r'/\*.*?\*/', '', m, flags=re.S); U = m.upper()
    body = U[re.search(r'\b(DECLARE|BEGIN|COMPOUND)\b', U).start():] if re.search(r'\b(DECLARE|BEGIN|COMPOUND)\b', U) else U
    tg = []
    for x in re.finditer(r'\b(INSERT\s+INTO|UPDATE|DELETE\s+FROM|MERGE\s+INTO)\s+(?:"?(\w+)"?\s*\.\s*)?"?(\w+)"?', body):
        pre = body[:x.start()]
        bm = list(re.finditer(r'\b(INSERTING|UPDATING|DELETING)\b', pre))
        # inside the IF INSERTING / UPDATING / DELETING branch only when no END IF closes it before the statement
        br = bm[-1].group(1)[0] if bm and not re.search(r'\bEND\s+IF\b', pre[bm[-1].end():]) else ''
        tg.append([x.group(1).split()[0], x.group(2) or '', x.group(3), br])
    ops = sorted(set(re.findall(r":=\s*'(I|U|D|INSERT|UPDATE|DELETE|INSERTED|UPDATED|DELETED)'", body)) |
                 set(re.findall(r"VALUES\s*\([^;]*?'(I|U|D|INSERT|UPDATE|DELETE)'", body, re.S)))
    cmp = sorted(set(re.findall(r':OLD\.(\w+)\s*(?:<>|!=)', body)) | set(re.findall(r'NVL\s*\(\s*:OLD\.(\w+)[^)]*\)\s*(?:<>|!=)', body)) |
                 set(re.findall(r"UPDATING\s*\(\s*'(\w+)'", body)))
    user = [n for n, p in (('app', r"FN_LDAP_GETIR_DHG_CONTEXT\s*\(\s*'USERNAME'"), ('os', r"'OS_KULLANICI'"), ('db', r"'SESSION_USER'|\bUSER\b"),
                           ('host', r"'HOST'|'TERMINAL'"), ('ip', r"'IP_ADRES'"), ('module', r"'MODULE'")) if re.search(p, body)]
    return {'targets': tg, 'ops': ops, 'cmp': cmp[:25], 'user': user, 'old': ':OLD.' in body, 'new': ':NEW.' in body,
            'disable': 'FN_GNL_TRIGGERDISABLE' in body, 'swallow': bool(re.search(r'WHEN\s+OTHERS\s+THEN\s+NULL', body)),
            'autonomous': 'AUTONOMOUS_TRANSACTION' in U, 'seq': sorted(set(re.findall(r'(\w+)\.NEXTVAL', body)))[:3],
            'calls': sorted(set(re.findall(r'\b([A-Z_]\w*\.[A-Z_]\w*)\s*\(', body)) - {'SYS_CONTEXT'})[:8]}

def fetch(env):
    from core.tools.merkez import Merkez
    k, t0 = Merkez(env), time.time()
    snap = {'env': env, 'date': time.strftime('%Y-%m-%d'), 'tables': {}, 'triggers': {}, 'uses': []}
    T = _pages(k, f"""select t.owner, t.table_name, nvl(t.num_rows, -1) nr, replace(substr(c.comments, 1, 300), '|', '/') cm
        from all_tables t left join all_tab_comments c on c.owner = t.owner and c.table_name = t.table_name
        where t.owner in {OW} and regexp_like(t.table_name, '{LOG_RE}') and t.table_name not like 'MLOG$%' and t.table_name not like 'RUPD$%'
          and t.table_name not like 'BIN$%'""", 'owner, table_name')
    for o, n, nr, cm in T: snap['tables'][f'{o}.{n}'] = {'num_rows': int(nr), 'comment': cm, 'cols': [], 'deps': []}
    names = sorted({n for _, n, _, _ in T})
    print(f'{len(T)} log tables', flush=True)
    for i in range(0, len(names), 40):
        ch = ','.join(f"'{x}'" for x in names[i:i + 40])
        for o, n, c, ty, nl, cm, _ in _pages(k, f"""select c.owner, c.table_name, c.column_name, c.data_type, c.nullable, replace(substr(m.comments, 1, 200), '|', '/') cm, c.column_id cid
                from all_tab_columns c left join all_col_comments m on m.owner = c.owner and m.table_name = c.table_name and m.column_name = c.column_name
                where c.owner in {OW} and c.table_name in ({ch})""", 'owner, table_name, cid'):
            if f'{o}.{n}' in snap['tables']: snap['tables'][f'{o}.{n}']['cols'].append([c, ty, nl, cm])
        for o, n, ty, ro, rn in k.sql(f"""select owner, name, type, referenced_owner, referenced_name from all_dependencies
                where referenced_owner in {OW} and referenced_name in ({ch}) and referenced_type = 'TABLE' and owner <> 'PUBLIC' and name not like 'BIN$%'"""):
            if f'{ro}.{rn}' in snap['tables']: snap['tables'][f'{ro}.{rn}']['deps'].append([o, n, ty])
    # triggers: on a log table's own base table (writers) and on the log table itself (id / date fillers)
    trg = sorted({(o, n) for t in snap['tables'].values() for o, n, ty in t['deps'] if ty == 'TRIGGER'})
    for i in range(0, len(trg), 50):
        cond = ' or '.join(f"(owner = '{o}' and trigger_name = '{n}')" for o, n in trg[i:i + 50])
        for o, n, to, tn, tt, ev, stt, wh in k.sql(f"""select owner, trigger_name, table_owner, table_name, trigger_type, triggering_event, status,
                replace(substr(when_clause, 1, 300), '|', '/') from all_triggers where {cond}"""):
            snap['triggers'][f'{o}.{n}'] = {'table': f'{to}.{tn}', 'type': tt, 'event': ev, 'status': stt, 'when': wh}
    for o, n in trg:
        key = f'{o}.{n}'
        if key not in snap['triggers']: continue
        try: snap['triggers'][key].update(trigger_facts(k.source(o, n, 'TRIGGER')))
        except Exception as e: snap['triggers'][key]['error'] = str(e)[:200]
    print(f'{len(snap["triggers"])} triggers', flush=True)
    # packages / procedures: which procedure inside uses the log table, and how (INSERT / UPDATE / DELETE / R = read)
    by = defaultdict(set)
    for tk, t in snap['tables'].items():
        for o, n, ty in t['deps']:
            if ty in ('PACKAGE BODY', 'PROCEDURE', 'FUNCTION'): by[(o, n, ty)].add(tk.split('.')[1])
    W = r'(^|[^A-Z0-9_$#])({p})([^A-Z0-9_$#]|$)'
    for (o, n, ty), tabs in sorted(by.items()):
        pat = '|'.join(sorted(tabs)); w = W.format(p=pat)
        q = f"""with s as (select line, upper(text) t from all_source where owner = '{o}' and name = '{n}' and type = '{ty}'),
            p as (select line, regexp_substr(t, '^\\s*(PROCEDURE|FUNCTION)\\s+([A-Z0-9_$#]+)', 1, 1, null, 2) proc from s
                  where regexp_like(t, '^\\s*(PROCEDURE|FUNCTION)\\s+[A-Z0-9_$#]+')),
            h as (select line, regexp_substr(t, '{w}', 1, 1, null, 2) tab, t from s where regexp_like(t, '{w}') and not regexp_like(t, '^\\s*--'))
            select h.tab, (select max(p.proc) keep (dense_rank last order by p.line) from p where p.line <= h.line) proc, h.line,
              case when regexp_like(h.t, 'INSERT\\s+INTO\\s+([A-Z0-9_]+\\.)?' || h.tab) or regexp_like(h.t, 'INSERT\\s+INTO\\s*$') then 'INSERT'
                   when regexp_like(h.t, 'UPDATE\\s+([A-Z0-9_]+\\.)?' || h.tab) then 'UPDATE'
                   when regexp_like(h.t, 'DELETE\\s+(FROM\\s+)?([A-Z0-9_]+\\.)?' || h.tab) then 'DELETE'
                   when regexp_like(h.t, 'MERGE\\s+INTO') then 'MERGE' else 'R' end op from h"""
        try:
            for tab, proc, line, op in k.sql(q): snap['uses'].append([o, n, ty, proc or '', int(line), tab, op])
        except Exception as e: print(f'  {o}.{n}: {str(e)[:100]}', file=sys.stderr)
    print(f'{len(snap["uses"])} uses in packages', flush=True)
    # size and last record (MAX of the log's date column; very large tables only over the last 120 days)
    for tk, t in snap['tables'].items():
        dc = [c[0] for c in t['cols'] if c[1].startswith(('DATE', 'TIMESTAMP'))]
        col = next((p for p in DATE_PRI if p in dc), dc[0] if dc else None)
        t['datecol'] = col
        mx = f"to_char(max({col}), 'YYYY-MM-DD HH24:MI')" if col else 'null'
        big = t['num_rows'] > 20_000_000
        q = (f'select count(*), {mx} from {tk}' if not big else f'select null, {mx} from {tk} where {col} > sysdate - 120' if col else 'select null, null from dual')
        try:
            r = k.sql(q)[0]; t['count'] = int(r[0]) if r[0] not in ('', None) else None; t['last'] = r[1] or ''
        except Exception as e: t['count_error'] = str(e)[:150]
    os.makedirs(os.path.dirname(SNAP), exist_ok=True)
    with open(SNAP, 'w', encoding='utf-8', newline='\n') as f: json.dump(snap, f, ensure_ascii=False, indent=0)
    print(f'{SNAP} written ({time.time() - t0:.0f}s); now: python codemap.py cm-logs check, then build')


def check(env):
    """run every card's SQL on UAT once with its :VALUES as NULL (parses and touches the right table; no rows come back)"""
    from core.tools.merkez import Merkez
    k = Merkez(env)
    cards = _cards()
    bad = 0
    for c in cards:
        for name, q in [('sql', c['sql'])] + [(m['q'], m['sql']) for m in c['more']]:
            if not q: continue
            t = re.sub(r':[A-Z][A-Z0-9_]*', 'NULL', q.rstrip().rstrip(';'))
            try: k.sql(f'select count(*) from ({t})')
            except Exception as e: bad += 1; print(f'{c["key"]} / {name}: {str(e)[:160]}')
    print(f'{len(cards)} cards checked, {bad} SQL errors')
    return 1 if bad else 0


# ---------------------------------------------------------------- state (PREPROD through Merkez: which log triggers are on)
# Merkez's answer when the database is down (the DBA opens and closes PREPROD), and Oracle's own codes for the same
CLOSED = re.compile(r'kapalı ya da erişilemiyor|ORA-(01033|01034|01089|01090|12514|12528|12541|12543|27101)\b')
OFF_FN = ('CORE', 'FN_GNL_TRIGGERDISABLE')        # triggers ask it first: TRUE = this facility's logging is off

def _state_write(d):
    js = ('// domains/medical/cm/web/data/cm_logs_state.js: generated by domains/medical/cm/code/logs.py state (do not edit). Which CM log triggers\n'
          '// are on in PREPROD: trg = {OWNER.TRIGGER: 1 on | 0 off} (a trigger PREPROD does not have is not listed), fn = 1 when\n'
          '// CORE.FN_GNL_TRIGGERDISABLE can switch logging off per facility there, date = when it was read (Turkish time).\n'
          'const CMLOGST=' + json.dumps(d, ensure_ascii=False, separators=(',', ':')) + ';\n')
    os.makedirs(os.path.dirname(STATE), exist_ok=True)
    open(STATE, 'w', encoding='utf-8', newline='\n').write(js)

def state(env):
    """the status of the snapshot's triggers in env (dictionary only). Database closed: the file is left as it is (exit 0);
    any other failure: the file is left as it is too (exit 1)."""
    from core.tools.merkez import Merkez
    if not os.path.isfile(SNAP): raise SystemExit(f'{SNAP} yok: önce  python codemap.py cm-logs fetch')
    known = set(json.load(open(SNAP, encoding='utf-8'))['triggers'])
    old = _js_obj(STATE, 'CMLOGST') or {}
    if not os.path.isfile(STATE): _state_write({'env': '', 'date': '', 'trg': {}, 'fn': None})     # the page includes the file: it is always there
    E = env.upper()
    try:
        k = Merkez(env)
        rows = _pages(k, f'select owner, trigger_name, status from all_triggers where owner in {OW}', 'owner, trigger_name')
    except OSError as e: raise SystemExit(f"Merkez'a ulaşılamadı ({str(e)[:160]}); önceki okuma kaldı")
    except RuntimeError as e:
        if not CLOSED.search(str(e)): raise SystemExit(f'{E} okunamadı ({str(e)[:200]}); önceki okuma kaldı')
        print(f'{E} kapalı: log durumu okunmadı, önceki okuma kaldı ({old.get("date") or "henüz okuma yok"})'); return 0
    if not rows: raise SystemExit(f'{E}: trigger listesi boş döndü; önceki okuma kaldı')
    trg = {f'{o}.{n}': 1 if st == 'ENABLED' else 0 for o, n, st in rows if f'{o}.{n}' in known}
    fn = None
    try:        # only one fact is kept from the source: does the function do anything but RETURN FALSE
        src = re.sub(r'--[^\n]*', '', k.source(*OFF_FN, 'FUNCTION')); src = re.sub(r'/\*.*?\*/', '', src, flags=re.S).upper()
        m = re.search(r'\bBEGIN\b', src)
        if m: fn = 0 if re.match(r'\s*RETURN\s*\(?\s*FALSE\s*\)?\s*;', src[m.end():]) else 1
    except Exception as e: print(f'  {".".join(OFF_FN)}: okunamadı ({str(e)[:100]})', file=sys.stderr)
    now = datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=3)))        # Turkish time, whatever the machine's zone is
    _state_write({'env': E, 'date': now.strftime('%d.%m.%Y %H:%M'), 'trg': dict(sorted(trg.items())), 'fn': fn})
    ot = old.get('trg') or {}
    chg = sorted(t for t in set(trg) | set(ot) if trg.get(t) != ot.get(t)) if old.get('env') == E else []
    print(f'{E} okundu: {sum(trg.values())} trigger açık, {len(trg) - sum(trg.values())} kapalı, {len(known - set(trg))} trigger {E} veritabanında yok'
          + (f'; önceki okumadan farklı {len(chg)}: {", ".join(chg[:12])}{" …" if len(chg) > 12 else ""}' if chg else ''))
    return 0


# ---------------------------------------------------------------- build (snapshot + graph + texts -> cm_logs.js)
EV_TR = {'I': 'eklenince', 'U': 'güncellenince', 'D': 'silinince'}
# common columns: what to look for, and where an analyst gets the value
NEED = [   # (columns, label, bind name, where the analyst gets the value)
    (('HASTANO', 'PATIENT_NO', 'HASTA_ID', 'HASTA_NO', 'HASTA_SAYI', 'YENI_HASTANO', 'HASTANO_YENI', 'YENI_HASTA_ID', 'HASTAID'), 'Hasta no', 'PATIENT_NO', 'Hasta Arama ya da ajandadaki hasta satırı (hasta bandında da yazar)'),
    (('SQ_SIPARIS_NO', 'RF_SIPARIS_NO', 'SIPARIS_NO', 'NEW_SQ_ORDER_NO', 'ORDERNO'), 'Order no', 'SIPARIS_NO', 'Hekim / hemşire order ekranındaki satır (Order Detay); hasta no ile de bulunur'),
    (('SQ_SIPARIS_DETAIL_NO', 'RF_SIPARIS_DETAIL_NO', 'SQ_SIPARIS_DETAY_NO'), 'Order detay no', 'SIPARIS_DETAIL_NO', 'Order Detay ekranındaki ilaç / hizmet satırı'),
    (('REPORT_NO', 'RAPORNO', 'RAPOR_SAYI', 'RAPOR_NO', 'MASTER_RAPOR_NO', 'NEW_RAPORNO'), 'Rapor no', 'REPORT_NO', 'Sonuçlar / raporlar listesindeki satır'),
    (('SEANSNO', 'YENI_SEANSNO', 'SEANCE_ID', 'RESERVATION_ID'), 'Seans / rezervasyon no', 'SEANS_NO', 'Ameliyathane planlama ekranındaki ameliyat satırı'),
    (('GELISNO', 'GELIS_ID', 'RF_GELIS', 'PATIENT_EPISODE_NO', 'VISIT_NO', 'YENI_GELISNO', 'EPISODE_NO'), 'Geliş no', 'EPISODE_NO', 'Ajandadaki hasta satırı / Tıbbi Kart başlığı'),
    (('REQUESTS_SIRANO',), 'İstek sıra no', 'DEMAND_SIRANO', 'Konsültasyon / istek ekranındaki satır'),
    (('DOCTORCODE', 'DOKTORKODU', 'HEKIM_KOD', 'PERSONNEL_CODE', 'PERSONEL_KOD', 'PERSONNEL_ID', 'USER_ID', 'KULLANICI'), 'Hekim / kullanıcı kodu', 'USER_CODE',
     'İşlemi yapan kullanıcının kodu (ekranın üst bilgisindeki kullanıcı; CM Admin kullanıcı tanımında)'),
    (('SUBEKODU', 'FACILITY_CODE', 'FACILITY_ID', 'FACILITY_CODE', 'YENI_SUBEKODU', 'SUBEKODU_YENI', 'YENI_SUBE_ID'), 'Şube kodu', 'FACILITY_CODE', 'Kullanıcının giriş yaptığı şube (ekranın üst bilgisinde)'),
]
USER_COLS = ('KULLANICIKODU', 'LOGINKISI', 'LOG_KULLANICI', 'LOG_KULLANICI', 'KULLANICI', 'KULLANICIKODU', 'KUL_KODU', 'LOG_DB_KULLANICI', 'EKLE_KULLANICI', 'KULLANICI_ADI', 'USERNAME', 'CREATE_KULLANICI', 'LOG_OS_KULLANICI', 'OS_KULLANICI')
MEAN0 = {'MODIFY_TIP': 'İşlem tipi (I ekleme, U güncelleme, D silme)', 'LOGINKISI': 'İşletim sistemi kullanıcısı (bilgisayara giriş yapan)',
         'MAKINA': 'İşlemin yapıldığı bilgisayar', 'KULLANICIKODU': 'Değişikliği yapan uygulama kullanıcısı', 'LOGTARIH': 'Logun yazıldığı an'}
OP_COLS = ('MODIFY_TIP', 'LOG_DML_TIP', 'LOG_TYPES', 'LOG_TIP', 'TRANSACTION_TYPES', 'ISLEM', 'OPERATION', 'DML_TIP', 'TRANSACTION_KIND', 'LOG_TIP', 'ACTION_TIP')


def _js_obj(path, var):
    if not os.path.isfile(path): return None
    s = open(path, encoding='utf-8').read()
    i = s.index('{', s.index(var)); return json.loads(s[i:s.rstrip().rstrip(';').rindex('}') + 1])

def _col_means():
    """TABLE.COL -> Turkish meaning (Kolon anlamları agents' output), when present"""
    import glob
    out = {}
    for f in glob.glob(data_file('cm', 'cm_columns_mean', '*.json')):
        try: d = json.load(open(f, encoding='utf-8'))
        except ValueError: continue
        for k, v in (d.items() if isinstance(d, dict) else []):
            if isinstance(v, list) and v and v[0]: out[k] = v[0]
    return out

def _screens(db, table):
    """web actions (Controller.Action) whose call chain writes a CM table, via the graph: table <- writes <- proc / trigger <- ... <- web"""
    if db is None: return []
    r = db.execute("SELECT id FROM nodes WHERE kind='table' AND name=?", (table,)).fetchone()
    if not r: return []
    seen, front, webs = {r[0]}, [r[0]], []
    first = True
    for _ in range(9):
        nxt = []
        for n in front:
            q = "SELECT e.src, s.kind, s.name FROM edges e JOIN nodes s ON s.id=e.src WHERE e.dst=?" + (" AND e.type='writes'" if first else
                " AND e.type IN ('calls','proc','api','action','ajax')")
            for sid, kind, name in db.execute(q, (n,)):
                if sid in seen or kind in ('table', 'trigger'): continue
                seen.add(sid)
                if kind == 'web': webs.append(name)
                else: nxt.append(sid)
        first, front = False, nxt
        if not front: break
    return sorted(set(webs))

def _nonull(o):
    """older snapshots hold Merkez's NULL as the word NULL"""
    if isinstance(o, dict): return {k: _nonull(v) for k, v in o.items()}
    if isinstance(o, list): return [_nonull(v) for v in o]
    return '' if o == 'NULL' else o

def _fmt_n(n): return f'{n:,}'.replace(',', '.') if isinstance(n, int) else ''

def _cards():
    snap = _nonull(json.load(open(SNAP, encoding='utf-8')))
    text = json.load(open(TEXT, encoding='utf-8')) if os.path.isfile(TEXT) else {}
    over, extra, groups, skip = text.get('cards', {}), text.get('extra', []), text.get('groups', {}), set(text.get('skip', []))
    means = _col_means()
    try:
        from core.db import connect
        db = connect()
        if not db.execute('SELECT 1 FROM nodes LIMIT 1').fetchone(): db = None
    except Exception: db = None
    trg = snap['triggers']
    uses = defaultdict(list)
    for o, n, ty, proc, line, tab, op in snap['uses']: uses[tab].append((f'{o}.{n}' + (f'.{proc}' if proc and ty == 'PACKAGE BODY' else ''), op))
    cards = []
    for tk, t in sorted(snap['tables'].items()):
        if tk in skip or tk.split('.')[1] in skip: continue
        o, name = tk.split('.')
        colnames = [c[0] for c in t['cols']]
        # writers: triggers on another table that write here; triggers on this table (they only fill id / date); package procedures
        writers = [(k, v) for k, v in trg.items() if v.get('table') != tk and any(x[2] == name and x[0] in ('INSERT', 'MERGE', 'UPDATE') for x in v.get('targets', []))]
        own = [(k, v) for k, v in trg.items() if v.get('table') == tk]
        pw = sorted({p for p, op in uses.get(name, []) if op in ('INSERT', 'UPDATE', 'MERGE', 'DELETE')})
        pr = sorted({p for p, op in uses.get(name, []) if op == 'R'} - set(pw))
        if not writers and not pw and not t['deps'] and not t.get('count'): continue      # nothing writes it and it is empty: not a live log
        ov = over.get(tk) or over.get(name) or {}
        who, ex, base_tables, wev = [], [], [], []
        for k, v in writers:
            ev = [e for e in ('INSERT', 'UPDATE', 'DELETE') if e in (v.get('event') or '')]
            brs = {x[3] for x in v.get('targets', []) if x[2] == name}
            evs = [e[0] for e in ev if not brs - {''} or e[0] in brs]
            base_tables.append(v['table']); wev.append(''.join(evs))
            st = '' if v.get('status') == 'ENABLED' else ' (UAT\'ta KAPALI)'
            when = f'; koşul: {v["when"]}' if v.get('when') else ''
            cmp = f'; yalnız şu kolonlar değişince: {", ".join(v["cmp"][:8])}{" …" if len(v["cmp"]) > 8 else ""}' if v.get('cmp') and 'U' in evs else ''
            who.append({'text': f'{v["table"]} tablosunda kayıt {" / ".join(EV_TR[e] for e in evs)} trigger {k}{st}{when}{cmp}',
                        'screen': ', '.join(_screens(db, v['table'].split('.')[1])[:6])})
            for e in evs: ex.append(f'{v["table"].split(".")[1]} kaydı {EV_TR[e]}' + (' (eski ve yeni değerler)' if e == 'U' and v.get('old') and v.get('new') else
                                    ' (silinen satırın son hâli)' if e == 'D' else ''))
        for p in pw:
            who.append({'text': f'{p} ({"/".join(sorted({op for q, op in uses[name] if q == p}))})', 'screen': ''})
        scr = _screens(db, name) if pw else []
        if scr and not any(w['screen'] for w in who): who.append({'text': 'Bu tabloya yazan ekran aksiyonları (koddan)', 'screen': ', '.join(scr[:8])})
        g = ov.get('group') or next((gname for gname, pats in groups.items() if any(re.search(p, name) or re.search(p, tk) for p in pats)), 'Diğer')
        # what / view / notes
        if ov.get('what'): what = ov['what']
        elif writers:
            b = sorted(set(base_tables))
            evall = [e for e in 'IUD' if any(e in x for x in wev)]
            what = (f'{", ".join(x.split(".")[1] for x in b)} tablosunda kayıt {" / ".join(EV_TR[e] for e in evall)} trigger satırın '
                    + ('eski ve yeni değerlerini' if any(v.get('old') and v.get('new') for _, v in writers) else 'değerlerini')
                    + ' buraya yazar' + ('; kim (kullanıcı), ne zaman ve hangi işlem yapıldığı görülür.' if any(c in colnames for c in USER_COLS) else '.'))
        elif pw: what = f'Uygulama bu tabloya {", ".join(p.split(".")[-1] for p in pw[:4])} prosedürüyle kayıt atar.'
        else: what = 'UAT\'ta bu tabloya yazan trigger ya da paket bulunamadı (eski / kullanılmayan log olabilir).'
        cols = []
        for c, ty, nl, cm in t['cols']:
            if c in OP_COLS or c in USER_COLS or c == t.get('datecol') or c.startswith(('LOG_',)) or c == 'MAKINA' or any(c in n[0] for n in NEED):
                m = means.get(f'{tk}.{c}') or cm or ('İşlem tipi (I ekleme, U güncelleme, D silme)' if c in OP_COLS else
                                                   'İşlemi yapan kullanıcı' if c in USER_COLS else 'Logun yazıldığı an' if c == t.get('datecol') else '')
                if m: cols.append({'c': c, 'm': m})
        for x in cols:
            if len(x['m']) < 4 and x['c'] in MEAN0: x['m'] = MEAN0[x['c']]
        cols = cols[:12]
        need, keys = [], []
        if o == 'KLINIK_ADM' and 'MODIFY_TIP' in colnames:        # definition logs: the definition's own key is the first column after the log columns
            i = colnames.index('MODIFY_TIP') + 1
            if i < len(colnames): keys.append((colnames[i], 'KOD')); need.append({'v': f'Tanım kodu ({colnames[i]})', 'from': "CM Admin'deki tanım ekranında değiştirilen satır"})
        for names, v, bind, frm in NEED:
            if keys: break
            hit = next((c for c in names if c in colnames), None)
            if hit: keys.append((hit, bind)); need.append({'v': v, 'from': frm})
        dc = t.get('datecol')
        def eq(c, b):        # a NEW_ / _NEW column has its OLD twin: a deleted row only has the old value
            o_ = re.sub(r'^NEW_', 'OLD_', c) if c.startswith('NEW_') else re.sub(r'_NEW$', '_OLD', c) if c.endswith('_NEW') else None
            return f'(:{b} IN ({c}, {o_}))' if o_ and o_ in colnames else f'{c} = :{b}'
        where = ' AND '.join([eq(c, b) for c, b in keys[:1]] + ([f'{dc} >= :START_DATED'] if dc else []))
        sql = f'SELECT *\n  FROM {tk}\n' + (f' WHERE {where}\n' if where else '') + (f' ORDER BY {dc} DESC' if dc else '')
        if dc: need.append({'v': 'Başlangıç tarihi', 'from': 'İşlemin yapıldığı günden biraz öncesi (TO_TARIH(\'01.11.2026\', \'DD.MM.YYYY\') gibi)'})
        more = []
        opc = next((c for c in OP_COLS if c in colnames), None)
        if opc and dc: more.append({'q': 'Son 7 günde işlem tipine göre kaç kayıt', 'sql': f'SELECT {opc}, COUNT(*)\n  FROM {tk}\n WHERE {dc} >= SYSDATE - 7\n GROUP BY {opc}'})
        notes = []
        if any(v.get('disable') for _, v in writers): notes.append('Trigger başta CORE.FN_GNL_TRIGGERDISABLE(şema, şube) ile şube bazında kapatılabiliyor; UAT\'ta fonksiyon her zaman "kapalı değil" döner (ilk satırı RETURN FALSE).')
        if any('app' in v.get('user', []) for _, v in writers): notes.append('Kullanıcı kolonu FN_LDAP_GETIR_DHG_CONTEXT(\'USERNAME\') ile dolar: uygulamanın oturuma yazdığı kullanıcı kodu; uygulama dışından (Toad, Mirth, job) yapılan değişiklikte boş ya da veritabanı kullanıcısı olur.')
        if any(v.get('status') != 'ENABLED' for _, v in writers): notes.append('Yazan trigger UAT\'ta kapalı (DISABLED): şu an bu tabloya trigger ile kayıt düşmez.')
        if any(v.get('swallow') for _, v in writers): notes.append('Trigger hatayı yutar (WHEN OTHERS THEN NULL): log yazılamazsa asıl işlem yine de tamamlanır, kayıt eksik kalabilir.')
        if t['num_rows'] > 20_000_000: notes.append('Çok büyük tablo: sorguda mutlaka tarih ve anahtar kolonla süzün.')
        if ov.get('notes'): notes.insert(0, ov['notes'])
        rows = t.get('count') if t.get('count') is not None else (t['num_rows'] if t['num_rows'] >= 0 else None)
        cards.append({'key': tk, 'name': ov.get('name') or (t['comment'] or name), 'group': g, 'where': tk, 'kind': 'Tablo (trigger)' if writers else 'Tablo',
                      'what': what, 'examples': ov.get('examples') or sorted(set(ex))[:6], 'who': ov.get('who') or who, 'view': ov.get('view', ''),
                      'cols': ov.get('cols') or cols, 'need': ov.get('need') or [{'v': n['v'], 'from': n['from']} for n in need],
                      'sql': ov.get('sql') or sql, 'more': ov.get('more') or more, 'rows': _fmt_n(rows) if rows is not None else '',
                      'rowsApprox': t.get('count') is None and rows is not None, 'last': (t.get('last') or '')[:10], 'notes': ' '.join(notes),
                      'trg': [k for k, _ in writers], 'readers': pr[:8]})
    for e in extra:
        c = {'examples': [], 'who': [], 'view': '', 'cols': [], 'need': [], 'sql': '', 'more': [], 'rows': '', 'last': '', 'notes': '', 'trg': [], 'readers': []}
        c.update(e); cards.append(c)
    return cards

def build():
    if not os.path.isfile(SNAP): raise SystemExit(f'{SNAP} yok: önce  python codemap.py cm-logs fetch')
    snap = json.load(open(SNAP, encoding='utf-8'))
    cards = _cards()
    d = {'src': f'CM kodu + {snap["env"].upper()} (salt okunur, Merkez) {snap["date"]}; log tabloları, trigger kaynakları ve paketler okundu, SQL\'ler UAT\'de denendi', 'L': cards}
    js = ('// domains/medical/cm/web/data/cm_logs.js: generated by domains/medical/cm/code/logs.py build (do not edit). CM logs for the "Loglar" tab:\n'
          '// what each log records, who writes it (trigger / package / application), columns, which value finds a record and where to get it, tested SQL.\n'
          'const CMLOG=' + json.dumps(d, ensure_ascii=False, separators=(',', ':')) + ';\n')
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    open(OUT, 'w', encoding='utf-8', newline='\n').write(js)
    print(f'{OUT}: {len(cards)} logs ({sum(1 for c in cards if c["trg"])} trigger logs)')

def main(argv):
    if not argv or argv[0] not in ('fetch', 'build', 'check', 'state'):
        print(__doc__); return 1
    env = argv[argv.index('--env') + 1] if '--env' in argv else 'preprod' if argv[0] == 'state' else 'uat'
    return fetch(env) if argv[0] == 'fetch' else check(env) if argv[0] == 'check' else state(env) if argv[0] == 'state' else build()
