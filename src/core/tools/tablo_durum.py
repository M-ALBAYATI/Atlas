"""Table state: how many rows every table of the four projects' column data has in PREPROD and when its last record was written.
Read through Merkez (read only): exact COUNT(*), dictionary statistics for very large tables, and MAX of the audit date columns
(EKLE_TARIH, UPDATE_DATE, CREATED ...); no row data is read. The page's shared tdWhy() (web/core/core.js) turns it into the reasons a
table may be unused (empty / old), the same for Kolon anlamları and Geçişler.

  python -I core/tools/tablo_durum.py [preprod]   -> <app>/web/data/<x>_tablo_durum.js (TDUR_<group>), then codemap.py map

Measure: empty = COUNT(*) is 0. Old = the newest audit date is older than CUT_YEARS years before the reading day; a table with no audit
date column, or too large to read its date without an index, gets no date (only an empty one moves). The name rule (backup / old
copies) is in tdWhy, not here."""
import datetime, json, os, re, sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if ROOT not in sys.path: sys.path.insert(0, ROOT)
MED = os.path.join(ROOT, 'domains', 'medical')

# app -> (column data file, its table, page group, output prefix, schema of bare table names)
APPS = {'cm': ('cm/web/data/cm_columns.js', 'CMCOL', 'cm', 'cm', ''),
        'cmadmin': ('cmadmin/web/data/ad_columns.js', 'ADCOL', 'ad', 'ad', ''),
        'mm': ('mm/web/data/mm_columns.js', 'MMCOL', 'mm', 'mm', ''),
        'enabiz': ('enabiz/web/data/enabiz_cols.js', 'ENCOL', 'en', 'enabiz', 'ENABIZ')}
CUT_YEARS = 2
BIG = 2_000_000          # more rows than this (statistics): no exact count and no unindexed MAX
# columns that record when the row was written or last changed (business dates such as start / expiry / birth are not used)
AUDIT = {'EKLE_TARIH', 'UPDATE_DATE', 'CREATE_TARIH', 'CREATED', 'CREATED_TARIH', 'CREATED_AT', 'CREATION_TARIH', 'EKLENEN_TARIH',
         'GUNCELLENEN_TARIH', 'UPDATED_AT', 'SON_MODIFIED', 'LAST_UPDATE_DATE', 'MODIFIED_DATE', 'ENT_DATE', 'ENT_TARIH', 'GUNCELLENME_DATE',
         'SON_GUNCELLEME_TARIH', 'LOGTARIH', 'LOG_TARIH', 'RECORD_DATED', 'KAYITTARIHI', 'EKLENME_DATED', 'YENI_EKLE_TARIH',
         'YENI_GUNCELLE_TARIH', 'UPD_TARIH', 'INS_DATE', 'DML_TARIH', 'TRANSACTION_DATED', 'ISLEMTARIHI', 'DEGISIKLIK_TARIHI'}
CLOSED = re.compile(r'kapal|ORA-12514|ORA-12541|ORA-01033|ORA-12528|TNS', re.I)
NAME = re.compile(r'[A-Z0-9_$#]+\.[A-Z0-9_$#]+')


def tables(app):
    f, var, _, _, sch = APPS[app]
    txt = open(os.path.join(MED, f), encoding='utf-8').read()
    m = re.search(r'^(?:const|var|let) ' + var + r'=(.*?);?\s*$', txt, re.M)
    return [t[0] if '.' in t[0] or not sch else f'{sch}.{t[0]}' for t in json.loads(m.group(1))['T']]


def chunks(xs, n):
    for i in range(0, len(xs), n): yield xs[i:i + n]


def read(env='preprod'):
    from core.tools.merkez import Merkez
    k = Merkez(env)
    L = {app: [t for t in tables(app) if NAME.fullmatch(t)] for app in APPS}
    allt = sorted({t for v in L.values() for t in v})
    pairs = lambda ts: ', '.join(f"('{t.split('.')[0]}', '{t.split('.')[1]}')" for t in ts)
    stat, dcol, idx = {}, {}, set()
    aud = ', '.join(f"'{c}'" for c in sorted(AUDIT))

    def dic(names):
        for part in chunks(sorted(names), 100):
            for o, t, nr in k.sql(f'select owner, table_name, num_rows from all_tables where (owner, table_name) in ({pairs(part)})', 500):
                stat[f'{o}.{t}'] = int(nr) if str(nr).isdigit() else None
            for o, t, c in k.sql("select owner, table_name, column_name from all_tab_columns where (data_type = 'DATE' or data_type like 'TIMESTAMP%') "
                                 f'and column_name in ({aud}) and (owner, table_name) in ({pairs(part)})', 500):
                dcol.setdefault(f'{o}.{t}', []).append(c)
            for o, t, c in k.sql('select table_owner, table_name, column_name from all_ind_columns where column_position = 1 '
                                 f'and column_name in ({aud}) and (table_owner, table_name) in ({pairs(part)})', 500):
                idx.add((f'{o}.{t}', c))
    dic(allt)
    # a listed name that is not a table here may be the schema's own synonym to a table of another schema: that table is read (a public synonym
    # is not followed: it can point at a different copy)
    src = {t: t for t in allt if t in stat}
    miss = [t for t in allt if t not in stat]
    syn = {}
    for part in chunks(miss, 100):
        for o, n, to, tn in k.sql('select owner, synonym_name, table_owner, table_name from all_synonyms where db_link is null and '
                                  f'(owner, synonym_name) in ({pairs(part)})', 500):
            syn[f'{o}.{n}'] = f'{to}.{tn}'
    dic({v for v in syn.values() if NAME.fullmatch(v)} - set(stat))
    for t, v in syn.items():
        if v in stat: src[t] = v
    out = {t: [None, 0, '', '', '' if src[t] == t else src[t]] for t in src}
    err = {t: "PREPROD'da tablo yok." for t in allt if t not in src}
    real = lambda t: src[t]

    def batch(ts, one, fill):
        """one SELECT per table, joined with UNION ALL; a failing batch is read table by table"""
        try:
            for r in k.sql(' union all '.join(one(t) for t in ts), 500): fill(r)
        except RuntimeError as e:
            if CLOSED.search(str(e)): raise
            if len(ts) == 1: err[ts[0]] = 'Okunamadı.'; return
            for t in ts: batch([t], one, fill)

    def fill_n(r):
        out[r[0]][0] = int(r[1])
    exact = [t for t in out if stat[real(t)] is None or stat[real(t)] <= BIG]
    for t in out:
        if t not in exact: out[t][0], out[t][1] = stat[real(t)], 1
    for i, part in enumerate(chunks(exact, 25)):
        batch(part, lambda t: f"select '{t}', count(*) from {real(t)}", fill_n)
        print(f'  sayım {min((i + 1) * 25, len(exact))}/{len(exact)}', file=sys.stderr, flush=True)

    def fill_d(r):
        if r[1] and r[1] != '1900-01-01': out[r[0]][2] = r[1]
    big = lambda t: stat[real(t)] is not None and stat[real(t)] > BIG
    dt = [t for t in out if dcol.get(real(t)) and out[t][0] and (not big(t) or any((real(t), c) in idx for c in dcol[real(t)]))]
    for t in dt:
        cs = dcol[real(t)] if not big(t) else [c for c in dcol[real(t)] if (real(t), c) in idx]
        out[t][3] = ', '.join(cs)
    for i, part in enumerate(chunks(dt, 15)):
        batch(part, lambda t: f"select '{t}', to_char(greatest({', '.join(f'nvl(cast(max({c}) as date), date \'1900-01-01\')' for c in out[t][3].split(', '))}), 'YYYY-MM-DD') from {real(t)}"
              if ', ' in out[t][3] else f"select '{t}', to_char(nvl(cast(max({out[t][3]}) as date), date '1900-01-01'), 'YYYY-MM-DD') from {real(t)}", fill_d)
        print(f'  tarih {min((i + 1) * 15, len(dt))}/{len(dt)}', file=sys.stderr, flush=True)
    return L, out, err


def write(env, L, out, err):
    tz = datetime.timezone(datetime.timedelta(hours=3))
    now = datetime.datetime.now(tz)
    cut = now.date().replace(year=now.year - CUT_YEARS).isoformat()
    for app, ts in L.items():
        _, _, grp, pfx, _ = APPS[app]
        d = {'env': env.upper(), 'date': now.strftime('%d.%m.%Y %H:%M'), 'cut': cut, 'years': CUT_YEARS,
             'T': {t: out[t] for t in ts if t in out and out[t][0] is not None}, 'err': {t: err[t] for t in ts if t in err}}
        js = ('// generated by core/tools/tablo_durum.py (do not edit). Table state in ' + env.upper() + ': T {table: [rows, 1 = rows from the\n'
              '// dictionary statistics, newest audit date YYYY-MM-DD or "", the audit columns read, the table read when the name is a synonym]}, err {table: why it was not read},\n'
              '// cut = an audit date before this day is old. Read by tdWhy (web/core/core.js) for Kolon anlamları and Geçişler.\n'
              f'const TDUR_{grp}=' + json.dumps(d, ensure_ascii=False, separators=(',', ':')) + ';\n')
        p = os.path.join(MED, app, 'web', 'data', f'{pfx}_tablo_durum.js')
        open(p, 'w', encoding='utf-8', newline='\n').write(js)
        n = d['T']
        print(f'{app}: {len(n)} tablo, boş {sum(1 for v in n.values() if v[0] == 0)}, eski {sum(1 for v in n.values() if v[2] and v[2] < cut)}, '
              f'tarihsiz {sum(1 for v in n.values() if v[0] and not v[2])}, okunamayan {len(d["err"])}')


if __name__ == '__main__':
    env = sys.argv[1] if len(sys.argv) > 1 else 'preprod'
    try: L, out, err = read(env)
    except RuntimeError as e:
        if CLOSED.search(str(e)): print(f'{env.upper()} kapalı: tablo durumu okunmadı, önceki okuma kaldı'); sys.exit(0)
        raise
    write(env, L, out, err)
