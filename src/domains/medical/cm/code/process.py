"""CM processes: the data of the CM "Süreçler" tab (domains/medical/cm/web/data/cm_process.js): every end-to-end business process of CM
(screens, services, procedures, tables, outside systems), in the card shape of MM's "ERP entegrasyonu" / "CM entegrasyonu" tabs.

python codemap.py cm-process build [--strict]  writes web/data/cm_process.js from the hand-written cards in data/process/*.json (one file per
                                              area, _meta.json: areas, systems, notes for unlinked screens / tables) and the graph (which
                                              controllers and CM tables no card names: the "Bağlanmayanlar" list). Warns on unknown links
                                              (log / MM flow / related process keys, tables the graph does not know); --strict fails on them.
python codemap.py cm-process check [--env uat] runs every card's SQL once on UAT through Merkez (read-only) with its :VALUES as NULL and
                                              writes the result to data/cm_process_check.json (the tab's source line shows it).
The cards are written from the CM code, KLN_DB and UAT (read-only); each was read a second time against the code and UAT."""
import glob, json, os, re, sqlite3, sys, time

from core.config import data_file, web_file, DB_PATH

DIR = data_file('cm', 'process')
CHECK = data_file('cm', 'cm_process_check.json')
OUT = web_file('cm', 'data', 'cm_process.js')
LOGS = web_file('cm', 'data', 'cm_logs.js')
MMCM = web_file('mm', 'data', 'mm_cm.js')
CM_SCHEMAS = ('KLINIK', 'KLINIK_ADM', 'KLINIK_AMH')
SRC_KINDS = ('web', 'api', 'proc', 'table', 'trigger', 'job', 'code', 'uat', 'note', 'doc')
# words that would put a person's data on screen: a card's SQL must not select them (KVKK); checked on build
PII = re.compile(r'\b(ADI|SOYADI|AD|SOYAD|PATIENT_NAME|HASTA_SOYADI|TCKIMLIK\w*|TC_KIMLIK\w*|TCKN|TELEFON\w*|CEP_TEL\w*|GSM|ADRES\w*|E_?MAIL|EPOSTA|MATERNITY_DATED|DOGUMTARIHI|ANNE_NAME|BABA_NAME)\b')


def _js_obj(path, var):
    if not os.path.isfile(path): return None
    s = open(path, encoding='utf-8').read()
    i = s.index('{', s.index(var)); return json.loads(s[i:s.rstrip().rstrip(';').rindex('}') + 1])

def _load():
    meta = json.load(open(os.path.join(DIR, '_meta.json'), encoding='utf-8'))
    cards = []
    for f in sorted(glob.glob(os.path.join(DIR, '*.json'))):
        if os.path.basename(f).startswith('_'): continue
        d = json.load(open(f, encoding='utf-8'))
        for p in d.get('processes', d if isinstance(d, list) else []):
            p['_file'] = os.path.basename(f); cards.append(p)
    return meta, cards

def _norm(p):
    """every field the view reads, with its default; steps / status / why in one shape"""
    o = {k: p.get(k, '') for k in ('key', 'area', 'name', 'short', 'about', 'who', 'when', 'from', 'undo', 'notes')}
    o['systems'] = list(p.get('systems') or [])
    o['steps'] = [{'text': s.get('text', ''), 'short': s.get('short', ''), 'screen': s.get('screen', ''), 'svc': s.get('svc', ''), 'proc': s.get('proc', ''),
                   'ext': s.get('ext', ''), 'reads': list(s.get('reads') or []),
                   'writes': [w if isinstance(w, dict) else {'table': w, 'op': 'YAZAR', 'n': ''} for w in (s.get('writes') or [])]} for s in p.get('steps') or []]
    for s in o['steps']:
        for w in s['writes']: w.setdefault('op', 'YAZAR'); w.setdefault('n', '')
    st = p.get('status') or {}
    o['status'] = {'where': st.get('where', ''), 'values': [{'v': v.get('v', ''), 'meaning': v.get('meaning', '')} for v in st.get('values') or []]}
    o['logs'] = list(p.get('logs') or []); o['mm'] = list(p.get('mm') or []); o['rel'] = list(p.get('rel') or [])
    o['bridge'] = [b if isinstance(b, dict) else {'q': b, 'n': ''} for b in (p.get('bridge') or [])]
    o['why'] = [{'q': w.get('q', ''), 'text': w.get('text', ''), 'sql': w.get('sql', '')} for w in p.get('why') or []]
    o['src'] = [s if isinstance(s, dict) else {'k': 'code', 'v': s} for s in (p.get('src') or [])]
    return o

def _graph():
    if not os.path.isfile(DB_PATH): return None, None, None
    c = sqlite3.connect(DB_PATH)
    web = [n for (n,) in c.execute("SELECT name FROM nodes WHERE kind='web'")]
    tabs = {}
    for n, f in c.execute("SELECT name, file FROM nodes WHERE kind='table'"):
        m = re.search(r'/(KLINIK|KLINIK_ADM|KLINIK_AMH)/', f or '')
        if m: tabs[n] = m.group(1)
    written = {n for (n,) in c.execute("SELECT DISTINCT n.name FROM edges e JOIN nodes n ON n.id=e.dst WHERE e.type='writes' AND n.kind='table'")}
    procs = {n for (n,) in c.execute("SELECT name FROM nodes WHERE kind='proc'")}
    return web, (tabs, written), procs

def _ctrl(n): return n.rsplit('.', 1)[0]

def _orphans(meta, cards, web, tabs):
    """controllers no card's source names, and CM tables something writes that no card mentions anywhere"""
    names = set(); words = set()
    for p in cards:
        for s in p['src']:
            if s['k'] == 'web': names.add(s['v'])
        words |= set(re.findall(r'[A-Z][A-Z0-9_$#]{2,}', json.dumps(p, ensure_ascii=False)))
    cov = {_ctrl(n) for n in names}
    on = meta.get('orphans', {})
    sn, tn = on.get('screens', {}), on.get('tables', {})
    O = {'about': on.get('about', ''), 'screens': [], 'tables': []}
    if web:
        cnt = {}
        for n in web: cnt[_ctrl(n)] = cnt.get(_ctrl(n), 0) + 1
        for c, k in sorted(cnt.items(), key=lambda x: (-x[1], x[0])):
            if c in cov: continue
            O['screens'].append({'n': c, 'c': k, 'why': sn.get(c, '')})
    for x in on.get('screenGroups', []): O['screens'].append(x)
    if tabs:
        t, written = tabs
        for name in sorted(written):
            if name not in t or name in words: continue
            why = tn.get(f'{t[name]}.{name}', '')
            if not why:
                why = ('Log / geçmiş tablosu (Loglar sekmesinde)' if re.search(r'LOG|HIST|AUDIT|TARIHCE', name) else
                       'Geçici / ara tablo' if re.search(r'TMP|TEMP|_GT$|GECICI', name) else
                       'Tanım / parametre tablosu' if re.search(r'PARAM|TANIM|_DEF|DEFINITION|_TYPE|ENUM|SETTING|AYAR|CONFIG', name) else '')
            O['tables'].append({'n': f'{t[name]}.{name}', 'why': why})
    return O

def _warn(meta, cards, procs, tabs):
    w = []
    keys = [p['key'] for p in cards]
    for k in {k for k in keys if keys.count(k) > 1}: w.append(f'çift key: {k}')
    areas = {a['k'] for a in meta['areas']}
    logs = {l['key'] for l in (_js_obj(LOGS, 'CMLOG') or {}).get('L', [])}
    mm = {f['key'] for f in (_js_obj(MMCM, 'MMCM') or {}).get('F', [])}
    allt = set(tabs[0]) if tabs else set()
    for p in cards:
        k = p['key']
        if not k or not p['name']: w.append(f'{k}: key / ad boş')
        if p['area'] not in areas: w.append(f'{k}: alan yok: {p["area"]}')
        if len(p['steps']) < 2: w.append(f'{k}: {len(p["steps"])} adım')
        for x in p['logs']:
            if logs and x not in logs: w.append(f'{k}: log key yok: {x}')
        for x in p['mm']:
            if mm and x not in mm: w.append(f'{k}: MM akışı yok: {x}')
        for x in p['rel']:
            if x not in keys: w.append(f'{k}: ilgili süreç yok: {x}')
        for s in p['src']:
            if s['k'] not in SRC_KINDS: w.append(f'{k}: kaynak türü: {s["k"]}')
        for wy in p['why']:
            if not wy['sql']: continue
            body = re.sub(r'--[^\n]*', '', wy['sql'])
            if PII.search(re.sub(r"'[^']*'", '', body).upper()): w.append(f'{k}: SQL kişisel veri kolonu içeriyor olabilir: {wy["q"][:50]}')
            if '@' in body: w.append(f'{k}: SQL DB link içeriyor: {wy["q"][:50]}')
        for s in p['steps']:
            for t in s['reads'] + [x['table'] for x in s['writes']]:
                sch, _, nm = t.rpartition('.')
                if sch in CM_SCHEMAS and allt and nm not in allt: w.append(f'{k}: grafikte olmayan CM tablosu: {t}')
    return w

def build(strict=False):
    meta, raw = _load()
    cards = [_norm(p) for p in raw]
    order = {a['k']: i for i, a in enumerate(meta['areas'])}
    cards.sort(key=lambda p: (order.get(p['area'], 99), raw[[q['key'] for q in raw].index(p['key'])].get('order', 50)))
    web, tabs, procs = _graph()
    warn = _warn(meta, cards, procs, tabs)
    for x in warn: print('uyarı:', x, file=sys.stderr)
    if strict and warn: return 1
    chk = json.load(open(CHECK, encoding='utf-8')) if os.path.isfile(CHECK) else None
    nsql = sum(1 for p in cards for w in p['why'] if w['sql'])
    src = meta.get('src', '') + (f'; {chk["ok"]}/{chk["n"]} SQL {chk["env"].upper()}\'de {chk["date"]} hatasız çalıştı' if chk and not chk.get('bad') else
                                 f'; SQL denetimi: {chk["bad"]} hatalı ({chk["date"]})' if chk else '; SQL\'ler henüz denetlenmedi')
    d = {'src': src, 'summary': meta.get('summary', ''), 'A': meta['areas'], 'P': cards, 'O': _orphans(meta, cards, web, tabs), 'nsql': nsql}
    js = ('// domains/medical/cm/web/data/cm_process.js: generated by domains/medical/cm/code/process.py build (do not edit). CM business processes for the\n'
          '// "Süreçler" tab: who, trigger, steps (screen, service, procedure, tables, outside system), status values, undo, logs / outside links / MM flows, why it got stuck.\n'
          'const CMPROC=' + json.dumps(d, ensure_ascii=False, separators=(',', ':')) + ';\n')
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    open(OUT, 'w', encoding='utf-8', newline='\n').write(js)
    by = {}
    for p in cards: by[p['area']] = by.get(p['area'], 0) + 1
    print(f'{OUT}: {len(cards)} süreç, {sum(len(p["steps"]) for p in cards)} adım, {nsql} SQL; '
          f'bağlanmayan {len(d["O"]["screens"])} ekran grubu, {len(d["O"]["tables"])} tablo; {len(warn)} uyarı')
    print(' · '.join(f'{a["n"]} {by[a["k"]]}' for a in meta['areas'] if a['k'] in by))
    return 0

def check(env):
    """every card's SQL once on UAT with its :VALUES as NULL (it parses and reaches the right tables; no rows come back)"""
    from core.tools.merkez import Merkez
    k = Merkez(env)
    meta, raw = _load()
    n = bad = 0; errs = []
    for p in map(_norm, raw):
        for w in p['why']:
            if not w['sql']: continue
            n += 1
            t = re.sub(r':[A-Z][A-Z0-9_]*', 'NULL', w['sql'].rstrip().rstrip(';'))
            try:
                txt = k.call('db_sorgu', {'sql': f'select count(*) from (\n{t}\n)', 'limit': 1})
                if re.search(r'ORA-\d|KVKK|reddedil', txt): raise RuntimeError(txt[:300])
            except Exception as e:
                bad += 1; errs.append({'key': p['key'], 'q': w['q'], 'err': str(e)[:300]}); print(f'{p["key"]} / {w["q"][:60]}: {str(e)[:200]}')
    json.dump({'env': env, 'date': time.strftime('%d.%m.%Y'), 'n': n, 'ok': n - bad, 'bad': bad, 'errors': errs},
              open(CHECK, 'w', encoding='utf-8', newline='\n'), ensure_ascii=False, indent=1)
    print(f'{n} SQL denendi, {bad} hatalı; {CHECK}')
    return 1 if bad else 0

def main(argv):
    if not argv or argv[0] not in ('build', 'check'):
        print(__doc__); return 1
    env = argv[argv.index('--env') + 1] if '--env' in argv else 'uat'
    return check(env) if argv[0] == 'check' else build('--strict' in argv)
