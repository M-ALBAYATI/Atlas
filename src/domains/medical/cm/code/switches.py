"""CM switches: the data of the CM "Switch'ler" tab (domains/medical/cm/web/data/cm_switches.js).

Every on / off key a CM screen or package reads, found by name in the code (no guessing):
  fs     özellik anahtarı      KLINIK.T_OZELLIK_ANAHTAR (+ _FACILITY / _DOCTOR / _SERVICE), FeatureSwitchHelper, Web /FeatureSwitch ekranı
  pilot  pilot şube tablosu    KLINIK.T_DENTAL_PILOT_SUBE, T_RECETEM_PILOT_SUBE / _DOCTOR (BaseController, /FeatureSwitch sekmeleri)
  sube   şube parametresi      KLINIK.FACILITY_PARAM = view on CORE.CR_SUBE_PARAMETRE (GetSubeParam, FacilityConfiguration,
                               FN_GNL_FACILITY_PARAM_GET / FN_GLB_GETIR_SUBE_PARAM / FROM FACILITY_PARAM in PL/SQL)
  app    uygulama ayarı        KLINIK.T_APP_CONFIG (AppSettingsDictionary; a şube parameter with the same key overrides it at login)
  user   kullanıcı tercihi     KLINIK_ADM.T_KULLANICI_KURALLAR (GetUserSelectionSettings RuleId)
  cfg    config dosyası        web.config <appSettings> / appsettings.json (key names only, values are never read)

python codemap.py cm-switches scan               prints what the code scan finds (no UAT)
python codemap.py cm-switches fetch [--env preprod] [--fallback uat]
                                                 reads PREPROD through Merkez (read-only): on / off counts and the facilities where a key is on,
                                                 the feature switch / pilot tables, user rule counts; each card's SELECT is tried once.
                                                 No parameter value is stored: only T/F-like classes and counts (data/cm_switches_db.json).
                                                 A switch PREPROD does not have yet comes from UAT; the card says so.
python codemap.py cm-switches build              writes web/data/cm_switches.js from the scan, the snapshot, the graph (screens) and the
                                                 hand-written texts in data/cm_switches_text.json."""
import json, os, re, sys, time
from collections import defaultdict

from core.config import REPOS_ROOT, SKIP_RE, data_file, web_file

SNAP = data_file('cm', 'cm_switches_db.json')      # PREPROD state (+ UAT for what PREPROD does not have yet)
TEXT = data_file('cm', 'cm_switches_text.json')
NAMES = data_file('cm', 'cm_switch_doctors.csv')   # hand-kept, optional: personnel code;name per line (exported from Toad: names are person data,
                                                   # Merkez does not return them). Without it the tab shows the personnel code.
OUT = web_file('cm', 'data', 'cm_switches.js')
CODE_REPO, DB_REPO = 'CM', 'KLN_DB'

SECRET = re.compile(r'(?i)(SIFRE|PASSWORD|PASSW|\bPASS\b|TOKEN|SECRET|API_?KEY|CRYPTO|SERIAL|KULLANICI$|KULLANICIADI$|USERNAME|_USER$|USER$|CON$|CONNECTION|'
                    r'CLIENTID|PRIVATE_?KEY)')
TOGGLE_NAME = re.compile(r'(?i)(_SWC$|SWC$|^IS_?|^IS[A-Z]|ENABLE|DISABLE|DEVREDISI|AKTIF|ACTIVE|^SHOW|^TURN_ON|ZORUNLU|KONTROL|SURECI$|'
                         r'_NEW$|ONLINE|SINGLESERVER|^USE_|^ATLAS_PLUS$|BARCODE$|PRINT_DIRECTLY|_CHECKED$|INTEGRATION$|CONTROL$)')
NOT_SWITCH = re.compile(r'(?i)(URL|PATH|DLL|PORT$|_KODU$|KODU$|HESAP|KDV|ADRES|_ADI$|ADI$|IMAGE|LOGO|SERVER$|VERSIYON|VERSION|_ID$|ID$|'
                        r'TABAN|TAVAN|DURATION|PERIOD|COUNT|TIME$|MINUTES?$|DEPLOYMENT|ENVIRONMENT|LANGUAGE|PATTERN|SEPERATOR|SYMBOL|CURRENCY|DOMAIN$)')
LIST_NAME = re.compile(r'(?i)(LIST$|LISTESI$|KODLARI$|EXCLUDE|FACILITIES$|SERVICES$|TIPLERI$|KODLAR$)')
BOOL_CMP = re.compile(r"""(?ix)(=\s*'[TFYNE01]'|'[TFYNE01]'\s*=|==\s*"(T|F|Y|N|E|H|1|0|true|false)"|"(T|F|Y|N|1|0|true|false)"\s*==|
                         \.Equals\("(T|F|Y|N|1|0|true|false)"|bool\.Parse|Convert\.ToBoolean|ToBoolean\(|NVL\s*\([^;]{0,160},\s*'[TFN0]'\s*\)|
                         parseBool|==\s*true|!=\s*"1"|!=\s*"T"|"true"|ToLower\(\)\s*==\s*"true")""")


def _rel(p): return p.replace('\\', '/')

def _walk(repo, exts):
    root = os.path.join(REPOS_ROOT, repo)
    for d, ds, fs in os.walk(root):
        rd = _rel(os.path.relpath(d, root))
        pre = '' if rd == '.' else rd + '/'
        ds[:] = [x for x in ds if not SKIP_RE.search(pre + x + '/')]
        for f in fs:
            if os.path.splitext(f)[1].lower() not in exts: continue
            rp = pre + f
            if SKIP_RE.search(rp): continue
            yield os.path.join(d, f), repo + '/' + rp

def _read(p):
    try:
        with open(p, encoding='utf-8-sig', errors='replace') as f: return f.read()
    except OSError: return ''

def _lines_at(text):
    idx = [0]
    for m in re.finditer('\n', text): idx.append(m.end())
    import bisect
    return lambda pos: bisect.bisect_right(idx, pos)

def _snip(lines, ln, n=1):
    s = ' '.join(x.strip() for x in lines[ln - 1:ln - 1 + n])
    s = re.sub(r'\s+', ' ', s)
    return '' if SECRET.search(s) and re.search(r'"[^"]{6,}"|\'[^\']{6,}\'', s) and 'Param' not in s else s[:240]


# ---------------------------------------------------------------- scan (code)
CS_PROBES = [   # (family, regex, group with the key or a fixed key)
    ('sube', re.compile(r'GetSubeParam\s*\((?:[^;"()]|"[^"]*"\s*,|\([^()]*\))*?"([A-Za-z0-9_.]+)"\s*,\s*(?:standardParameters|standartParameters|sp|_?standardParameters\w*)'), 1),
    ('sube', re.compile(r'ParamKodu\s*=\s*"([A-Za-z0-9_.]+)"'), 1),
    ('sube', re.compile(r'FacilityConfiguration\s*\.\s*(?:Find|FirstOrDefault|Where|Any)\s*\([^;]{0,80}?ConfigKey\s*(?:\.Equals\(|==)\s*"([A-Za-z0-9_.]+)"'), 1),
    ('app', re.compile(r'AppSettingsDictionary\s*(?:\.ContainsKey\(|\[|\.TryGetValue\(|\.GetValueOrDefault\()\s*"([A-Za-z0-9_.]+)"'), 1),
    ('cfg', re.compile(r'(?:Web)?ConfigurationManager\s*\.\s*AppSettings\s*(?:\[\s*|\.Get\(\s*)"([A-Za-z0-9_.:]+)"'), 1),
    ('cfg', re.compile(r'(?<![\w.])(?:_configuration|configuration|Configuration|_config)\s*(?:\.GetValue<\w+>\(\s*|\[\s*|\.GetSection\(\s*)"([A-Za-z0-9_.:]+)"'), 1),
    ('user', re.compile(r'(?<![\w])RuleId\s*=\s*"?(\d+)"?\s*;'), 1),
    ('pilot', re.compile(r'(?<![\w.])(?:base\.|this\.)?IsDentalPilotFacility\s*\('), 'DENTAL_PILOT'),
    ('pilot', re.compile(r'(?<![\w.])(?:base\.|this\.)?IsRecetemPilot\s*\('), 'RECETEM_PILOT'),
]
DB_PROBES = [
    ('sube', re.compile(r"(?is)FN_GNL_FACILITY_PARAM_GET\s*\((?:[^()']|\([^()]*\))*?,\s*'{1,2}([A-Za-z0-9_.]+)'{1,2}\s*\)"), 1),
    ('sube', re.compile(r"(?is)FN_GLB_GETIR_SUBE_PARAM\s*\((?:[^()']|\([^()]*\))*?,\s*'{1,2}([A-Za-z0-9_.]+)'{1,2}\s*\)"), 1),
]
SUBE_FROM = re.compile(r'(?i)\bFROM\s+(?:KLINIK\.)?FACILITY_PARAM\b(?!\s*@)')
SUBE_KEY = re.compile(r"(?is)PARAMKODU\s*(?:=\s*'{1,2}([A-Za-z0-9_.]+)'{1,2}|IN\s*\(([^)]{1,400})\))")
FS_PROP = re.compile(r'public\s+static\s+bool\s+(\w+)\s*\{\s*get\s*\{\s*return\s+IsActiveForCurrentUser\(\s*(\w+)')
FS_CONST = re.compile(r'public\s+const\s+string\s+(\w+)\s*=\s*"([^"]+)"')


def scan():
    """[(family, key, file, line, snippet, ctx)] from the CM code and the CM PL/SQL; ctx = the few lines around (for T/F detection)"""
    hits = []
    helper = os.path.join(REPOS_ROOT, CODE_REPO, 'AtlasPlus.Web', 'Common', 'FeatureSwitchHelper.cs')
    ht = _read(helper)
    consts = dict(FS_CONST.findall(ht))
    props = {p: consts.get(c, c) for p, c in FS_PROP.findall(ht)}
    fs_re = re.compile(r'FeatureSwitchHelper\s*\.\s*(' + '|'.join(map(re.escape, props)) + r')\b') if props else None
    fs_direct = re.compile(r'FeatureSwitchHelper\s*\.\s*IsActive\s*\(\s*"([A-Za-z0-9_]+)"')
    for p, rp in _walk(CODE_REPO, {'.cs', '.cshtml', '.js'}):
        t = _read(p)
        if not t or len(t) > 3_000_000: continue
        if not any(s in t for s in ('GetSubeParam', 'ParamKodu', 'ConfigKey', 'AppSettingsDictionary', 'AppSettings', 'onfiguration', 'RuleId',
                                     'PilotFacility', 'RecetemPilot', 'FeatureSwitchHelper')): continue
        at, lines = _lines_at(t), t.split('\n')
        def add(fam, key, pos):
            ln = at(pos)
            if fam == 'pilot' and re.search(r'(public\s+bool|function)\s+Is(Dental|Recetem)', lines[ln - 1]): return
            if lines[ln - 1].lstrip().startswith(('//', '*', '/*', '@*')): return          # commented-out code
            hits.append((fam, key, rp, ln, _snip(lines, ln), ' '.join(lines[max(0, ln - 2):ln + 3])))
        for fam, rx, g in CS_PROBES:
            for m in rx.finditer(t):
                add(fam, m.group(g) if isinstance(g, int) else g, m.start())
        if fs_re:
            for m in fs_re.finditer(t):
                if rp.endswith('FeatureSwitchHelper.cs'): continue
                add('fs', props[m.group(1)], m.start())
        for m in fs_direct.finditer(t): add('fs', m.group(1).upper(), m.start())
    for p, rp in _walk(DB_REPO, {'.pkb', '.prc', '.fnc', '.trg', '.tbl', '.vw'}):
        t = _read(p)
        if not t or not re.search(r'(?i)FACILITY_PARAM|FACILITY_PARAM|FEATURE_SWITCH', t): continue
        at, lines = _lines_at(t), t.split('\n')
        def addd(key, pos):
            ln = at(pos)
            l0 = lines[ln - 1].lstrip()
            if l0.startswith('--'): return
            hits.append(('sube', key, rp, ln, _snip(lines, ln, 2), ' '.join(lines[max(0, ln - 3):ln + 3])))
        for fam, rx, g in DB_PROBES:
            for m in rx.finditer(t):
                if re.search(r'(?i)FUNCTION\s+(FN_GNL_FACILITY_PARAM_GET|FN_GLB_GETIR_SUBE_PARAM)', t[max(0, m.start() - 40):m.start() + 40]): continue
                addd(m.group(1), m.start())
        for m in SUBE_FROM.finditer(t):
            win = t[m.end():m.end() + 500]
            k = SUBE_KEY.search(win)
            if not k: continue
            keys = [k.group(1)] if k.group(1) else re.findall(r"'{1,2}([A-Za-z0-9_.]+)'{1,2}", k.group(2))
            for key in keys: addd(key, m.start())
        for m in re.finditer(r"(?i)T_OZELLIK_ANAHTAR\b[^;]{0,300}?SWITCH_CODE\s*=\s*'([A-Z0-9_]+)'", t):
            ln = at(m.start())
            hits.append(('fs', m.group(1), rp, ln, _snip(lines, ln, 2), ' '.join(lines[max(0, ln - 2):ln + 3])))
    # one hit per (family, key, file, line)
    seen, out = set(), []
    for h in hits:
        k = (h[0], h[1], h[2], h[3])
        if k in seen: continue
        seen.add(k); out.append(h)
    return out


def _kind(fam, key, ctxs, uat=None):
    """'toggle' (açık / kapalı), 'list' (kapsam listesi: şu formlar / şubeler / servisler) or None (adres, yol, kod: switch değil)"""
    if SECRET.search(key): return None
    if fam in ('fs', 'pilot', 'user'): return 'toggle'
    if NOT_SWITCH.search(key) and not re.search(r'(?i)_SWC$|^IS_?[A-Z]', key): return None
    if LIST_NAME.search(key): return 'list'
    if TOGGLE_NAME.search(key): return 'toggle'
    if any(BOOL_CMP.search(c) for c in ctxs): return 'toggle'
    if uat and uat.get('n') and not uat.get('val'): return 'toggle'          # every UAT value is T / F like
    return None

def _on_value(ctxs):
    """the value the code reads as 'on', from the comparisons around the uses"""
    j = ' '.join(ctxs)
    for v, off in (("'T'", 'F'), ('"T"', 'F'), ("'E'", 'H'), ("'Y'", 'N'), ('"1"', '0'), ("'1'", '0'), ('"true"', 'false'), ('true', 'false')):
        if v in j: return v.strip('\'"'), off
    return 'T', 'F'


# ---------------------------------------------------------------- graph: where in the app
def _graph():
    try:
        from core.db import connect
        db = connect()
        if not db.execute('SELECT 1 FROM nodes LIMIT 1').fetchone(): return None
        return db
    except Exception: return None

_NODE_CACHE = {}
def _encl(db, f, ln):
    """the graph node (action, view, js, util, dal, proc, trigger) whose definition holds file:line"""
    if db is None: return None
    if f not in _NODE_CACHE:
        _NODE_CACHE[f] = db.execute("SELECT id, kind, name, line FROM nodes WHERE file=? AND kind IN ('web','api','util','dal','proc','trigger','view','js','cs') "
                                    "ORDER BY line", (f,)).fetchall()
    best = None
    for r in _NODE_CACHE[f]:
        if r[3] <= ln: best = r
        else: break
    return best

def _up_webs(db, nid, kind):
    """the MVC actions a use belongs to: an action is itself; a view / js: the actions that render it (through partials / includes);
    C#, WebAPI, Utility, DAL, PL/SQL: callers up to the first MVC actions (call edges only, so screens that merely ajax the action are not added)"""
    if kind == 'web': return []
    types = "('renders','partial','includes')" if kind in ('view', 'js') else "('calls','proc','api','action')"
    seen, front, webs = {nid}, [nid], []
    for _ in range(4 if kind in ('view', 'js') else 9):
        nxt = []
        for n in front:
            for sid, k, name in db.execute(f"SELECT e.src, s.kind, s.name FROM edges e JOIN nodes s ON s.id=e.src WHERE e.dst=? AND e.type IN {types}", (n,)):
                if sid in seen or k == 'table': continue
                seen.add(sid)
                if k == 'web': webs.append(name)
                else: nxt.append(sid)
        front = nxt
        if not front or len(webs) > 60: break
    return sorted(set(webs))

LAYER = {'web': 'MVC action', 'api': 'WebAPI', 'util': 'Utility', 'dal': 'DAL', 'proc': 'PL/SQL', 'trigger': 'Trigger', 'view': 'Razor', 'js': 'JS', 'cs': 'C#'}


# ---------------------------------------------------------------- fetch (PREPROD through Merkez, UAT for what PREPROD lacks)
def _cls(col):
    return (f"CASE WHEN UPPER(TRIM({col})) IN ('T','Y','1','E','TRUE','EVET','ON') THEN 'on' "
            f"WHEN {col} IS NULL OR UPPER(TRIM({col})) IN ('F','N','0','H','FALSE','HAYIR','OFF') THEN 'off' ELSE 'val' END")

def _chunks(xs, n=80):
    for i in range(0, len(xs), n): yield xs[i:i + n]

def _q(keys): return ','.join("'" + k.replace("'", "''") + "'" for k in keys)

ABL = {'preprod': "PREPROD'dan", 'uat': "UAT'tan", 'test': "TEST'ten", 'dev': "DEV'den", 'edu': "EDU'dan"}
FS_PARAM = {'ONCEKI_SIPARIS', 'DIYET_SIPARIS_GUN'}     # feature switches whose PARAM_DEGER is a day count
ENV_TR = {'preprod': "PREPROD'da", 'uat': "UAT'ta", 'test': "TEST'te", 'dev': "DEV'de", 'edu': "EDU'da"}

def _try(k, q, fallback=None):
    """rows of one SELECT, or None when the object / column is missing in that environment (PREPROD lags UAT)"""
    try: return k.sql(q)
    except Exception as e:
        if fallback: return _try(k, fallback)
        print(f'  {k.env}: okunamadı ({str(e)[:120]})'); return None

def _read_env(k, by):
    """one environment's state: şube parameters, T_APP_CONFIG classes, feature switches, pilot tables, user rule counts (no value is kept)"""
    d = {'sube': {}, 'app': {}, 'fs': {}, 'pilot': {}, 'user': {}, 'fac': {}, 'missing': []}
    for r in _try(k, "SELECT FACILITY_CODE, SUBE_KISA_ADI FROM CORE.CR_SUBE WHERE ACTIVE = 1 AND DELETED = 0 ORDER BY FACILITY_CODE") or []:
        d['fac'][r[0]] = r[1]
    keys = sorted(by['sube'] | by['app'])
    for ch in _chunks(keys):
        q = (f"SELECT FP.PARAMETRE_KOD, SUM(CASE WHEN c='on' THEN 1 ELSE 0 END), SUM(CASE WHEN c='off' THEN 1 ELSE 0 END), "
             f"SUM(CASE WHEN c='val' THEN 1 ELSE 0 END), "
             f"LISTAGG(CASE WHEN c IN ('on','val') THEN FACILITY_CODE END, ',') WITHIN GROUP (ORDER BY FACILITY_CODE) "
             f"FROM (SELECT FP.PARAMETRE_KOD, F.SUBE_KOD, {_cls('FP.PARAMETRE_DEGER')} c FROM CORE.CR_SUBE_PARAMETRE FP "
             f"JOIN CORE.CR_SUBE F ON F.ID = FP.SUBE_ID WHERE FP.AKTIF = 1 AND FP.DELETED = 0 AND F.AKTIF = 1 AND F.DELETED = 0 "
             f"AND FP.PARAMETRE_KOD IN ({_q(ch)})) FP GROUP BY FP.PARAMETRE_KOD")
        for r in _try(k, q) or []:
            d['sube'][r[0]] = {'on': int(r[1] or 0), 'off': int(r[2] or 0), 'val': int(r[3] or 0), 'n': int(r[1] or 0) + int(r[2] or 0) + int(r[3] or 0),
                               'where': [x for x in (r[4] or '').split(',') if x][:120]}
        for r in _try(k, f"SELECT KEY, {_cls('VALUE')} FROM KLINIK.T_APP_CONFIG WHERE KEY IN ({_q(ch)})") or []: d['app'].setdefault(r[0], []).append(r[1])
    full = ("SELECT s.SWITCH_CODE, s.SWITCH_NAME, s.IS_ACTIVE, s.ALL_FACILITIES, {pv}, "
            "(SELECT LISTAGG(f.FACILITY_CODE, ',') WITHIN GROUP (ORDER BY f.FACILITY_CODE) FROM KLINIK.T_OZELLIK_ANAHTAR_SUBE f "
            " WHERE f.SWITCH_CODE = s.SWITCH_CODE AND f.IS_ACTIVE = 'Y'), "
            "(SELECT COUNT(*) FROM KLINIK.T_OZELLIK_ANAHTAR_SUBE f WHERE f.SWITCH_CODE = s.SWITCH_CODE AND f.IS_ACTIVE = 'N'), "
            "(SELECT COUNT(*) FROM KLINIK.T_OZELLIK_ANAHTAR_HEKIM d WHERE d.SWITCH_CODE = s.SWITCH_CODE), {sv}, "
            "(SELECT MAX(l.CHANGED_AT) FROM KLINIK.T_OZELLIK_ANAHTAR_LOG l WHERE l.SWITCH_CODE = s.SWITCH_CODE) FROM KLINIK.T_OZELLIK_ANAHTAR s")
    rows = _try(k, full.format(pv='s.PARAM_DEGER', sv='(SELECT COUNT(*) FROM KLINIK.T_OZELLIK_ANAHTAR_SERVIS v WHERE v.SWITCH_CODE = s.SWITCH_CODE)'),
                full.format(pv='NULL', sv='0'))
    if rows is None: d['missing'].append('fs')
    for r in rows or []:
        d['fs'][r[0]] = {'name': r[1], 'active': r[2], 'all': r[3], 'param': (r[4] or '')[:20] if re.fullmatch(r'\d{0,6}', r[4] or '') else '',
                         'where': [x for x in (r[5] or '').split(',') if x], 'offFac': int(r[6] or 0), 'doctors': int(r[7] or 0),
                         'services': int(r[8] or 0), 'last': (r[9] or '')[:10]}
    dr = defaultdict(list)
    for r in _try(k, "SELECT SWITCH_CODE, FACILITY_CODE, HEKIM_KOD FROM KLINIK.T_OZELLIK_ANAHTAR_HEKIM ORDER BY 1, 2, 3") or []: dr[(r[0], r[1])].append(r[2])
    for r in _try(k, "SELECT SWITCH_CODE, FACILITY_CODE, IS_ACTIVE, ALL_DOCTORS FROM KLINIK.T_OZELLIK_ANAHTAR_SUBE ORDER BY 1, 2") or []:
        if r[0] in d['fs']: d['fs'][r[0]].setdefault('scope', []).append({'f': r[1], 'on': r[2] == 'Y', 'all': r[3] != 'N', 'dr': dr.get((r[0], r[1]), [])})
    for code, q in (('DENTAL_PILOT', "SELECT FACILITY_CODE, IS_ACTIVE, 'Y', 0 FROM KLINIK.T_DENTAL_PILOT_SUBE ORDER BY 1"),
                    ('RECETEM_PILOT', "SELECT f.FACILITY_CODE, f.IS_ACTIVE, f.ALL_DOCTORS, (SELECT COUNT(*) FROM KLINIK.T_RECETEM_PILOT_HEKIM d "
                                      "WHERE d.FACILITY_CODE = f.FACILITY_CODE) FROM KLINIK.T_RECETEM_PILOT_SUBE f ORDER BY 1")):
        rows = _try(k, q)
        if rows is None: d['missing'].append('pilot:' + code); continue
        pd = defaultdict(list)
        if code == 'RECETEM_PILOT':
            for r in _try(k, "SELECT FACILITY_CODE, HEKIM_KOD FROM KLINIK.T_RECETEM_PILOT_HEKIM ORDER BY 1, 2") or []: pd[r[0]].append(r[1])
        d['pilot'][code] = {'where': [r[0] for r in rows if r[1] == 'Y'], 'off': [r[0] for r in rows if r[1] != 'Y'],
                            'doctorsOnly': [r[0] for r in rows if r[1] == 'Y' and r[2] == 'N'], 'doctors': sum(int(r[3] or 0) for r in rows),
                            'scope': [{'f': r[0], 'on': r[1] == 'Y', 'all': r[2] != 'N', 'dr': pd.get(r[0], [])} for r in rows]}
    if by['user']:
        rows = _try(k, f"SELECT RULE_ID, {_cls('KEY_VAL')}, COUNT(*) FROM KLINIK_ADM.T_KULLANICI_KURALLAR WHERE RULE_ID IN ({','.join(sorted(by['user']))}) "
                       f"GROUP BY RULE_ID, {_cls('KEY_VAL')}")
        if rows is None: d['missing'].append('user')
        for r in rows or []: d['user'].setdefault(r[0], {})[r[1]] = int(r[2])
    return d

def fetch(env='preprod', fallback='uat'):
    """state from env (PREPROD: copy of live); a feature switch, pilot table or user rule table that env does not have yet is read from the
    fallback (UAT) and marked on the card (envOf). PREPROD closed (DBA): stop and say so, never switch environments silently."""
    from core.tools.merkez import Merkez
    text = json.load(open(TEXT, encoding='utf-8')) if os.path.isfile(TEXT) else {}
    hits = scan()
    by = defaultdict(set)
    for fam, key, *_ in hits:
        if not SECRET.search(key): by[fam].add(key)
    for e in text.get('extra', []):
        if e.get('fam'): by[e['fam']].add(e['code'])
    try: k = Merkez(env); main = _read_env(k, by)
    except Exception as e: raise SystemExit(f'{env.upper()} okunamadı (veritabanı kapalı olabilir, DBA açıp kapatır): {str(e)[:200]}')
    if not main['fac']: raise SystemExit(f'{env.upper()} okunamadı: veritabanı kapalı olabilir (DBA açıp kapatır). Başka ortama geçilmedi.')
    snap = {'env': env, 'fallback': fallback, 'date': time.strftime('%d.%m.%Y %H:%M'),
            **{x: main[x] for x in ('sube', 'app', 'fs', 'pilot', 'user', 'fac')}, 'envOf': {}, 'sql': {}}
    kf = None
    need_fs = sorted(c for c in by['fs'] if c not in main['fs'])
    need_pilot = [x.split(':')[1] for x in main['missing'] if x.startswith('pilot:')]
    if fallback and (need_fs or need_pilot or 'user' in main['missing']):
        kf = Merkez(fallback); fb = _read_env(kf, by)
        for c in need_fs:
            if c in fb['fs']: snap['fs'][c] = fb['fs'][c]; snap['envOf'][f'fs:{c}'] = fallback
        for c in need_pilot:
            if c in fb['pilot']: snap['pilot'][c] = fb['pilot'][c]; snap['envOf'][f'pilot:{c}'] = fallback
        if 'user' in main['missing']:
            snap['user'] = fb['user']
            for r in by['user']: snap['envOf'][f'user:{r}'] = fallback
        for c, n in fb['fac'].items(): snap['fac'].setdefault(c, n)
    # every card's SELECT once in the environment its state comes from (binds -> a real facility / user, row data is not kept)
    for c in _cards(hits, snap, text, None):
        if not c.get('sql'): continue
        q = re.sub(r':FACILITY_CODE', "'48'", c['sql'])
        q = re.sub(r':[A-Z][A-Z0-9_]*', "'0'", q)
        kk = kf if kf and snap['envOf'].get(c['key']) == fallback else k
        try: kk.sql(q, 1); snap['sql'][c['key']] = 'ok'
        except Exception as e: snap['sql'][c['key']] = str(e)[:200]
    os.makedirs(os.path.dirname(SNAP), exist_ok=True)
    with open(SNAP, 'w', encoding='utf-8', newline='\n') as f: json.dump(snap, f, ensure_ascii=False, indent=1)
    old = data_file('cm', 'cm_switches_uat.json')
    if os.path.isfile(old): os.remove(old)
    bad = {k_: v for k_, v in snap['sql'].items() if v != 'ok'}
    print(f'{SNAP}: {env.upper()} {len(snap["sube"])} şube parametresi, {len(snap["app"])} T_APP_CONFIG anahtarı, {len(snap["fs"])} özellik anahtarı, '
          f'{len(snap["pilot"])} pilot tablosu, {len(snap["user"])} kullanıcı kuralı; {fallback.upper()} kaynaklı: {", ".join(sorted(snap["envOf"])) or "yok"}; '
          f'SQL denemesi {len(snap["sql"]) - len(bad)} tamam, {len(bad)} hatalı')
    for k_, v in bad.items(): print('  hatalı SQL', k_, v)


# ---------------------------------------------------------------- cards
SRC = {'fs': ('Özellik anahtarı', 'ekran'), 'pilot': ('Pilot şube', 'ekran'), 'sube': ('Şube parametresi', 'db'), 'app': ('Uygulama ayarı', 'db'),
       'user': ('Kullanıcı tercihi', 'ekran'), 'cfg': ('Config dosyası', 'config')}

CHAIN = {
    'fs': ('FeatureSwitchHelper.Is…Enabled (AtlasPlus.Web/Common/FeatureSwitchHelper.cs) → EF API GET api/FeatureSwitch/switches/{kod}?facilityCode=&doctorCode= '
           '(FeatureSwitchController, EF.Api.Project) → KLINIK.T_OZELLIK_ANAHTAR (IS_ACTIVE, ALL_FACILITIES) → T_OZELLIK_ANAHTAR_SUBE (şube IS_ACTIVE, ALL_DOCTORS) '
           '→ T_OZELLIK_ANAHTAR_HEKIM. Giriş yapan kullanıcının şubesi ve personel kodu ile sorulur.',
           'Sunucu başına HttpRuntime.Cache, anahtar + şube + doktor için 1 dk (okunamazsa son değer 30 sn). /FeatureSwitch ekranında kayıt o sunucunun önbelleğini '
           'hemen temizler (ClearCache); diğer IIS sunucularında en geç 1 dk sonra yenilenir.'),
    'pilot': ('BaseController.IsDentalPilotFacility / IsRecetemPilot → EF API api/Dental/pilot-facility/{şube} ya da api/RecetemPilot/config/{şube} → '
              'KLINIK.T_DENTAL_PILOT_SUBE ya da T_RECETEM_PILOT_SUBE (+ T_RECETEM_PILOT_HEKIM).',
              'HttpRuntime.Cache şube bazında 5 dk (Reçetem: API yanıt vermezse 1 dk kapalı sayılır). /FeatureSwitch sekmesinde kayıt o sunucunun önbelleğini temizler.'),
    'sube': ('Web: Controller.GetSubeParam(şube, "KOD") → POST WebAPI Ehr/GetSubeParam (EhrAPIController) → Utility Ehr.GetSubeParam → DAL Ehr.GetSubeParam → '
             'KLINIK.PKG_EHR_BASE_RAPOR.GETIR_FACILITY_PARAM → CORE.FN_GNL_FACILITY_PARAM_GET → CORE.CR_SUBE_PARAMETRE (ACTIVE = 1, DELETED = 0); boşsa \'F\'. '
             'PL/SQL: paket kendisi FN_GNL_FACILITY_PARAM_GET / FN_GLB_GETIR_SUBE_PARAM ya da KLINIK.FACILITY_PARAM view\'ını (CR_SUBE_PARAMETRE üstünde) okur. '
             'Session.FacilityConfiguration: girişte PKG_ADM_BASE_GLOBAL.GETIR_SUBE_CONFIGURATION (FACILITY_PARAM).',
             'GetSubeParam ve PL/SQL her çağrıda DB\'den okur (önbellek yok). FacilityConfiguration oturumda tutulur: değişiklik kullanıcı yeniden girince görülür.'),
    'app': ('ApplicationHelper.GetGlobalApplicationVariables(şube).AppSettingsDictionary → uygulama açılışında PKG_ADM_BASE_GLOBAL.GETIR_APP_CONFIGS (KLINIK.T_APP_CONFIG KEY / VALUE '
            '+ SUBE_TEMP_PATH) yüklenir; girişte AccountController aynı anahtarlı şube parametrelerini (GETIR_SUBE_CONFIGURATION) üstüne yazar.',
            'Statik sözlük (ApplicationHelper, IIS süreci başına, şube bazında): ilk yüklemeden sonra güncellenmez. Değişiklik IIS uygulama havuzu yeniden başlayınca görülür.'),
    'user': ('Controller → GetUserSelectionSettings (RuleId) → PKG_ADM_BASE_WORKITEMS.GETIR_KULLANICI_SELECTION_AYARLAR → KLINIK_ADM.T_KULLANICI_KURALLAR (USER_ID, RULE_ID → KEY_VAL).',
             'Her açılışta okunur (önbellek yok).'),
    'cfg': ('ConfigurationManager.AppSettings["…"] (Web / WebAPI web.config) ya da IConfiguration (EF API appsettings.json). Değer sunucudaki dosyadadır; Atlas değeri okumaz ve yazmaz.',
            'Dosya değişince IIS uygulamayı yeniden başlatır (web.config); appsettings.json için uygulama yeniden başlatılmalı.'),
}

def _sql(fam, key, on, off):
    k = key.replace("'", "''")
    if fam == 'sube':
        sel = (f"SELECT F.SUBE_KOD, F.SUBE_KISA_ADI, FP.PARAMETRE_DEGER, FP.AKTIF, FP.LASTMODIFIED\n  FROM CORE.CR_SUBE_PARAMETRE FP\n"
               f"  JOIN CORE.CR_SUBE F ON F.ID = FP.SUBE_ID\n WHERE FP.PARAMETRE_KOD = '{k}'\n   AND FP.DELETED = 0\n   AND F.SUBE_KOD = :FACILITY_CODE")
        allq = (f"SELECT F.SUBE_KOD, F.SUBE_KISA_ADI, FP.PARAMETRE_DEGER\n  FROM CORE.CR_SUBE_PARAMETRE FP\n  JOIN CORE.CR_SUBE F ON F.ID = FP.SUBE_ID\n"
                f" WHERE FP.PARAMETRE_KOD = '{k}'\n   AND FP.AKTIF = 1 AND FP.DELETED = 0 AND F.AKTIF = 1\n ORDER BY F.SUBE_KOD")
        upd = (f"-- ÇALIŞTIRMADAN ÖNCE ONAY ALIN (açmak için '{on}', kapatmak için '{off}')\nUPDATE CORE.CR_SUBE_PARAMETRE FP\n   SET FP.PARAMETRE_DEGER = '{on}',\n"
               f"       FP.LASTMODIFIED = SYSTIMESTAMP,\n       FP.LASTMODIFIED_BY = :KULLANICI\n WHERE FP.PARAMETRE_KOD = '{k}'\n   AND FP.DELETED = 0\n"
               f"   AND FP.SUBE_ID = (SELECT ID FROM CORE.CR_SUBE WHERE FACILITY_CODE = :FACILITY_CODE);\n"
               f"-- Şubede satır yoksa INSERT gerekir: OWNER_ID koddan çıkarılamadı, aynı şubenin başka bir parametresindeki OWNER_ID'ye bakın.\n"
               f"INSERT INTO CORE.CR_SUBE_PARAMETRE (PARAMETER_CODE, PARAMETRE_DEGER, FACILITY_ID, OWNER_ID, CREATED_BY, CREATED, DELETED, ACTIVE)\n"
               f"SELECT '{k}', '{on}', F.ID, :OWNER_ID, :KULLANICI, SYSTIMESTAMP, 0, 1\n  FROM CORE.CR_SUBE F\n WHERE F.SUBE_KOD = :FACILITY_CODE\n"
               f"   AND NOT EXISTS (SELECT 1 FROM CORE.CR_SUBE_PARAMETRE X WHERE X.SUBE_ID = F.ID AND X.PARAMETRE_KOD = '{k}' AND X.DELETED = 0);")
        return sel, [{'q': 'Bütün şubelerdeki değer', 'sql': allq}], upd
    if fam == 'app':
        sel = f"SELECT KEY, VALUE, UPDATE_USER, UPDATE_DATE\n  FROM KLINIK.T_APP_CONFIG\n WHERE KEY = '{k}'"
        sube = (f"-- Aynı anahtar şube parametresi olarak varsa girişte T_APP_CONFIG'i ezer\nSELECT F.SUBE_KOD, FP.PARAMETRE_DEGER\n  FROM CORE.CR_SUBE_PARAMETRE FP\n"
                f"  JOIN CORE.CR_SUBE F ON F.ID = FP.SUBE_ID\n WHERE FP.PARAMETRE_KOD = '{k}'\n   AND FP.AKTIF = 1 AND FP.DELETED = 0")
        upd = (f"-- ÇALIŞTIRMADAN ÖNCE ONAY ALIN (açmak için '{on}', kapatmak için '{off}'); etkisi IIS yeniden başlayınca görülür\nUPDATE KLINIK.T_APP_CONFIG\n"
               f"   SET VALUE = '{on}', UPDATE_USER = :KULLANICI, UPDATE_DATE = SYSDATE\n WHERE KEY = '{k}';")
        return sel, [{'q': 'Şube parametresi olarak ezilmiş mi', 'sql': sube}], upd
    if fam == 'fs':
        pv = 's.PARAM_DEGER, ' if key in FS_PARAM else ''          # PARAM_DEGER: only the day-count keys; PREPROD (and live) do not have the column yet
        sel = (f"SELECT s.SWITCH_CODE, s.IS_ACTIVE, s.ALL_FACILITIES, {pv}f.IS_ACTIVE AS FACILITY_ACIK, f.ALL_DOCTORS\n  FROM KLINIK.T_OZELLIK_ANAHTAR s\n"
               f"  LEFT JOIN KLINIK.T_OZELLIK_ANAHTAR_SUBE f\n         ON f.SWITCH_CODE = s.SWITCH_CODE AND f.FACILITY_CODE = :FACILITY_CODE\n WHERE s.SWITCH_CODE = '{k}'")
        more = [{'q': 'Açık olduğu şubeler', 'sql': f"SELECT FACILITY_CODE, IS_ACTIVE, ALL_DOCTORS, NOTU_YAZI, UPDATED_AT\n  FROM KLINIK.T_OZELLIK_ANAHTAR_SUBE\n WHERE SWITCH_CODE = '{k}'\n ORDER BY FACILITY_CODE"},
                {'q': 'Doktor adları (kişi verisi: Toad\'da çalıştırın)', 'sql': f"SELECT d.FACILITY_CODE, d.HEKIM_KOD, p.UNVAN, p.ADI, p.SOYADI\n  FROM KLINIK.T_OZELLIK_ANAHTAR_HEKIM d\n  JOIN KLINIK.PERSONNEL p ON p.PERSONELKODU = d.HEKIM_KOD\n WHERE d.SWITCH_CODE = '{k}'\n ORDER BY d.FACILITY_CODE, p.ADI"},
                {'q': 'Değişiklik geçmişi', 'sql': f"SELECT CHANGED_AT, CHANGED_BY, ACTION, FACILITY_CODE, ESKI_DEGER, YENI_DEGER, DETAIL\n  FROM KLINIK.T_OZELLIK_ANAHTAR_LOG\n WHERE SWITCH_CODE = '{k}'\n ORDER BY CHANGED_AT DESC"}]
        upd = (f"-- ÇALIŞTIRMADAN ÖNCE ONAY ALIN. Tercih edilen yol /FeatureSwitch ekranıdır: geçmişe (T_OZELLIK_ANAHTAR_LOG) yazar ve önbelleği temizler.\n"
               f"UPDATE KLINIK.T_OZELLIK_ANAHTAR SET IS_ACTIVE = 'Y', UPDATED_AT = SYSDATE, UPDATED_BY = :KULLANICI WHERE SWITCH_CODE = '{k}';\n"
               f"MERGE INTO KLINIK.T_OZELLIK_ANAHTAR_SUBE t\nUSING (SELECT '{k}' SWITCH_CODE, :FACILITY_CODE FACILITY_CODE FROM DUAL) s\n"
               f"   ON (t.SWITCH_CODE = s.SWITCH_CODE AND t.FACILITY_CODE = s.FACILITY_CODE)\n WHEN MATCHED THEN UPDATE SET t.IS_ACTIVE = 'Y', t.UPDATED_AT = SYSDATE, t.UPDATED_BY = :KULLANICI\n"
               f" WHEN NOT MATCHED THEN INSERT (SWITCH_CODE, FACILITY_CODE, IS_ACTIVE, ALL_DOCTORS, CREATED_BY) VALUES (s.SWITCH_CODE, s.FACILITY_CODE, 'Y', 'Y', :KULLANICI);")
        return sel, more, upd
    if fam == 'pilot':
        t = 'T_DENTAL_PILOT_SUBE' if key == 'DENTAL_PILOT' else 'T_RECETEM_PILOT_SUBE'
        sel = f"SELECT *\n  FROM KLINIK.{t}\n WHERE FACILITY_CODE = :FACILITY_CODE"
        more = [{'q': 'Bütün pilot şubeler', 'sql': f"SELECT *\n  FROM KLINIK.{t}\n ORDER BY FACILITY_CODE"}]
        if key == 'RECETEM_PILOT': more.append({'q': 'Açık olduğu doktorlar ve adları (kişi verisi: Toad\'da çalıştırın)', 'sql': "SELECT d.FACILITY_CODE, d.HEKIM_KOD, p.UNVAN, p.ADI, p.SOYADI\n  FROM KLINIK.T_RECETEM_PILOT_HEKIM d\n  JOIN KLINIK.PERSONNEL p ON p.PERSONELKODU = d.HEKIM_KOD\n ORDER BY d.FACILITY_CODE, p.ADI"})
        cols = 'FACILITY_CODE, IS_ACTIVE' + (', ALL_DOCTORS' if key == 'RECETEM_PILOT' else '') + ', CREATED_BY'
        vals = ":FACILITY_CODE, 'Y'" + (", 'Y'" if key == 'RECETEM_PILOT' else '') + ', :KULLANICI'
        upd = (f"-- ÇALIŞTIRMADAN ÖNCE ONAY ALIN. Tercih edilen yol /FeatureSwitch ekranının sekmesidir (önbelleği temizler).\nMERGE INTO KLINIK.{t} t\n"
               f"USING (SELECT :FACILITY_CODE FACILITY_CODE FROM DUAL) s ON (t.FACILITY_CODE = s.FACILITY_CODE)\n WHEN MATCHED THEN UPDATE SET t.IS_ACTIVE = 'Y', t.UPDATED_AT = SYSDATE, t.UPDATED_BY = :KULLANICI\n"
               f" WHEN NOT MATCHED THEN INSERT ({cols}) VALUES ({vals});")
        return sel, more, upd
    if fam == 'user':
        sel = f"SELECT USER_ID, RULE_ID, IS_ACTIVE, KEY_VAL, KEY_ADI\n  FROM KLINIK_ADM.T_KULLANICI_KURALLAR\n WHERE RULE_ID = {k}\n   AND USER_ID = :USER_ID"
        more = [{'q': 'Değere göre kaç kullanıcı', 'sql': f"SELECT KEY_VAL, COUNT(*)\n  FROM KLINIK_ADM.T_KULLANICI_KURALLAR\n WHERE RULE_ID = {k}\n GROUP BY KEY_VAL"}]
        upd = f"-- ÇALIŞTIRMADAN ÖNCE ONAY ALIN (kullanıcının kendi tercihi)\nUPDATE KLINIK_ADM.T_KULLANICI_KURALLAR\n   SET KEY_VAL = '1'\n WHERE RULE_ID = {k}\n   AND USER_ID = :USER_ID;"
        return sel, more, upd
    return '', [], ''


def _uat(fam, key, snap):
    """(state 'on' / 'off' / 'part' / '' , text) for the card, from the snapshot"""
    if not snap: return '', ''
    fac = snap.get('fac', {})
    ev = (snap.get('envOf') or {}).get(f'{fam}:{key}') or snap.get('env', 'uat')
    E = ENV_TR.get(ev, ev.upper() + "'de")
    lag = f"{ENV_TR.get(snap.get('env'), '')} henüz yok; durum {ABL.get(ev, ev.upper())}. " if ev != snap.get('env') else ''
    nm = lambda cs: ', '.join(f'{c} {fac.get(c, "")}'.strip() for c in cs[:25]) + (f' … (+{len(cs) - 25})' if len(cs) > 25 else '')
    if fam == 'fs':
        s = snap['fs'].get(key)
        if not s: return 'off', f'{E} T_OZELLIK_ANAHTAR satırı yok (anahtar tanımsız: kod varsayılanı geçerli).'
        if s['active'] != 'Y': return 'off', lag + 'Ana anahtar KAPALI (IS_ACTIVE = N): hiçbir şubede açık değil.'
        if s['all'] == 'Y': return 'on', lag + 'Açık: tüm şube ve doktorlarda (ALL_FACILITIES = Y).' + (f' Parametre değeri: {s["param"]}.' if s.get('param') else '') + (f' Gün sınırı uygulanmayan {s["services"]} servis.' if s.get('services') else '')
        w = s['where']
        return ('part' if w else 'off'), lag + (f'Yalnız seçili şubelerde açık ({len(w)}): {nm(w)}.' if w else 'Kapsam seçili şubeler ama açık şube yok.') + (f' {s["doctors"]} doktor kaydı (ALL_DOCTORS = N şubeler için).' if s['doctors'] else '')
    if fam == 'pilot':
        s = snap['pilot'].get(key)
        if not s: return '', ''
        w = s['where']
        return ('part' if w else 'off'), lag + (f'Pilot (açık) şubeler ({len(w)}): {nm(w)}.' if w else 'Pilot şube yok: her yerde eski akış.') + (f' Kapalı satır: {", ".join(s["off"])}.' if s['off'] else '') + (f' Yalnız seçili doktorlarda: {", ".join(s["doctorsOnly"])} ({s["doctors"]} doktor).' if s.get('doctorsOnly') else '')
    if fam == 'user':
        s = snap['user'].get(key)
        if not s: return 'off', f'{E} bu kurala ait kullanıcı satırı yok (herkes varsayılanda).'
        return ('part' if s.get('on') else 'off'), lag + f'{s.get("on", 0)} kullanıcıda açık, {s.get("off", 0)} kullanıcıda kapalı' + (f', {s["val"]} kullanıcıda başka değer' if s.get('val') else '') + '.'
    if fam in ('sube', 'app'):
        s, a = snap['sube'].get(key), snap['app'].get(key)
        parts, st = [], ''
        if a:
            parts.append('T_APP_CONFIG: ' + ('açık' if a[0] == 'on' else 'kapalı' if a[0] == 'off' else 'değer girili (açık / kapalı değil)'))
            st = 'on' if a[0] == 'on' else 'off' if a[0] == 'off' else 'part'
        if s:
            if s['val'] and not s['on'] and not s['off']: parts.append(f'{s["val"]} şubede değer girili: {nm(s["where"])}')
            else:
                parts.append(f'{s["on"]} şubede açık, {s["off"]} şubede kapalı' + (f', {s["val"]} şubede başka değer' if s['val'] else '') + (f'. Açık / değerli: {nm(s["where"])}' if s['where'] else ''))
            st = 'on' if s['on'] and not s['off'] else 'part' if s['on'] or s['val'] else (st or 'off')
        if not parts: return 'off', f'{E} bu anahtarın satırı yok: kod varsayılanı geçerli (çoğunlukla kapalı, GETIR_FACILITY_PARAM boşu \'F\' döner).'
        return st, '; '.join(parts) + '.'
    return '', 'Değer sunucudaki config dosyasında; veritabanından okunamaz.'


def _where(fam, key, snap):
    """[{f: facility code, n: short name, on, all: all doctors, dr: doctor codes}] or 'all' (every facility) or None (not facility based)"""
    if not snap: return None
    fac = snap.get('fac', {})
    out = lambda xs: [{'f': x['f'], 'n': fac.get(x['f'], ''), 'on': x['on'], 'all': x['all'], 'dr': x['dr']} for x in xs]
    if fam == 'fs':
        s = snap['fs'].get(key)
        if not s: return None
        if s['all'] == 'Y': return 'all'
        return out(s.get('scope', []))
    if fam == 'pilot':
        s = snap['pilot'].get(key)
        return out(s.get('scope', [])) if s else None
    if fam == 'sube':
        s = snap['sube'].get(key)
        return [{'f': f, 'n': fac.get(f, ''), 'on': True, 'all': True, 'dr': []} for f in s['where']] if s and s['where'] else None
    return None


def _env(fam, key, snap):
    if not snap or fam == 'cfg': return ''
    return ((snap.get('envOf') or {}).get(f'{fam}:{key}') or snap.get('env', '')).upper()


def _cards(hits, snap, text, db):
    over = text.get('cards', {}) if text else {}
    groups = defaultdict(list)
    for h in hits: groups[(h[0], h[1])].append(h)
    # a key seen both as app and sube (AppSettingsDictionary carries şube parameters): one card, family by where UAT has it
    cards = []
    for (fam, key), hs in sorted(groups.items(), key=lambda x: (x[0][0], x[0][1].upper())):
        if SECRET.search(key): continue
        ctxs = [h[5] for h in hs]
        u = None
        if snap and fam in ('sube', 'app'): u = snap['sube'].get(key) or ({'n': 1, 'val': 0} if snap['app'].get(key) and snap['app'][key][0] != 'val' else None)
        ov = over.get(f'{fam}:{key}') or over.get(key) or {}
        if 'kind' in ov and ov['kind'] is None: continue           # written off as not a switch in the texts
        kind = ov.get('kind') or _kind(fam, key, ctxs, u)
        if not kind: continue
        on, off = {'fs': ('Y', 'N'), 'pilot': ('Y', 'N'), 'user': ('1', '0')}.get(fam) or _on_value(ctxs)
        if ov.get('on'): on, off = ov['on'], ov.get('off', off)
        uses, screens = [], set()
        for f, h in ((h[2], h) for h in hs):
            n = _encl(db, f, h[3])
            nm = n[2] if n else ''
            lay = LAYER.get(n[1], '') if n else ('PL/SQL' if f.startswith(DB_REPO) else '')
            if n and db is not None:
                if n[1] == 'web': screens.add(n[2])
                for w in _up_webs(db, n[0], n[1]): screens.add(w)
            uses.append({'f': f.split('/', 1)[1], 'l': h[3], 'n': nm, 'lay': lay, 'code': h[4]})
        uses.sort(key=lambda x: ({'Razor': 0, 'JS': 1, 'MVC action': 2, 'C#': 3, 'WebAPI': 4, 'Utility': 5, 'DAL': 6, 'PL/SQL': 7, 'Trigger': 8}.get(x['lay'], 9), x['f'], x['l']))
        scr = sorted(s for s in screens if not s.startswith(('Web.Admin', 'Rcm.')))
        sel, more, upd = _sql(fam, key, on, off)
        st, ut = _uat(fam, key, snap)
        src, how = SRC[fam]
        name = ov.get('name') or ((snap or {}).get('fs', {}).get(key, {}).get('name') if fam == 'fs' else '') or key
        manage = ov.get('manage') or {
            'fs': 'Ekrandan: CM Web /FeatureSwitch (Özellik Aç / Kapat; menüde yok, link ile). Ana anahtar, kapsam (tüm şubeler / seçili şubeler), şube ve doktor. Her değişiklik T_OZELLIK_ANAHTAR_LOG\'a yazılır.',
            'pilot': 'Ekrandan: CM Web /FeatureSwitch, ' + ('"Diş Modülü"' if key == 'DENTAL_PILOT' else '"Reçetem"') + ' sekmesi (şube; Reçetem\'de doktor da).',
            'sube': 'DB\'den, şube bazında: CORE.CR_SUBE_PARAMETRE (PARAMETER_CODE = \'' + key + '\', şube = CR_SUBE.SUBE_KOD). CM ve CM Admin repolarında bu tabloya yazan ekran koddan çıkarılamadı (CM Admin\'de yalnız SYSTEM_PARAM tanım listesi var).',
            'app': 'DB\'den, genel (bütün şubeler): KLINIK.T_APP_CONFIG (KEY = \'' + key + '\'). Aynı adlı şube parametresi varsa o şubede onu ezer. Bu tabloya yazan ekran koddan çıkarılamadı.',
            'user': 'Kullanıcı bazında: KLINIK_ADM.T_KULLANICI_KURALLAR (RULE_ID = ' + key + ', USER_ID). Kullanıcının kendi ayar ekranından yazıldığı yer: koddan çıkarılamadı.',
            'cfg': 'Config dosyasından: web.config <appSettings> ya da appsettings.json anahtarı "' + key + '" (sunucu bazında). Değer yazılmaz.'}[fam]
        what = ov.get('what') or ''
        if not what:
            pl = [u_ for u_ in uses if u_['lay'] == 'PL/SQL']
            what = 'Koddan çıkarılamadı; kodda okunduğu yer: ' + (', '.join(sorted({u_['n'] for u_ in pl if u_['n']})[:3]) if pl else (uses[0]['f'].split('/')[-1] if uses else '-')) + '.'
        cards.append({'key': f'{fam}:{key}', 'code': key, 'name': name, 'fam': fam, 'src': src, 'how': how, 'kind': kind, 'what': what,
                      'on': ov.get('whenOn', ''), 'off': ov.get('whenOff', ''), 'screen': ov.get('screen', ''), 'manage': manage,
                      'scope': {'fs': 'şube + doktor (+ servis)', 'pilot': 'şube' + (' + doktor' if key == 'RECETEM_PILOT' else ''), 'sube': 'şube', 'app': 'genel (şube parametresi ezer)',
                                'user': 'kullanıcı', 'cfg': 'sunucu'}[fam],
                      'chain': CHAIN[fam][0], 'cache': CHAIN[fam][1], 'uses': uses[:40], 'nUses': len(uses), 'screens': scr[:30], 'nScreens': len(scr),
                      'sql': sel, 'more': more, 'upd': upd, 'onv': on, 'offv': off, 'uat': st, 'uatText': ut, 'env': _env(fam, key, snap), 'where': _where(fam, key, snap), 'notes': ov.get('notes', ''),
                      'sqlOk': (snap or {}).get('sql', {}).get(f'{fam}:{key}', '')})
    have = {c['key']: c for c in cards}
    for e in (text.get('extra', []) if text else []):
        if e['key'] in have:                  # the scan found it too: keep its code lines, take the written texts
            have[e['key']].update({k: v for k, v in e.items() if k not in ('uses', 'nUses', 'notes')})
            continue
        c = {'uses': [], 'screens': [], 'nUses': 0, 'nScreens': 0, 'more': [], 'sql': '', 'upd': '', 'on': '', 'off': '', 'screen': '', 'notes': '', 'sqlOk': '',
             'uat': '', 'uatText': '', 'kind': 'toggle', 'chain': '', 'cache': '', 'onv': '', 'offv': '', 'scope': ''}
        c.update(e)
        if snap and c.get('fam') in ('fs', 'pilot') and not c.get('uatText'): c['uat'], c['uatText'] = _uat(c['fam'], c['code'], snap)
        c['env'] = _env(c.get('fam', ''), c['code'], snap)
        c['where'] = _where(c.get('fam', ''), c['code'], snap)
        if not c.get('sql') and c.get('fam'): c['sql'], c['more'], c['upd'] = _sql(c['fam'], c['code'], 'T', 'F')
        cards.append(c)
    return cards


def _names(path=NAMES):
    """{personnel code: name} of the hand-kept file: two columns split by ; , or a tab, quotes and a header line allowed, UTF-8 or Windows-1254"""
    if not os.path.isfile(path): return {}
    raw = open(path, 'rb').read()
    try: txt = raw.decode('utf-8-sig')
    except UnicodeDecodeError: txt = raw.decode('cp1254', 'replace')
    d = {}
    for line in txt.splitlines():
        m = re.match(r'\s*"?([^";,\t]+?)"?\s*[;,\t]\s*"?(.*?)"?\s*$', line)
        if not m or not m.group(2).strip() or re.fullmatch(r'(?i)(doctor|doktor|personel)[ _]?(code|kodu?)', m.group(1).strip()): continue
        d[m.group(1).strip()] = re.sub(r'\s+', ' ', m.group(2).replace('"', '')).strip()
    return d


def build():
    snap = json.load(open(SNAP, encoding='utf-8')) if os.path.isfile(SNAP) else None
    text = json.load(open(TEXT, encoding='utf-8')) if os.path.isfile(TEXT) else {}
    hits = scan()
    cards = _cards(hits, snap, text, _graph())
    src = 'CM kodu (CM, KLN_DB) taraması' + (f' + {snap["env"].upper()} (salt okunur, Merkez) {snap["date"]}' + (f'; {snap["fallback"].upper()}: {len(snap["envOf"])} switch' if snap.get('envOf') else '') if snap else ' (veritabanı durumu yok: python codemap.py cm-switches fetch)')
    d = {'src': src, 'env': (snap or {}).get('env', '').upper(), 'S': cards}
    names = _names()      # only the doctors a switch names go to the page
    dn = {c: names[c] for c in sorted({c for s in cards for x in (s.get('where') if isinstance(s.get('where'), list) else []) for c in x.get('dr', [])}) if c in names}
    if dn: d['DN'] = dn
    js = ('// domains/medical/cm/web/data/cm_switches.js: generated by domains/medical/cm/code/switches.py build (do not edit). CM switches for the "Switch\'ler" tab:\n'
          '// every on / off key the CM code reads, where it is used, where it is set (screen / DB / config), how the value is read, ready SQL and the state in PREPROD (UAT for what PREPROD does not have yet).\n'
          'const CMSWC=' + json.dumps(d, ensure_ascii=False, separators=(',', ':')) + ';\n')
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    open(OUT, 'w', encoding='utf-8', newline='\n').write(js)
    by = defaultdict(int)
    for c in cards: by[c['fam']] += 1
    print(f'{OUT}: {len(cards)} switch (' + ', '.join(f'{SRC[k][0]} {v}' for k, v in sorted(by.items())) + ')')


def main(argv):
    if hasattr(sys.stdout, 'reconfigure'): sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    if not argv or argv[0] not in ('scan', 'fetch', 'build'):
        print(__doc__); return 1
    if argv[0] == 'scan':
        hits = scan()
        g = defaultdict(list)
        for h in hits: g[(h[0], h[1])].append(h)
        for (fam, key), hs in sorted(g.items()):
            k = _kind(fam, key, [h[5] for h in hs])
            print(f'{fam:5} {k or "-":6} {key:45} {len(hs):3}  {hs[0][2]}:{hs[0][3]}')
        print(f'{len(g)} anahtar, {len(hits)} kullanım'); return 0
    env = argv[argv.index('--env') + 1] if '--env' in argv else 'preprod'
    fb = argv[argv.index('--fallback') + 1] if '--fallback' in argv else 'uat'
    return fetch(env, fb) if argv[0] == 'fetch' else build()
