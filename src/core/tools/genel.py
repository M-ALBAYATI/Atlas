"""Genel: counts from PREPROD (a copy of the live database) for the Genel tab: when the hospitals are busy, the monthly volume, the
health of the integrations.

  python codemap.py genel state [--env E] [--sure SN]   counts through Merkez (default PREPROD) -> shared/genel/data/genel_state.js;
                                            incremental (CACHE): the newest periods, then missing ones for SN seconds (default 900)
  python codemap.py genel sql [file] [--haric enabiz,ek.form]   the same queries for live as one statement to run in Toad
                                            (default genel_canli.sql; MM and E-Nabız, other databases on live, beside it as
                                            _mm / _enabiz; --haric leaves out a source the live user cannot read)
                                            --parca splits the CM file by source (a slow one does not hold the rest)
                                            --sadece gun (or q43,q44 …) writes only those sources' queries
  python codemap.py genel load <file> […]   their exported results (columns Q, R) -> genel_state.js (env CANLI)
  python codemap.py genel hangfire          only the Hangfire dashboards (ATLAS_HANGFIRE), into the present data file; state reads them too

Only COUNT(*) grouped by a hospital code, a date part or a status code is read: no row data, no person, user or doctor column
(nothing is grouped by one). A closed database (the DBA opens PREPROD) writes nothing: the page keeps the last read and its time.
A source that cannot be read this time keeps its previous figures with their own read time (its "d").

  yogun  weekday (0 = Monday) x hour of the last 13 full weeks (91 days up to yesterday): visits, orders, forms
  ay     per month (the last 24, the current one up to now) and per week (the last 104, Monday first) and hospital: visits,
         admissions, surgeries, prescriptions, lab requests; the page sets each period beside the same period a year before
  ent    per day (the last 30) and per month (the last 12): integration records sent (b), failed (h), waiting (w)
  ek     drug order rejections and their reasons, surgery cancellations, durations and start hours, length of stay, the busiest
         services and forms, order kinds per month, Medula result codes (EK below)
  yon    drug administration on time per hospital, month and service; ÜTS and İTS results per hospital (YON)
  birim  the last 30 days per hospital (visits, admissions, orders, drug administrations, operations) and per hospital and service (BIRIM)
  hf     the Hangfire dashboards of MM ÜTS, E-Nabız and CM integration: 7 days and 24 hours of runs, the recurring jobs (HF_APPS)
  gun    per day (the last 37) and per type: E-Nabız packages, İTS notification types, ÜTS process types, ERP service calls (GUN)
"""
import datetime, json, os, re, sys

from core.config import web_file

OUT = web_file('genel', 'data', 'genel_state.js')
CLOSED = re.compile(r'kapalı ya da erişilemiyor|ORA-(01033|01034|01089|01090|12514|12528|12541|12543|27101)\b')
HOSP = 'select subekodu, subeadi, aktif from KLINIK.FACILITIES order by subekodu'
# PREPROD is a copy of live, brought up to date on weekday mornings (the DBA closes it about 17:45 and opens it 08:00-11:00). Left open
# over a day it is not brought up to date: read then, its "yesterday" would be an older day cut short. The newest patient arrival is
# the time of the copy; only a copy of today is read (user's decision, 21.11.2026).
SNAP = ("select to_char(max(x.GIRTARIH), 'DD.MM.YYYY HH24:MI'), to_char(sysdate, 'DD.MM.YYYY') from PM.PATIENT_MOVEMENT x "
        "where x.GIRTARIH >= sysdate - 10 and x.GIRTARIH <= sysdate")

# (key, table with alias, date column, extra condition): the weekday x hour map
YOGUN = [('muayene', 'PM.PATIENT_MOVEMENT x', 'x.GIRTARIH', "x.TIP = 'O'"),
         ('order', 'KLINIK.PATIENT_REQUEST x', 'x.TARIH', ''),
         ('form', 'KLINIK.PATIENT_MEDICAL x', 'x.TARIH', '')]
# (key, table with alias, date column, hospital column, condition, what is counted): the monthly volume
AY = [('muayene', 'PM.PATIENT_MOVEMENT x', 'x.GIRTARIH', 'x.SUBEKODU', "x.TIP = 'O'", 'count(*)'),
      ('yatis', 'PM.PATIENT_MOVEMENT x', 'x.GIRTARIH', 'x.SUBEKODU', "x.TIP = 'I'", 'count(*)'),
      ('ameliyat', 'KLINIK_AMH.SURGERY_APPOINTMENT x', 'x.TARIH', 'x.SUBEKODU',
       'exists (select 1 from KLINIK_AMH.SURGERY a where a.HASTANO = x.HASTANO and a.SEANSNO = x.SEANSNO)', 'count(*)'),
      ('recete', 'KLINIK.MEDULA_PRESCRIPTION_GONDER x', 'x.EKLE_TARIH', 'x.SUBEKODU', 'x.ERECETENO is not null', 'count(distinct x.ERECETENO)'),
      ('lab', 'KLINIK.REQUESTS x', 'x.TARIH', 'x.SUBEKODU', 'x.SAMPLE_NO is not null', 'count(*)')]
# (key, part, table with alias, date column, status: a CASE giving b / h / w, null = not counted): the integrations; a key with
# several parts (ERP: one per flow) sums them
ENT = [('enabiz', 'gonderim', 'ENABIZ.E_NABIZ_TRANSMISSION x', 'x.TRANSMISSION_DATED',
        "case when x.DURUM = 3 then 'b' when x.DURUM = 2 then 'h' when x.DURUM in (0, 1) then 'w' end"),
       ('uts', 'kullanim', 'STK_DEPO.T_UTS x', 'x.CREATE_TARIH',
        "case when x.IS_SEND in (1, 4) then 'b' when x.IS_SEND in (-1, 2, 5) then 'h' when x.IS_SEND = 0 then 'w' end"),
       ('its', 'bildirim', 'STK_DEPO.T_ITS_BILDIRIM_DETAY x', 'x.CREATE_TARIH',
        "case when x.BILDIRIM_SONUC_KOD = '00000' then 'b' when x.BILDIRIM_SONUC_KOD is not null or x.TRACEY_STATUS = 'E' then 'h' else 'w' end"),
       ('erp', 'ikmal', 'STK_DEPO.T_SUPPLY_ISTEM x', 'x.CREATE_TARIH',
        "case when nvl(x.IS_DELETED, 0) = 1 then null when x.SERVIS_SUCCESS = 1 then 'b' when x.SERVIS_SUCCESS in (0, 2) then 'h' else 'w' end"),
       ('erp', 'satinalma', 'STK_DEPO.T_SATINALMA_ISTEM x', 'x.CREATE_TARIH',
        "case when nvl(x.IS_DELETED, 0) = 1 then null when x.SERVIS_SUCCESS = 1 then 'b' when x.SERVIS_SUCCESS in (0, 2) then 'h' else 'w' end"),
       ('erp', 'iade', 'STK_DEPO.T_TEDARIKCI_IADE_ERP x', 'x.CREATE_TARIH',
        "case when x.IS_GONDER_ERP = 1 then 'b' when x.IS_GONDER_ERP = 0 then 'h' else 'w' end"),
       ('medula', 'recete', 'KLINIK.MEDULA_PRESCRIPTION_GONDER x', 'x.EKLE_TARIH',
        "case when x.IADE_SONUCKODU = '0000' then 'b' when x.IADE_SONUCKODU is not null then 'h' else 'w' end")]
# A record sent again counts once a day (user's decision, 22.11.2026): E-Nabız writes a new transmission per attempt (the record is the
# dataset row it carried, E_NABIZ_TRANSMISSION_DATASET), İTS a new notification per attempt (the record is the product's QR code and the
# notification type). Per day and record: sent if an attempt succeeded, failed if none did and one failed, else waiting. The record key
# is only grouped inside and counted, never read out. ÜTS keeps one row per usage (a retry updates it) and the ERP flows one per request.
DEDUP = {'enabiz': ('ENABIZ.E_NABIZ_TRANSMISSION x left join ENABIZ.E_NABIZ_TRANSMISSION_DATASET z on z.TRANSMISSION_ID = x.ID',
                    "case when z.DATASET_ID is not null then z.BILGILERI_SET_TYPES || '-' || z.DATASET_ID else 'g' || x.ID end",
                    {'k': 'x.DATASET_TYPES'}),
         'its': ('STK_DEPO.T_ITS_BILDIRIM_DETAY x left join STK_DEPO.T_ITS_BILDIRIM_BASLIK y0 on y0.ID = x.ITS_BILDIRIM_BASLIK_ID',
                 "nvl(x.QR_KOD, 'd' || x.ID) || '|' || y0.BILDIRIM_TIP", {'k': 'y0.BILDIRIM_TIP', 'f': 'y0.FACILITY_ID'})}


def _dd(src, lo, hi, cols=(), per='DD'):
    """one row per period and record of a DEDUP source: dt (per DD day, MM month; None: the whole window, no dt), the asked columns
    (k type, f hospital), s its status (b / h / w)"""
    tab, key, C = DEDUP[src]
    dc, st = next((e[3], e[4]) for e in ENT if e[0] == src)
    fl = lambda v: f"max(case when ({st}) = '{v}' then 1 else 0 end)"
    dt = [f"trunc({dc}, '{per}')"] if per else []
    sel = [f'{dt[0]} dt'] if dt else []
    return (f"(select {', '.join(sel + [f'{C[c]} {c}' for c in cols])}, "
            f"case when {fl('b')} = 1 then 'b' when {fl('h')} = 1 then 'h' when {fl('w')} = 1 then 'w' end s "
            f"from {tab} where {dc} >= {lo} and {dc} < {hi} group by {', '.join(dt + [C[c] for c in cols] + [key])}) y")


def _where(*cs): return ' and '.join(c for c in cs if c)


M12, D30, D91 = "add_months(trunc(sysdate, 'MM'), -11)", 'trunc(sysdate) - 30', 'trunc(sysdate) - 91'
_ILAC = ("exists (select 1 from KLINIK.PATIENT_REQUEST h where h.SUBEKODU = d.SUBEKODU and h.SQ_SIPARIS_NO = d.RF_SIPARIS_NO and h.HASTANO = d.HASTANO "
         "and h.SIPARIS_KAFA_TYPES = 'I')")


def _gh(c): return f"mod(trunc({c}) - trunc({c}, 'IW'), 7)", f"to_char({c}, 'HH24')"


def _top(inner, name):
    """the first 20 of a (k, n, p) count with the code's name beside it"""
    return f'select t.k, ({name}) ad, t.n, t.p from ({inner} order by n desc fetch first 20 rows only) t'


def _cmp(tab, dc, kc, cond):
    """the last 30 days (n) beside the 30 before (p), per code"""
    return (f"select {kc} k, sum(case when {dc} >= {D30} then 1 else 0 end) n, sum(case when {dc} < {D30} then 1 else 0 end) p "
            f"from {tab} where " + _where(cond, f'{dc} >= trunc(sysdate) - 60', f'{dc} < trunc(sysdate)') + f' group by {kc}')


_AG, _AH = _gh('x.START_DATED')
_SV = 'select max(s.SERVISADI) from KLINIK.SERVICES s where s.SERVISKODU = t.k'
# the extra counts: key -> [(part, query or [queries tried in turn])]; every part of a key must read, else the key keeps its previous
# read; a name list ("ad": the code tables live in other schemas, in some databases only as the SS_ copy) may stay empty. Only counts,
# averages and code names (reasons, services, forms, order kinds); no free text column (IPTAL_REASON_DETAY, Medula's message).
EK = {
    'ilac': [('ay', "select to_char(d.TARIH, 'YYYY-MM') a, sum(case when d.SIPARIS_DETAIL_STATUSU = 'R' then 1 else 0 end) r, count(*) n "
                    f"from KLINIK.PATIENT_REQUEST_DETAIL d where d.TARIH >= {M12} and d.TARIH < sysdate and {_ILAC} "
                    "group by to_char(d.TARIH, 'YYYY-MM')"),
             ('neden', "select d.RED_NEDENI k, count(*) n from KLINIK.PATIENT_REQUEST_DETAIL d where d.SIPARIS_DETAIL_STATUSU = 'R' "
                       f"and d.TARIH >= {M12} and d.TARIH < sysdate and {_ILAC} group by d.RED_NEDENI"),
             ('ad', [f'select DETAIL_VALUE, max(DETAIL_TANIM) from {t} where FK_DEGER_TANIM = 72 group by DETAIL_VALUE'
                     for t in ('KLINIK.SS_VALUE_TANIM_DETAIL', 'KLINIK_ADM.VALUE_TANIM_DETAIL')])],
    'aml': [('ay', "select to_char(x.TARIH, 'YYYY-MM') a, count(*) n, count(x.IPTAL_REASON) i, "
                   "round(avg(case when x.END_DATED > x.START_DATED and x.END_DATED - x.START_DATED < 1 "
                   "then (x.END_DATED - x.START_DATED) * 1440 end)) dk "
                   f"from KLINIK_AMH.SURGERY_APPOINTMENT x where x.TARIH >= {M12} and x.TARIH < sysdate group by to_char(x.TARIH, 'YYYY-MM')"),
            ('neden', "select x.IPTAL_REASON k, count(*) n from KLINIK_AMH.SURGERY_APPOINTMENT x where x.IPTAL_REASON is not null "
                      f"and x.TARIH >= {M12} and x.TARIH < sysdate group by x.IPTAL_REASON"),
            ('ad', ['select ID, max(NAME) from KLINIK_AMH.OPERATION_IPTAL_REASONS where nvl(LANG_ID, 1) = 1 group by ID']),
            ('saat', f'select {_AG} g, {_AH} s, count(*) n from KLINIK_AMH.SURGERY_APPOINTMENT x where x.START_DATED >= {D91} '
                     f'and x.START_DATED < trunc(sysdate) group by {_AG}, {_AH}')],
    'yatis': [('ay', "select to_char(x.CIKTARIH, 'YYYY-MM') a, count(*) n, round(avg(x.CIKTARIH - x.GIRTARIH), 2) o "
                     f"from PM.PATIENT_MOVEMENT x where x.TIP = 'I' and x.CIKTARIH > x.GIRTARIH and x.CIKTARIH >= {M12} "
                     "and x.CIKTARIH < sysdate group by to_char(x.CIKTARIH, 'YYYY-MM')"),
              ('servis', f'select t.k, ({_SV}) ad, t.n, t.o from '
                         "(select x.SERVISKODU k, count(*) n, round(avg(x.CIKTARIH - x.GIRTARIH), 2) o from PM.PATIENT_MOVEMENT x "
                         f"where x.TIP = 'I' and x.CIKTARIH > x.GIRTARIH and x.CIKTARIH >= {M12} and x.CIKTARIH < sysdate "
                         'group by x.SERVISKODU order by n desc fetch first 20 rows only) t')],
    'servis': [('muayene', _top(_cmp('PM.PATIENT_MOVEMENT x', 'x.GIRTARIH', 'x.SERVISKODU', "x.TIP = 'O'"), _SV))],
    'form': [('top', [_top(_cmp('KLINIK.PATIENT_MEDICAL x', 'x.TARIH', 'x.FORM_ID', ''),
                           f'select max(nvl(f.MENUADI, f.FORMADI)) from {t} f where f.FORM_ID = t.k' if t else 'select null from dual')
                      for t in ('KLINIK.SS_MEDICAL_FORMS', 'KLINIK.MEDICAL_FORMS', '')])],
    'order': [('ay', "select to_char(x.TARIH, 'YYYY-MM') a, x.SIPARIS_KAFA_TYPES k, count(*) n from KLINIK.PATIENT_REQUEST x "
                     f"where x.TARIH >= {M12} and x.TARIH < sysdate group by to_char(x.TARIH, 'YYYY-MM'), x.SIPARIS_KAFA_TYPES"),
              ('ad', [f'select SIPARIS_KAFA_TYPES, max(DISPLAY_ADI) from {t} group by SIPARIS_KAFA_TYPES'
                      for t in ('KLINIK.SS_MEDICAL_SIPARIS_TIPLERI', 'KLINIK.MEDICAL_SIPARIS_TIPLERI')])],
    'medula': [('kod', "select nvl(x.IADE_SONUCKODU, '-') k, count(*) n from KLINIK.MEDULA_PRESCRIPTION_GONDER x "
                       "where x.EKLE_TARIH >= trunc(sysdate) - 29 and x.EKLE_TARIH < sysdate group by nvl(x.IADE_SONUCKODU, '-')")],
    # E-Nabız per package (dataset type) the last 30 days: [type, sent, failed, waiting]; the names come from the E-Nabız code (_EN_AD)
    'enabiz': [('paket', "select y.k k, sum(case when y.s = 'b' then 1 else 0 end) b, sum(case when y.s = 'h' then 1 else 0 end) h, "
                         "sum(case when y.s = 'w' then 1 else 0 end) w from " + _dd('enabiz', 'trunc(sysdate) - 29', 'sysdate', ('k',), None) + " group by y.k")],
}


# Dikkat (unusual days): the last DAYS days per day and per type (E-Nabız package, İTS notification type, ÜTS process type, ERP service),
# [sent, failed, waiting]. The ERP service log (STK_ERP, OBJDB) writes a row per attempt: a document (ENTITY_ID) retried counts once
# a day (user's decision, 22.11.2026): succeeded if any attempt that day succeeded, failed if none did and one failed, waiting if
# it was only started. ENTITY_ID is only grouped inside and counted, never read out (a row without it counts on its own).
DAYS, DCHUNK = 37, 7        # 7 days at a time: types x days stays under Merkez's 500 rows


def _sc(st, v): return f"sum(case when ({st}) = '{v}' then 1 else 0 end)"


_EST = {e[0]: e for e in ENT}
# a table with {lo} / {hi} gets the chunk's own bounds (_gun), so a per-record inner query reads only its days
_YS = (_sc('y.s', 'b'), _sc('y.s', 'h'), _sc('y.s', 'w'))
GUN = [('enabiz', _dd('enabiz', '{lo}', '{hi}', ('k',)), 'y.dt', 'y.k', *_YS),
       ('uts', _EST['uts'][2], _EST['uts'][3], 'x.PROCESS_TIP', _sc(_EST['uts'][4], 'b'), _sc(_EST['uts'][4], 'h'), _sc(_EST['uts'][4], 'w')),
       ('its', _dd('its', '{lo}', '{hi}', ('k',)), 'y.dt', 'y.k', *_YS)]
GUN.append(('erplog', "(select trunc(x.LOG_DATE) d, x.API_ADI a, "
                       "max(case when upper(x.ISTEM_DURUMU) = 'RETURN' and x.IS_SUCCESS = 1 then 1 else 0 end) ok, "
                       "max(case when upper(x.ISTEM_DURUMU) = 'ERROR' or (upper(x.ISTEM_DURUMU) = 'RETURN' and nvl(x.IS_SUCCESS, 0) = 0) then 1 else 0 end) er "
                       "from STK_ERP.T_ERP_SERVIS_LOG x where x.LOG_DATE >= {lo} and x.LOG_DATE < {hi} "
                       "group by trunc(x.LOG_DATE), x.API_ADI, nvl(x.ENTITY_ID, 'r' || x.ID)) y", 'y.d', 'y.a',
            'sum(y.ok)', 'sum(case when y.ok = 0 and y.er = 1 then 1 else 0 end)', 'sum(case when y.ok = 0 and y.er = 0 then 1 else 0 end)'))


# Hangfire: the dashboards of MM's ÜTS service, E-Nabız and CM's integration service (Cplus.Hangfire), read over HTTP (GET only;
# nothing is pressed). Their addresses are not written here: ATLAS_HANGFIRE in the server's environment file, "mm=<url>;enabiz=<url>;cm=<url>".
# Read: the overview's counters, its history graph (7 days per day, 24 hours per hour: succeeded, failed) and the recurring jobs list
# (id, method, cron, next and last execution, the last run's state). The failed jobs page is not read: its exception text may hold row data.
HF_APPS = [('mm', 'MM ÜTS servisi'), ('enabiz', 'E-Nabız'), ('cm', 'CM entegrasyonu')]


def _hf_urls():
    out = {}
    for part in os.environ.get('ATLAS_HANGFIRE', '').split(';'):
        k, _, v = part.partition('=')
        if k.strip() and v.strip(): out[k.strip()] = v.strip().rstrip('/')
    return out


def _hf_get(url):
    import urllib.request
    req = urllib.request.Request(url, headers={'User-Agent': 'Atlas'})
    with urllib.request.urlopen(req, timeout=40) as r: return r.read().decode('utf-8', 'replace')


def _hf_txt(s):
    import html
    return ' '.join(html.unescape(re.sub(r'<[^>]+>', ' ', s)).split())


def _hf_graph(page):
    """history graph -> {YYYY-MM-DDTHH (UTC): [succeeded, failed]}"""
    import html
    m = re.search(r'id="historyGraph"([^>]*)>', page)
    if not m: return {}
    a = m.group(1)
    g = {}
    for i, n in enumerate(('succeeded', 'failed')):
        v = re.search(rf'data-{n}="([^"]*)"', a)
        for k, c in (json.loads(html.unescape(v.group(1))) if v else {}).items():
            g.setdefault(k[:13], [0, 0])[i] += int(c or 0)      # succeeded and failed differ in the fraction of a second
    return g


def _hf_jobs(page):
    """recurring jobs: [[id, method, cron, next (epoch; -1 cannot be scheduled), last (epoch), last state]]"""
    hd = [_hf_txt(h).lower() for h in re.findall(r'<th[^>]*>(.*?)</th>', (re.search(r'<thead>(.*?)</thead>', page, re.S) or [None, ''])[1], re.S)]
    col = {n: hd.index(n) for n in ('id', 'cron', 'job', 'next execution', 'last execution') if n in hd}
    if len(col) < 5: raise ValueError('recurring: tablo başlığı tanınmadı')
    out = []
    for row in re.split(r'<tr class="js-jobs-list-row', page)[1:]:
        tds = re.findall(r'<td[^>]*>(.*?)</td>', row.split('</tr>')[0], re.S)
        if len(tds) < len(hd): continue
        nx, la = tds[col['next execution']], tds[col['last execution']]
        mn, ml = re.search(r'data-moment="(\d+)"', nx), re.search(r'data-moment="(\d+)"', la)
        st = re.search(r'label-state-([a-z]+)', la)
        if st: st = st.group(1)
        else:
            c = re.search(r'background-color:\s*(#[0-9a-fA-F]+)', la)
            st = {'#5cb85c': 'succeeded', '#d9534f': 'failed', '#f0ad4e': 'processing', '#5bc0de': 'scheduled'}.get(c.group(1).lower(), 'other') if c else None
        out.append([_hf_txt(tds[col['id']]), _hf_txt(tds[col['job']]), _hf_txt(tds[col['cron']]),
                    int(mn.group(1)) if mn else (-1 if re.search(r'label-danger', nx) else None), int(ml.group(1)) if ml else None,
                    st if ml else None])
    return out


def _hf_app(base, now):
    home = _hf_get(base + '/?period=week')
    m = {}
    for k, v in re.findall(r'data-metric="(enqueued|failed|retries|recurring|servers):[a-z-]+"[^>]*>([\d.,]*)<', home):
        m[k] = max(m.get(k, 0), int(v.replace('.', '').replace(',', '') or 0))     # a counter is on the page twice, once empty
    ver = re.search(r'Hangfire (\d+\.\d+\.\d+)', home)
    week = sorted(([k[:10], *v] for k, v in _hf_graph(home).items()))
    day = sorted(([k[:13], *v] for k, v in _hf_graph(_hf_get(base + '/?period=day')).items()))
    return {'d': now, 'v': ver.group(1) if ver else '', 'm': m, 'g': week, 's': day, 'j': _hf_jobs(_hf_get(base + '/recurring?count=1000'))}


def _hangfire(old):
    """{key: app} for the dashboards with an address; one that cannot be read keeps its previous read with its error"""
    urls, now, out = _hf_urls(), _now(), {}
    if not urls: return None
    prev = (old.get('hf') or {}).get('a') or {}
    for k, _ in HF_APPS:
        if k not in urls: continue
        try: out[k] = _hf_app(urls[k], now)
        except Exception as e:      # noqa: BLE001 (a dashboard that is down or changed: the reason only, the rest go on)
            print(f'  hangfire {k}: {str(e)[:160]}', file=sys.stderr)
            out[k] = {**(prev.get(k) or {}), 'e': 'Okunamadı.', 'ed': now}
    return {'t': int(datetime.datetime.now().timestamp()), 'a': out}

# Yönetici: drug administration on time (the nurse screen calls a dose late 30 minutes after its planned time; earlier than 30 minutes
# before it is early, user's choice 21.11.2026), per hospital and month, per hospital and per ordering department (REQUESTS.ISTEYENBOLUM; PATIENT_REQUEST.SERVISKODU is mostly empty) for the last 30 days; ÜTS and İTS
# results per hospital (MM's FACILITY_ID is the hospital code). "As needed" orders (SIPARIS_TYPES G) have no planned time and are left out.
# Columns: on time, early, late (given, UYGULANDI_SWC T), not given (UYGULANDI_SWC F).
_IPL = ("case when length(i.UYGULAMA_PLANLAMA_SAATI) = 5 and substr(i.UYGULAMA_PLANLAMA_SAATI, 3, 1) = ':' then trunc(i.UYGULAMA_PLANLAMA_DATED) "
        "+ to_number(substr(i.UYGULAMA_PLANLAMA_SAATI, 1, 2)) / 24 + to_number(substr(i.UYGULAMA_PLANLAMA_SAATI, 4, 2)) / 1440 else i.UYGULAMA_PLANLAMA_DATED end")
_IDF = f"(i.UYGULAMA_DATED - ({_IPL})) * 1440"
_IOK = "i.UYGULANDI_SWC = 'T' and i.UYGULAMA_DATED is not null"
_ICOL = (f"sum(case when {_IOK} and {_IDF} between -30 and 30 then 1 else 0 end) z, sum(case when {_IOK} and {_IDF} < -30 then 1 else 0 end) e, "
         f"sum(case when {_IOK} and {_IDF} > 30 then 1 else 0 end) g, sum(case when i.UYGULANDI_SWC = 'F' then 1 else 0 end) f")
# The order is joined on its primary key (hospital, order number; PREPROD 24.11.2026: joined on the patient number alone a single day
# ran past Merkez's 120 s, on the key in seconds, with the same drug orders). The planned date has no index: the request date (TARIH,
# indexed) is bounded too; a dose is planned from 2,2 days before to 7 days after its request date (PREPROD, 24.11.2026).
_ITAB = ("KLINIK.REQUESTS i join KLINIK.PATIENT_REQUEST h on h.SUBEKODU = i.SUBEKODU and h.SQ_SIPARIS_NO = i.RF_SIPARIS_NO "
         "and h.HASTANO = i.HASTANO")
_ICND = "h.SIPARIS_KAFA_TYPES = 'I' and nvl(h.SIPARIS_TYPES, ' ') <> 'G'"
_ITR = 'i.TARIH >= {lo} - 8 and i.TARIH < {hi} + 3'
_I30 = ("i.UYGULAMA_PLANLAMA_DATED >= trunc(sysdate) - 30 and i.UYGULAMA_PLANLAMA_DATED < trunc(sysdate) and "
        + _ITR.format(lo='trunc(sysdate) - 30', hi='trunc(sysdate)'))
IL_MONTHS, IL_CHUNK = 12, 3      # months of the trend, read 3 at a time (hospitals x months under Merkez's 500 rows)


def _il_ay(a, b):
    m = "trunc(sysdate, 'MM')"
    return (f"select i.SUBEKODU k, to_char(i.UYGULAMA_PLANLAMA_DATED, 'YYYY-MM') ay, {_ICOL} from {_ITAB} where {_ICND} "
            f"and i.UYGULAMA_PLANLAMA_DATED >= add_months({m}, {a}) and i.UYGULAMA_PLANLAMA_DATED < add_months({m}, {b}) "
            f"and i.UYGULAMA_PLANLAMA_DATED < trunc(sysdate) and {_ITR.format(lo=f'add_months({m}, {a})', hi=f'add_months({m}, {b})')} group by i.SUBEKODU, to_char(i.UYGULAMA_PLANLAMA_DATED, 'YYYY-MM')")


_MMS = "case when ({st}) = '{v}' then 1 else 0 end"
YON = [('ilac_sube', f"select i.SUBEKODU k, {_ICOL} from {_ITAB} where {_ICND} and {_I30} group by i.SUBEKODU"),
       ('ilac_servis', f"select t.k, ({_SV}) ad, t.z, t.e, t.g, t.f from (select i.ISTEYENBOLUM k, {_ICOL} from {_ITAB} where {_ICND} and {_I30} "
                       "group by i.ISTEYENBOLUM order by count(*) desc fetch first 60 rows only) t"),
       ('uts_sube', "select x.FACILITY_ID k, " + ', '.join(f"sum({_MMS.format(st=_EST['uts'][4], v=v)}) {v}" for v in 'bhw')
                    + " from STK_DEPO.T_UTS x where x.CREATE_TARIH >= trunc(sysdate) - 30 and x.CREATE_TARIH < trunc(sysdate) group by x.FACILITY_ID"),
       ('its_sube', "select y.f k, " + ', '.join(f"sum(case when y.s = '{v}' then 1 else 0 end) {v}" for v in 'bhw')
                    + " from " + _dd('its', 'trunc(sysdate) - 30', 'trunc(sysdate)', ('f',), None) + " where y.f is not null group by y.f")]


# Yoğun birimler: the last 30 days (today not counted) per hospital, and per hospital and service (its first 30). Only counts: no staff
# column is read, nothing is grouped by a person (user's decision, 21.11.2026: no per-doctor or per-nurse load). The service of a drug
# administration is the ordering department (REQUESTS.ISTEYENBOLUM; PATIENT_REQUEST.SERVISKODU is mostly empty).
_B30 = "{c} >= trunc(sysdate) - 30 and {c} < trunc(sysdate)"
_BAML = 'exists (select 1 from KLINIK_AMH.SURGERY a where a.HASTANO = x.HASTANO and a.SEANSNO = x.SEANSNO)'
# (key, from, hospital column, service column or None, date column, condition)
BIRIM = [('muayene', 'PM.PATIENT_MOVEMENT x', 'x.SUBEKODU', 'x.SERVISKODU', 'x.GIRTARIH', "x.TIP = 'O'"),
         ('yatis', 'PM.PATIENT_MOVEMENT x', 'x.SUBEKODU', 'x.SERVISKODU', 'x.GIRTARIH', "x.TIP = 'I'"),
         ('order', 'KLINIK.PATIENT_REQUEST x', 'x.SUBEKODU', None, 'x.TARIH', ''),
         ('ilac', f'{_ITAB}', 'i.SUBEKODU', 'i.ISTEYENBOLUM', 'i.UYGULAMA_DATED', f"{_ICND} and i.UYGULANDI_SWC = 'T'"),
         ('ameliyat', 'KLINIK_AMH.SURGERY_APPOINTMENT x', 'x.SUBEKODU', None, 'x.TARIH', _BAML)]
BCHUNK = 4      # services per hospital: the hospitals in four groups (by the last character of the code), under Merkez's 500 rows


def _b_sube(tab, hc, dc, cond):
    return f"select {hc} k, count(*) n from {tab} where " + _where(cond, _B30.format(c=dc)) + f" group by {hc}"


def _b_servis(tab, hc, sc, dc, cond, part, parts):
    grp = f'mod(ascii(substr({hc}, -1)), {parts}) = {part}' if parts > 1 else ''
    return (f"select t.k, t.s, (select max(v.SERVISADI) from KLINIK.SERVICES v where v.SERVISKODU = t.s) ad, t.n from "
            f"(select {hc} k, {sc} s, count(*) n, row_number() over (partition by {hc} order by count(*) desc) r from {tab} where "
            + _where(cond, _B30.format(c=dc), grp) + f" group by {hc}, {sc}) t where t.r <= 30")


# Hasta akışı (user's choices, 24.11.2026): daily counts per hospital (the first column the day, then the hospital); the page sums
# them over the window. Only counts, averages as sums and their counts, no person column. Read from AKIS_START on (PREPROD: one week
# at first, then a day more each day up to 30 days). Triage colour, consultation answer time and occupancy per service are not read:
# no source was found (24.11.2026).
AKIS_START = '2026-11-17'
_HT = 'KLINIK.PATIENT_MEDICAL t where t.SUBEKODU = h.SUBEKODU and t.HASTANO = h.HASTANO and t.SIKAYETNO = h.SIKAYETNO'
_HD = "to_char(h.{c}, 'YYYY-MM-DD')"
_HR = 'h.{c} >= {{lo}} and h.{c} < {{hi}} and h.{c} < trunc(sysdate)'
# (key, query, parts by hospital, days in one query, key columns after the day)
AKIS = [
    # emergency: every visit of service 23 (Acil Servis, every visit type); arrivals by hour
    ('acil_saat', f"select {_HD.format(c='GIRTARIH')} p, h.SUBEKODU k, to_char(h.GIRTARIH, 'HH24') s, count(*) n from PM.PATIENT_MOVEMENT h "
                  f"where h.SERVISKODU = '23' and {_HR.format(c='GIRTARIH')} and {{part}} group by {_HD.format(c='GIRTARIH')}, h.SUBEKODU, "
                  "to_char(h.GIRTARIH, 'HH24')", 2, 1, 2),
    # emergency: arrival to the first examination form (Fizik Muayene 304, Hekim İzlem 397) within 24 hours; n, examined, minutes summed
    ('acil_bek', f"select p, k, count(*) n, count(e) m, round(sum((e - g) * 1440)) t from (select {_HD.format(c='GIRTARIH')} p, h.SUBEKODU k, "
                 f"h.GIRTARIH g, (select min(t.TARIH) from {_HT} and t.FORM_ID in (304, 397) and t.TARIH >= h.GIRTARIH and t.TARIH < h.GIRTARIH + 1) e "
                 f"from PM.PATIENT_MOVEMENT h where h.SERVISKODU = '23' and {_HR.format(c='GIRTARIH')} and {{part}}) group by p, k", 1, 1, 1),
    # inpatients at 00:00 of each day (admitted before, not discharged then; a stay open for over a year is left out)
    ('yatak', "select to_char(g.d, 'YYYY-MM-DD') p, x.k, count(*) n from (select ({lo}) + level - 1 d from dual connect by level <= ({hi}) - ({lo})) g "
              "join (select h.SUBEKODU k, h.GIRTARIH gt, h.CIKTARIH ct from PM.PATIENT_MOVEMENT h where h.TIP = 'I' and h.CIKTARIH >= {lo} "
              "and h.GIRTARIH < {hi} and {part} union all select h.SUBEKODU k, h.GIRTARIH gt, h.CIKTARIH ct from PM.PATIENT_MOVEMENT h "
              "where h.TIP = 'I' and h.CIKTARIH is null and h.GIRTARIH < {hi} and h.GIRTARIH >= {lo} - 365 and {part}) x "
              "on x.gt < g.d and (x.ct >= g.d or x.ct is null) where g.d < trunc(sysdate) group by to_char(g.d, 'YYYY-MM-DD'), x.k", 1, 7, 1),
    # discharges and those before noon, per hospital and service
    ('taburcu', f"select {_HD.format(c='CIKTARIH')} p, h.SUBEKODU k, h.SERVISKODU s, count(*) n, "
                "sum(case when to_number(to_char(h.CIKTARIH, 'HH24')) < 12 then 1 else 0 end) o from PM.PATIENT_MOVEMENT h "
                f"where h.TIP = 'I' and {_HR.format(c='CIKTARIH')} and {{part}} group by {_HD.format(c='CIKTARIH')}, h.SUBEKODU, h.SERVISKODU", 4, 1, 2),
    # admissions with the fall risk (811), pressure ulcer (377) and nurse first assessment (4, its pain score) form in the first 24 hours
    ('deger', f"select {_HD.format(c='GIRTARIH')} p, h.SUBEKODU k, count(*) n, "
              + ', '.join(f'sum(case when exists (select 1 from {_HT} and t.FORM_ID = {f} and t.TARIH < h.GIRTARIH + 1) then 1 else 0 end) {c}'
                          for f, c in ((811, 'd'), (377, 'b'), (4, 'a')))
              + f" from PM.PATIENT_MOVEMENT h where h.TIP = 'I' and {_HR.format(c='GIRTARIH')} and {{part}} group by {_HD.format(c='GIRTARIH')}, h.SUBEKODU", 1, 1, 1),
    # discharges with an epikriz (SONUCLAR, report type E, active) written from admission until 24 hours after discharge
    ('epikriz', f"select {_HD.format(c='CIKTARIH')} p, h.SUBEKODU k, count(*) n, sum(case when exists (select 1 from KLINIK.RESULTS s "
                "where s.HASTANO = h.HASTANO and s.TARIH >= {lo} - 60 and s.TARIH < {hi} + 1 and s.TARIH >= h.GIRTARIH and s.TARIH < h.CIKTARIH + 1 "
                f"and s.REPORT_TYPE = 'E' and s.AKTIF = 'T') then 1 else 0 end) m from PM.PATIENT_MOVEMENT h where h.TIP = 'I' and {_HR.format(c='CIKTARIH')} "
                f"and {{part}} group by {_HD.format(c='CIKTARIH')}, h.SUBEKODU", 4, 1, 1),
    # critical laboratory alerts: notified to the doctor, minutes to it; read by the doctor, minutes to it
    ('kritik', "select to_char(n.EKLE_TARIH, 'YYYY-MM-DD') p, n.FACILITY_ID k, count(*) n, "
               "count(case when n.BILDIRIM_TARIH >= n.EKLE_TARIH then 1 end) b, "
               "round(sum(case when n.BILDIRIM_TARIH >= n.EKLE_TARIH then (n.BILDIRIM_TARIH - n.EKLE_TARIH) * 1440 end)) bt, "
               "count(case when n.RAPOR_READ_TARIH >= n.EKLE_TARIH then 1 end) o, "
               "round(sum(case when n.RAPOR_READ_TARIH >= n.EKLE_TARIH then (n.RAPOR_READ_TARIH - n.EKLE_TARIH) * 1440 end)) ot "
               "from KLINIK.RAPOR_BILDIRIM_BILGI n where n.RAPOR_TIP = 'L' and n.EKLE_TARIH >= {lo} and n.EKLE_TARIH < {hi} "
               "and n.EKLE_TARIH < trunc(sysdate) group by to_char(n.EKLE_TARIH, 'YYYY-MM-DD'), n.FACILITY_ID", 1, 7, 1),
    # MM transfer requests (DepoPlus "Transfer Talebi"): shipped (first e-waybill's despatch), hours to it
    ('transfer', "select to_char(r.CREATE_TARIH, 'YYYY-MM-DD') p, r.KAYNAK_SUBE_ID k, count(*) n, count(w.d) m, round(sum((w.d - r.CREATE_TARIH) * 24), 1) t "
                 "from STK_DEPO.T_SUPPLY_ISTEM r left join (select e.SUPPLY_ISTEM_ID id, min(to_date(to_char(e.ACTUAL_DESPATCH_TARIH, 'YYYY-MM-DD') "
                 "|| ' ' || nvl(e.ACTUAL_DESPATCH_ZAMAN, '00:00:00'), 'YYYY-MM-DD HH24:MI:SS')) d from STK_DEPO.T_EWAYBILLS_ERP e "
                 "where e.ACTUAL_DESPATCH_TARIH >= {lo} group by e.SUPPLY_ISTEM_ID) w on w.id = r.ID and w.d >= r.CREATE_TARIH "
                 "where nvl(r.IS_DELETED, 0) = 0 and r.CREATE_TARIH >= {lo} and r.CREATE_TARIH < {hi} and r.CREATE_TARIH < trunc(sysdate) "
                 "group by to_char(r.CREATE_TARIH, 'YYYY-MM-DD'), r.KAYNAK_SUBE_ID", 1, 3, 1)]
# read whole each time: active beds per hospital (out of service left out), transfer requests waiting for shipment per warehouse
AKIS_NOW = [('yatak_say', "select l.FACILITY_CODE k, count(*) n from CORE.V_KONUM_DETAY l where l.ACTIVE = 1 and l.DELETED = 0 "
                          "and l.YATAK_ID is not null and (l.YATAK_DURUM_ID is null or l.YATAK_DURUM_ID <> 7) group by l.FACILITY_CODE"),
            ('transfer_bek', "select w.DEPO_KOD k, max(w.DEPO_ADI) ad, max(w.FACILITY_ID) f, count(*) n, "
                             "sum(case when r.CREATE_TARIH < sysdate - 7 then 1 else 0 end) o from STK_DEPO.T_SUPPLY_ISTEM r "
                             "join STK_DEPO.T_DEPO w on w.ID = r.REQUESTED_DEPO_ID where nvl(r.IS_DELETED, 0) = 0 "
                             "and r.ERP_DURUM = 'Sevkiyat Bekliyor' group by w.DEPO_KOD order by count(*) desc fetch first 60 rows only")]


AKIS_OUT = ('acil', 'yatak', 'taburcu', 'deger', 'epikriz', 'kritik', 'transfer')


def _akis_q(q, lo, hi, part, parts):
    return q.replace('{lo}', lo).replace('{hi}', hi).replace('{part}', _pcond('h.SUBEKODU', part, parts) or '1 = 1')


def _akis(by, now_rows, d, k_of, nm):
    """the page's figures from {key: {day: rows without the day}} and the whole reads; d / k_of(key): read time, missing days"""
    def tot(key, kc):
        H, G = {}, {}
        for day, rs in (by.get(key) or {}).items():
            for r in rs:
                for D, x in ((H, r[0]), (G, day)):
                    v = D.setdefault(x, [0] * (len(r) - kc))
                    for i, y in enumerate(r[kc:]): v[i] += _int(y)
        return [[x, *v] for x, v in H.items()], [[x, *v] for x, v in sorted(G.items())]
    out = {}
    for key, *_ in AKIS:
        if key == 'acil_bek' or by.get(key) is None: continue
        kc = next(a[-1] for a in AKIS if a[0] == key)
        o = {'d': d(key), **({'k': k_of(key)} if k_of(key) else {})}
        if key == 'acil_saat':
            if by.get('acil_bek') is None: continue
            S = {}
            for rs in by[key].values():
                for h, s, n in rs: S[(h, s)] = S.get((h, s), 0) + _int(n)
            r, g = tot('acil_bek', 1)
            out['acil'] = {**o, 'saat': [[h, _int(s), n] for (h, s), n in S.items()], 'r': r, 'g': g,
                           'n': len(by[key]), **({'k': max(k_of(key), k_of('acil_bek'))} if k_of(key) or k_of('acil_bek') else {})}
            continue
        if key == 'yatak':
            out['yatak'] = {**o, 'g': [[day, h, _int(n)] for day, rs in sorted(by[key].items()) for h, n in rs],
                            'b': [[h, _int(n)] for h, n in (now_rows.get('yatak_say') or [])]}
            continue
        if key == 'taburcu':
            S = {}
            for rs in by[key].values():
                for h, s, n, b in rs:
                    v = S.setdefault(s, [0, 0]); v[0] += _int(n); v[1] += _int(b)
            top = sorted(((s, v) for s, v in S.items() if s not in ('', None)), key=lambda kv: -kv[1][0])[:20]
            n2 = nm([s for s, _ in top])
            H, G = {}, {}
            for day, rs in by[key].items():
                for h, s, n, b in rs:
                    for D, x in ((H, h), (G, day)):
                        v = D.setdefault(x, [0, 0]); v[0] += _int(n); v[1] += _int(b)
            out[key] = {**o, 'r': [[h, *v] for h, v in H.items()], 'g': [[x, *v] for x, v in sorted(G.items())],
                        's': [[s, n2(s) or None, *v] for s, v in top]}
            continue
        r, g = tot(key, kc)
        out[key] = {**o, 'r': r, 'g': g, 'n': len(by[key])}
        if key == 'transfer':
            out[key]['bek'] = [[_val(c) for c in row] for row in (now_rows.get('transfer_bek') or [])]
    return out


def _gun(tab, dc, kc, b, h, w, s, c):
    lo, hi = f'trunc(sysdate) - {s}', 'trunc(sysdate) ' + ('+ ' if c >= s else '- ') + str(abs(c - s))
    tab = tab.replace('{lo}', lo).replace('{hi}', hi)
    return (f"select to_char({dc}, 'YYYY-MM-DD') g, {kc} k, {b} b, {h} h, {w} w from {tab} where "
            + _where(f'{dc} >= {lo}', f'{dc} < {hi}', f'{dc} < sysdate')
            + f" group by to_char({dc}, 'YYYY-MM-DD'), {kc}")


def _en_ad():
    """E-Nabız package names {type: name}, as read from the E-Nabız code (enabiz/data/enabiz_columns_deger.json)"""
    p = os.path.join(os.path.dirname(os.path.dirname(OUT)), '..', '..', 'enabiz', 'data', 'enabiz_columns_deger.json')
    try: d = json.load(open(os.path.normpath(p), encoding='utf-8'))
    except (OSError, ValueError): return {}
    def find(o):
        if isinstance(o, dict):
            for k, v in o.items():
                if k == 'E_NABIZ_TRANSMISSION.DATASET_TYPES' and isinstance(v, dict): return v.get('v') or []
                r = find(v)
                if r: return r
        elif isinstance(o, list):
            for v in o:
                r = find(v)
                if r: return r
    return {str(r[0]): r[2] for r in find(d) or [] if len(r) > 2}
MONTHS, CHUNK = 24, 6       # the monthly volume is read 6 months at a time: hospitals x months stays under Merkez's 500 rows
WEEKS, WCHUNK = 104, 9      # the weekly one 9 weeks at a time


LIVE, UAT_AD = False, None


class Closed(Exception): pass


def _now(): return datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=3))).strftime('%d.%m.%Y %H:%M')


def _yogun(k, tab, dc, cond):
    g = f"mod(trunc({dc}) - trunc({dc}, 'IW'), 7)"
    return (f"select {g} g, to_char({dc}, 'HH24') s, count(*) n from {tab} where "
            + _where(cond, f'{dc} >= trunc(sysdate) - 91', f'{dc} < trunc(sysdate)') + f" group by {g}, to_char({dc}, 'HH24')")


def _ay(tab, dc, hc, cond, what, a, b):
    m = "trunc(sysdate, 'MM')"
    return (f"select {hc} k, to_char({dc}, 'YYYY-MM') ay, {what} n from {tab} where "
            + _where(cond, f'{dc} >= add_months({m}, {a})', f'{dc} < add_months({m}, {b})', f'{dc} < sysdate')
            + f" group by {hc}, to_char({dc}, 'YYYY-MM')")


def _hafta(tab, dc, hc, cond, what, a, b):
    w = "trunc(sysdate, 'IW')"
    return (f"select {hc} k, to_char(trunc({dc}, 'IW'), 'YYYY-MM-DD') hf, {what} n from {tab} where "
            + _where(cond, f'{dc} >= {w} + {7 * a}', f'{dc} < {w} + {7 * b}', f'{dc} < sysdate')
            + f" group by {hc}, to_char(trunc({dc}, 'IW'), 'YYYY-MM-DD')")


def _ent(tab, dc, st, fmt, since):
    return (f"select to_char({dc}, '{fmt}') d, {st} s, count(*) n from {tab} where " + _where(f'{dc} >= {since}', f'{dc} < sysdate')
            + f" group by to_char({dc}, '{fmt}'), {st}")


def _old():
    """the previous read (a source that fails now keeps it)"""
    if not os.path.isfile(OUT): return {}
    s = open(OUT, encoding='utf-8').read()
    m = re.search(r'GENEL=(\{.*\});\s*$', s, re.S)
    try: return json.loads(m.group(1)) if m else {}
    except ValueError: return {}


def _write(d):
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    js = ('// generated by core/tools/genel.py state (do not edit). Genel: counts read from PREPROD through Merkez, no row data.\n'
          '// env, date (Turkish time), snap (PREPROD: the newest record, the time of the copy), h [[hospital code, name, 1 active]], yogun {key: {d, n [[weekday 0 = Monday, hour, count]]}},\n'
          '// ay {key: {d, n {YYYY-MM: {hospital code: count}}, w {Monday of the week YYYY-MM-DD: {hospital code: count}}}},\n'
          '// ent {key: {d, g {YYYY-MM-DD: [sent, failed, waiting]}, a {YYYY-MM: [...]},\n'
          '// p {part: [sent, failed, waiting] of the last 30 days}}, ek {key: {d, part: [[row]]}} (EK in genel.py),\n'
          '// gun {key: {d, r [[YYYY-MM-DD, type, sent, failed, waiting (ERP service log: documents a day, "u": "belge")]]}} (GUN in genel.py),\n'
          '// yon {ilac_ay {d, r [[hospital, YYYY-MM, on time, early, late, not given]]}, ilac_sube / ilac_servis (with name) the same for 30 days,\n'
          '// uts_sube / its_sube [[hospital, sent, failed, waiting]]} (YON in genel.py),\n'
          '// birim {sube_<key> {d, r [[hospital, count]]}, servis_<key> {d, r [[hospital, service, name, count]]}} the last 30 days (BIRIM in genel.py),\n'
          '// akis {acil {d, k?, n days, saat [[hospital, hour, arrivals]], r / g [[hospital / day, arrivals, examined, minutes to it]]},\n'
          '// yatak {g [[day, hospital, inpatients at 00:00]], b [[hospital, active beds]]}, taburcu {r / g [[hospital / day, discharges, before noon]],\n'
          '// s [[service, name, discharges, before noon]]}, deger {r / g [[.., admissions, fall risk, pressure ulcer, nurse first assessment in 24 h]]},\n'
          '// epikriz {r / g [[.., discharges, with epikriz]]}, kritik {r / g [[.., alerts, notified, minutes, read, minutes]]},\n'
          '// transfer {r / g [[.., requests, shipped, hours]], bek [[warehouse, name, hospital, waiting, over 7 days]]}} (AKIS in genel.py),\n'
          '// hf {t read epoch, a {app: {d, v, m {counter: n}, g [[day, ok, failed]], s [[hour UTC, ok, failed]], j [[id, method, cron, next, last, state]], e?}}}, err {key: why it was not read this time}. null: never read.\n'
          'const GENEL=' + json.dumps(d or None, ensure_ascii=False, separators=(',', ':')) + ';\n')
    tmp = OUT + '.tmp'
    with open(tmp, 'w', encoding='utf-8', newline='\n') as f: f.write(js)
    os.replace(tmp, OUT)


def _int(x): return int(x) if re.fullmatch(r'-?\d+', str(x).strip()) else 0


def _val(x):
    """a number stays a number, a code or a name a string"""
    t = str(x).strip() if x is not None else ''
    if re.fullmatch(r'-?\d+', t): return int(t)
    if re.fullmatch(r'-?\d*[.,]\d+', t): return float(t.replace(',', '.'))
    return '' if t in ('', 'NULL', 'None') else t


def _ek(rows, old, now):
    out = {}
    for key, parts in EK.items():
        o = {}
        for part, qs in parts:
            r = None
            qs = [qs] if isinstance(qs, str) else qs
            if LIVE and len(qs) > 1:   # live is laid out like UAT: no SS_ copies; the code tables by their owner, not the KLINIK synonym
                qs = [re.sub(r'KLINIK\.(MEDICAL_FORMS|MEDICAL_SIPARIS_TIPLERI)\b', r'KLINIK_ADM.\1', q) for q in qs if 'SS_' not in q][:1]
                if 'VALUE_TANIM_DETAIL' in qs[0]:   # on live a synonym to a copy it cannot read: the names (setup, alike everywhere) from UAT
                    o[part] = [[_val(c) for c in row] for row in (UAT_AD(qs[0]) if UAT_AD else [])]
                    continue
            for i, q in enumerate(qs):
                r = rows(q, 'ek.' + key, quiet=part == 'ad' or i < len(qs) - 1)
                if r is not None: break
            if r is None and part == 'ad': r = []
            if r is None: o = None; break
            o[part] = [[_val(c) for c in row] for row in r]
        out[key] = {'d': now, **o} if o is not None else (old.get('ek') or {}).get(key)
    return out


def _collect(rows, old, now, err):
    """every source through rows(query, key, quiet) -> rows or None (not read)"""
    yogun = {}
    for key, tab, dc, cond in YOGUN:
        r = rows(_yogun(key, tab, dc, cond), 'yogun.' + key)
        yogun[key] = {'d': now, 'n': [[_int(g), _int(s), _int(n)] for g, s, n in r]} if r is not None else (old.get('yogun') or {}).get(key)
    ay = {}
    for key, tab, dc, hc, cond, what in AY:
        n, ok = {}, True
        for a in range(-(MONTHS - 1), 1, CHUNK):
            r = rows(_ay(tab, dc, hc, cond, what, a, min(a + CHUNK, 1)), 'ay.' + key)
            if r is None: ok = False; break
            for h, m, c in r: n.setdefault(m, {})[h or ''] = n.get(m, {}).get(h or '', 0) + _int(c)
        w = {}
        for a in range(-(WEEKS - 1), 1, WCHUNK):
            if not ok: break
            r = rows(_hafta(tab, dc, hc, cond, what, a, min(a + WCHUNK, 1)), 'ay.' + key)
            if r is None: ok = False; break
            for h, m, c in r: w.setdefault(m, {})[h or ''] = w.get(m, {}).get(h or '', 0) + _int(c)
        ay[key] = {'d': now, 'n': n, 'w': w} if ok else (old.get('ay') or {}).get(key)
    ent = {}
    for key, p, tab, dc, st in ENT:
        if key in err: continue
        q = ((lambda lo, per: (_dd(key, lo, 'sysdate', (), per), 'y.dt', 'y.s')) if key in DEDUP else (lambda lo, per: (tab, dc, st)))
        g = rows(_ent(*q('trunc(sysdate) - 29', 'DD'), 'YYYY-MM-DD', 'trunc(sysdate) - 29'), key)
        a = rows(_ent(*q(M12, 'MM'), 'YYYY-MM', M12), key) if g is not None else None
        if g is None or a is None: ent[key] = None; continue
        o = ent.get(key) or {'d': now, 'g': {}, 'a': {}, 'p': {}, **({'t': 1} if key in DEDUP else {})}
        if key not in ent or ent[key] is None: ent[key] = o
        pp = o['p'].setdefault(p, [0, 0, 0])
        for src, dst in ((g, o['g']), (a, o['a'])):
            for d, s, c in src:
                if s not in ('b', 'h', 'w'): continue
                i = 'bhw'.index(s); dst.setdefault(d, [0, 0, 0])[i] += _int(c)
                if dst is o['g']: pp[i] += _int(c)
    for key in {e[0] for e in ENT}:
        if key in err or ent.get(key) is None:          # a part failed: the whole source keeps its previous read
            ent[key] = (old.get('ent') or {}).get(key)
    ek = _ek(rows, old, now)
    if ek.get('enabiz'):
        ek['enabiz']['ad'] = _en_ad()
        if ek['enabiz'].get('d') == now: ek['enabiz']['t'] = 1     # read now: per record (an older read counted transmissions)
    gun = {}
    for key, tab, dc, kc, b, h, w in GUN:
        r, ok = [], True
        for s in range(DAYS - 1, -1, -DCHUNK):
            x = rows(_gun(tab, dc, kc, b, h, w, s, min(DCHUNK, s + 1)), 'gun.' + key)
            if x is None: ok = False; break
            r += [[str(g), _val(k), _int(n1), _int(n2), _int(n3)] for g, k, n1, n2, n3 in x]
        gun[key] = ({'d': now, 'r': r, **({'u': 'belge'} if key == 'erplog' else {'t': 1} if key in DEDUP else {})} if ok
                    else (old.get('gun') or {}).get(key))
    yon, r, ok = {}, [], True
    for a in range(-(IL_MONTHS - 1), 1, IL_CHUNK):
        x = rows(_il_ay(a, min(a + IL_CHUNK, 1)), 'yon.ilac_ay')
        if x is None: ok = False; break
        r += [[_val(k), str(m), *(_int(c) for c in cs)] for k, m, *cs in x]
    yon['ilac_ay'] = {'d': now, 'r': r} if ok else (old.get('yon') or {}).get('ilac_ay')
    for key, q in YON:
        x = rows(q, 'yon.' + key)
        yon[key] = {'d': now, 'r': [[_val(c) for c in row] for row in x]} if x is not None else (old.get('yon') or {}).get(key)
    birim = {}
    for key, tab, hc, sc, dc, cond in BIRIM:
        x = rows(_b_sube(tab, hc, dc, cond), 'birim.' + key)
        birim['sube_' + key] = {'d': now, 'r': [[_val(k), _int(n)] for k, n in x]} if x is not None else (old.get('birim') or {}).get('sube_' + key)
        if not sc: continue
        r, ok = [], True
        for part in range(BCHUNK):
            x = rows(_b_servis(tab, hc, sc, dc, cond, part, BCHUNK), 'birim.' + key)
            if x is None: ok = False; break
            r += [[_val(k), _val(v), _val(ad), _int(n)] for k, v, ad, n in x]
        birim['servis_' + key] = {'d': now, 'r': r} if ok else (old.get('birim') or {}).get('servis_' + key)
    by = {}
    for key, q, *_ in AKIS:      # live: the last 30 days in one statement each (added last: the query ids keep their order)
        x = rows(_akis_q(q, 'trunc(sysdate) - 30', 'trunc(sysdate)', 0, 1), 'akis.' + key)
        if x is None: by[key] = None; continue
        D = by[key] = {}
        for row in x: D.setdefault(str(row[0]), []).append([_val(c) for c in row[1:]])
    nowr = {key: rows(q, 'akis.' + key) for key, q in AKIS_NOW}
    ak = _akis(by, nowr, lambda k: now, lambda k: 0, lambda codes: (lambda s: ''))
    oa = old.get('akis') or {}
    akis = {k: ak.get(k) or oa.get(k) for k in AKIS_OUT}
    return {'yogun': yogun, 'ay': ay, 'ent': ent, 'ek': ek, 'gun': gun, 'yon': yon, 'birim': birim, 'akis': akis}


# ---------------------------------------------------------------------------------------------------------------------------------
# PREPROD reads incrementally (user's decision, 24.11.2026: past periods do not change; counting 12 / 24 months, 104 weeks or 30 days
# again every day ran into Merkez's 120 s call limit). Every series is kept per period (day, month or ISO week) in a cache beside the
# data file (gitignored, CACHE): only counts per period and code, no person column. A run reads the newest periods again (the last 3
# days, the running month and, in its first 5 days, the one before, the last 2 weeks) and then fills periods the cache does not have,
# oldest last, one chunk per source in turn until FILL_SEC is spent; the next run goes on. Periods out of the window are dropped. The
# page's figures (the same shape as a full read) are summed from the cache. A source's "d" is the time its newest period was read and
# "k" the number of its periods not read yet. A period that cannot be read keeps its previous count. Live (genel sql / load) still
# reads every period in one statement (_collect).
CACHE = os.environ.get('CODEMAP_GENEL_CACHE') or web_file('genel', 'data', 'genel_gunluk.json')
FILL_SEC = int(os.environ.get('GENEL_DOLDUR_SN') or 900)
_LBL = {'DD': "to_char({c}, 'YYYY-MM-DD')", 'MM': "to_char({c}, 'YYYY-MM')", 'IW': "to_char(trunc({c}, 'IW'), 'YYYY-MM-DD')"}


def _today():
    return datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=3))).date()


def _label(kind, i, t):
    if kind == 'DD': return (t - datetime.timedelta(days=i)).isoformat()
    if kind == 'IW': return (t - datetime.timedelta(days=t.weekday() + 7 * i)).isoformat()
    y, m = divmod(t.year * 12 + t.month - 1 - i, 12)
    return f'{y:04d}-{m + 1:02d}'


def _bounds(kind, a, b):
    """SQL bounds of the offsets a (newest) .. b (oldest): [lo, hi)"""
    if kind == 'DD': return f'trunc(sysdate) - {b}', f'trunc(sysdate) + {1 - a}'
    if kind == 'IW': return f"trunc(sysdate, 'IW') - {7 * b}", f"trunc(sysdate, 'IW') + {7 * (1 - a)}"
    return f"add_months(trunc(sysdate, 'MM'), {-b})", f"add_months(trunc(sysdate, 'MM'), {1 - a})"


class Src:
    """one incremental series: kind DD / MM / IW, win periods, first offset (0: today counts, 1: from yesterday), q(lo, hi, part,
    parts) -> SQL whose first column is the period's label, parts (a period read in parts: hospitals by the last digit), chunk
    (periods in one query while filling); daily (a month source whose month does not fit in one call: q groups by day, days are
    read daily at a time, kept under 'g' and a month is their sum, its first keys columns the group)"""
    def __init__(self, id, kind, win, first, q, parts=1, chunk=1, recent=None, daily=0, keys=0, start=None):
        self.id, self.kind, self.win, self.first, self.q, self.parts, self.chunk = id, kind, win, first, q, parts, chunk
        self.recent = recent if recent is not None else {'DD': 3, 'IW': 2, 'MM': 1}[kind]
        self.daily, self.keys, self.start = daily, keys, start

    def offs(self):
        if self.daily: return list(range(0, self.win))
        top = self.first + self.win
        if self.start: top = min(top, (_today() - datetime.date.fromisoformat(self.start)).days + 1)     # a day source read from its start day
        return list(range(self.first, top))

    def days(self):
        """the day view of a daily month source"""
        return Src(self.id, 'DD', 0, self.first, self.q, self.parts, self.daily)


def _mdays(lab, t, first):
    """day offsets of a month label, up to the newest counted day"""
    y, m = map(int, lab.split('-'))
    d0, d1 = datetime.date(y, m, 1), datetime.date(y + m // 12, m % 12 + 1, 1) - datetime.timedelta(days=1)
    top = min(d1, t - datetime.timedelta(days=first))
    return [(t - d0).days - i for i in range((top - d0).days + 1)]


def _sum(rs, keys):
    o = {}
    for r in rs:
        v = o.setdefault(tuple(r[:keys]), [0] * (len(r) - keys))
        for i, x in enumerate(r[keys:]): v[i] += _int(x)
    return [[*k, *v] for k, v in o.items()]


def _num(x):
    try: return float(str(x).replace(',', '.')) if x not in ('', None) else 0.0
    except ValueError: return 0.0      # Merkez masks a long run of digits (a long decimal)


def _rng(c, lo, hi, first):
    return f'{c} >= {lo} and {c} < {hi} and {c} < ' + ('sysdate' if first == 0 else 'trunc(sysdate)')


def _pcond(hc, part, parts): return f'mod(ascii(substr({hc}, -1)), {parts}) = {part}' if parts > 1 else ''


def _lq(kind, tab, dc, first, cols, grp, cond=''):
    """select <label>, cols from tab where cond and the range, grouped by the label and grp; {lo} {hi} {part} filled later"""
    L = _LBL[kind].format(c=dc)
    return (f'select {L} p, {cols} from {tab} where ' + _where(cond, _rng(dc, '{lo}', '{hi}', first), '{part}')
            + f' group by {L}' + (f', {grp}' if grp else ''))


def _q(tpl, hc=None):
    return lambda lo, hi, part, parts: tpl.replace('{lo}', lo).replace('{hi}', hi).replace('{part}', (_pcond(hc, part, parts) if hc else '') or '1 = 1')


def _srcs():
    S = []
    for key, tab, dc, cond in YOGUN:
        S.append(Src(f'yogun.{key}', 'DD', 91, 1, _q(_lq('DD', tab, dc, 1, f"to_char({dc}, 'HH24') s, count(*) n", f"to_char({dc}, 'HH24')", cond)), chunk=7))
    for key, tab, dc, hc, cond, what in AY:
        S.append(Src(f'ay.{key}.n', 'MM', MONTHS, 0, _q(_lq('MM', tab, dc, 0, f'{hc} k, {what} n', hc, cond))))
        S.append(Src(f'ay.{key}.w', 'IW', WEEKS, 0, _q(_lq('IW', tab, dc, 0, f'{hc} k, {what} n', hc, cond)), chunk=4))
    for key, p, tab, dc, st in ENT:
        for kind, win in (('DD', 30), ('MM', 12)):
            if key in DEDUP:
                per, L = kind, _LBL[kind].format(c='y.dt')
                tpl = f"select {L} p, y.s s, count(*) n from " + _dd(key, '{lo}', '{hi}', (), per) + f" group by {L}, y.s"
            else: tpl = _lq(kind, tab, dc, 0, f'{st} s, count(*) n', st)
            S.append(Src(f'ent.{key}.{p}.{kind}', kind, win, 0, _q(tpl), chunk=7 if kind == 'DD' else 1))
    for key, tab, dc, kc, b, h, w in GUN:
        L = _LBL['DD'].format(c=dc)
        tpl = (f'select {L} p, {kc} k, {b} b, {h} h, {w} w from {tab} where ' + _where(_rng(dc, '{lo}', '{hi}', 0))
               + f' group by {L}, {kc}')
        S.append(Src(f'gun.{key}', 'DD', DAYS, 0, _q(tpl), chunk=7))
    IC = f'{_ICND} and {_ITR}'
    S.append(Src('yon.ilac_ay', 'MM', IL_MONTHS, 1, _q(_lq('DD', _ITAB, 'i.UYGULAMA_PLANLAMA_DATED', 1, f'i.SUBEKODU k, {_ICOL}', 'i.SUBEKODU', IC)),
                 daily=3, keys=1))
    S.append(Src('yon.ilac', 'DD', 30, 1, _q(_lq('DD', _ITAB, 'i.UYGULAMA_PLANLAMA_DATED', 1, f'i.SUBEKODU k, i.ISTEYENBOLUM s, {_ICOL}, count(*) c',
                                                  'i.SUBEKODU, i.ISTEYENBOLUM', IC), 'i.SUBEKODU'), parts=2))
    S.append(Src('yon.uts_sube', 'DD', 30, 1, _q(_lq('DD', 'STK_DEPO.T_UTS x', 'x.CREATE_TARIH', 1, 'x.FACILITY_ID k, '
                                                     + ', '.join(f"sum({_MMS.format(st=_EST['uts'][4], v=v)}) {v}" for v in 'bhw'), 'x.FACILITY_ID')), chunk=7))
    L = _LBL['DD'].format(c='y.dt')
    S.append(Src('yon.its_sube', 'DD', 30, 1, _q(f"select {L} p, y.f k, " + ', '.join(f"sum(case when y.s = '{v}' then 1 else 0 end) {v}" for v in 'bhw')
                                                 + ' from ' + _dd('its', '{lo}', '{hi}', ('f',), 'DD') + f' where y.f is not null group by {L}, y.f'), chunk=7))
    for key, tab, hc, sc, dc, cond in BIRIM:
        cols, grp = (f'{hc} k, {sc} s, count(*) n', f'{hc}, {sc}') if sc else (f'{hc} k, count(*) n', hc)
        S.append(Src(f'birim.{key}', 'DD', 30, 1, _q(_lq('DD', tab, dc, 1, cols, grp, cond), hc), parts=4 if sc else 1, chunk=1 if sc else 7))
    D, IL = 'd.TARIH', f'KLINIK.PATIENT_REQUEST_DETAIL d'
    S += [Src('ek.ilac.ay', 'MM', 12, 0, _q(_lq('DD', IL, D, 0, "sum(case when d.SIPARIS_DETAIL_STATUSU = 'R' then 1 else 0 end) r, count(*) n", '', _ILAC)),
              daily=7),
          Src('ek.ilac.neden', 'MM', 12, 0, _q(_lq('DD', IL, D, 0, 'd.RED_NEDENI k, count(*) n', 'd.RED_NEDENI', f"d.SIPARIS_DETAIL_STATUSU = 'R' and {_ILAC}")),
              daily=7, keys=1),
          Src('ek.aml.ay', 'MM', 12, 0, _q(_lq('MM', 'KLINIK_AMH.SURGERY_APPOINTMENT x', 'x.TARIH', 0,
                                                "count(*) n, count(x.IPTAL_REASON) i, round(sum(case when x.END_DATED > x.START_DATED and x.END_DATED - x.START_DATED < 1 "
                                                "then (x.END_DATED - x.START_DATED) * 1440 end)) dk, count(case when x.END_DATED > x.START_DATED "
                                                "and x.END_DATED - x.START_DATED < 1 then 1 end) dn", ''))),
          Src('ek.aml.neden', 'MM', 12, 0, _q(_lq('MM', 'KLINIK_AMH.SURGERY_APPOINTMENT x', 'x.TARIH', 0, 'x.IPTAL_REASON k, count(*) n', 'x.IPTAL_REASON',
                                                   'x.IPTAL_REASON is not null'))),
          Src('ek.aml.saat', 'DD', 91, 1, _q(_lq('DD', 'KLINIK_AMH.SURGERY_APPOINTMENT x', 'x.START_DATED', 1, f'{_AH} s, count(*) n', _AH)), chunk=7),
          Src('ek.yatis.ay', 'MM', 12, 0, _q(_lq('MM', 'PM.PATIENT_MOVEMENT x', 'x.CIKTARIH', 0, 'count(*) n, round(sum(x.CIKTARIH - x.GIRTARIH), 2) t', '',
                                                  "x.TIP = 'I' and x.CIKTARIH > x.GIRTARIH"))),
          Src('ek.yatis.servis', 'MM', 12, 0, _q(_lq('MM', 'PM.PATIENT_MOVEMENT x', 'x.CIKTARIH', 0, 'x.SERVISKODU k, count(*) n, round(sum(x.CIKTARIH - x.GIRTARIH), 2) t',
                                                      'x.SERVISKODU', "x.TIP = 'I' and x.CIKTARIH > x.GIRTARIH"))),
          Src('ek.servis.muayene', 'DD', 60, 1, _q(_lq('DD', 'PM.PATIENT_MOVEMENT x', 'x.GIRTARIH', 1, 'x.SERVISKODU k, count(*) n', 'x.SERVISKODU', "x.TIP = 'O'")), chunk=2),
          Src('ek.form.top', 'DD', 60, 1, _q(_lq('DD', 'KLINIK.PATIENT_MEDICAL x', 'x.TARIH', 1, 'x.FORM_ID k, count(*) n', 'x.FORM_ID'), 'x.FORM_ID'), parts=2),
          Src('ek.order.ay', 'MM', 12, 0, _q(_lq('MM', 'KLINIK.PATIENT_REQUEST x', 'x.TARIH', 0, 'x.SIPARIS_KAFA_TYPES k, count(*) n', 'x.SIPARIS_KAFA_TYPES'))),
          Src('ek.medula.kod', 'DD', 30, 0, _q(_lq('DD', 'KLINIK.MEDULA_PRESCRIPTION_GONDER x', 'x.EKLE_TARIH', 0, "nvl(x.IADE_SONUCKODU, '-') k, count(*) n",
                                                    "nvl(x.IADE_SONUCKODU, '-')")), chunk=7)]
    for key, q, parts, chunk, _ in AKIS:
        S.append(Src(f'akis.{key}', 'DD', 30, 1, lambda lo, hi, part, n, q=q: _akis_q(q, lo, hi, part, n), parts=parts, chunk=chunk, start=AKIS_START))
    return S


def _cache():
    try: return json.load(open(CACHE, encoding='utf-8'))
    except (OSError, ValueError): return {}


def _cache_write(c):
    os.makedirs(os.path.dirname(CACHE), exist_ok=True)
    tmp = CACHE + '.tmp'
    with open(tmp, 'w', encoding='utf-8') as f: json.dump(c, f, ensure_ascii=False, separators=(',', ':'))
    os.replace(tmp, CACHE)


def _seed(c, old, t, S):
    """a period the cache does not have but the data file does (an earlier full read, a live load) is taken from the file"""
    def put(id, lab, rows, d):
        e = c.setdefault(id, {'p': {}, 'r': {}})
        if lab not in e['r']: e['p'][lab], e['r'][lab] = rows, d
    labs = {s.id: {_label(s.kind, i, t) for i in s.offs()} for s in S}
    for key, o in (old.get('ay') or {}).items():
        if not o: continue
        for part, kind in (('n', 'n'), ('w', 'w')):
            id = f'ay.{key}.{kind}'
            for lab, hs in (o.get(part) or {}).items():
                if lab in labs.get(id, ()) and lab < _label('MM' if part == 'n' else 'IW', 0, t): put(id, lab, [[h, n] for h, n in hs.items()], o['d'])
    for key, o in (old.get('ent') or {}).items():
        ps = [e[1] for e in ENT if e[0] == key]
        if not o or len(ps) != 1: continue        # a source of several parts keeps no per-part day: read again
        for part, kind in (('g', 'DD'), ('a', 'MM')):
            id = f'ent.{key}.{ps[0]}.{kind}'
            for lab, v in (o.get(part) or {}).items():
                if lab in labs.get(id, ()) and lab < _label(kind, 0, t) and not (kind == 'DD' and lab >= _label('DD', 2, t)):
                    put(id, lab, [[s, n] for s, n in zip('bhw', v) if n], o['d'])
    for key, o in (old.get('gun') or {}).items():
        if not o: continue
        by = {}
        for d, k, b, h, w in o.get('r') or []: by.setdefault(d, []).append([k, b, h, w])
        for lab, rows in by.items():
            if lab in labs.get(f'gun.{key}', ()) and lab < _label('DD', 2, t): put(f'gun.{key}', lab, rows, o['d'])
    o = (old.get('yon') or {}).get('ilac_ay')
    if o:
        by = {}
        for k, m, *cs in o.get('r') or []: by.setdefault(m, []).append([k, *cs])
        for lab, rows in by.items():
            if lab in labs['yon.ilac_ay'] and lab < _label('MM', 0, t): put('yon.ilac_ay', lab, rows, o['d'])
    for key, part, f in (('ilac', 'ay', lambda r: [r[1], r[2]]), ('order', 'ay', None)):
        o = (old.get('ek') or {}).get(key)
        if not o: continue
        by = {}
        for r in o.get(part) or []: by.setdefault(r[0], []).append(f(r) if f else r[1:])
        id = f'ek.{key}.{part}'
        for lab, rows in by.items():
            if lab in labs[id] and lab < _label('MM', 0, t): put(id, lab, rows, o['d'])


SURE = {}      # seconds per source in this run (GENEL_SURE=1 prints them)


def _read(rows, s, a, b, t, out):
    """offsets a..b of a source in one query (each part on its own); out[label] = rows without the label; False if not read"""
    lo, hi = _bounds(s.kind, a, b)
    got = {_label(s.kind, i, t): [] for i in range(a, b + 1)}
    import time
    for part in range(s.parts):
        t0 = time.time()
        r = rows(s.q(lo, hi, part, s.parts), s.id)
        SURE[s.id] = SURE.get(s.id, 0) + time.time() - t0
        if r is None: return False
        if len(r) >= 500:                    # Merkez's row limit: the read is cut; fewer periods per query
            if b > a:
                m = (a + b) // 2
                return _read(rows, s, a, m, t, out) and _read(rows, s, m + 1, b, t, out)
            print(f'  {s.id}: bir dönem 500 satırı geçti', file=sys.stderr); return False
        for row in r:
            if str(row[0]) in got: got[str(row[0])].append([_val(c) for c in row[1:]])
    out.update(got)
    return True


def _runs(offs, chunk):
    """contiguous offsets in runs of at most chunk: [(newest, oldest)]"""
    out, cur = [], []
    for i in sorted(offs):
        if cur and (i != cur[-1] + 1 or len(cur) >= chunk): out.append((cur[0], cur[-1])); cur = []
        cur.append(i)
    if cur: out.append((cur[0], cur[-1]))
    return out


def _incremental(rows, old, now, err, fill_sec=None):
    """every incremental source: the newest periods, then the missing ones until the time is spent; returns the cache"""
    import time
    t, S, c = _today(), _srcs(), _cache()
    _seed(c, old, t, S)
    cur = {_label('MM', 0, t)} | ({_label('MM', 1, t)} if t.day <= 5 else set())

    def need(s):
        """daily: the months to sum from days (the running ones and those not read), their day offsets"""
        e = c[s.id]
        ms = [m for m in (_label('MM', i, t) for i in s.offs()) if m in cur or m not in e['r']]
        return ms, [d for m in ms for d in _mdays(m, t, s.first)]

    def store(s, got):
        e = c[s.id]
        if not s.daily:
            for k, v in got.items(): e['p'][k], e['r'][k] = v, now
            return
        g, gr = e.setdefault('g', {}), e.setdefault('gr', {})
        for k, v in got.items(): g[k], gr[k] = v, now

    def months(s):
        """a month whose every day is read is their sum; days of finished months are dropped"""
        e, (ms, _) = c[s.id], need(s)
        g, gr = e.setdefault('g', {}), e.setdefault('gr', {})
        for m in ms:
            ls = [_label('DD', d, t) for d in _mdays(m, t, s.first)]
            if ls and all(l in g for l in ls):
                e['p'][m], e['r'][m] = _sum([r for l in ls for r in g[l]], s.keys), max((gr[l] for l in ls), key=_dkey)
        keep = set(need(s)[0]) | cur
        for l in [l for l in g if l[:7] not in keep]: g.pop(l, None); gr.pop(l, None)

    for s in S:
        e = c.setdefault(s.id, {'p': {}, 'r': {}})
        keep = {_label(s.kind, i, t) for i in s.offs()}
        for k in [k for k in e['r'] if k not in keep]: e['p'].pop(k, None); e['r'].pop(k, None)
        if s.daily: rd, rec = s.days(), list(range(s.first, s.first + 3))
        else: rd, rec = s, list(range(s.first, s.first + s.recent)) + ([1] if s.kind == 'MM' and t.day <= 5 and s.first == 0 else [])
        for a, b in _runs(rec, rd.chunk if s.kind != 'MM' or s.daily else 2):
            got = {}
            if _read(rows, rd, a, b, t, got):
                store(s, got)
                err.pop(s.id, None)
    end = time.time() + (FILL_SEC if fill_sec is None else fill_sec)
    todo = {s.id: _runs([d for d in need(s)[1] if _label('DD', d, t) not in c[s.id].get('g', {})], s.daily) if s.daily
            else _runs([i for i in s.offs() if _label(s.kind, i, t) not in c[s.id]['r']], s.chunk) for s in S}
    bad = set()
    while time.time() < end and any(todo.values()):
        for s in S:
            if not todo[s.id] or s.id in bad or time.time() >= end: continue
            a, b = todo[s.id].pop(0)
            got = {}
            if _read(rows, s.days() if s.daily else s, a, b, t, got): store(s, got)
            else: bad.add(s.id); todo[s.id] = []      # a source that fails now is tried again next run
        if all(not v or k in bad for k, v in todo.items()): break
    for s in S:
        if s.daily: months(s)
    _cache_write(c)
    return c, t, S


def _win(c, s, t, offs=None):
    """{label: rows} of a source's window (or of the given offsets), its 'd' and how many periods are missing"""
    e = c.get(s.id) or {'p': {}, 'r': {}}
    labs = [_label(s.kind, i, t) for i in (offs or s.offs())]
    p = {l: e['p'][l] for l in labs if l in e['r']}
    newest = next((e['r'][l] for l in labs if l in e['r']), None)
    return p, newest, sum(1 for l in labs if l not in e['r'])


def _meta(d, k): return {'d': d, **({'k': k} if k else {})}


def _dkey(d): return datetime.datetime.strptime(d, '%d.%m.%Y %H:%M')


def _names(rows, c, kind, codes, qs):
    """code -> name for the codes the cache has no name for; qs: queries tried in turn, {in} the code list"""
    ad = c.setdefault('ad', {}).setdefault(kind, {})
    need = [x for x in {str(x) for x in codes if x not in ('', None)} if x not in ad]
    for i in range(0, len(need), 400):
        lst = ', '.join("'" + x.replace("'", "''") + "'" for x in need[i:i + 400])
        for j, q in enumerate(qs):
            r = rows(q.replace('{in}', lst), 'ad.' + kind, quiet=True)
            if r is not None:
                for k, n in r: ad[str(_val(k))] = str(n) if n not in (None, '') else ''
                break
    return lambda k: ad.get(str(k), '')


def _wk(lab): return datetime.date.fromisoformat(lab).weekday()


def _collect_inc(rows, old, now, err, fill_sec=None):
    """the page's figures from the incremental cache (same shape as _collect)"""
    c, t, S = _incremental(rows, old, now, err, fill_sec)
    by = {s.id: s for s in S}
    W = lambda id, offs=None: _win(c, by[id], t, offs)
    O = lambda part, key: (old.get(part) or {}).get(key)
    SV = ['select SERVISKODU, max(SERVISADI) from KLINIK.SERVICES where SERVISKODU in ({in}) group by SERVISKODU']
    yogun = {}
    for key, *_ in YOGUN:
        p, d, k = W(f'yogun.{key}')
        if not d: yogun[key] = O('yogun', key); continue
        n = {}
        for lab, rs in p.items():
            for h, x in rs: n[(_wk(lab), _int(h))] = n.get((_wk(lab), _int(h)), 0) + _int(x)
        yogun[key] = {**_meta(d, k), 'n': [[g, h, x] for (g, h), x in sorted(n.items())]}
    ay = {}
    for key, *_ in AY:
        (pn, dn, kn), (pw, dw, kw) = W(f'ay.{key}.n'), W(f'ay.{key}.w')
        if not dn and not dw: ay[key] = O('ay', key); continue
        f = lambda p: {lab: {(str(h) if h != '' else ''): _int(x) for h, x in rs} for lab, rs in p.items() if rs}
        ay[key] = {**_meta(dn or dw, kn + kw), 'n': f(pn), 'w': f(pw)}
    ent = {}
    for key in dict.fromkeys(e[0] for e in ENT):
        parts = [e[1] for e in ENT if e[0] == key]
        res = [(W(f'ent.{key}.{p}.DD'), W(f'ent.{key}.{p}.MM')) for p in parts]
        if not all(g[1] and a[1] for g, a in res): ent[key] = O('ent', key); continue
        o = {'g': {}, 'a': {}, 'p': {}, **({'t': 1} if key in DEDUP else {})}
        for p, ((pg, dg, kg), (pa, da, ka)) in zip(parts, res):
            pp = o['p'].setdefault(p, [0, 0, 0])
            for src, dst in ((pg, o['g']), (pa, o['a'])):
                for lab, rs in src.items():
                    for st, n in rs:
                        if st not in ('b', 'h', 'w'): continue
                        i = 'bhw'.index(st); dst.setdefault(lab, [0, 0, 0])[i] += _int(n)
                        if dst is o['g']: pp[i] += _int(n)
        o.update(_meta(min((x[0][1] for x in res), key=_dkey), sum(x[0][2] + x[1][2] for x in res)))
        ent[key] = o
    ek = {}
    for key in EK:
        ek[key] = O('ek', key)
    def ekd(*ids):
        ws = [W(i) for i in ids]
        return ws, (min((w[1] for w in ws), key=_dkey) if all(w[1] for w in ws) else None), sum(w[2] for w in ws)
    (wa, wn), d, k = ekd('ek.ilac.ay', 'ek.ilac.neden')
    if d:
        R = {}
        for rs in wn[0].values():
            for x, n in rs: R[x] = R.get(x, 0) + _int(n)
        ad = (O('ek', 'ilac') or {}).get('ad') or []
        ek['ilac'] = {**_meta(d, k), 'ay': [[lab, *rs[0]] for lab, rs in sorted(wa[0].items()) if rs], 'neden': [[x, n] for x, n in R.items()], 'ad': ad}
    (wa, wn, ws), d, k = ekd('ek.aml.ay', 'ek.aml.neden', 'ek.aml.saat')
    if d:
        R, H = {}, {}
        for rs in wn[0].values():
            for x, n in rs: R[x] = R.get(x, 0) + _int(n)
        for lab, rs in ws[0].items():
            for h, n in rs: H[(_wk(lab), _int(h))] = H.get((_wk(lab), _int(h)), 0) + _int(n)
        ayr = [[lab, _int(n), _int(i), round(_num(dk) / _int(dn)) if _int(dn) and dk not in ('', None) else ''] for lab, rs in sorted(wa[0].items()) if rs
               for n, i, dk, dn in rs[:1]]
        ek['aml'] = {**_meta(d, k), 'ay': ayr, 'neden': [[x, n] for x, n in R.items()],
                     'ad': (O('ek', 'aml') or {}).get('ad') or [], 'saat': [[g, h, n] for (g, h), n in sorted(H.items())]}
    (wa, wsv), d, k = ekd('ek.yatis.ay', 'ek.yatis.servis')
    if d:
        T = {}
        for rs in wsv[0].values():
            for x, n, tt in rs: v = T.setdefault(x, [0, 0.0]); v[0] += _int(n); v[1] += _num(tt)
        top = sorted(T.items(), key=lambda kv: -kv[1][0])[:20]
        nm = _names(rows, c, 'servis', [x for x, _ in top], SV)
        ek['yatis'] = {**_meta(d, k), 'ay': [[lab, _int(rs[0][0]), round(_num(rs[0][1]) / _int(rs[0][0]), 2) if _int(rs[0][0]) else 0]
                                             for lab, rs in sorted(wa[0].items()) if rs],
                       'servis': [[x, nm(x), n, round(tt / n, 2) if n else 0] for x, (n, tt) in top]}
    for key, part, sid, qs in (('servis', 'muayene', 'ek.servis.muayene', ('servis', SV)),
                               ('form', 'top', 'ek.form.top', ('form', [f'select f.FORM_ID, max(nvl(f.MENUADI, f.FORMADI)) from {tb} f where f.FORM_ID in ({{in}}) group by f.FORM_ID'
                                                                       for tb in ('KLINIK.SS_MEDICAL_FORMS', 'KLINIK.MEDICAL_FORMS')]))):
        s = by[sid]
        (p1, d, k1), (p2, _, k2) = W(sid, range(1, 31)), W(sid, range(31, 61))
        if not d: continue
        N, P = {}, {}
        for p, D in ((p1, N), (p2, P)):
            for rs in p.values():
                for x, n in rs: D[x] = D.get(x, 0) + _int(n)
        top = sorted(N.items(), key=lambda kv: -kv[1])[:20]
        nm = _names(rows, c, qs[0], [x for x, _ in top], qs[1])
        ek[key] = {**_meta(d, k1 + k2), part: [[x, nm(x) or None, n, P.get(x, 0)] for x, n in top]}
    (wo,), d, k = ekd('ek.order.ay')
    if d:
        ek['order'] = {**_meta(d, k), 'ay': [[lab, x, _int(n)] for lab, rs in sorted(wo[0].items()) for x, n in rs], 'ad': (O('ek', 'order') or {}).get('ad') or []}
    (wm,), d, k = ekd('ek.medula.kod')
    if d:
        R = {}
        for rs in wm[0].values():
            for x, n in rs: R[x] = R.get(x, 0) + _int(n)
        ek['medula'] = {**_meta(d, k), 'kod': [[x, n] for x, n in R.items()]}
    for key, parts in EK.items():           # the code name lists (setup tables) and E-Nabız: read whole, as before
        for part, qs in parts:
            if part != 'ad' and key != 'enabiz': continue
            qs = [qs] if isinstance(qs, str) else qs
            r = None
            for i, q in enumerate(qs):
                r = rows(q, 'ek.' + key, quiet=part == 'ad' or i < len(qs) - 1)
                if r is not None: break
            if key == 'enabiz':
                ek['enabiz'] = {'d': now, 'paket': [[_val(x) for x in row] for row in r], 't': 1} if r is not None else O('ek', 'enabiz')
            elif r is not None and ek.get(key): ek[key][part] = [[_val(x) for x in row] for row in r]
    if ek.get('enabiz'): ek['enabiz']['ad'] = _en_ad()
    gun = {}
    for key, *_ in GUN:
        p, d, k = W(f'gun.{key}')
        if not d: gun[key] = O('gun', key); continue
        gun[key] = {**_meta(d, k), 'r': [[lab, *row] for lab, rs in sorted(p.items()) for row in rs],
                    **({'u': 'belge'} if key == 'erplog' else {'t': 1} if key in DEDUP else {})}
    yon = {}
    p, d, k = W('yon.ilac_ay')
    yon['ilac_ay'] = {**_meta(d, k), 'r': [[row[0], lab, *row[1:5]] for lab, rs in sorted(p.items()) for row in rs]} if d else O('yon', 'ilac_ay')
    p, d, k = W('yon.ilac')
    if d:
        H, V = {}, {}
        for rs in p.values():
            for h, sv, z, e_, g, f, n in rs:
                for D, x in ((H, h), (V, sv)):
                    v = D.setdefault(x, [0, 0, 0, 0, 0])
                    for i, y in enumerate((z, e_, g, f, n)): v[i] += _int(y)
        top = sorted(V.items(), key=lambda kv: -kv[1][4])[:60]
        nm = _names(rows, c, 'servis', [x for x, _ in top], SV)
        yon['ilac_sube'] = {**_meta(d, k), 'r': [[x, *v[:4]] for x, v in H.items()]}
        yon['ilac_servis'] = {**_meta(d, k), 'r': [[x, nm(x) or None, *v[:4]] for x, v in top]}
    else: yon['ilac_sube'], yon['ilac_servis'] = O('yon', 'ilac_sube'), O('yon', 'ilac_servis')
    for key in ('uts_sube', 'its_sube'):
        p, d, k = W(f'yon.{key}')
        if not d: yon[key] = O('yon', key); continue
        H = {}
        for rs in p.values():
            for h, b, hh, w in rs:
                v = H.setdefault(h, [0, 0, 0]); v[0] += _int(b); v[1] += _int(hh); v[2] += _int(w)
        yon[key] = {**_meta(d, k), 'r': [[x, *v] for x, v in H.items()], **({'t': 1} if key == 'its_sube' else {})}
    birim = {}
    for key, tab, hc, sc, dc, cond in BIRIM:
        p, d, k = W(f'birim.{key}')
        if not d:
            birim['sube_' + key] = (old.get('birim') or {}).get('sube_' + key)
            if sc: birim['servis_' + key] = (old.get('birim') or {}).get('servis_' + key)
            continue
        H, V = {}, {}
        for rs in p.values():
            for row in rs:
                h, n = row[0], _int(row[-1])
                H[h] = H.get(h, 0) + n
                if sc: V[(h, row[1])] = V.get((h, row[1]), 0) + n
        birim['sube_' + key] = {**_meta(d, k), 'r': [[h, n] for h, n in H.items()]}
        if sc:
            per = {}
            for (h, sv), n in V.items(): per.setdefault(h, []).append((sv, n))
            top = [(h, sv, n) for h, l in per.items() for sv, n in sorted(l, key=lambda x: -x[1])[:30]]
            nm = _names(rows, c, 'servis', [sv for _, sv, _ in top], SV)
            birim['servis_' + key] = {**_meta(d, k), 'r': [[h, sv, nm(sv) or None, n] for h, sv, n in top]}
    ab, dd, kk, oa = {}, {}, {}, old.get('akis') or {}
    for key, *_ in AKIS:
        p, d, k = W(f'akis.{key}')
        ab[key], dd[key], kk[key] = (p if d else None), d, k
    nowr = {key: rows(q, 'akis.' + key) for key, q in AKIS_NOW}
    if nowr['yatak_say'] is None: nowr['yatak_say'] = (oa.get('yatak') or {}).get('b')
    if nowr['transfer_bek'] is None: nowr['transfer_bek'] = (oa.get('transfer') or {}).get('bek')
    ak = _akis(ab, nowr, dd.get, lambda k: kk.get(k) or 0, lambda codes: _names(rows, c, 'servis', codes, SV))
    akis = {k: ak.get(k) or oa.get(k) for k in AKIS_OUT}
    _cache_write(c)
    return {'yogun': yogun, 'ay': ay, 'ent': ent, 'ek': ek, 'gun': gun, 'yon': yon, 'birim': birim, 'akis': akis}


def _hosp(r): return [[c, n, 1 if a == 'T' else 0] for c, n, a in r]


def _say(d, err):
    print(f"genel: {sum(1 for v in d['yogun'].values() if v)} yoğunluk, {sum(1 for v in d['ay'].values() if v)} hacim, "
          f"{sum(1 for v in d['ent'].values() if v)} entegrasyon, {sum(1 for v in d['ek'].values() if v)} ek kaynak, "
          f"{sum(1 for v in d['gun'].values() if v)} günlük tür kırılımı, "
          f"{sum(1 for v in d['yon'].values() if v)} yönetici kaynağı, {sum(1 for v in (d.get('birim') or {}).values() if v)} birim kaynağı, "
          f"{sum(1 for v in (d.get('akis') or {}).values() if v)} hasta akışı kaynağı okundu; okunamayan {len(err)}"
          + (f' ({", ".join(sorted(err))})' if err else ''))


def state(env, fill_sec=None):
    from core.tools.merkez import Merkez
    E = env.upper()
    old = _old()
    hf = _hangfire(old)

    def keep(msg, code):
        if hf is not None and old: _write({**old, 'hf': hf}); msg += ' (Hangfire okundu)'
        print(msg, file=sys.stderr if code else sys.stdout)
        return code
    try:
        k = Merkez(env)
        snap, today = (list(k.sql(SNAP)[0]) + [None, None])[:2]
        if not snap or str(snap)[:10] != str(today)[:10]:
            return keep(f'{E} bugün güncellenmemiş (en yeni kayıt {snap or "yok"}): genel istatistik okunmadı, önceki okuma kaldı', 0)
        hosp = _hosp(k.sql(HOSP))
    except OSError as e: return keep(f"Merkez'a ulaşılamadı ({str(e)[:160]}); önceki okuma kaldı", 1)
    except RuntimeError as e:
        if CLOSED.search(str(e)): return keep(f'{E} kapalı: genel istatistik okunmadı, önceki okuma kaldı', 0)
        return keep(f'{E} okunamadı ({str(e)[:200]}); önceki okuma kaldı', 1)
    now, err = _now(), {}

    def rows(q, key, quiet=False):
        try: return k.sql(q)
        except RuntimeError as e:
            if CLOSED.search(str(e)): raise Closed()
            if quiet: return None
            err[key] = 'Tablo bulunamadı.' if re.search(r'ORA-00942|ORA-00904', str(e)) else 'Okunamadı.'
            print(f'  {key}: {str(e)[:160]}', file=sys.stderr)
            return None

    try: d = _collect_inc(rows, old, now, err, fill_sec)
    except Closed: return keep(f'{E} kapandı: genel istatistik yarım kaldı, önceki okuma kaldı', 0)
    if not any([*d['yogun'].values(), *d['ay'].values(), *d['ent'].values()]):
        return keep(f'{E}: hiçbir kaynak okunamadı, önceki okuma kaldı', 1)
    _write({'env': E, 'date': now, 'snap': snap, 'h': hosp, **d, 'err': err, 'hf': hf if hf is not None else old.get('hf')})
    _say(d, err)
    if os.environ.get('GENEL_SURE'):
        print('genel süre (sn): ' + ', '.join(f'{k} {v:.0f}' for k, v in sorted(SURE.items(), key=lambda kv: -kv[1])) + f'; toplam {sum(SURE.values()):.0f}')
    return 0


# Live: Merkez has no connection to it. "sql" writes every query as one statement (one WITH, a UNION ALL of two columns: the
# query's id and its row joined with |) to run in Toad; "load" reads the exported result (CSV or the copied grid) into the page's
# data file. Live reads each period in one query and the code names from KLINIK_ADM's own tables (laid out like UAT).
def _live():
    global CHUNK, WCHUNK, DCHUNK, IL_CHUNK, BCHUNK, LIVE
    CHUNK, WCHUNK, DCHUNK, IL_CHUNK, BCHUNK, LIVE = MONTHS, WEEKS, DAYS, IL_MONTHS, 1, True


def _ncol(q):
    """columns of the top-level select list"""
    d, n, inq, i = 0, 1, False, q.lower().index('select') + 6
    while i < len(q):
        c = q[i]
        if c == "'": inq = not inq
        elif not inq:
            if c == '(': d += 1
            elif c == ')': d -= 1
            elif d == 0 and c == ',': n += 1
            elif d == 0 and q[i:i + 6].lower() == ' from ': return n
        i += 1
    raise ValueError(q[:80])


def _ids():
    """query -> (id, source key); the ids never depend on what is left out"""
    _live()
    ids = {HOSP: ('q01', 'h')}

    def rows(q, key, quiet=False):
        ids.setdefault(q, (f'q{len(ids) + 1:02d}', key)); return []
    _collect(rows, {}, '', {})
    return ids


# on live CM, MM, E-Nabız and OBJDB are separate databases: one file each (beside the CM one, _mm / _enabiz / _objdb)
LIVE_DB = {'mm': {'uts', 'its', 'erp', 'uts_sube', 'its_sube', 'transfer', 'transfer_bek'}, 'enabiz': {'enabiz'}, 'objdb': {'erplog'}}     # STK_ERP's service log is in OBJDB


def _db(key): return next((d for d, ks in LIVE_DB.items() if key.split('.')[-1] in ks), 'cm')


def _part(key):
    """--parca: the CM file split so a slow source does not hold the rest (hospitals and the busy hours, each volume, the extras)"""
    if key == 'h' or key.startswith('yogun.'): return 'yogun'
    if key.startswith('ay.'): return 'hacim_' + key[3:]
    return 'ek' if key.startswith('ek.') else key


def sql_file(out, skip=(), parca=False, only=()):
    """skip: sources left out (enabiz, ay.lab, ek.form …), e.g. a table the live user cannot read; only: these sources or query ids (gun, q43 …)"""
    allq = {q: (i, k) for q, (i, k) in _ids().items() if not ({k, k.split('.')[-1]} & set(skip))
            and (not only or {i, k, k.split('.')[0], k.split('.')[-1]} & set(only))}
    base, ext = os.path.splitext(out)
    files = {}
    for q, (i, k) in allq.items():
        db = _db(k)
        name = db if db != 'cm' or not parca else _part(k)
        files.setdefault((db, name), {})[q] = i
    for (db, name), ids in files.items():
        path = out if name == 'cm' else f'{base}_{name}{ext}'
        w = ',\n'.join(f"{i} ({', '.join(f'c{j}' for j in range(1, _ncol(q) + 1))}) as (\n  {q}\n)" for q, i in ids.items())
        u = '\nunion all\n'.join(f"select '{i}' q, " + " || '|' || ".join(f'to_char(c{j})' for j in range(1, _ncol(q) + 1)) + f' r from {i}'
                                 f"\nunion all\nselect '{i}' q, null r from dual" for q, i in ids.items())   # the empty row: it was read
        with open(path, 'w', encoding='utf-8', newline='\r\n') as f:
            f.write(f'-- Atlas Genel ({db.upper()} veritabanı): yalnız sayım, ortalama ve kod adı (kişi verisi yok). Sonuç iki sütundur (Q, R);\n'
                    '-- CSV olarak dışa aktarılır, sonra bütün CSV\'ler birlikte: python -I codemap.py genel load <dosya> [<dosya> …]\nwith\n'
                    + w + '\n' + u + '\n')
        print(f'genel: {db.upper()} {len(ids)} sorgu -> {path}')
    if parca and os.path.isfile(out): os.remove(out)      # the whole CM file would only be run by mistake beside its parts
    return 0


def load(paths):
    ids = {q: i for q, (i, k) in _ids().items()}
    res, read = {}, set()
    for path in paths:
        raw = open(path, 'rb').read()
        try: txt = raw.decode('utf-8-sig')
        except UnicodeDecodeError: txt = raw.decode('cp1254')
        for l in txt.splitlines():
            m = re.match(r'\s*"?(q\d+)"?\s*[\t,;]\s*(.*)$', l)
            if not m: continue
            r = m.group(2).strip()
            if len(r) >= 2 and r[0] == r[-1] == '"': r = r[1:-1].replace('""', '"')
            if r: res.setdefault(m.group(1), []).append(r)
            else: read.add(m.group(1))
    if not read: raise SystemExit('sonuç satırı bulunamadı (ilk sütun q01, q02 … olmalı)')
    cols = {i: _ncol(q) for q, i in ids.items()}

    def rows(q, key, quiet=False):
        i = ids[q]
        if i not in read: return None
        return [(x.split('|', cols[i] - 1) + [''] * cols[i])[:cols[i]] for x in res.get(i, [])]
    global UAT_AD

    def UAT_AD(q):
        from core.tools.merkez import Merkez
        try: return Merkez('uat').sql(q)
        except (OSError, RuntimeError) as e:
            print(f"  ilaç red nedeni adları UAT'tan okunamadı ({str(e)[:120]}); kodlar yazılır", file=sys.stderr); return []
    now, err = _now(), {}
    old = _old()
    old = old if old.get('env') == 'CANLI' else {}      # a source left out never keeps another database's figures
    d = _collect(rows, old, now, err)
    h = rows(HOSP, 'h')
    _write({'env': 'CANLI', 'date': now, 'h': _hosp(h) if h is not None else old.get('h') or [], **d, 'err': err, 'hf': _old().get('hf')})
    _say(d, err)
    return 0


def hangfire_only():
    """only the Hangfire dashboards, into the present data file (the rest stays as read)"""
    old = _old()
    hf = _hangfire(old)
    if hf is None: print('ATLAS_HANGFIRE tanımlı değil: Hangfire okunmadı', file=sys.stderr); return 1
    if not old: print('genel verisi yok: önce genel state ya da genel load', file=sys.stderr); return 1
    _write({**old, 'hf': hf})
    print('genel: Hangfire ' + ', '.join(f"{k} {len(v.get('j') or [])} job" + (' (okunamadı)' if v.get('e') else '') for k, v in hf['a'].items()))
    return 0


def main(argv):
    if not argv or argv[0] not in ('state', 'sql', 'load', 'hangfire') or (argv[0] == 'load' and len(argv) < 2):
        print(__doc__); return 1
    if hasattr(sys.stdout, 'reconfigure'): sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    skip = argv[argv.index('--haric') + 1].split(',') if '--haric' in argv else ()
    only = argv[argv.index('--sadece') + 1].split(',') if '--sadece' in argv else ()
    rest = [a for i, a in enumerate(argv) if a not in ('--haric', '--sadece', '--parca') and (i == 0 or argv[i - 1] not in ('--haric', '--sadece'))]
    if argv[0] == 'sql': return sql_file(rest[1] if len(rest) > 1 else 'genel_canli.sql', skip, '--parca' in argv, only)
    if argv[0] == 'load': return load(argv[1:])
    if argv[0] == 'hangfire': return hangfire_only()
    return state(argv[argv.index('--env') + 1] if '--env' in argv else 'preprod',
                 int(argv[argv.index('--sure') + 1]) if '--sure' in argv else None)
