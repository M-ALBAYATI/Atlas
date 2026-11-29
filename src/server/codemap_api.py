"""CodeMap API: what Merkez's test Claude reads from the map and the one thing it may write (an item's test record). Standard library only.

  python3 -I server/codemap_api.py            serve on 127.0.0.1:<ApiPort> (systemd: codemap-api.service; nginx publishes it under /api/)

Every request carries  Authorization: Bearer <CODEMAP_API_KEY>  (environment file). Read:
  GET  /api/v1/saglik                              is the map there, when was it built
  GET  /api/v1/bul?q=<text>[&tur=proc|table|web|view|js|ng|api|util|dal][&cap=30]     nodes by name
  GET  /api/v1/etki?ad=<name>[&ad=<name>...]       for procs / tables / actions / methods: the screens that reach them
  GET  /api/v1/madde/<KEY>                         the item's record (map filling and test runs written here)
Map questions (read only; the same data codemap.py prints, as JSON; every answer cut to cap, "kesildi" says how much was left out;
proje=cm|enabiz|mm|cmadmin, default cm). Every answer carries "metin": the command's printed output (masked, at most 40 000 characters,
the last line says when it was cut) beside the structured fields. A name that is not found: 404 with similar names in "hata".
  GET  /api/v1/ekran?ad=<preset|view>[&ara=<text>][&profil=0|1|2][&tumu=1][&cap=200]      buttons / menus -> action -> procs -> tables (screen);
                                                   no ad: the project's presets (screen --list)
  GET  /api/v1/gezinme?ad=..[&ara=<text>][&servis=<name|code>][&derinlik=5][&profil=..][&tumu=1][&cap=300]   menu -> screens -> popups (nav);
                                                   no ad: the project's presets (nav --list)
  GET  /api/v1/sart?ad=..[&ara=<button|screen text>][&servis=..][&cap=30]   display condition, where its value is set, procs (nav --cond);
                                                   no ad: the project's preset (Doktor, E-Nabız, MM, CM Admin)
  GET  /api/v1/tablo?ad=<TABLE>[&yon=yazan|okuyan][&proje=..][&cap=40]   procs writing / reading it, the screens reaching them (table),
                                                   column meanings
  GET  /api/v1/log[?proje=cm|mm|enabiz][&ara=<text>][&cap=20]   logs (the "Loglar" tabs): what each log records, who writes it, columns,
                                                   which value finds a record and the SQL; no ara: the list of logs
  GET  /api/v1/job[?proje=cm|mm|enabiz][&ara=<text>][&cap=60]   scheduled work (the map's "Zamanlanmış iş" rows): how often, what it
                                                   reaches, what it does, on or off
  GET  /api/v1/madde/<KEY>/kart[?cap=60]           the item's test card (screens to test, open items to test with it, other screens the
                                                   changed code reaches, database changes, technical detail); no names, work log, scores
Jira texts in the card go through the Jira mask. X-Merkez-User: <who Merkez calls for> is checked for shape and written to api.log only.
Write (only the item's record: domains/<domain>/shared/jira/tests/<KEY>.json, then the map is rebuilt and published):
  POST /api/v1/madde/<KEY>/test                    one test run (+ optionally the item's map when the map has none yet)
  PUT  /api/v1/madde/<KEY>/test/<ID>/pdf           the run's PDF report (application/pdf)
Texts are checked against a fixed shape and masked (secrets, patient names / numbers, TC kimlik no) before they are stored; nothing
else on the server can be written through this API.
The page's own calls (no Bearer key; Atlas tests the item itself, see codemap_server.py test-queue):
  POST /api/v1/test-iste/<KEY>                     ask for a test run (no key, no daily limit); one per item at a
                                                   time; writes state/test-sira/<KEY>.json
                                                   {"senaryo": <text>, "plan": <the approved plan>} both optional
  POST /api/v1/test-plan/<KEY>                     a short test plan for the analyst to edit and approve before the test (server/test_plan.py;
                                                   the same Jira login; a fast Claude run, synchronous): {plan, sn}
  GET  /api/v1/test-durum/<KEY>                    sirada / calisiyor / bitti / hata (state/test-durum/<KEY>.json)
  POST /api/v1/test-durdur/<KEY>                   stops the running test (Claude and its tools end; state "durduruldu")
  GET  /api/v1/test-liste                          every item's last test and documentation state (the page's Testler tab)
  GET  /api/v1/olaylar                             the page's live view (Server-Sent Events): isler (that list), akis (the running jobs'
                                                   live progress) and surum (surum.json)
  GET  /api/v1/test-akis/<KEY>                     a job's progress, running or ended (state/test-akis: phases, steps, events, screenshots)
  GET  /api/v1/test-gorsel/<KEY>/<file>            one screenshot of that run, only one its progress lists as showable (dok-akis, dok-gorsel too)
  GET  /api/v1/test-canli/<KEY>/<rol>              the running test's live screen of one role, as a stream (MJPEG), only while it runs (27.11.2026)
  GET  /api/v1/test-video/<KEY>/<n>                part n of the test's screen recording (WebM) of the run its progress names (27.11.2026)
                                                   at once after each change; ?tek=1: both as one JSON answer
  (dok-iste / dok-durum / dok-durdur: the same for the documentation)
  POST /api/v1/test-pdf/<KEY>  [{"id": "<run>"}]   a finished Atlas test's PDF, made when asked for (the last run without id; no key)
  test-iste / dok-iste with  X-Atlas-Claude: <key>   the person's own Claude account for this job (claude setup-token; optional): kept in
                                                   memory only, never written; the runner takes it once:
  POST /api/v1/claude-anahtar/<KEY> {"is", "jeton"}  Bearer key, from this machine only (codemap_server.py test-queue)
  POST /api/v1/jira-ekle/<KEY>  {"pdf": <name>}    attaches Atlas's own test / documentation PDF of the item to the item in Jira, as the
                                                   user: Authorization: Basic base64(Jira e-mail:API token), passed to Jira and never kept
  POST /api/v1/test-yorum/<KEY> {"metin", "gorseller": [n]}   Akış: the last Atlas test's ready comment (edited) to the item, with its pictures
  POST /api/v1/test-bulgu/<KEY> {"run", "i", "ok"}  Akış: a finding the test was not sure of marked as not the item's (or the mark taken back);
                                                   the run's result is worked out again; kept in the record with who and when
  POST /api/v1/jira-yorum/<KEY> {"metin": <text>}  the person's comment on the item (Developer / Analist by title, checked by accountId)
  POST /api/v1/jira-varsayilan {"keys": [...]}    each item's default Assignee for the two moves (reporter / first developer), read only
  POST /api/v1/jira-asama/<KEY>  {"yon": "ileri"|"geri", "yap"}   Pano: the person's own item (Assignee) one stage on or back, by a
                                                   transition Jira opens to that account; nothing else changes
  POST /api/v1/jira-gecis/<KEY>  {"hedef": "uat"|"geri"}   the transition to that stage, default Assignee, the people (read only);
                                 with "yap": true, "atanan": <accountId>, "not": <text>: moves the item as the user (same login)
  POST /api/v1/sor  {"soru", "adaylar", "sekme"[, "gorseller"]}  Claude'a sor: a short answer from the map and where the page goes (server/sor.py;
                                                   the same Jira login, a limit per account); "derin": true starts the code step
                                                   (repos + UAT's data dictionary): {"is": <id>}
  GET  /api/v1/sor/<id>                           the code step's state and answer; POST /api/v1/sor/<id> stops it
  POST /api/v1/sor-kayit {"soru", "yanit", "git", "ms"}   an answer the page found itself, to the log (state/sor-log.jsonl; read on the
                                                   server only, no page shows it); with the Jira login
"""
import contextlib, datetime, hmac, io, json, os, re, secrets, shutil, sqlite3, subprocess, sys, threading, time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

HERE = os.path.dirname(os.path.abspath(__file__))
TOOL = os.path.dirname(HERE)
sys.path.insert(0, TOOL)
S = json.load(open(os.path.join(HERE, 'settings.json'), encoding='utf-8-sig'))
ROOT = S['Root']
DOMAIN = (S.get('Domains') or ['medical'])[0]
os.environ.setdefault('CODEMAP_DOMAIN', DOMAIN)
os.environ.setdefault('CODEMAP_DB_DIR', os.path.join(ROOT, 'db'))
os.environ.setdefault('CODEMAP_REPOS_ROOT', os.path.join(ROOT, 'repos'))

from core.built import built_graph, data_files                 # noqa: E402
from core.config import DB_PATH, MAP_OUT, TESTS_DIR, TESTS_JS, web_file      # noqa: E402  (after the environment above)
from core.queries import KIND_ALIAS, loc, lookup, screens_of, table_report, table_triggers, table_users      # noqa: E402
from core.text import cut_txt                                       # noqa: E402
from core.tools.jira import mask                                    # noqa: E402
from core.views.conditions import COND_KINDS, cond_detail, cond_line, cond_plain, cond_stats, nav_conds      # noqa: E402
from core.views.nav import NAV_KINDS, NAV_TYPES, SERVICES, nav_build, nav_visible, nv_anc      # noqa: E402
from core.views.screen import Screen, build_screen, load_presets, screen_report, screen_stats      # noqa: E402
import core.views.angular, domains.medical.cmadmin.code.nav         # noqa: E402,F401  their Nav classes add themselves to NAV_TYPES (as core/cli.py)

KEY_RE = re.compile(r'^[A-Z][A-Z0-9]{1,15}-\d{1,7}$')
ID_RE = re.compile(r'^\d{8}-\d{6}-[0-9a-f]{4}$')
PDF_DIR = os.path.join(TESTS_DIR, 'pdf')
LOG = os.path.join(ROOT, 'log', 'api.log')
MAX_JSON, MAX_PDF, MAX_RUNS = 512 * 1024, 25 * 1024 * 1024, 50
WRITE = threading.Lock()
RESULTS = ('GECTI', 'KALDI', 'KISMI', 'TETKIK_EDILEMEDI')
STATES = ('gecti', 'kaldi', 'kismi', 'edilemedi')
SEVERITY = ('kritik', 'onemli', 'dusuk')
DB_STATES = ('yeni', 'değişti', 'okunur')


class Bad(Exception):
    def __init__(self, code, msg, login=False): super().__init__(msg); self.code = code; self.login = login   # login: Jira'ya ekle, the window opens


def tr_dt():
    """now in Turkey's time (UTC+3 all year) whatever the machine's zone is (the server runs in UTC): the records' times are Turkey's"""
    return datetime.datetime.now(datetime.timezone.utc).replace(tzinfo=None) + datetime.timedelta(hours=3)


def now(): return tr_dt().strftime('%Y-%m-%d %H:%M')


def log(m):
    os.makedirs(os.path.dirname(LOG), exist_ok=True)
    with open(LOG, 'a', encoding='utf-8') as f: f.write(f'{datetime.datetime.now():%Y-%m-%d %H:%M:%S} {" ".join(str(m).splitlines())}\n')


@contextlib.contextmanager
def tree_lock():
    """the Atlas clone's working tree: the API's writes and the server jobs' git pull / commit (codemap_server.tree_lock) take turns"""
    with open(os.path.join(ROOT, 'state', 'tree.lock'), 'a') as f:
        if os.name == 'posix':
            import fcntl; fcntl.flock(f, fcntl.LOCK_EX)
        yield


# ---------- shape checks: every text is cut to its length and masked; anything else in the body is ignored

def txt(v, n, name, need=False):
    if v is None or v == '':
        if need: raise Bad(400, f'{name} gerekli')
        return ''
    if not isinstance(v, (str, int, float)): raise Bad(400, f'{name} metin olmalı')
    return mask(str(v).replace('\r', '').strip()[:n])


def one_of(v, allowed, name, need=True):
    if v in (None, '') and not need: return ''
    if v not in allowed: raise Bad(400, f'{name} şunlardan biri olmalı: {", ".join(allowed)}')
    return v


def rows(v, n, name, shape):
    """a list of at most n rows; shape(row) turns one row into the stored form"""
    if v is None: return []
    if not isinstance(v, list): raise Bad(400, f'{name} liste olmalı')
    return [shape(r, f'{name}[{i}]') for i, r in enumerate(v[:n])]


def obj(r, name):
    if not isinstance(r, dict): raise Bad(400, f'{name} nesne olmalı')
    return r


def fill_shape(f):
    """the item's map, the same columns as jira_items.js: screens [name, what, where], code [name, what], procs / tables [name, state, note]"""
    f = obj(f or {}, 'harita')
    scr = lambda r, n: [txt(obj(r, n).get('ad'), 200, n + '.ad', True), txt(r.get('ne'), 400, n + '.ne'), txt(r.get('yer'), 300, n + '.yer')]
    code = lambda r, n: [txt(obj(r, n).get('ad'), 200, n + '.ad', True), txt(r.get('ne'), 400, n + '.ne')]
    db = lambda r, n: [txt(obj(r, n).get('ad'), 200, n + '.ad', True), one_of(r.get('durum'), DB_STATES, n + '.durum', False), txt(r.get('not'), 400, n + '.not')]
    out = {'screens': rows(f.get('ekranlar'), 60, 'ekranlar', scr), 'code': rows(f.get('kod'), 80, 'kod', code),
           'procs': rows(f.get('prosedurler'), 80, 'prosedurler', db), 'tables': rows(f.get('tablolar'), 80, 'tablolar', db)}
    a = f.get('aciklama')
    if a:
        a = obj(a, 'aciklama')
        lst = lambda k: rows(a.get(k), 20, 'aciklama.' + k, lambda r, n: txt(r, 400, n, True))
        out['anl'] = {'ne': txt(a.get('ne'), 600, 'aciklama.ne'), 'akis': lst('akis'), 'veri': lst('veri'), 'test': lst('test')}
    return {k: v for k, v in out.items() if v}


def run_shape(b):
    """one test run as Merkez's report has it (sonuc, ozet, maddeler, bulgular, analisteNotlar) plus who / where / which screens"""
    def item(r, n):        # [expectation, state, evidence] (as Merkez sends it) + an Atlas run's details apart from the evidence text:
        # {neden: reason's label, kod, aciklama, gorsel: [screenshot names], ekran, kaynak: madde | senaryo} (15.11.2026: not mixed into the evidence)
        row = [txt(obj(r, n).get('madde'), 400, n + '.madde', True), one_of(r.get('durum'), STATES, n + '.durum'), txt(r.get('kanit'), 1500, n + '.kanit')]
        d = {'neden': txt(r.get('neden_etiket'), 120, n + '.neden_etiket'), 'kod': txt(r.get('neden'), 40, n + '.neden'),
             'aciklama': txt(r.get('neden_aciklama'), 600, n + '.neden_aciklama'), 'ekran': txt(r.get('ekran'), 200, n + '.ekran'),
             'kaynak': one_of(r.get('kaynak'), ('madde', 'senaryo', 'plan'), n + '.kaynak', False),
             'gorsel': [txt(g, 60, n + '.gorseller') for g in (r.get('gorseller') or [])[:10] if isinstance(g, str) and re.fullmatch(r'[a-z0-9_]{1,60}', g)]}
        d = {k: v for k, v in d.items() if v}
        return row + [d] if d else row
    find = lambda r, n: {'onem': one_of(obj(r, n).get('onem'), SEVERITY, n + '.onem'), 'baslik': txt(r.get('baslik'), 300, n + '.baslik', True),
                         'adimlar': txt(r.get('adimlar'), 2000, n + '.adimlar'), 'beklenen': txt(r.get('beklenen'), 800, n + '.beklenen'),
                         'gorulen': txt(r.get('gorulen'), 800, n + '.gorulen'),
                         **({'kapsam': r['kapsam']} if r.get('kapsam') in ('disi', 'belirsiz') else {})}   # Atlas: beside the item, or not sure (28.11.2026)
    scr = lambda r, n: [txt(obj(r, n).get('ad'), 200, n + '.ad', True), one_of(r.get('durum'), STATES, n + '.durum'), txt(r.get('not'), 400, n + '.not')]
    return {'date': now(), 'env': txt(b.get('ortam'), 40, 'ortam', True), 'by': txt(b.get('baslatan'), 80, 'baslatan', True),
            'role': txt(b.get('rol'), 40, 'rol'), 'result': one_of(b.get('sonuc'), RESULTS, 'sonuc'), 'summary': txt(b.get('ozet'), 2000, 'ozet', True),
            'screens': rows(b.get('ekranlar'), 60, 'ekranlar', scr), 'items': rows(b.get('maddeler'), 60, 'maddeler', item),
            'findings': rows(b.get('bulgular'), 40, 'bulgular', find), 'notes': rows(b.get('analisteNotlar'), 30, 'analisteNotlar', lambda r, n: txt(r, 400, n, True)),
            'source': txt(b.get('kaynak'), 40, 'kaynak') or 'merkez',
            **({'request': rows(b.get('istek'), 12, 'istek', lambda r, n: txt(r, 500, n, True))} if b.get('istek') else {}),   # the request's latest form (Atlas)
            **({'scenario': txt(b.get('senaryo'), 3000, 'senaryo')} if b.get('senaryo') else {}),
            **({'missing': rows(b.get('eksik'), 20, 'eksik', lambda r, n: txt(r, 400, n, True))} if b.get('eksik') else {}),   # what the binding rules' check found missing (Atlas, 22.11.2026)
            **({'claude': 'kisi'} if b.get('hesap') == 'kisi' else {}),                                              # done with the person's own Claude account                          # the user's own scenario (Atlas)
            **({'plan': plan_shape(b['plan'], txt(obj(b['plan'], 'plan').get('onaylayan'), 80, 'plan.onaylayan'), txt(b['plan'].get('onay'), 20, 'plan.onay'))} if b.get('plan') else {})}   # the approved plan (Atlas)


def plan_shape(v, who, at):
    """the test plan the analyst approved (test_plan.py made it, the page let it be edited): role, screen, path, 1-12 steps {is, beklenen}, what is
    not tested and why, the test data; who approved it and when"""
    v = obj(v, 'plan')
    st = rows(v.get('adimlar'), 12, 'plan.adimlar', lambda r, n: {'is': txt(obj(r, n).get('is'), 300, n + '.is', True), 'beklenen': txt(r.get('beklenen'), 300, n + '.beklenen')})
    if not st: raise Bad(400, 'Planda en az bir adım olmalı.')
    return {'rol': txt(v.get('rol'), 40, 'plan.rol'), 'ekran': txt(v.get('ekran'), 200, 'plan.ekran'), 'yol': txt(v.get('yol'), 300, 'plan.yol'), 'adimlar': st,
            'edilemez': rows(v.get('edilemez'), 8, 'plan.edilemez', lambda r, n: {'kisim': txt(obj(r, n).get('kisim'), 300, n + '.kisim', True), 'neden': txt(r.get('neden'), 200, n + '.neden')}),
            'veri': rows(v.get('veri'), 8, 'plan.veri', lambda r, n: txt(r, 300, n, True)), 'onaylayan': who, 'onay': at}


# ---------- the item's record and the page data built from all records

def rec_path(key): return os.path.join(TESTS_DIR, key + '.json')


def read_rec(key):
    try:
        with open(rec_path(key), encoding='utf-8') as f: return json.load(f)
    except FileNotFoundError: return None


def write_json(p, d):
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p + '.tmp', 'w', encoding='utf-8', newline='\n') as f: json.dump(d, f, ensure_ascii=False, indent=1)
    os.replace(p + '.tmp', p)


def write_page_data():
    """jira_tests.js: every record in one constant, read by shared/jira/jira.js (merged into the items at page load)"""
    recs = {}
    if os.path.isdir(TESTS_DIR):
        for f in sorted(os.listdir(TESTS_DIR)):
            if f.endswith('.json') and KEY_RE.match(f[:-5]):
                with open(os.path.join(TESTS_DIR, f), encoding='utf-8') as fh: recs[f[:-5]] = json.load(fh)
    body = ('// shared/jira/data/jira_tests.js: test runs and map fillings Merkez wrote for the items (server/codemap_api.py writes it from\n'
            '// shared/jira/tests/<KEY>.json; do not edit by hand). Merged into JIRA.items by jira.js.\n'
            'const JIRA_TESTS=' + json.dumps(recs, ensure_ascii=False, separators=(',', ':')).replace('</', '<\\/').replace('<!--', '<\\!--') + ';\n')   # inlined in a <script>: a stored "</script>" must not end it
    with open(TESTS_JS + '.tmp', 'w', encoding='utf-8', newline='\n') as f: f.write(body)
    os.replace(TESTS_JS + '.tmp', TESTS_JS)


def rebuild_soon():
    """the map takes the new record: a flag the watch job also honours, and a map-publish run now (it waits for no lock: if another
    job runs, the flag makes the next watch round do it)"""
    open(os.path.join(ROOT, 'state', 'map-requested'), 'w').close()
    subprocess.Popen([S.get('Python') or sys.executable, '-I', os.path.join(HERE, 'codemap_server.py'), 'map-publish'],
                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)


def save_run(key, b):
    run = run_shape(b)
    if isinstance(b.get('sure_dk'), int) and 0 <= b['sure_dk'] < 1440: run['min'] = b['sure_dk']   # an Atlas run's minutes (the page's Süre)
    fill = fill_shape(b.get('harita')) if b.get('harita') else {}
    meta = {'title': txt(b.get('baslik'), 300, 'baslik'), 'app': one_of(b.get('proje'), ('cm', 'en', 'mm', 'ad'), 'proje', False),
            'status': txt(b.get('statu'), 60, 'statu'), 'publish': txt(b.get('yayin'), 40, 'yayin')}
    with WRITE, tree_lock():
        rec = read_rec(key) or {'key': key, 'runs': []}
        for k, v in meta.items():
            if v: rec[k] = v
        if fill:
            old = rec.get('fill') or {}
            old.update(fill)                      # a later run's map replaces the earlier one column by column
            rec['fill'] = old; rec['fillDate'] = run['date']
        run['id'] = f'{tr_dt():%Y%m%d-%H%M%S}-{secrets.token_hex(2)}'
        rec['runs'] = (rec.get('runs') or []) + [run]
        for gone in rec['runs'][:-MAX_RUNS]:      # oldest runs drop out with their PDF
            if gone.get('pdf'):
                try: os.remove(os.path.join(PDF_DIR, gone['pdf']))
                except FileNotFoundError: pass
        rec['runs'] = rec['runs'][-MAX_RUNS:]
        write_json(rec_path(key), rec); write_page_data()
    log(f'test {key} {run["id"]} {run["result"]} by {run["by"]} ({run["env"]}){" + harita" if fill else ""}')
    rebuild_soon()
    return {'id': run['id'], 'kayit': f'shared/jira/tests/{key}.json'}


def save_pdf(key, rid, data):
    if not data.startswith(b'%PDF-'): raise Bad(400, 'PDF değil')
    with WRITE, tree_lock():
        rec = read_rec(key)
        run = next((r for r in (rec or {}).get('runs', []) if r.get('id') == rid), None)
        if not run: raise Bad(404, f'{key} için {rid} test kaydı yok')
        name = f'{key}-{rid}.pdf'
        os.makedirs(PDF_DIR, exist_ok=True)
        with open(os.path.join(PDF_DIR, name + '.tmp'), 'wb') as f: f.write(data)
        os.replace(os.path.join(PDF_DIR, name + '.tmp'), os.path.join(PDF_DIR, name))
        run['pdf'] = name
        write_json(rec_path(key), rec); write_page_data()
    log(f'pdf {key} {rid} {len(data)} bytes')
    rebuild_soon()
    return {'pdf': f'shared/jira/tests/pdf/{name}'}


def scope_ends():
    """{scope: its go-live day} from the scope calendar (shared/jira/jira_pubdata.js PUBS, written by hand from the PMO mails)"""
    return {x['sc']: x['live'] for x in js_const(web_file('jira', 'jira_pubdata.js'), 'PUBS', True) or [] if isinstance(x, dict) and x.get('sc') and x.get('live')}


def prune_pdfs(today=None):
    """the test and documentation PDFs and screenshot folders of items whose scope has ended (its go-live day has passed; user's decision,
    15.11.2026): the PDF files and state/testler|dokumanlar/<KEY>/ are deleted, the record's rows (result, time) stay without their PDF link, and
    the job states lose it too, so no broken link is left on the page. An item with no known scope keeps everything. Run by codemap-morning"""
    today = today or datetime.date.today().isoformat()
    ends, by = scope_ends(), jira_items()['by']
    gone = []
    with WRITE, tree_lock():
        for f in sorted(os.listdir(TESTS_DIR)) if os.path.isdir(TESTS_DIR) else []:
            k = f[:-5]
            if not f.endswith('.json') or not KEY_RE.match(k): continue
            rec = read_rec(k) or {}
            sc = (by.get(k) or {}).get('publish') or rec.get('publish')
            if not sc or sc not in ends or today <= ends[sc]: continue
            files = []
            for r in (rec.get('runs') or []) + ([rec['doc']] if isinstance(rec.get('doc'), dict) else []):
                if r.get('pdf'): files.append(r.pop('pdf')); r['pdfGone'] = today
            for n in files:
                try: os.remove(os.path.join(PDF_DIR, os.path.basename(n)))
                except FileNotFoundError: pass
            for d in ('testler', 'dokumanlar'):
                shutil.rmtree(os.path.join(ROOT, 'state', d, k), ignore_errors=True)
            for j in JOBS.values():                               # the run's live progress goes with its screenshots
                try: os.remove(os.path.join(ROOT, 'state', 'test-akis', k + j + '.json'))
                except OSError: pass
            for j in JOBS.values():
                st = os.path.join(TEST_STATE, k + j + '.json')
                try:
                    o = json.load(open(st, encoding='utf-8'))
                    if o.pop('pdf', None): write_json(st, o)
                except (OSError, ValueError): pass
            if files: write_json(rec_path(k), rec); gone.append(f'{k} ({sc}, {len(files)} PDF)')
        if gone: write_page_data()
    log('pdf temizliği: ' + (', '.join(gone) if gone else 'kapsamı biten maddede PDF yok'))
    if gone: rebuild_soon()
    return gone


def save_doc(key, data, summary, run_id, minutes=None, by='', own=False):
    """the work's documentation of an item (Atlas's dok job): one per item, a new one replaces the old with its PDF.
    by: who asked for it (the Jira name dok-iste checked; 16.11.2026), kept as doc.by"""
    if not data.startswith(b'%PDF-'): raise Bad(400, 'PDF değil')
    with WRITE, tree_lock():
        rec = read_rec(key) or {'key': key, 'runs': []}
        old = (rec.get('doc') or {}).get('pdf')
        name = f'{key}-dokuman-{tr_dt():%Y%m%d-%H%M%S}.pdf'
        os.makedirs(PDF_DIR, exist_ok=True)
        with open(os.path.join(PDF_DIR, name + '.tmp'), 'wb') as f: f.write(data)
        os.replace(os.path.join(PDF_DIR, name + '.tmp'), os.path.join(PDF_DIR, name))
        rec['doc'] = {'date': now(), 'pdf': name, 'summary': txt(summary, 600, 'ozet'), 'run': run_id}
        if isinstance(minutes, int) and 0 <= minutes < 1440: rec['doc']['min'] = minutes
        if by: rec['doc']['by'] = txt(by, 80, 'by')
        if own: rec['doc']['claude'] = 'kisi'                     # written with the person's own Claude account (the key is not kept)
        write_json(rec_path(key), rec); write_page_data()
        if old and old != name:
            try: os.remove(os.path.join(PDF_DIR, old))
            except FileNotFoundError: pass
    log(f'dokuman {key} {len(data)} bytes')
    rebuild_soon()
    return {'pdf': f'shared/jira/tests/pdf/{name}'}


# ---------- Atlas's own test runs: the page asks, server/codemap_server.py (test-queue, codemap-test.path) runs them

TEST_QUEUE = os.path.join(ROOT, 'state', 'test-sira')     # one <KEY>.json per asked test; the path unit starts the runner when it is not empty
TEST_STAGES = ('Test', 'UAT', 'PRELIVE', 'Done')              # after Unit Test (user's decision, 15.11.2026); the page shows the button only there
TEST_STATE = os.path.join(ROOT, 'state', 'test-durum')    # <KEY>.json: sirada / calisiyor / bitti / hata, written by the API and the runner


JOBS = {'test': '', 'dok': '.dok'}                          # the page's two jobs: the item test and the work's documentation; file suffix


def test_state(k, kind='test'):
    try:
        with open(os.path.join(TEST_STATE, k + JOBS[kind] + '.json'), encoding='utf-8') as f: return json.load(f)
    except (FileNotFoundError, ValueError): return {'key': k, 'durum': 'yok'}


def test_list():
    """GET /test-liste from the page's Testler tab: the last state of every item's test and documentation job (running, done, failed),
    newest first; the finished runs' history is in the page's own data (jira_tests.js)"""
    out = []
    for f in (os.listdir(TEST_STATE) if os.path.isdir(TEST_STATE) else []):
        kind = 'dok' if f.endswith('.dok.json') else 'test'
        if not f.endswith('.json') or not KEY_RE.match(f[:-9] if kind == 'dok' else f[:-5]): continue
        try:
            with open(os.path.join(TEST_STATE, f), encoding='utf-8') as fh: s = json.load(fh)
        except (OSError, ValueError): continue
        out.append({'key': s.get('key'), 'is': kind, **{a: s.get(a) for a in ('durum', 'istek', 'basla', 'bitis', 'sonuc', 'pdf', 'hata', 'dk', 'baslatan', 'bas_ts')},
                    **({'id': s['id']} if kind == 'test' and s.get('durum') == 'bitti' and s.get('id') else {}),      # the finished run's record
                    **({'pdf_is': s['pdf_is']} if kind == 'test' and isinstance(s.get('pdf_is'), dict) else {})})     # its PDF, asked for (pdf_ask)
    return sorted(out, key=lambda s: s.get('bitis') or s.get('basla') or s.get('istek') or '', reverse=True)


# ---------- a job's live progress (the page's Testler > Akış; 21.11.2026): written by the runner (server/atlas_is.py Akis) into
# state/test-akis/<KEY>[.dok].json. The API only reads it: the whole of one job (test-akis/<KEY>, a finished one too), the running ones
# together (olaylar: akis) and a screenshot of the job's own run folder, only when the progress file lists it as showable
TEST_AKIS = os.path.join(ROOT, 'state', 'test-akis')
RUN_DIRS = {'test': 'testler', 'dok': 'dokumanlar'}           # state/<this>/<KEY>/<run>/g/: the run's screenshots
RUN_RE = re.compile(r'^\d{8}-\d{6}$')
IMG_RE = re.compile(r'^[A-Za-z0-9][\w.-]{0,79}\.(png|jpe?g|gif|webp)$')
IMG_TYPE = {'png': 'image/png', 'jpg': 'image/jpeg', 'jpeg': 'image/jpeg', 'gif': 'image/gif', 'webp': 'image/webp'}


def akis_raw(k, kind='test'):
    try:
        with open(os.path.join(TEST_AKIS, k + JOBS[kind] + '.json'), encoding='utf-8') as f: d = json.load(f)
    except (OSError, ValueError): return {}
    return d if isinstance(d, dict) else {}


def akis_read(k, kind='test'):
    """GET /test-akis/<KEY>: the job's progress through the mask ({} when it has none: a job from before this, or a Merkez run)"""
    return masked(akis_raw(k, kind))


def akis_live():
    """the akis message of olaylar: {KEY|job: progress} of the jobs that run now"""
    out = {}
    for f in (os.listdir(TEST_AKIS) if os.path.isdir(TEST_AKIS) else []):
        kind = 'dok' if f.endswith('.dok.json') else 'test'
        k = f[:-9] if kind == 'dok' else f[:-5]
        if not f.endswith('.json') or not KEY_RE.match(k) or test_state(k, kind).get('durum') != 'calisiyor': continue
        d = akis_read(k, kind)
        if d and not d.get('son'): out[f'{k}|{kind}'] = d
    return out


def akis_sig():
    try: return tuple(sorted((e.name, e.stat().st_mtime_ns) for e in os.scandir(TEST_AKIS) if e.name.endswith('.json')))
    except OSError: return ()


def akis_image(k, kind, name):
    """GET /test-gorsel/<KEY>/<file>: (bytes, content type) of a screenshot the job's progress lists as showable, from that run's own
    folder. Anything else (another name, a picture the job's output does not use yet, a pruned run) is 404"""
    d = akis_raw(k, kind)                                         # the file's own names (the mask is for texts)
    if not IMG_RE.match(name) or not RUN_RE.match(str(d.get('run') or '')) or not any(isinstance(g, dict) and g.get('dosya') == name and g.get('ok') for g in d.get('gorseller') or []):
        raise Bad(404, 'görsel yok')
    try:
        with open(os.path.join(ROOT, 'state', RUN_DIRS[kind], k, d['run'], 'g', name), 'rb') as f: data = f.read(8 * 1024 * 1024 + 1)
    except OSError: raise Bad(404, 'görsel yok')
    if len(data) > 8 * 1024 * 1024: raise Bad(413, 'görsel çok büyük')
    return data, IMG_TYPE[name.rsplit('.', 1)[1].lower()]


CANLI_DIR = os.path.join(ROOT, 'state', 'gorsel')               # the browsers' role folders (tarayici/kayit.cjs writes kayit-<KEY>/canli.jpg)
CANLI_SEM = threading.BoundedSemaphore(int(S.get('CanliYayinEnFazla', 16)))   # live screens streamed at a time (each holds a thread)


def canli_kare(k, rol):
    """the newest live frame of a running test's role: (path, mtime) or None"""
    f = os.path.join(CANLI_DIR, rol, f'kayit-{k}', 'canli.jpg')
    try: return f, os.stat(f).st_mtime_ns
    except OSError: return None


def akis_video(k, n):
    """GET /test-video/<KEY>/<n>: (bytes, type) of part n of the test's screen recording, of the run its progress names, only a part its
    progress lists (video: {parca: [{dosya, …}]})"""
    d = akis_raw(k)
    P = (d.get('video') or {}).get('parca') if isinstance(d.get('video'), dict) else None
    if not n.isdigit() or not isinstance(P, list) or int(n) >= len(P) or not RUN_RE.match(str(d.get('run') or '')): raise Bad(404, 'video yok')
    f = str((P[int(n)] or {}).get('dosya') or '')
    if not re.fullmatch(r'[a-z0-9_]{1,20}-\d{10,14}\.webm', f): raise Bad(404, 'video yok')
    try:
        with open(os.path.join(ROOT, 'state', 'testler', k, d['run'], 'video', f), 'rb') as h: data = h.read(200 * 1024 * 1024 + 1)
    except OSError: raise Bad(404, 'video yok')
    if len(data) > 200 * 1024 * 1024: raise Bad(413, 'video çok büyük')
    return data, 'video/webm'


def test_allowed(x, kind='test'):
    """a test (and its plan) or a documentation is asked only after Unit Test; an E-Nabız only item is not tested"""
    if x.get('status') not in TEST_STAGES: raise Bad(409, ('Test' if kind == 'test' else 'Dokümantasyon') + ', madde Unit Test aşamasını geçince başlatılır.')
    ap = x.get('app')
    ap = ap if isinstance(ap, list) else [ap]
    if kind == 'test' and 'en' in ap and 'cm' not in ap:            # an E-Nabız only item; CM + E-Nabız is tested on its CM side (user's decisions, 15.11.2026)
        raise Bad(409, 'E-Nabız maddeleri test edilmez; yalnız dokümantasyon yazılır.')


# ---------- the person's own Claude account for their test or documentation (user's decision, 16.11.2026): optional. The page sends the key
# (claude setup-token) in X-Atlas-Claude on test-iste / dok-iste; it is kept only in this process's memory, bound to the job with a one-time
# reference (jeton). The queue file, the state, the test record and the log never have it. The runner (codemap_server.py test-queue) takes it
# once from 127.0.0.1 (claude-anahtar, with the API key and the reference) and gives it to that job's Claude alone; taken, stopped or
# 10 minutes old, it is dropped. A server restart drops it too: the job then ends with a plain message (the server's account is not used)
CLAUDE_KEY_RE = re.compile(r'[A-Za-z0-9_\-]{20,400}')
CLAUDE_KEYS, CLAUDE_KEYS_LOCK, CLAUDE_KEY_TTL = {}, threading.Lock(), 600     # (KEY, kind) -> (key, reference, epoch)


def claude_key_gc():
    t = time.time()
    for x in [x for x, v in CLAUDE_KEYS.items() if t - v[2] > CLAUDE_KEY_TTL]: CLAUDE_KEYS.pop(x, None)


def claude_key_put(k, kind, key):
    j = secrets.token_urlsafe(24)
    with CLAUDE_KEYS_LOCK:
        claude_key_gc(); CLAUDE_KEYS[(k, kind)] = (key, j, time.time())
    return j


def claude_key_take(k, kind, j):
    """POST /api/v1/claude-anahtar/<KEY> {is, jeton} from the runner on this machine: the key once, then it is gone"""
    with CLAUDE_KEYS_LOCK:
        claude_key_gc(); v = CLAUDE_KEYS.get((k, kind))
        if not v or not hmac.compare_digest(v[1].encode(), str(j or '').encode()): raise Bad(404, 'anahtar yok')
        CLAUDE_KEYS.pop((k, kind), None)
    return {'anahtar': v[0]}


def test_ask(k, ip, kind='test', scenario=None, who='', plan=None, claude=None):
    """POST /test-iste/<KEY> or /dok-iste/<KEY> from the page: no key and no daily limit (user's decision, 15.11.2026); one job of a kind
    per item at a time; both are asked after Unit Test. The documentation needs no test (user's decision, 15.11.2026).
    Every ask is logged in state/test-istek-<day>.log. scenario: the user's own test steps for this run (optional; masked, at most 3000
    characters), handed to the test's Claude as data (atlas_is.senaryo). who: the starter's Jira name (a test needs a Jira login, 16.11.2026),
    kept in the job state and the queue file; atlas_is writes it as the run's baslatan. claude: the person's own Claude key (memory only:
    claude_key_put); the state and the queue file say only hesap: kisi"""
    who = txt(who, 80, 'baslatan')
    sen = txt(scenario, 3000, 'senaryo') if kind == 'test' else ''
    pl = plan_shape(masked(plan), who or 'Atlas', now()) if plan and kind == 'test' else None     # the approved plan: who approved it, when
    x = jira_items()['by'].get(k)
    if not x: raise Bad(404, f'{k} maddesi haritada yok.')
    test_allowed(x, kind)
    with WRITE:
        st = test_state(k, kind)
        if st.get('durum') in ('sirada', 'calisiyor'): raise Bad(409, 'Bu madde için test zaten çalışıyor.' if kind == 'test' else 'Dokümantasyon zaten hazırlanıyor.')
        if os.path.exists(os.path.join(TEST_STOP, k + JOBS[kind])) and pid_alive(st.get('pid')): raise Bad(409, 'Durdurma sürüyor; birkaç saniye sonra yeniden deneyin.')
        cnt = os.path.join(ROOT, 'state', f'test-istek-{datetime.date.today().isoformat()}.log')
        os.makedirs(TEST_QUEUE, exist_ok=True)
        st = {'key': k, 'durum': 'calisiyor', 'istek': now(), 'basla': now(), 'bas_ts': int(time.time()), **({'baslatan': who} if who else {}), **({'hesap': 'kisi'} if claude else {})}   # bas_ts: the page's seconds counter   # no queue: the job starts at once (user's decision, 15.11.2026)
        write_json(os.path.join(TEST_STATE, k + JOBS[kind] + '.json'), st)
        write_json(os.path.join(TEST_QUEUE, k + JOBS[kind] + '.json'), {'key': k, 'is': kind, 'istek': st['istek'], **({'senaryo': sen} if sen else {}), **({'baslatan': who} if who else {}), **({'plan': pl} if pl else {}),
                                                                      **({'hesap': 'kisi', 'claude_jeton': claude_key_put(k, kind, claude)} if claude else {})})
        with open(cnt, 'a', encoding='utf-8') as f: f.write(f'{now()} {kind} {k} {ip}' + (f' {who}' if who else '') + (' +senaryo' if sen else '') + (' +plan' if pl else '') + (' +kendi-claude' if claude else '') + '\n')
    log(f'{kind}-iste {k} {ip}' + (f' {who}' if who else ''))
    return st


def pdf_ask(k, ip, rid=None):
    """POST /test-pdf/<KEY> [{id}] from the page's "PDF al" (user's decision, 21.11.2026: a test ends without a PDF, it is made when asked
    for): the PDF of the item's finished Atlas test run (id: the run's record; the last run without it). No key, as test-durum; one at a time
    per item. The runner prints it from the run's own report body (atlas_is.pdf_one, no Claude); how it goes is the state's pdf_is"""
    with WRITE:
        st = test_state(k)
        rid = str(rid or st.get('id') or '')
        if not re.fullmatch(r'\d{8}-\d{6}-[0-9a-f]{4}', rid): raise Bad(404, 'Bu maddenin test kaydı yok.')
        run = next((r for r in (read_rec(k) or {}).get('runs', []) if r.get('id') == rid), None) if rid else None
        if not run: raise Bad(404, 'Bu maddenin test kaydı yok.')
        if run.get('pdf'):                                             # made before: the page takes it from the state at once
            st['pdf_is'] = {'id': rid, 'durum': 'bitti', 'pdf': f"shared/jira/tests/pdf/{run['pdf']}"}
            write_json(os.path.join(TEST_STATE, k + '.json'), st); return st
        if run.get('source') != 'atlas': raise Bad(409, 'PDF yalnız Atlas testinde hazırlanır.')
        q = os.path.join(TEST_QUEUE, k + '.pdf.json')
        if os.path.exists(q) and time.time() - os.path.getmtime(q) < 300: raise Bad(409, 'PDF hazırlanıyor.')
        runs = os.path.join(ROOT, 'state', RUN_DIRS['test'], k)
        if not any(kayit_id(os.path.join(runs, d, 'kayit.json')) == rid for d in (os.listdir(runs) if os.path.isdir(runs) else [])):
            raise Bad(404, 'Bu testin rapor dosyaları sunucuda yok; PDF için test yeniden çalıştırılmalı.')
        st['pdf_is'] = {'id': rid, 'durum': 'hazirlaniyor', 'istek': now()}
        os.makedirs(TEST_QUEUE, exist_ok=True)
        write_json(os.path.join(TEST_STATE, k + '.json'), st)
        write_json(q, {'key': k, 'is': 'pdf', 'id': rid, 'istek': st['pdf_is']['istek']})
    log(f'test-pdf {k} {rid} {ip}')
    return st


def kayit_id(f):
    try: return json.load(open(f, encoding='utf-8')).get('id')
    except (OSError, ValueError, AttributeError): return None


TEST_STOP = os.path.join(ROOT, 'state', 'test-durdur')     # <KEY>[.dok]: a stop ask; codemap_server.py test-queue ends the job's Claude and removes it


def pid_alive(pid):
    if not pid: return False
    if os.name == 'nt':                                       # a local try-out on Windows
        import ctypes
        h = ctypes.windll.kernel32.OpenProcess(0x1000, False, int(pid))   # PROCESS_QUERY_LIMITED_INFORMATION
        if not h: return False
        code = ctypes.c_ulong(); ctypes.windll.kernel32.GetExitCodeProcess(h, ctypes.byref(code)); ctypes.windll.kernel32.CloseHandle(h)
        return code.value == 259                              # STILL_ACTIVE
    try: os.kill(int(pid), 0); return True
    except ProcessLookupError: return False
    except PermissionError: return True


def test_stop(k, ip, kind='test'):
    """POST /test-durdur/<KEY> or /dok-durdur/<KEY> from the page ("Durdur"): the state is "durduruldu" at once. A job a runner holds gets a
    stop ask (state/test-durdur): the runner ends its Claude process and the tools it started within a few seconds and frees the job.
    A job no live runner holds (not started yet, or its runner gone) is only taken off the queue. "Yeniden dene" is a new ask (test_ask)"""
    with CLAUDE_KEYS_LOCK: CLAUDE_KEYS.pop((k, kind), None)
    with WRITE:
        st = test_state(k, kind)
        if st.get('durum') not in ('sirada', 'calisiyor'): raise Bad(409, 'Çalışan bir iş yok.')
        name = k + JOBS[kind]
        if pid_alive(st.get('pid')):
            os.makedirs(TEST_STOP, exist_ok=True)
            with open(os.path.join(TEST_STOP, name), 'w', encoding='utf-8') as f: f.write(now())
        else:
            try: os.remove(os.path.join(TEST_QUEUE, name + '.json'))
            except FileNotFoundError: pass
        st.update(durum='durduruldu', bitis=now(), hata=None)
        write_json(os.path.join(TEST_STATE, name + '.json'), st)
    log(f'{kind}-durdur {k} {ip}')
    return st


# ---------- reading the graph (read-only connection)

def db():
    if not os.path.exists(DB_PATH): raise Bad(503, 'harita veritabanı henüz yok')
    return contextlib.closing(sqlite3.connect(f'file:{DB_PATH}?mode=ro', uri=True, timeout=30))


def find(q, kind, cap):
    k = KIND_ALIAS.get(kind.lower(), kind.lower()) if kind else ''
    with db() as c:
        rs = c.execute('SELECT kind, name, file, line FROM nodes WHERE lname LIKE ?' + (' AND kind=?' if k else '') + ' ORDER BY length(name) LIMIT ?',
                       (f'%{q.lower()}%',) + ((k,) if k else ()) + (cap,)).fetchall()
    return [{'tur': r[0], 'ad': r[1], 'dosya': r[2], 'satir': r[3]} for r in rs]


def impact(names):
    out = []
    with db() as c:
        for n in names[:30]:
            rs = lookup(c, n)[:10]
            hit = {'ad': n, 'eslesen': [f'{r[1]}:{r[2]}' for r in rs], 'web': set(), 'view': set(), 'js': set(), 'ng': set(), 'cs': set(), 'prosedur': set()}
            for r in rs:
                starts = [r[0]]
                if r[1] == 'table':      # a table: the procs / triggers that write or read it, then their screens
                    ps = c.execute("SELECT e.src, n.name FROM edges e JOIN nodes n ON n.id=e.src WHERE e.dst=? AND e.type IN ('writes','reads')", (r[0],)).fetchall()
                    starts = [p[0] for p in ps]; hit['prosedur'] |= {p[1] for p in ps}
                for s in starts:
                    for k, v in screens_of(c, s).items(): hit[k] |= v
            out.append({k: sorted(v)[:200] if isinstance(v, set) else v for k, v in hit.items()})
    return out


# ---------- map questions (read only): the screen map, the UI navigation map, display conditions, a table's users, an item's test card.
# Each answer is the data the codemap.py command prints (screen, nav, nav --cond, table), built by the same functions, and cut to `cap`.

PROJ = {'cm': ('cm', 'Doktor'), 'enabiz': ('enabiz', 'E-Nabız'), 'mm': ('mm', 'MM'), 'cmadmin': ('cmadmin', 'CM Admin')}     # project -> folder, default preset
PROJ_ALIAS = {'en': 'enabiz', 'e-nabız': 'enabiz', 'e-nabiz': 'enabiz', 'ad': 'cmadmin', 'cm-admin': 'cmadmin'}
APP_PROJ = {None: 'cm', '': 'cm', 'angular': 'enabiz', 'mm': 'mm', 'ad': 'cmadmin'}      # screens.json preset "app" -> project
ITEM_PROJ = {'cm': 'cm', 'en': 'enabiz', 'mm': 'mm', 'ad': 'cmadmin'}                     # jira_items.js "app" -> project
COLS = {'cm': ('cm', 'cm_columns.js', 'CMCOL'), 'enabiz': ('enabiz', 'enabiz_cols.js', 'ENCOL'), 'mm': ('mm', 'mm_columns.js', 'MMCOL'),
        'cmadmin': ('cmadmin', 'ad_columns.js', 'ADCOL')}
USER_RE = re.compile(r'^[\w.@+\- ]{1,80}$')
CACHE, CACHE_LOCK = {}, threading.RLock()      # reentrant: one cached value is made from others (jira_items -> js_const, map_data)


def arg(q, k, d=''): return ((q.get(k) or [d])[0] or '').strip()


def num(q, k, d, lo, hi):
    v = arg(q, k)
    return max(lo, min(hi, int(v))) if v else d


def flag(q, k): return arg(q, k).lower() in ('1', 'true', 'evet', 'e')


def proj_of(q):
    p = arg(q, 'proje', 'cm').lower()
    p = PROJ_ALIAS.get(p, p)
    if p not in PROJ: raise Bad(400, 'proje şunlardan biri olmalı: ' + ', '.join(PROJ))
    return p


def target(q, default=True):
    """the preset (screens.json, any project) or the view the question is about: ad=<preset|view>; with no ad the project's
    default preset (default=True) or None, None (the caller answers with the project's list)"""
    p, pre = proj_of(q), load_presets()
    name = arg(q, 'ad') or (PROJ[p][1] if default else '')
    if not name: return p, None, None, pre
    key = next((k for k in pre if k.lower() == name.lower()), None)
    if key:
        kp = APP_PROJ.get((pre[key] or {}).get('app'), 'cm')
        if arg(q, 'proje') and kp != p: raise Bad(400, f'"{key}" ön ayarı {kp} projesinindir')
        p = kp
    return p, key, name, pre


def presets_txt(pre): return 'ön ayarlar: ' + ', '.join(pre) + ' (ya da bir view: Views/Ehr/MedicalCard.cshtml)'


def not_found(c, name, pre):
    """404 for a screen name: the presets and the views whose name is like it"""
    t = re.sub(r'(?i)\.cshtml$', '', name.replace('\\', '/').split('/')[-1]).lower()
    sug = [r[0] for r in c.execute("SELECT name FROM nodes WHERE kind IN ('view','ng') AND lname LIKE ? ORDER BY length(name) LIMIT 10", (f'%{t}%',))] if len(t) >= 3 else []
    return Bad(404, f'ekran bulunamadı: {name}' + ('; benzerleri: ' + ', '.join(sug) if sug else '') + '; ' + presets_txt(pre))


# the "metin" field: what the codemap.py command prints for the same question, masked, at most MAX_TEXT characters
MAX_TEXT, PRINT_LOCK = 40000, threading.Lock()


def printed(fn, *a):
    """stdout of a codemap.py report function (one at a time: redirect_stdout is process wide)"""
    buf = io.StringIO()
    with PRINT_LOCK, contextlib.redirect_stdout(buf): fn(*a)
    return buf.getvalue()


def text_out(t):
    t = mask(t.rstrip('\n'))
    if len(t) <= MAX_TEXT: return t
    cut = t[:MAX_TEXT].rsplit('\n', 1)[0]
    return cut + f'\n… metin {MAX_TEXT} karakterde kesildi ({t[len(cut):].count(chr(10))} satır dışarıda kaldı); cap ya da ara ile daraltın.'


def preset_list(p, pre, nav):
    """ad empty: the project's presets (screen --list / nav --list)"""
    L = [{'ad': k, 'kokler': v.get('roots', []), 'db_menu': len(v.get('db_items', []))} for k, v in pre.items()
         if isinstance(v, dict) and APP_PROJ.get(v.get('app'), 'cm') == p]
    razor = all(pre[x['ad']].get('app') not in NAV_TYPES for x in L)
    lines = [f'ön ayarlar ({p}):'] + [f'  {x["ad"]}: {", ".join(x["kokler"])}  ({x["db_menu"]} DB menü öğesi)' for x in L]
    if nav or razor: lines.append('ya da bir view: ad=' + ('Views/Warehouse/WarehouseManagement.cshtml' if p == 'mm' else 'Views/Ehr/MedicalCard.cshtml' if p == 'cm' else '<bileşen dosyası>'))
    else: lines.append('bu projenin ekranları Razor değil: buton haritası yok, gezinme ve sart uçları kullanılır')
    return {'proje': p, 'liste': L, 'metin': text_out('\n'.join(lines))}


def masked(v):
    """every text in a structure through the Jira mask"""
    if isinstance(v, str): return mask(v)
    if isinstance(v, list): return [masked(x) for x in v]
    if isinstance(v, dict): return {k: masked(x) for k, x in v.items()}
    return v


# data files the page reads (JS constants): parsed once, again when the file changes
JS_TOKEN = re.compile(r'''"(?:[^"\\]|\\.)*"|'((?:[^'\\]|\\.)*)'|(?<=[{,\s])([A-Za-z_$][\w$]*)(?=\s*:)''', re.S)


def js_json(t):
    """a JS object literal (unquoted keys, 'single quoted' strings) as JSON text"""
    def tok(m):
        if m.group(2): return '"' + m.group(2) + '"'
        if m.group(1) is not None: return json.dumps(re.sub(r"\\(['\\])|\\(.)", lambda e: e.group(1) or json.loads('"\\' + e.group(2) + '"'), m.group(1)), ensure_ascii=False)
        return m.group(0)
    return JS_TOKEN.sub(tok, t)


def cached(key, paths, make):
    stamp = tuple(os.path.getmtime(p) if os.path.exists(p) else 0 for p in paths)
    with CACHE_LOCK:
        hit = CACHE.get(key)
        if hit and hit[0] == stamp: return hit[1]
        v = make(); CACHE[key] = (stamp, v)
        return v


def js_const(path, name, lit=False):
    """const NAME=<value> from a page data file; lit: a JS literal rather than JSON"""
    def make():
        try: t = open(path, encoding='utf-8-sig').read()
        except FileNotFoundError: return None
        i = t.find(f'const {name}=')
        if i < 0: return None
        body = t[i + len(name) + 7:]
        if lit: body = js_json(body)
        return json.JSONDecoder().raw_decode(body)[0]
    return cached((path, name), [path], make)


def map_data():
    """D, the graph data the built page carries (NAV: the UI map, SCR: screens with their titles)"""
    return cached('D', [MAP_OUT] + data_files(), built_graph)


def node_name(c, i): return c.execute('SELECT name FROM nodes WHERE id=?', (i,)).fetchone()[0]


def screen_map(q):
    """GET /ekran: the screen's buttons and menus -> web action -> procedures -> tables (codemap.py screen)"""
    p, key, name, pre = target(q, default=False)
    if not name: return preset_list(p, pre, False)
    pp = pre[key] if key else {'roots': [name]}
    if pp.get('app') in NAV_TYPES: raise Bad(400, f'{key} ekranları Razor değil, buton haritası yok: gezinme ve sart uçları kullanılır')
    cap, g, every = num(q, 'cap', 200, 1, 1000), arg(q, 'ara').lower(), flag(q, 'tumu')
    prof = num(q, 'profil', None, 0, 2) if arg(q, 'profil') else None
    with db() as c:
        app = pp.get('app') or ('mm' if p == 'mm' or not key and any(r[2].startswith('DepoPlus.Web/') for r in lookup(c, 'view:' + name)) else None)
        sc = Screen(c, app)
        sd = build_screen(sc, key or '', pp, prof)
        if not sd['roots']: raise not_found(c, name, pre)
        metin = printed(screen_report, c, key or name, cap * 6, every, g or None, prof)
        st, nm = screen_stats(sd, every), lambda i: sc.kind[i][1]
        roots, n = [], 0
        for ro in sd['roots']:
            its = [it for it in ro['items'] if (every or not it['h']) and (not g or g in (it['l'] + ' ' + it['s']).lower())]
            rows = []
            for it in its:
                n += 1
                if n > cap: continue
                acts = []
                for a, d, how in it['a'][:10]:
                    x = sd['acts'][a]
                    ts = sorted(x['t'].items(), key=lambda t: (t[1] != 'W', nm(t[0])))
                    acts.append({'aksiyon': x['n'], 'tahmini': how.startswith('~'), 'uzerinden': how if how and d > 1 and not how.startswith('~') else '',
                                 'acilan_view': x['v'], 'prosedur_sayisi': len(x['p']), 'prosedurler': [nm(i) for i in x['p'][:25]],
                                 'tablo_sayisi': len(ts), 'tablolar': [{'ad': nm(t), 'yazar': m == 'W'} for t, m in ts[:25]]})
                rows.append({'bolum': it['s'], 'etiket': it['l'], 'tur': it['k'], 'yer': f'{it["f"]}:{it["ln"]}' if it['f'] else it.get('url', ''),
                             'sart': it['c'], 'fonksiyonlar': it['fn'][:5], 'db_menu': bool(it.get('db')), 'gizli': bool(it['h']),
                             'aksiyon_sayisi': len(it['a']), 'islemler': acts})
            roots.append({'view': ro['view'], 'sayfa_sarti': ro['page_cond'], 'oge_sayisi': len(its), 'ogeler': rows})
    return {'proje': p, 'ekran': key or name, 'profil': sd['profile'], 'bulunamayan': sd['missing'],
            'ozet': {'oge': st['elements'], 'bolum': st['sections'], 'etiketli': st['labelled'], 'aksiyona_ulasan': st['to_action'],
                     'prosedure_ulasan': st['to_proc'], 'db_menu': st['db_items'], 'aksiyon': st['actions'], 'prosedur': st['procs'],
                     'tablo': st['tables'], 'yazilan_tablo': st['tables_written'], 'gizli': st['hidden']},
            'kokler': roots, 'kesildi': max(0, n - cap), 'metin': text_out(metin)}


def nav_of(q, c):
    p, key, name, pre = target(q)
    depth, prof = num(q, 'derinlik', 5, 1, 8), (num(q, 'profil', None, 0, 2) if arg(q, 'profil') else None)
    if not key and not [r for r in lookup(c, 'view:' + name) if r[1] == 'view']: raise not_found(c, name, pre)
    with PRINT_LOCK, contextlib.redirect_stdout(io.StringIO()): nv = nav_build(c, key or name, depth, prof, flag(q, 'tumu'))
    if not nv: raise not_found(c, name, pre)
    svc = arg(q, 'servis')
    code = next((k for k, v in SERVICES.items() if svc.lower() in (k.lower(), v.lower()) or svc.lower() in v.lower()), svc) if svc else None
    kn = {**NAV_KINDS, **((pre.get(key) or {}).get('kinds') or {})}
    return p, key or name, nv, code, nav_visible(nv.nodes, code), kn


def nav_pick(nodes, vis, text):
    """the visible nodes whose title, button text, view or url holds text, with their ancestors (all visible nodes when text is empty)"""
    if not text: return [n['i'] for n in nodes if vis[n['i']]]
    t, keep = text.lower(), set()
    for n in nodes:
        if vis[n['i']] and t in ' '.join([n['t'], *n['l'], n['v'], n['u'], n['f']]).lower():
            keep.add(n['i']); keep.update(nv_anc(nodes, n['i']))
    return sorted(keep)


def nav_line(nodes, n, kn, ind):
    """one node as codemap.py nav prints it"""
    lab = ' / '.join(x for x in n['l'] if x and x != n['t'])[:60]
    sv = ', '.join(('değil ' if s[0] == '!' else '') + SERVICES.get(s.lstrip('!'), s) for s in n['svc'])
    return (f'{"  " * ind}{n["t"]} [{kn[n["k"]]}]' + (f' ← "{lab}"' if lab else '') + (f' {{{sv}}}' if sv else '')
            + (f' ({n["pr"]})' if n['pr'] else '') + (f' Yetki:{",".join(n["y"][:2])}' if n['y'] else '') + (f' ({n["o"]})' if n['o'] else '')
            + (f'  → yukarıda: {nodes[n["r"]]["t"]}' if n['r'] >= 0 else '') + (f'  {n["b"] or n["f"]}' if n['b'] or n['f'] else f'  {n["u"]}' if n['u'] else ''))


def nav_text(nodes, ids, kn, extra=None):
    """the picked nodes as an indented tree (depth = how many picked ancestors); extra(n, pad) adds lines under a node"""
    keep, out = set(ids), []
    for i in ids:
        n = nodes[i]; ind = sum(1 for a in nv_anc(nodes, i) if a in keep)
        out.append(nav_line(nodes, n, kn, ind))
        if extra: out += extra(n, '  ' * ind + '    ')
    return out


def nav_map(q):
    """GET /gezinme: menu -> screens -> popups / tabs, which button opens what (codemap.py nav)"""
    cap = num(q, 'cap', 300, 1, 2000)
    if not arg(q, 'ad'):
        p, _, _, pre = target(q, default=False)
        return preset_list(p, pre, True)
    with db() as c:
        p, name, nv, code, vis, kn = nav_of(q, c)
    nodes = nv.nodes
    pick = nav_pick(nodes, vis, arg(q, 'ara'))
    from collections import Counter
    cnt = Counter(kn[n['k']] for n in nodes if vis[n['i']] and n['r'] < 0)
    def row(n):
        return {'no': n['i'], 'ust': n['p'], 'baslik': n['t'], 'tur': kn[n['k']], 'derinlik': n['d'],
                'buton': [x for x in n['l'] if x and x != n['t']][:4],
                'servis': [('değil ' if s[0] == '!' else '') + SERVICES.get(s.lstrip('!'), s) for s in n['svc']],
                'profil': n['pr'], 'yetki': n['y'][:4], 'acilis': n['o'], 'tekrar_of': nodes[n['r']]['t'] if n['r'] >= 0 else '',
                'view': n['v'], 'yer': n['b'] or n['f'] or n['u']}
    rep = sum(1 for n in nodes if vis[n['i']] and n['r'] >= 0)
    head = (f'nav {name}{" · servis " + SERVICES.get(code, code) if code else ""}: ' + ', '.join(f'{k} {v}' for k, v in cnt.most_common())
            + f' · {rep} tekrar (→ yukarıda)' + (f' · "{arg(q, "ara")}" geçen {len(pick)} düğüm (üstleriyle)' if arg(q, 'ara') else ''))
    lines = [head] + nav_text(nodes, pick[:cap], kn) + ([f'... {len(pick) - cap} düğüm daha (cap)'] if len(pick) > cap else [])
    return {'proje': p, 'ekran': name, 'servis': SERVICES.get(code, code) if code else '', 'sayilar': dict(cnt.most_common()),
            'tekrar': rep, 'dugum_sayisi': len(pick),
            'dugumler': [row(nodes[i]) for i in pick[:cap]], 'kesildi': max(0, len(pick) - cap), 'metin': text_out('\n'.join(lines))}


def cond_map(q):
    """GET /sart: a button's or screen's display condition and where its value comes from (codemap.py nav --cond)"""
    cap, hedef = num(q, 'cap', 30, 1, 300), arg(q, 'ara') or arg(q, 'hedef')
    with db() as c:
        p, name, nv, code, vis, kn = nav_of(q, c)
        table = nav_conds(nv)
    nodes, pl = nv.nodes, cond_plain()
    def atom(j):
        a = table[j]; w = pl.get(f"{a['k']}|{a['v']}|{a.get('e', '')}") or {}
        return {'kisa': a['s'], 'tur': COND_KINDS.get(a['k'], a['k']), 'cumle': a['t'], 'degisken': a['v'], 'ifade': a.get('e', ''),
                'atandigi_yer': a.get('at', ''), 'tanim': a.get('df', ''), 'metot': a.get('m', ''), 'zincir': a.get('ch', [])[:5],
                'cagiran_web': a.get('w', [])[:5], 'prosedurler': a.get('p', [])[:10], 'tablolar': a.get('tb', [])[:10],
                'gereken': w.get('need', ''), 'kaynak': w.get('from', '')}
    if hedef:
        t = hedef.lower()
        pick = [n for n in nodes if vis[n['i']] and t in ' '.join([n['t'], *n['l'], n['v'], n['u']]).lower()]
    else: pick = [n for n in nodes if vis[n['i']] and (n.get('ca') or n.get('cp'))]
    out = []
    for n in pick[:cap]:
        inh = list(dict.fromkeys(j for a in nv_anc(nodes, n['i']) for j in nodes[a].get('ca', []) + nodes[a].get('cp', []) if j not in n['ca']))
        out.append({'no': n['i'], 'baslik': n['t'], 'tur': kn[n['k']], 'yol': ' › '.join(nodes[a]['t'] for a in reversed(list(nv_anc(nodes, n['i'])))),
                    'buton': [x for x in n['l'] if x and x != n['t']][:4], 'yer': n['b'] or n['f'] or n['u'],
                    'kendi': [atom(j) for j in n.get('ca', [])], 'ekran_icerigi': [atom(j) for j in n.get('cp', [])],
                    'ustten': [atom(j) for j in inh[:10]], 'her_zaman': not (n.get('ca') or n.get('cp') or inh)})
    st = cond_stats([n for n in nodes if vis[n['i']]], table)
    lines = [f'nav {name} --cond' + (f' · "{hedef}" geçen {len(pick)} düğüm' if hedef else f' · şartlı {len(pick)} düğüm'),
             f'çıkma şartı: {st["nodes"]} düğümde şart (' + ', '.join(f'{COND_KINDS.get(k, k).lower()} {v}' for k, v in st['kinds'].items())
             + f'); {st["atoms"]} şartın {st["at"]} değerin atandığı satıra, {st["proc"]} prosedüre bağlandı']
    for n in pick[:cap]:
        lines.append(f'{" › ".join(nodes[a]["t"] for a in reversed(list(nv_anc(nodes, n["i"]))))} ›')
        lines.append(nav_line(nodes, n, kn, 1))
        for j in n.get('ca', []): lines.append(f'      şart: {table[j]["s"]}  ({cond_detail(table[j])})')
        if n.get('cp'): lines.append(f'      ekran içeriği şartı: {cond_line([table[j] for j in n["cp"]])}')
        inh = [table[j] for a in nv_anc(nodes, n['i']) for j in nodes[a].get('ca', []) + nodes[a].get('cp', []) if j not in n['ca']]
        if inh: lines.append(f'      üstten: {cut_txt(cond_line(inh), 200)}')
        if not (n.get('ca') or n.get('cp') or inh): lines.append('      şart: her zaman')
    if len(pick) > cap: lines.append(f'... {len(pick) - cap} düğüm daha (cap)')
    return {'proje': p, 'ekran': name, 'hedef': hedef, 'ozet': {'sartli_dugum': st['nodes'], 'turler': {COND_KINDS.get(k, k): v for k, v in st['kinds'].items()},
            'sart': st['atoms'], 'atandigi_yere_bagli': st['at'], 'prosedure_bagli': st['proc']},
            'dugum_sayisi': len(pick), 'dugumler': out, 'kesildi': max(0, len(pick) - cap), 'metin': text_out('\n'.join(lines))}


def col_meanings(table, p=None):
    """the table's column meanings from the projects' "Kolon anlamları" data (the asked project first)"""
    short = table.upper().split('.')[-1]
    for proj in ([p] if p else []) + [x for x in PROJ if x != p]:
        folder, f, const = COLS[proj]
        d = js_const(web_file(folder, 'data', f), const) or {}
        rows = [t for t in d.get('T', []) if isinstance(t, list) and t and str(t[0]).upper().split('.')[-1] == short]
        if not rows: continue
        t = next((r for r in rows if str(r[0]).upper() == table.upper()), rows[0])
        if proj == 'enabiz':      # [table, entity, dataset no, title, EF config, [[column, type, meaning, .., source (6), property (7)]]]
            cols = [{'kolon': c[0], 'tip': c[1], 'anlam': c[2], 'kaynak': c[6] if len(c) > 6 else ''} for c in t[5]]
            return {'proje': proj, 'tablo': t[0], 'aciklama': t[3], 'kolonlar': cols}
        cols = [{'kolon': c[0], 'tip': c[1], 'bos_olabilir': c[2] == 'Y', 'anahtar': bool(c[3]), 'anlam': c[4], 'kaynak': c[5]} for c in t[2]]
        return {'proje': proj, 'tablo': t[0], 'aciklama': t[1], 'kolonlar': cols}
    return None


def table_map(q):
    """GET /tablo: who writes and reads a table, the screens reaching them (codemap.py table), and its column meanings"""
    name, cap = arg(q, 'ad'), num(q, 'cap', 40, 1, 200)
    if not name: raise Bad(400, 'ad gerekli (tablo adı)')
    p = proj_of(q) if arg(q, 'proje') else None
    with db() as c:
        rows = [r for r in lookup(c, name if ':' in name else 'table:' + name) if r[1] == 'table']
        if not rows:
            sug = c.execute("SELECT name FROM nodes WHERE kind='table' AND lname LIKE ? ORDER BY length(name) LIMIT 10", (f'%{name.lower().split(":")[-1]}%',)).fetchall()
            raise Bad(404, f'tablo bulunamadı: {name}' + ('; benzerleri: ' + ', '.join(r[0] for r in sug) if sug else ''))
        if len(rows) > 1: raise Bad(400, f'"{name}" birden çok tabloya uyuyor: ' + ', '.join(r[2] for r in rows[:15]))
        t = rows[0]
        yon = arg(q, 'yon').lower()
        if yon not in ('', 'yazan', 'okuyan'): raise Bad(400, 'yon şunlardan biri olmalı: yazan, okuyan')
        which = {'yazan': 'writes', 'okuyan': 'reads'}.get(yon)
        out = {'tablo': t[2], 'dosya': loc(t[3], t[4]), 'yon': yon or 'ikisi'}
        metin = printed(table_report, c, rows[:1], which, cap)
        for typ, label in (('writes', 'yazanlar'), ('reads', 'okuyanlar')):
            if which and which != typ: continue
            total, res = table_users(c, t[0], typ, cap)
            out[label + '_sayisi'] = total
            out[label] = [{'tur': k, 'ad': n, 'yer': loc(f, l), 'web': sorted(hit.get('web', ()))[:30], 'view': sorted(hit.get('view', ()))[:30],
                           'js': sorted(hit.get('js', ()))[:30], 'ng': sorted(hit.get('ng', ()))[:30],
                           'ekransiz_giris': sorted(hit.get('cs', ()))[:10] if not any(hit.get(x) for x in ('web', 'view', 'js', 'ng')) else [],
                           'tetiklendigi_tablo': on} for i, k, n, f, l, hit, on in res]
            out[label + '_web_aksiyonlari'] = sorted({w for r in out[label] for w in r['web']})[:200]
        out['tetikleyiciler'] = table_triggers(c, t[0])
        out['kesildi'] = max(0, out.get('yazanlar_sayisi', 0) - cap) + max(0, out.get('okuyanlar_sayisi', 0) - cap)
    cm = col_meanings(t[2], p)
    if cm and len(cm['kolonlar']) > 300: cm['kolonlar'], cm['kesildi'] = cm['kolonlar'][:300], len(cm['kolonlar']) - 300
    out['kolon_anlamlari'] = cm
    if cm:
        metin += f'\nKOLON ANLAMLARI ({cm["proje"]}, {cm["tablo"]}{" · " + cm["aciklama"] if cm["aciklama"] else ""}):\n' + '\n'.join(
            f'  {k["kolon"]} {k["tip"]}{" (anahtar)" if k.get("anahtar") else ""}: {k["anlam"] or "-"}' for k in cm['kolonlar'])
    out['metin'] = text_out(metin)
    return out


# ---------- an item's test card: what shared/jira/jira.js draws when an item is opened (Kısaca, Test edilecek ekranlar, Birlikte test
# edilmeli, Etkilenebilecek diğer ekranlar, Veritabanı, Nasıl çalışır, Test için, Teknik ayrıntı). Names, work log, difficulty and
# performance are not part of it and are not returned. The screen naming follows jrUi / jrUiIx / jpScrs in jira.js and jira_pub.js.

UI_SHARED = 'Ortak sayfa çerçevesi'
UI_FRAME = re.compile(r'(^|/)(app\.component\.ts|_Layout\.cshtml)$|/@theme/|^Scripts/Base/')
DONE_ST = re.compile(r'^(Done|Declined|PRELIVE|To Do)$', re.I)


def ui_key(p): return re.sub(r'^.*?(?=(?:Views|Scripts|src/app)/)', '', str(p)).replace('.component.html', '.component.ts')


def ui_base(p): return re.sub(r'^_|\.(cshtml|js|component\.ts)$', '', str(p).split('/')[-1]).lower().replace('-', '')


def ui_norm(s): return re.sub(r'[\s-]', '', s).lower()


class UiNames:
    """where a changed file is in the interface: (name there or None, the menus and screens that lead to it)"""
    def __init__(self, D, vn, vna, auto_t):
        self.X, self.vn, self.vna, self.auto_t, self.memo = {}, vn or {}, vna or {}, auto_t or {}, {}
        for P in ((D.get('NAV') or {}).get('presets') or {}).values():
            g = 'en' if P.get('app') == 'angular' else P.get('app') or 'cm'
            M = self.X.setdefault(g, {'p': {}, 'b': {}}); N = P.get('n') or []
            def way(i, N=N, app=P.get('app')):
                r, j, c = [], N[i][2], 0
                while j >= 0 and c < 20:
                    if N[j][1] != 'kok' or not app: r.insert(0, N[j][0])
                    j, c = N[j][2], c + 1
                return ' › '.join(r)
            for i, a in enumerate(N):
                if not a[4] or a[1] in ('kok', 'dis'): continue
                k = ui_key(a[4]); b = ui_base(k); real = ui_norm(a[0]) != b or a[0] in (a[3] or []); o = M['p'].get(k)
                if not o or (not o['n'] and real):
                    e = {'n': a[0] if real else None, 'w': way(i)}; M['p'][k] = e
                    if real and b not in M['b']: M['b'][b] = e
        self.scr = {s[1]: s[0][0] for s in ((D.get('SCR') or {}).get('s') or []) if s and s[0]}
        self.vnab = {}
        for f, n in self.vna.items():
            if n and ui_base(f) not in self.vnab: self.vnab[ui_base(f)] = n

    def scrs(self, v):      # jpScrs: a CM view's title in Ekran ⇄ Tablo, else its Turkish name in JIRA_VN
        bn = re.sub(r'^_|\.cshtml$', '', v.split('/')[-1]).lower()
        t = self.scr.get(v)
        if t and t.replace(' ', '').lower() != bn: return [t]
        k = re.sub(r'(?i)\.cshtml$', '', re.sub(r'^Views/', '', v))
        return [self.vn.get(k) or re.sub(r'^_', '', k.split('/')[-1])]

    def __call__(self, p, apps, hosts=None):
        k = ui_key(p); ck = (tuple(apps), k)
        if ck not in self.memo:
            try: self.memo[ck] = self.find(k, apps, hosts)
            except Exception: self.memo[ck] = (None, '')
        return self.memo[ck]

    def find(self, k, apps, hosts):
        b, ng = ui_base(k), k.startswith('src/app/')
        A = [a for a in dict.fromkeys(list(apps) + ['cm', 'mm', 'en', 'ad']) if a in self.X and (a in ('en', 'ad') if ng else a in ('cm', 'mm'))]
        at = None
        for a in A:
            e = self.X[a]['p'].get(k); at = at or e
            if a == 'cm' and re.match(r'(?i)^Views/.*\.cshtml$', k):
                t = [n for n in self.scrs(k) if ui_norm(n) != b]
                if t: return ', '.join(t), e['w'] if e else ''
            if e and e['n']: return e['n'], e['w']
        aw = at['w'] if at else ''
        v = self.vna.get(re.sub(r'\.(js|cshtml|component\.ts)$', '', k))
        if v: return v, aw
        if v is None and self.vnab.get(b): return self.vnab[b], aw
        if v == '' or UI_FRAME.search(k): return UI_SHARED, ''
        ft = self.auto_t.get(k)
        if ft and ui_norm(ft) != b: return ft, aw
        if hosts:
            H = [u for u in (self(h, apps) for h in hosts) if u[0] and u[0] != UI_SHARED]
            T = list(dict.fromkeys(u[0] for u in H))
            if T: return ', '.join(T[:3]) + (f' +{len(T) - 3}' if len(T) > 3 else ''), H[0][1] if len(T) == 1 else ''
        if k.endswith('.js'):
            for a in A:
                e = self.X[a]['b'].get(b)
                if e: return e['n'], e['w']
        if ng:
            d = k.split('/')
            for n in range(len(d) - 1, 3, -1):
                pre = '/'.join(d[:n]) + '/'
                for a in A:
                    for f, e in self.X[a]['p'].items():
                        if e['n'] and f.startswith(pre):
                            part = 'ekleme / düzenleme' if re.search(r'addorupdate|form$|(^|[^a-z])(add|edit|update)([^a-z]|$)', b) else 'detay' if 'detail' in b else 'alt bölüm'
                            return e['n'] + ' · ' + part, ' › '.join(x for x in (e['w'], e['n']) if x)
        return None, aw


JR_COLS = ('screens', 'code', 'procs', 'tables')


def jira_items():
    """jira_items.js with what the page adds at load: Merkez's records (fill), the map from the commits (JIRA_AUTO, screens named), aff"""
    files = {n: web_file('jira', 'data', n) for n in ('jira_items.js', 'jira_auto.js', 'jira_vnames.js', 'jira_tests.js')}
    def make():
        J = js_const(files['jira_items.js'], 'JIRA', True) or {'items': []}
        auto = js_const(files['jira_auto.js'], 'JIRA_AUTO') or {}
        ui = UiNames(map_data(), js_const(files['jira_vnames.js'], 'JIRA_VN', True), js_const(files['jira_vnames.js'], 'JIRA_VNA', True),
                     js_const(files['jira_auto.js'], 'JIRA_AUTO_T'))
        items = [dict(x) for x in J.get('items', [])]
        by = {x.get('key'): x for x in items}
        tests = js_const(files['jira_tests.js'], 'JIRA_TESTS') or {}
        for k, r in tests.items():
            x = by.get(k)
            if not x:
                x = {'app': r.get('app') or 'cm', 'key': k, 'title': r.get('title') or k, 'status': r.get('status') or 'Test', 'publish': r.get('publish') or J.get('scope'),
                     'screens': [], 'code': [], 'procs': [], 'tables': [], 'commits': [], 'scripts': [], 'note': 'Merkez testinden eklendi.'}
                items.append(x); by[k] = x
            f = r.get('fill') or {}
            if not any(x.get(c) for c in JR_COLS):
                for c in JR_COLS:
                    if f.get(c): x[c] = f[c]
            if not x.get('anl') and f.get('anl'): x['anl'] = f['anl']
        for x in items:
            a = auto.get(x.get('key'))
            if not a: continue
            ap = x['app'] if isinstance(x.get('app'), list) else [x.get('app')]
            ch = {str(c[1])[:7]: c[5] for c in a.get('commits') or [] if len(c) > 5}
            if not x.get('commits'): x['commits'] = a.get('commits') or []
            else:
                for c in x['commits']:
                    if len(c) > 5 and not c[5]: c[5] = ch.get(str(c[1])[:7])
                    elif len(c) == 5: c.append(ch.get(str(c[1])[:7]))
            if not any(x.get(c) for c in JR_COLS):
                for c in JR_COLS: x[c] = a.get(c) or []
                x['screens'] = [[u[0] or s[0], s[1], s[2], u[1], 1 if u[0] else 0] for s in x['screens'] for u in [ui(s[2], ap, s[3] if len(s) > 3 else None)]]
            x['aff'] = [[u[0] or s[0], s[1], u[1], 1 if u[0] else 0] for s in a.get('aff') or [] for u in [ui(s[1], ap, s[2] if len(s) > 2 else None)]]
            x['affn'] = a.get('affn') or 0
        return {'scope': J.get('scope'), 'items': items, 'by': by}
    return cached('jira', list(files.values()) + [MAP_OUT], make)


def together(x, J):
    """jrTog: open items that changed the same screen or procedure, [(item, why)], most shared first; a screen or procedure that
    ten or more open items changed (a switch list, a shared script) says nothing"""
    key = lambda t, v: t + '/'.join(str(v).lower().split('/' if t == 's' else '.')[-2:])
    def mine(y):
        return [(key('s', s[2]), 'aynı ekran: ' + str(s[0])) for s in y.get('screens') or [] if len(s) > 2 and s[2] and s[1] != 'etkilenir'] + \
               [(key('p', p[0]), 'aynı prosedür: ' + str(p[0]).split('.')[-1]) for p in y.get('procs') or [] if len(p) > 1 and p[1] in ('yeni', 'değişti')]
    if 'ix' not in J:
        ix = {}
        for y in J['items']:
            if not DONE_ST.match(y.get('status') or ''):
                for k, _ in mine(y): ix.setdefault(k, []).append(y)
        J['ix'] = ix
    R = {}
    for k, w in mine(x):
        s = J['ix'].get(k)
        if not s or len(s) > 9: continue
        for y in s:
            if y is not x: R.setdefault(id(y), (y, []))[1].append(w)
    return [(y, ', '.join(list(dict.fromkeys(w))[:2])) for y, w in sorted(R.values(), key=lambda r: -len(r[1]))]


def item_card(k, q):
    """GET /madde/<KEY>/kart"""
    cap = num(q, 'cap', 60, 1, 300)
    J = jira_items()
    x = J['by'].get(k)
    if not x: raise Bad(404, f'{k} maddesi haritada yok')
    apps = x['app'] if isinstance(x.get('app'), list) else [x.get('app')]
    a, S, P, T, C = x.get('anl') or {}, x.get('screens') or [], x.get('procs') or [], x.get('tables') or [], x.get('code') or []
    commits, cm = x.get('commits') or [], apps[0] == 'cm'
    U, un = {}, []
    for s in S:
        if len(s) > 4 and s[4] == 0 and not s[3]: un.append(s[0]); continue
        o = U.get(s[0])
        if not o: U[s[0]] = list(s)
        elif o[1] != s[1]: o[1] = 'değişti'
    states = ('yeni', 'değişti', 'silindi', 'etkilenir')
    scr = [{'ad': s[0], 'durum': s[1] if s[1] in states else '', 'not': s[1] if s[1] not in states else '', 'yol': s[3] if len(s) > 3 and s[3] else ''} for s in U.values()]
    tg = together(x, J)
    A0 = x.get('aff') or []
    A = sorted({s[0]: s for s in A0 if s[0] not in U}.values(), key=lambda s: (-(s[3] or 0), s[0]))
    n_aff = len(A) + max(0, (x.get('affn') or 0) - len(A0))
    cnt = lambda L, st: sum(1 for r in L if len(r) > 1 and r[1] == st)
    dbl = [f'{n} {t}' for n, t in ((cnt(P, 'yeni'), 'yeni prosedür'), (cnt(P, 'değişti'), 'prosedür değişti'), (cnt(P, 'çağrılır'), 'prosedür yeni çağrılıyor'),
                                    (cnt(T, 'yeni'), 'yeni tablo'), (cnt(T, 'değişti'), 'tablo değişti')) if n]
    wr = [t[0] for t in T if len(t) > 1 and (t[1] == 'yazılır' or 'yaz' in ((t[2] if len(t) > 2 else '') or ''))]
    scripts = x.get('scripts') or []
    att = [f for f, *_ in x.get('att') or [] if re.search(r'(?i)script|\.sql$', f)]
    ne = a.get('ne') or (x.get('note') if x.get('note') and not str(x['note']).startswith('Haritası henüz') else '')
    db_part = {'ozet': dbl, 'yazilan_tablolar': wr, 'basilan_script': len(scripts), 'jira_script_eki': len(att), 'veri': a.get('veri') or []}
    if not (dbl or wr or scripts or att): db_part['degisiklik_yok'] = bool(cm and commits)      # only CM's database repo is read
    card = {'anahtar': k, 'baslik': x.get('title') or '', 'proje': [ITEM_PROJ.get(p, p) for p in apps], 'statu': x.get('status') or '',
            'kapsam': x.get('publish') or '', 'kisaca': ne,
            'test_edilecek_ekranlar': scr[:cap], 'arayuzde_adi_bulunamayan_dosyalar': list(dict.fromkeys(un))[:cap],
            'birlikte_test_edilmeli': [{'anahtar': y.get('key'), 'baslik': y.get('title') or '', 'statu': y.get('status') or '', 'neden': w} for y, w in tg[:cap]],
            'etkilenebilecek_diger_ekranlar': {'sayi': n_aff, 'ekranlar': [{'ad': s[0], 'yol': s[2], 'adi_bilinen': bool(s[3])} for s in A[:cap]]},
            'veritabani': db_part, 'nasil_calisir': a.get('akis') or [], 'test_icin': a.get('test') or [],
            'teknik': {'kod': [{'katman': c[0], 'ne': c[1]} for c in C[:cap] if len(c) > 1],
                       'prosedurler': [{'ad': p[0], 'durum': p[1] if len(p) > 1 else '', 'not': p[2] if len(p) > 2 else ''} for p in P[:cap]],
                       'tablolar': [{'ad': t[0], 'durum': t[1] if len(t) > 1 else '', 'not': t[2] if len(t) > 2 else ''} for t in T[:cap]],
                       'basilan_scriptler': [{'tur': s[0], 'ne': s[1]} for s in scripts[:cap] if len(s) > 1],
                       # a commit: repo, hash, date, subject and what it did; its author (a person) is left out
                       'commitler': [{'repo': c[0], 'hash': c[1], 'tarih': c[2], 'konu': c[4], 'degisenler': [{'durum': r[0], 'tur': r[1], 'ne': r[2]} for r in (c[5] if len(c) > 5 and c[5] else [])][:40]}
                                     for c in commits[:cap] if len(c) > 4]},
            'kesildi': {k2: v for k2, v in (('ekran', len(scr) - cap), ('birlikte', len(tg) - cap), ('etkilenen', len(A) - cap), ('commit', len(commits) - cap)) if v > 0}}
    card = masked(card)
    card['metin'] = text_out(card_text(card))
    return card


def card_text(d):
    """the test card as the page shows it, as plain text"""
    L = [f'{d["anahtar"]} · {d["baslik"]}', f'proje {", ".join(d["proje"])} · statü {d["statu"]} · kapsam {d["kapsam"]}']
    sec = lambda t, rows: (L.append(''), L.append(t), L.extend(rows)) if rows else None
    sec('KISACA', [d['kisaca']] if d['kisaca'] else [])
    sec(f'TEST EDİLECEK EKRANLAR ({len(d["test_edilecek_ekranlar"])})', [f'- {s["ad"]}' + (f' [{s["durum"]}]' if s['durum'] else '') + (f' · {s["not"]}' if s['not'] else '')
        + (f' · yol: {s["yol"]}' if s['yol'] else '') for s in d['test_edilecek_ekranlar']]
        + ([f'- arayüzdeki adı bulunamayan dosyalar: {", ".join(d["arayuzde_adi_bulunamayan_dosyalar"])}'] if d['arayuzde_adi_bulunamayan_dosyalar'] else []))
    sec(f'BİRLİKTE TEST EDİLMELİ ({len(d["birlikte_test_edilmeli"])})', [f'- {y["anahtar"]} [{y["statu"]}] {y["baslik"]} · {y["neden"]}' for y in d['birlikte_test_edilmeli']])
    e = d['etkilenebilecek_diger_ekranlar']
    sec(f'ETKİLENEBİLECEK DİĞER EKRANLAR ({e["sayi"]})', [f'- {s["ad"]}' + (f' · yol: {s["yol"]}' if s['yol'] else '') for s in e['ekranlar']]
        + ([f'- ve {e["sayi"] - len(e["ekranlar"])} ekran daha'] if e['sayi'] > len(e['ekranlar']) else []))
    v = d['veritabani']
    sec('VERİTABANI', ([' · '.join(v['ozet'])] if v['ozet'] else []) + ([f'yazılan tablo: {", ".join(v["yazilan_tablolar"])}'] if v['yazilan_tablolar'] else [])
        + ([f'basılan script: {v["basilan_script"]}'] if v['basilan_script'] else []) + ([f"Jira'daki script eki: {v['jira_script_eki']}"] if v['jira_script_eki'] else [])
        + (['Veritabanı değişikliği yok.'] if v.get('degisiklik_yok') else []) + [f'- {x}' for x in v['veri']])
    sec('NASIL ÇALIŞIR', [f'{i}. {x}' for i, x in enumerate(d['nasil_calisir'], 1)])
    sec('TEST İÇİN', [f'- {x}' for x in d['test_icin']])
    t = d['teknik']
    sec('TEKNİK AYRINTI', [f'kod: {c["katman"]} · {c["ne"]}' for c in t['kod']]
        + [f'prosedür: {p["ad"]}' + (f' [{p["durum"]}]' if p['durum'] else '') + (f' · {p["not"]}' if p['not'] else '') for p in t['prosedurler']]
        + [f'tablo: {x["ad"]}' + (f' [{x["durum"]}]' if x['durum'] else '') + (f' · {x["not"]}' if x['not'] else '') for x in t['tablolar']]
        + [f'script: {s["tur"]} · {s["ne"]}' for s in t['basilan_scriptler']]
        + [line for c in t['commitler'] for line in [f'commit {c["repo"]} {c["hash"]} {c["tarih"]} · {c["konu"]}']
           + [f'    {r["durum"] or ""} {r["tur"]}: {r["ne"]}'.rstrip() for r in c['degisenler']]])
    if d['kesildi']: L += ['', 'kesildi: ' + ', '.join(f'{k} {v}' for k, v in d['kesildi'].items())]
    return '\n'.join(L)


# ---------- logs (each project's "Loglar" tab) and scheduled work (the map's "Zamanlanmış iş" rows, from each app's bridge.py)
LOG_FILES = {'cm': ('cm', 'cm_logs.js', 'CMLOG'), 'mm': ('mm', 'mm_logs.js', 'MMLOG'), 'enabiz': ('enabiz', 'enabiz_logs.js', 'ELOG')}
TRAIL = re.compile(r'"(?:\\.|[^"\\])*"|,(\s*[\]}])')
JOB_TTL = 600


def js_data(path, name):
    """const NAME=<JS literal> from a page data file, trailing commas allowed (E-Nabız's hand-written ELOG has them)"""
    def make():
        try: t = open(path, encoding='utf-8-sig').read()
        except FileNotFoundError: return None
        i = t.find(f'const {name}=')
        if i < 0: return None
        body = TRAIL.sub(lambda m: m.group(1) if m.group(1) is not None else m.group(0), js_json(t[i + len(name) + 7:]))
        return json.JSONDecoder().raw_decode(body)[0]
    return cached((path, name, 'lit'), [path], make)


def log_cards(proj):
    """one project's logs as [{proje, grup, ad, yer, tur, ...}]; CM and MM: cards; E-Nabız: [title, colour, text, code?] sections"""
    folder, f, const = LOG_FILES[proj]
    d = js_data(web_file(folder, 'data', f), const)
    if not d: return []
    if proj == 'enabiz':
        return [{'proje': proj, 'grup': g.get('g', ''), 'ad': it.get('t', ''), 'tur': it.get('tag', ''), 'yer': it.get('sub', ''),
                 'bolumler': [{'baslik': x[0], 'metin': x[2] if len(x) > 2 else '', 'kod': x[3] if len(x) > 3 else ''} for x in it.get('sec', [])]}
                for g in d for it in g.get('items', [])]
    return [{'proje': proj, 'grup': c.get('group', ''), 'ad': c.get('name', ''), 'anahtar': c.get('key', ''), 'yer': c.get('where', ''),
             'tur': c.get('kind', ''), 'ne': c.get('what', ''), 'ornek': c.get('examples', []),
             'yazan': [w.get('text', '') + (f" (ekran: {w['screen']})" if w.get('screen') else '') for w in c.get('who', [])],
             'kolonlar': [{'kolon': x.get('c', ''), 'anlam': x.get('m', '')} for x in c.get('cols', [])],
             'bulmak_icin': [{'deger': x.get('v', ''), 'nereden': x.get('from', '')} for x in c.get('need', [])],
             'sql': c.get('sql', ''), 'diger_sql': [{'soru': x.get('q', ''), 'sql': x.get('sql', '')} for x in c.get('more', [])],
             'satir': c.get('rows', ''), 'son_kayit': c.get('last', ''), 'not': c.get('notes', '')} for c in d.get('L', [])]


def log_text(c):
    if c['proje'] == 'enabiz':
        out = [f"[{c['proje']}] {c['ad']} ({c['tur']}{', ' + c['yer'] if c['yer'] else ''}) · {c['grup']}"]
        for b in c['bolumler']:
            out.append(f"  {b['baslik']}: {b['metin']}")
            if b['kod']: out.append('    ' + b['kod'].replace('\n', '\n    '))
        return '\n'.join(out)
    out = [f"[{c['proje']}] {c['ad']} · {c['yer']} ({c['tur']}) · {c['grup']}", f"  Ne: {c['ne']}"]
    if c['yazan']: out.append('  Yazan: ' + '; '.join(c['yazan']))
    if c['kolonlar']: out.append('  Kolonlar: ' + '; '.join(f"{k['kolon']}: {k['anlam']}" for k in c['kolonlar']))
    if c['bulmak_icin']: out.append('  Kaydı bulmak için: ' + '; '.join(f"{k['deger']} ({k['nereden']})" for k in c['bulmak_icin']))
    if c['satir'] or c['son_kayit']: out.append(f"  UAT: {c['satir'] or '?'} satır, son kayıt {c['son_kayit'] or '?'}")
    if c['sql']: out.append('  SQL:\n    ' + c['sql'].replace('\n', '\n    '))
    for x in c['diger_sql']: out.append(f"  {x['soru']}:\n    " + x['sql'].replace('\n', '\n    '))
    if c['not']: out.append(f"  Not: {c['not']}")
    return '\n'.join(out)


def log_projects(q, what):
    if not arg(q, 'proje'): return list(LOG_FILES)
    p = proj_of(q)
    if p not in LOG_FILES: raise Bad(400, f'{p} için {what} yok (cm, mm, enabiz); CM Admin tabloları CM loglarında')
    return [p]


def logs(q):
    """GET /log: logs of one project (or all): no ara: the list (group, name, where); ara: the matching cards in full"""
    ps, ara, cap = log_projects(q, 'log haritası'), arg(q, 'ara').lower(), num(q, 'cap', 20, 1, 200)
    cards = [c for p in ps for c in log_cards(p)]
    if not ara:
        lines, grp = [f'{len(cards)} log ({", ".join(ps)}); ayrıntı için ara ile adını, tablosunu ya da yazan prosedürü ver'], None
        for c in cards:
            if (c['proje'], c['grup']) != grp:
                grp = (c['proje'], c['grup'])
                lines.append(f"[{c['proje']}] {c['grup']}")
            lines.append(f"  {c['ad']} · {c['yer']}")
        return {'proje': ps, 'log_sayisi': len(cards), 'loglar': [{k: c[k] for k in ('proje', 'grup', 'ad', 'yer', 'tur')} for c in cards],
                'kesildi': 0, 'metin': text_out('\n'.join(lines))}
    hit = [c for c in cards if ara in json.dumps(c, ensure_ascii=False).lower()]
    if not hit: raise Bad(404, f'"{arg(q, "ara")}" geçen log yok ({", ".join(ps)}); ara vermeden listeye bak')
    return {'proje': ps, 'ara': arg(q, 'ara'), 'log_sayisi': len(hit), 'loglar': hit[:cap], 'kesildi': max(0, len(hit) - cap),
            'metin': text_out('\n\n'.join(log_text(c) for c in hit[:cap]) + (f'\n... {len(hit) - cap} log daha (cap)' if len(hit) > cap else ''))}


def job_rows():
    """[(project, row)] from cm / enabiz / mm bridge.py (the rows the page's map shows); made again when the graph changes or after JOB_TTL"""
    def make():
        from core.config import REPOS
        from core.db import meta
        from core.text import read_text
        from domains.medical.cm.code.bridge import _jobs as cm_jobs
        from domains.medical.enabiz.code.bridge import jobs as en_jobs
        from domains.medical.mm.code.bridge import jobs as mm_jobs
        ctx = {'read_text': read_text, 'REPOS': REPOS, 'meta': meta}
        with db() as c: base = meta(c, 'base')
        out = []
        for p, f in (('cm', lambda: cm_jobs(ctx)), ('enabiz', lambda: en_jobs(ctx, base)), ('mm', lambda: mm_jobs(ctx))):
            try: out += [(p, r) for r in f()]
            except Exception as e: log(f'job {p}: {e}')
        return time.time(), out
    t, rows = cached(('jobs',), [DB_PATH], make)
    if time.time() - t > JOB_TTL:
        with CACHE_LOCK: CACHE.pop(('jobs',), None)
        t, rows = cached(('jobs',), [DB_PATH], make)
    return rows


def jobs(q):
    """GET /job: scheduled work (Hangfire, Quartz, Windows services, timers, cron, DB jobs) of one project or all"""
    ps, ara, cap = log_projects(q, 'zamanlanmış iş'), arg(q, 'ara').lower(), num(q, 'cap', 60, 1, 300)
    out = []
    for p, r in job_rows():
        if p not in ps: continue
        # who closed a job (git log) is a person's name: the API gives no names
        desc = re.sub(r' Kapatan: .*$', '', str(r[9]), flags=re.S)
        j = {'proje': p, 'ad': str(r[0])[4:], 'nerede': r[1], 'sinif': r[2], 'dosya': r[3], 'siklik': r[7], 'hedef': r[8], 'ne_yapar': desc,
             'durum': r[10] if len(r) > 10 else ''}
        if ara and ara not in json.dumps(j, ensure_ascii=False).lower(): continue
        out.append(j)
    if not out: raise Bad(404, f'"{arg(q, "ara")}" geçen zamanlanmış iş yok ({", ".join(ps)})' if ara else 'zamanlanmış iş bulunamadı')
    lines = [f'{len(out)} zamanlanmış iş ({", ".join(ps)})' + (f' · "{arg(q, "ara")}" geçen' if ara else '')]
    for j in out[:cap]:
        lines += [f"[{j['proje']}] {j['ad']} · {j['siklik']} · {j['durum'] or '?'}", f"  nerede: {j['nerede']} · {j['sinif']} ({j['dosya']})",
                  f"  hedef: {j['hedef']}", f"  {j['ne_yapar']}"]
    if len(out) > cap: lines.append(f'... {len(out) - cap} iş daha (cap)')
    return {'proje': ps, 'is_sayisi': len(out), 'isler': out[:cap], 'kesildi': max(0, len(out) - cap), 'metin': text_out('\n'.join(lines))}


def health():
    t = os.path.getmtime(MAP_OUT) if os.path.exists(MAP_OUT) else None
    return {'durum': 'ok', 'alan': DOMAIN, 'harita': datetime.datetime.fromtimestamp(t).strftime('%Y-%m-%d %H:%M') if t else None,
            'veritabani': os.path.exists(DB_PATH)}


# ---------- Bildir: the page's report button (15.11.2026). No key (as test-iste); the report and its picture stay on the server
# (state/bildirimler, not the repo) and go to the user by e-mail; the page lists nothing (user's decision, 15.11.2026).
# The address it goes to is settings.json BildirimMail (gitignored; never in the repo or the page); the relay only from the environment file:
# BILDIR_SMTP (host[:port]), optional BILDIR_KIMDEN, BILDIR_SMTP_USER / _PASS.

BILDIR_DIR = os.path.join(ROOT, 'state', 'bildirimler')
MAX_BILDIR, MAX_BILDIR_PNG, BILDIR_HOUR = 8 * 1024 * 1024, 5 * 1024 * 1024, 20
BILDIR_TYPES = {'hata': 'Hata', 'gelistirme': 'Geliştirme isteği'}
BILDIR_TO = S.get('BildirimMail') or os.environ.get('BILDIR_KIME', '')
BILDIR_SEEN = {}                                              # ip -> times of its reports in the last hour


def report_png(v):
    """the page's picture: a data URL or base64 of a real PNG (signature and IHDR checked), at most 5 MB"""
    import base64
    if not isinstance(v, str): raise Bad(400, 'görüntü metin olmalı')
    v = re.sub(r'^data:image/png;base64,', '', v.strip())
    try: b = base64.b64decode(v, validate=True)
    except ValueError: raise Bad(400, 'görüntü base64 olmalı')
    if len(b) > MAX_BILDIR_PNG: raise Bad(413, 'görüntü en fazla 5 MB')
    if b[:8] != b'\x89PNG\r\n\x1a\n' or b[12:16] != b'IHDR': raise Bad(400, 'görüntü PNG olmalı')
    return b


def report_save(b, ip):
    rec = {'tarih': now(), 'ad': txt(b.get('ad'), 60, 'ad', True), 'tur': one_of(b.get('tur'), tuple(BILDIR_TYPES), 'tur'),
           'aciklama': txt(b.get('aciklama'), 4000, 'açıklama', True), 'sekme': txt(b.get('sekme'), 200, 'sekme'),
           'adres': txt(b.get('adres'), 800, 'adres'), 'ip': ip}
    png = report_png(b['goruntu']) if b.get('goruntu') else None
    with WRITE:
        t = datetime.datetime.now().timestamp()
        seen = [x for x in BILDIR_SEEN.get(ip, []) if t - x < 3600]
        if len(seen) >= BILDIR_HOUR: raise Bad(429, 'Bir saatte en çok 20 bildirim gönderilir.')
        BILDIR_SEEN[ip] = seen + [t]
        rid = f'{tr_dt():%Y%m%d-%H%M%S}-{secrets.token_hex(2)}'
        rec['id'] = rid
        if png:
            os.makedirs(BILDIR_DIR, exist_ok=True)
            with open(os.path.join(BILDIR_DIR, rid + '.png'), 'wb') as f: f.write(png)
            rec['goruntu'] = rid + '.png'
        rec['eposta'] = 'gönderiliyor' if os.environ.get('BILDIR_SMTP') and BILDIR_TO else 'ayar yok'
        write_json(os.path.join(BILDIR_DIR, rid + '.json'), rec)
    log(f'bildir {rid} {rec["tur"]} {ip}{" +png" if png else ""}')
    if rec['eposta'] == 'gönderiliyor': threading.Thread(target=report_mail, args=(rec, png), daemon=True).start()
    return {'durum': 'ok', 'id': rid}


def report_mail(rec, png):
    """one e-mail per report, the picture attached; the outcome is written back to the report (eposta: gitti / hata)"""
    import smtplib
    from email.message import EmailMessage
    host, _, port = os.environ['BILDIR_SMTP'].partition(':')
    m = EmailMessage()
    m['Subject'] = f'Atlas bildirimi · {BILDIR_TYPES[rec["tur"]]} · {rec["ad"]}'
    m['From'] = os.environ.get('BILDIR_KIMDEN') or 'atlas@' + (host or 'localhost')
    m['To'] = BILDIR_TO
    m.set_content('\n'.join([f'Ad: {rec["ad"]}', f'Tür: {BILDIR_TYPES[rec["tur"]]}', f'Tarih: {rec["tarih"]}', f'Sekme: {rec["sekme"] or "-"}',
                             f'Adres: {rec["adres"] or "-"}', '', rec['aciklama'], '', f'Kayıt: state/bildirimler/{rec["id"]}.json']))
    if png: m.add_attachment(png, maintype='image', subtype='png', filename=f'atlas-bildirim-{rec["id"]}.png')
    try:
        with smtplib.SMTP(host, int(port or 25), timeout=30) as s:
            s.ehlo()
            if s.has_extn('starttls'):                        # as Merkez: the internal relay's own certificate is not verified
                import ssl
                c = ssl.create_default_context(); c.check_hostname = False; c.verify_mode = ssl.CERT_NONE
                s.starttls(context=c); s.ehlo()
            if os.environ.get('BILDIR_SMTP_USER'): s.login(os.environ['BILDIR_SMTP_USER'], os.environ.get('BILDIR_SMTP_PASS', ''))
            s.send_message(m)
        rec['eposta'] = 'gitti'
    except (OSError, smtplib.SMTPException) as e:
        rec['eposta'] = 'hata'; log(f'bildir {rec["id"]} e-posta gönderilemedi: {type(e).__name__}: {e}')
    with WRITE: write_json(os.path.join(BILDIR_DIR, rec['id'] + '.json'), rec)


# ---------- Jira'ya ekle (16.11.2026): the page's button beside a test / documentation PDF attaches that PDF to the item in Jira under the
# user's own account. The user's Jira e-mail and API token stay in the browser (localStorage + the browser's password manager); they come in
# this one request as  Authorization: Basic base64(e-mail:token)  and go to Jira as they are. Never written to disk or the log, never kept,
# never handed to a Claude run. Only Atlas's own PDF of that item (named in its record, under shared/jira/tests/pdf/) to an item Atlas knows;
# no other Jira call. Jira's address: settings.json JiraSite, else the Jira fetch's own (core/tools/jira.py SITE).

JIRA_ATTACH_FAIL = {401: 'Jira girişi kabul edilmedi: e-posta ya da API anahtarı yanlış.',
                    403: 'Bu maddeye ek ekleme yetkiniz yok.',
                    404: 'Madde Jira\'da görünmüyor: Jira girişi yanlış olabilir ya da maddeyi görme yetkiniz yok.',   # Jira answers a wrong login so
                    413: 'PDF, Jira\'nın ek boyutu sınırını aşıyor.'}
JIRA_AUTH_RE = re.compile(r'^[^\s@:]{1,64}@[^\s@:]{1,190}\.[^\s@:]{2,24}:[\x21-\x7e]{16,400}$')


def jira_site():
    from core.tools.jira import SITE
    return (S.get('JiraSite') or SITE).rstrip('/')


def jira_attach(k, b, auth):
    """POST /jira-ekle/<KEY> {pdf: <file name>}: the PDF goes to Jira's attachments of the item as the user who sent the Authorization"""
    import base64, http.client, urllib.error, urllib.request
    name =os.path.basename(str(b.get('pdf') or '').split('/')[-1])
    if not re.match(r'^[\w.-]+\.pdf$', name) or not name.startswith(k + '-'): raise Bad(400, 'PDF adı geçersiz.')
    if k not in jira_items()['by']: raise Bad(404, 'Madde Atlas\'ta yok.')
    rec = read_rec(k) or {}
    own = {r.get('pdf') for r in rec.get('runs') or [] if isinstance(r, dict)} | ({rec['doc'].get('pdf')} if isinstance(rec.get('doc'), dict) else set())
    path = os.path.join(PDF_DIR, name)
    if name not in own or not os.path.isfile(path): raise Bad(404, 'PDF bulunamadı; kapsamı biten maddenin PDF\'i silinmiş olabilir.')
    m = re.match(r'^Basic ([A-Za-z0-9+/=]{8,800})$', auth or '')
    try: cred = base64.b64decode(m.group(1), validate=True).decode('ascii') if m else ''
    except ValueError: cred = ''
    if not JIRA_AUTH_RE.match(cred): raise Bad(400, 'Jira e-postası ve API anahtarı gerekli.', True)
    jira_me(auth)                                            # the login checked with Jira first (GET /myself), as on every page call that needs it
    with open(path, 'rb') as f: data = f.read()
    sep = '----atlas' + secrets.token_hex(12)
    body = (f'--{sep}\r\nContent-Disposition: form-data; name="file"; filename="{name}"\r\nContent-Type: application/pdf\r\n\r\n').encode() + data + f'\r\n--{sep}--\r\n'.encode()
    req = urllib.request.Request(f'{jira_site()}/rest/api/3/issue/{k}/attachments', body, method='POST',
                                 headers={'Authorization': auth, 'X-Atlassian-Token': 'no-check', 'Accept': 'application/json',
                                          'Content-Type': f'multipart/form-data; boundary={sep}'})
    del cred
    try:
        with urllib.request.urlopen(req, timeout=120) as r: out = json.loads(r.read().decode('utf-8') or '[]')
    except urllib.error.HTTPError as e:
        log(f'jira-ekle {k} {name}: Jira {e.code}')
        raise Bad(e.code if e.code in JIRA_ATTACH_FAIL else 502, JIRA_ATTACH_FAIL.get(e.code, f'Jira eki kabul etmedi (kod {e.code}).'), e.code in (401, 404))
    except (OSError, ValueError, http.client.HTTPException) as e:     # no answer, or not JSON: only the kind goes to the log
        log(f'jira-ekle {k} {name}: {type(e).__name__}')
        raise Bad(502, 'Jira\'ya ulaşılamadı.')
    a = out[0] if isinstance(out, list) and out and isinstance(out[0], dict) else {}
    log(f'jira-ekle {k} {name} eklendi')
    gif = ''
    rid = next((r.get('id') for r in rec.get('runs') or [] if isinstance(r, dict) and r.get('pdf') == name), None)
    g = run_gif(k, rid) if rid else None                         # a test PDF: its replay goes with it (user's choice A, 21.11.2026)
    if g:
        try:
            with open(g, 'rb') as f: gif = jira_upload(k, f'{k}-{rid}-tekrar.gif', f.read(), 'image/gif', auth)
            log(f'jira-ekle {k} tekrar.gif eklendi')
        except (Bad, OSError) as e: log(f'jira-ekle {k} tekrar.gif eklenemedi ({e})')
    return {'durum': 'ok', 'ad': a.get('filename') or name, 'id': str(a.get('id') or ''), **({'gif': gif} if gif else {})}


def run_gif(k, rid):
    """the replay GIF (atlas_is.tekrar_yap) of the item's run whose record is rid, or None"""
    import glob
    for f in glob.glob(os.path.join(ROOT, 'state', RUN_DIRS['test'], k, '*', 'kayit.json')):
        try:
            with open(f, encoding='utf-8') as h: i = json.load(h).get('id')
        except (OSError, ValueError, AttributeError): continue
        g = os.path.join(os.path.dirname(f), 'tekrar.gif')
        if i == rid and os.path.isfile(g) and os.path.getsize(g) <= 8 * 1024 * 1024: return g
    return None


# ---------- Jira'da ilerlet (16.11.2026, user's decision): on Testler > Maddeler, an item in Test goes to UAT (Assignee: the reporter) or back
# to the developer (Assignee: the first of Developers) with the person's own Jira login ("Jira'ya ekle"'s). Claude never does it; only the
# person's press after the window that names the item, the stage and the new Assignee. The transition is read from Jira each time (never
# a name or id in the code): uat = the one to the status named UAT, geri = the one to a failed-test / development status. Developers
# (customfield_12330) is only read, never written. The login is used for this request only, never written to disk or the log.

MOVE_TO = {'uat': [r'^uat$'], 'geri': [r'fail', r'başarısız|basarisiz', r'reopen', r'^in progress$', r'development']}
MOVE_NAME = {'uat': 'UAT', 'geri': 'yazılımcıya geri'}
JIRA_USERS = {}                                               # lower-cased team name -> [accountId, displayName] (public ids; this process only)


def jira_auth(auth):
    import base64
    m = re.match(r'^Basic ([A-Za-z0-9+/=]{8,800})$', auth or '')
    try: cred = base64.b64decode(m.group(1), validate=True).decode('ascii') if m else ''
    except ValueError: cred = ''
    if not JIRA_AUTH_RE.match(cred): raise Bad(400, 'Jira e-postası ve API anahtarı gerekli.', True)
    return auth


def jira_call(method, path, auth, body=None, what='istek'):
    """one Jira REST call as the user; Jira's refusals as short Turkish text (only the code goes to the log)"""
    import http.client, urllib.error, urllib.request
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(jira_site() + path, data, method=method, headers={'Authorization': auth, 'Accept': 'application/json',
                                 **({'Content-Type': 'application/json'} if data else {})})
    try:
        with urllib.request.urlopen(req, timeout=60) as r: t = r.read().decode('utf-8')
        return json.loads(t) if t.strip() else {}
    except urllib.error.HTTPError as e:
        log(f'jira {what} {method} {path.split("?")[0]}: Jira {e.code}')
        if e.code in (401, 404): raise Bad(e.code, JIRA_ATTACH_FAIL[e.code], True)
        if e.code == 403: raise Bad(403, 'Jira bu işleme izin vermedi.')
        if e.code == 400: raise Bad(400, f'Jira isteği kabul etmedi ({what}).')
        raise Bad(502, f'Jira yanıt vermedi (kod {e.code}).')
    except (OSError, ValueError, http.client.HTTPException) as e:
        log(f'jira {what}: {type(e).__name__}'); raise Bad(502, 'Jira\'ya ulaşılamadı.')


def jira_me(auth):
    """who the Jira login is (GET /myself): the page shows the name, Testi başlat writes it as the run's starter. Nothing is kept"""
    me = jira_call('GET', '/rest/api/3/myself', jira_auth(auth), what='giriş') or {}
    if not me.get('accountId'): raise Bad(401, JIRA_ATTACH_FAIL[401], True)
    return {'ad': str(me.get('displayName') or '')[:80], 'id': str(me['accountId'])}


def atlas_testers(auth):
    """the accountIds of the people who test with Atlas (jira_team.js JT_ATLAS_TEST; user's decision, 16.11.2026: only they move an item to
    UAT or back). The rule: a listed name is the Jira account that Jira's user search finds for it whose display name has the same first and
    last word (Turkish letters folded, case ignored; active Atlassian accounts only), as team_users does for the whole team. A name with no
    such account matches nobody"""
    team_users(auth)
    p = web_file('jira', 'jira_team.js')               # and the full-rights people (JT_ATLAS_TAM; user's decision, 16.11.2026)
    return {JIRA_USERS[n][0] for n in (tr_low(x) for x in (js_const(p, 'JT_ATLAS_TEST', True) or []) + (js_const(p, 'JT_ATLAS_TAM', True) or [])) if n in JIRA_USERS}


YORUM_TITLE = re.compile(r'(?i)yazılım|analist')               # Developer or Analist by title (jira_team.js JT_TITLES); jira.js jrYoCan uses the same rule
MAX_YORUM = 4000


def comment_writers(auth):
    """the accountIds that may add a comment (user's decision, 16.11.2026): people in jira_team.js whose title says Developer or Analist
    (YORUM_TITLE), matched to Jira accounts by the rule of team_users / atlas_testers"""
    team_users(auth)
    titles = js_const(web_file('jira', 'jira_team.js'), 'JT_TITLES', True) or {}
    tam = {tr_low(n) for n in js_const(web_file('jira', 'jira_team.js'), 'JT_ATLAS_TAM', True) or []}   # the full-rights people may too
    return {JIRA_USERS[tr_low(n)][0] for n, t in titles.items() if YORUM_TITLE.search(t or '') and tr_low(n) in JIRA_USERS} | {JIRA_USERS[n][0] for n in tam if n in JIRA_USERS}


def adf_inline(s, people=None):
    """a line as ADF inline nodes: "@Ad Soyad" of a team member (people: tr_low name -> [accountId, Jira name]) becomes a real mention"""
    low = tr_low(s)
    if not people or len(low) != len(s): return [{'type': 'text', 'text': s}] if s else []
    rx = re.compile('@(' + '|'.join(re.escape(n) for n in sorted(people, key=len, reverse=True)) + r')(?![\w])')
    out, i = [], 0
    for m in rx.finditer(low):
        if m.start() > i: out.append({'type': 'text', 'text': s[i:m.start()]})
        a, n = people[m.group(1)]
        out.append({'type': 'mention', 'attrs': {'id': a, 'text': '@' + n}}); i = m.end()
    if i < len(s): out.append({'type': 'text', 'text': s[i:]})
    return out


def adf_doc(text, people=None):
    """the person's own text as Jira's rich text: blank lines part paragraphs, lines in a paragraph keep their breaks, lines starting with
    "- " / "• " / "* " become a bullet list and "1. " / "1) " a numbered one; "@Ad Soyad" of a team member a mention (people, adf_inline)"""
    content, para, lst = [], [], None
    def flush_para():
        nonlocal para
        if para:
            c = []
            for i, l in enumerate(para):
                if i: c.append({'type': 'hardBreak'})
                c += adf_inline(l, people)
            content.append({'type': 'paragraph', 'content': c}); para = []
    def flush_list():
        nonlocal lst
        if lst: content.append(lst); lst = None
    for raw in text.split('\n'):
        l = raw.rstrip()
        b = re.match(r'^\s*(?:[-•*])\s+(.*)$', l)
        o = re.match(r'^\s*(\d{1,3})[.)]\s+(.*)$', l)
        if b or o:
            flush_para()
            kind = 'bulletList' if b else 'orderedList'
            if not lst or lst['type'] != kind:
                flush_list(); lst = {'type': kind, 'content': []}
                if o and int(o.group(1)) != 1: lst['attrs'] = {'order': int(o.group(1))}
            t = (b or o).group(1 if b else 2).strip()
            lst['content'].append({'type': 'listItem', 'content': [{'type': 'paragraph', 'content': adf_inline(t, people)}]})
        elif not l.strip(): flush_para(); flush_list()
        else: flush_list(); para.append(l)
    flush_para(); flush_list()
    return {'type': 'doc', 'version': 1, 'content': content}


def jira_comment(k, b, auth):
    """POST /jira-yorum/<KEY> {metin}: the person's comment on the item, as them (Developer / Analist only, checked by accountId). Not masked:
    it is the person's own text going to Jira (the map's copy is masked when the item is fetched again)"""
    auth = jira_auth(auth)
    me = jira_me(auth)
    if k not in jira_items()['by']: raise Bad(404, 'Madde Atlas\'ta yok.')
    t = str(b.get('metin') or '').replace('\r', '').strip()
    if not t: raise Bad(400, 'Yorum boş.')
    if len(t) > MAX_YORUM: raise Bad(413, f'Yorum en çok {MAX_YORUM} karakter olur.')
    if me['id'] not in comment_writers(auth): raise Bad(403, 'Yorum eklemek ekipte Developer ve Analist olanlara açıktır.')
    people = {n: v for n, v in JIRA_USERS.items() if n in set(team_names())}     # filled by comment_writers -> team_users above
    r = jira_call('POST', f'/rest/api/3/issue/{k}/comment', auth, {'body': adf_doc(t, people)}, 'yorum') or {}
    log(f'jira-yorum {k} {me["ad"]} ({len(t)} karakter)')
    return {'durum': 'ok', 'id': str(r.get('id') or ''), 'ad': me['ad'], 'tarih': datetime.date.today().strftime('%d.%m.%Y')}


def jira_defaults(b, auth):
    """POST /jira-varsayilan {keys: [...]}: each item's default Assignee for the two moves, read from Jira in one search as the user:
    uat = the reporter (who opened it) unless it is the current Assignee (then ''), geri = the first of Developers, else the last developer
    (last_dev). Read only; for the names on the buttons (the page leaves out the signed-in person for uat)"""
    jira_me(auth)
    from urllib.parse import quote
    J = jira_items()['by']
    keys = [k for k in (b.get('keys') or [])[:100] if isinstance(k, str) and KEY_RE.match(k) and k in J]
    if not keys: return {}
    r = jira_call('GET', f'/rest/api/3/search/jql?jql={quote("key in (" + ",".join(keys) + ")")}&fields=reporter,assignee,customfield_12330&maxResults=100', auth, what='varsayılan')
    out = {}
    for i in (r or {}).get('issues') or []:
        f = i.get('fields') or {}
        devs = [d for d in f.get('customfield_12330') or [] if isinstance(d, dict)]
        rep, dhg = f.get('reporter') or {}, f.get('assignee') or {}
        out[i.get('key')] = {'uat': rep.get('displayName') or '' if rep.get('accountId') != dhg.get('accountId') else '', 'atanan': dhg.get('displayName') or '',
                             'geri': (devs[0].get('displayName') if devs else '') or last_dev(i.get('key') or '')}
    return out


def tr_low(s): return str(s or '').replace('İ', 'i').replace('I', 'ı').lower().replace('ı', 'i')


def team_names():
    p = web_file('jira', 'jira_team.js')
    n = list((js_const(p, 'JT_TITLES', True) or {}).keys()) + (js_const(p, 'JT_TEST', True) or []) + (js_const(p, 'JT_ATLAS_TEST', True) or []) + (js_const(p, 'JT_ATLAS_TAM', True) or [])
    return sorted({tr_low(x) for x in n if x})


def team_users(auth):
    """the team (jira_team.js) as Jira accounts: user search by name, matched on first + last word (as jtTitle); kept in this process"""
    from concurrent.futures import ThreadPoolExecutor
    from urllib.parse import quote
    need = [n for n in team_names() if n not in JIRA_USERS]
    def one(n):
        try: r = jira_call('GET', f'/rest/api/3/user/search?query={quote(n)}&maxResults=10', auth, what='kişi')
        except Bad as e:
            if e.login: raise
            return
        w = n.split()
        for u in r if isinstance(r, list) else []:
            d = tr_low(u.get('displayName')).split()
            if u.get('accountType') == 'atlassian' and u.get('active', True) and d and d[0] == w[0] and d[-1] == w[-1]:
                JIRA_USERS[n] = [u['accountId'], u.get('displayName') or n]; return
    if need:
        with ThreadPoolExecutor(6) as ex: list(ex.map(one, need))
    return [JIRA_USERS[n] for n in team_names() if n in JIRA_USERS]


DEV_TITLE = re.compile(r'(?i)yazılım')                         # a developer by title (jira_team.js JT_TITLES); a manager / director is not one
BOSS_TITLE = re.compile(r'(?i)müdür|direktör')


def last_dev(k, T=None):
    """the item's last developer when its Developers field is empty: the last one who held it (assignee history, jira_times.js h) whose title says
    developer (jira_team.js JT_TITLES; not a manager or director); '' when none"""
    T = {tr_low(n): ti for n, ti in (T if T is not None else js_const(web_file('jira', 'jira_team.js'), 'JT_TITLES', True) or {}).items()}   # ı / i alike
    h =((js_const(web_file('jira', 'data', 'jira_times.js'), 'JIRA_T') or {}).get(k) or {}).get('h') or []
    for n in reversed(h):
        ti = T.get(tr_low(n)) or ''
        if DEV_TITLE.search(ti) and not BOSS_TITLE.search(ti): return n
    return ''


def move_people(x, kind, f, me_id, auth):
    """whom a move may assign the item to and the default (user's decisions, 16.11.2026):
    uat = the test team of the item's project (jira_team.js JT_TEST_PROJE; a project not listed: JT_TEST) and the one who opened it (reporter),
    never the person who presses the button (me_id); the default is the reporter unless that is me_id or the item's current Assignee (then none:
    the person picks one; the current Assignee may still be picked);
    geri = the item's Developers and the team's developers by title; the default is always the item's developer (the first of Developers, else
    its last developer: last_dev), even when that is the person who presses it: work sent back goes to its developer. Accounts as team_users"""
    team_users(auth)
    tp = web_file('jira', 'jira_team.js')
    acc = lambda names: [JIRA_USERS[n] for n in (tr_low(v) for v in names) if n in JIRA_USERS]
    people = {}
    if kind == 'uat':
        by = js_const(tp, 'JT_TEST_PROJE', True) or {}
        apps = x.get('app') if isinstance(x.get('app'), list) else [x.get('app')]
        names = [n for a in apps for n in (by.get(a) if a in by else js_const(tp, 'JT_TEST', True) or [])]
        rep, dhg = f.get('reporter') or {}, f.get('assignee') or {}
        add = [[rep.get('accountId'), rep.get('displayName') or '']] + acc(names) + [[dhg.get('accountId'), dhg.get('displayName') or '']]
        for a, n in add:
            if a and a != me_id: people.setdefault(a, n)
        d = rep.get('accountId') or ''
        d = d if d in people and d != dhg.get('accountId') else ''
    else:
        T = js_const(tp, 'JT_TITLES', True) or {}
        devs = [d for d in (f.get('customfield_12330') or []) if isinstance(d, dict) and d.get('accountId')]
        add = [[d['accountId'], d.get('displayName') or ''] for d in devs]
        if not devs: add += acc([last_dev(x.get('key') or '', T)] if last_dev(x.get('key') or '', T) else [])
        d = add[0][0] if add else ''
        add += acc(n for n, ti in T.items() if DEV_TITLE.search(ti) and not BOSS_TITLE.search(ti))
        for a, n in add:
            if a: people.setdefault(a, n)
    return sorted([[a, n] for a, n in people.items()], key=lambda q: tr_low(q[1])), d


def jira_move_info(k, kind, auth, me_id=''):
    """the item's state in Jira, the transition to the asked stage, the default Assignee and whom it may go to (move_people; read only)"""
    if kind not in MOVE_TO: raise Bad(400, 'hedef uat ya da geri olmalı')
    x = jira_items()['by'].get(k)
    if not x: raise Bad(404, 'Madde Atlas\'ta yok.')
    f = (jira_call('GET', f'/rest/api/3/issue/{k}?fields=status,reporter,assignee,customfield_12330', auth, what='madde') or {}).get('fields') or {}
    status = (f.get('status') or {}).get('name') or ''
    tr = (jira_call('GET', f'/rest/api/3/issue/{k}/transitions?includeUnavailableTransitions=true', auth, what='geçiş') or {}).get('transitions') or []
    pick = None
    for pat in MOVE_TO[kind]:
        pick = next((t for t in tr if re.search(pat, tr_low((t.get('to') or {}).get('name')))), None)
        if pick: break
    kisiler, dflt = move_people(x, kind, f, me_id, auth)
    why = '' if tr_low(status) == 'test' else f'Madde Jira\'da Test aşamasında değil ({status}).'
    if not why and not pick: why = f'Jira\'da bu maddeden {MOVE_NAME[kind]} aşamasına giden geçiş yok.'
    if not why and pick.get('isAvailable') is False: why = 'Jira bu geçişi sizin hesabınıza açmıyor (yetki ya da aşama şartı).'
    yo = move_draft(k) if kind == 'geri' else None
    if yo: yo['uslup'] = next((u for n, u in YORUM_USLUP.items() if JIRA_USERS.get(n, [None])[0] == me_id), 'deniz')
    return {'key': k, 'durum': status, 'hedef': (pick or {}).get('to', {}).get('name') or '', 'gecis': (pick or {}).get('name') or '',
            'gecisId': (pick or {}).get('id') or '', 'izin': not why, 'neden': why, 'varsayilan': dflt, 'kisiler': kisiler,
            **({'taslak': yo['metin'], 'uslup': yo['uslup'], 'gorseller': [{'n': g['n'], 'dosya': g['dosya']} for g in yo['gorseller']]} if yo else {})}


# ---------- the ready comment of Yazılımcıya geri gönder (user's decision, 21.11.2026; atlas_is.jira_yorum): the item's last Atlas test, when it
# ended with a finding in what the item changed, left yorum.json in its run's folder. The window shows it (editable) with its screenshots;
# on the press the chosen screenshots go to the item's attachments and the comment, in Jira's wiki text (REST v2: "!file|thumbnail!" shows an
# attached picture in the comment), with "[Görsel n]" lines where the person left them
YORUM_IMG = re.compile(r'^\s*\[Görsel (\d{1,2})\]\s*$')
# whose way of writing the comment follows (user's decision, 21.11.2026: the two analysts who test): Elif names the developer with "@" after the
# question; everyone else (Deniz, and the full-rights people who look at it) gets Deniz's, with no "@". Lower-cased team names (tr_low)
YORUM_USLUP = {'ahmet aslan': 'elif'}
WIKI_ESC = re.compile(r'([{}\[\]!*_^~+|\\])')


def move_draft(k, hepsi=False):
    """{metin, gorseller: [{n, dosya}], run, tur, eklendi} of the item's last finished Atlas test, or None (no such run, or before this).
    Yazılımcıya geri gönder takes only a fault's comment (tur "hata"); Akış (hepsi) takes every result's (22.11.2026). eklendi: who added
    it to Jira and when (the run's yorum-eklendi.json), so that every viewer sees it was added"""
    d = akis_raw(k, 'test')
    run = str(d.get('run') or '')
    if not RUN_RE.match(run) or d.get('son') != 'bitti': return None
    try:
        with open(os.path.join(ROOT, 'state', RUN_DIRS['test'], k, run, 'yorum.json'), encoding='utf-8') as f: yo = json.load(f)
    except (OSError, ValueError): return None
    if not isinstance(yo, dict) or not str(yo.get('metin') or '').strip(): return None
    if not hepsi and yo.get('tur', 'hata') != 'hata': return None
    try:
        with open(os.path.join(ROOT, 'state', RUN_DIRS['test'], k, run, 'yorum-eklendi.json'), encoding='utf-8') as f: ek = json.load(f)
    except (OSError, ValueError): ek = None
    ok = {g.get('dosya') for g in d.get('gorseller') or [] if isinstance(g, dict) and g.get('ok')}   # only what the run showed (akis_image's rule)
    G = []
    for g in yo.get('gorseller') or []:
        try: n = int(g.get('n'))
        except (AttributeError, TypeError, ValueError): continue
        if g.get('dosya') in ok and IMG_RE.match(str(g['dosya'])) and 0 < n < 100: G.append({'n': n, 'dosya': g['dosya']})
    return {'metin': str(yo['metin'])[:MAX_YORUM], 'gorseller': G[:8], 'run': run, 'tur': str(yo.get('tur') or 'hata'),
            **({'eklendi': {'ad': str(ek.get('ad') or '')[:80], 'tarih': str(ek.get('tarih') or '')[:20]}} if isinstance(ek, dict) else {})}


def draft_comment(k, note, yo, want, auth):
    """the ready comment to the item as the person: the ticked pictures (only the draft's own) to the attachments, the text in wiki text
    (REST v2) with them, or ADF (v3) with none; the number of pictures that went"""
    pics = [g for g in (yo or {}).get('gorseller', []) if g['n'] in want]
    files = {}
    for g in pics:
        with open(os.path.join(ROOT, 'state', RUN_DIRS['test'], k, yo['run'], 'g', g['dosya']), 'rb') as f: data = f.read(8 * 1024 * 1024 + 1)
        if len(data) > 8 * 1024 * 1024: continue
        files[g['n']] = jira_upload(k, f"{k}-{yo['run']}-{g['dosya']}", data, IMG_TYPE[g['dosya'].rsplit('.', 1)[1].lower()], auth)
    people = {n: v for n, v in JIRA_USERS.items() if n in set(team_names())}
    if files: jira_call('POST', f'/rest/api/2/issue/{k}/comment', auth, {'body': wiki_text(note, people, files)}, 'yorum')
    else:
        note = '\n'.join(l for l in note.split('\n') if not YORUM_IMG.match(l)).strip()
        if note: jira_call('POST', f'/rest/api/3/issue/{k}/comment', auth, {'body': adf_doc(note, people)}, 'yorum')
    return len(files)


def test_comment(k, b, auth):
    """POST /test-yorum/<KEY> {metin, gorseller: [n]}: Akış's "Jira'ya yorum ekle" (user's wish, 22.11.2026): the last Atlas test's ready
    comment, as the person edited it, to the item as a comment with the ticked pictures. Only the Atlas testers and the people who may comment
    (checked by accountId); the item's stage and Assignee are not touched. Kept in the run's folder that it was added (who, when)"""
    auth = jira_auth(auth)
    me = jira_me(auth)
    if me['id'] not in atlas_testers(auth) | comment_writers(auth): raise Bad(403, 'Yorum eklemek Atlas ile test edenlere ve ekipte Developer ya da Analist olanlara açıktır.')
    if k not in jira_items()['by']: raise Bad(404, 'Madde Atlas\'ta yok.')
    yo = move_draft(k, True)
    if not yo: raise Bad(404, 'Maddenin son Atlas testinin hazır yorumu yok.')
    note = str(b.get('metin') or '').replace('\r', '').strip()
    if not note: raise Bad(400, 'Yorum boş.')
    if len(note) > MAX_YORUM: raise Bad(413, f'Yorum en çok {MAX_YORUM} karakter olur.')
    want = {int(n) for n in b.get('gorseller') or [] if isinstance(n, int) or (isinstance(n, str) and n.isdigit())} if isinstance(b.get('gorseller'), list) else set()
    n = draft_comment(k, note, yo, want, auth)
    ek = {'ad': me['ad'], 'tarih': datetime.datetime.now().strftime('%d.%m.%Y %H:%M')}
    try:
        with open(os.path.join(ROOT, 'state', RUN_DIRS['test'], k, yo['run'], 'yorum-eklendi.json'), 'w', encoding='utf-8') as f: json.dump(ek, f, ensure_ascii=False)
    except OSError as e: log(f'test-yorum {k}: işaret yazılamadı ({type(e).__name__})')
    log(f'test-yorum {k} {me["ad"]} ({len(note)} karakter, {n} görsel)')
    return {'durum': 'ok', 'eklendi': ek, 'gorsel': n}


def run_result(run):
    """an Atlas run's result from its expectations and findings, as atlas_is.duzelt works it out: never Geçti beside a finding in the item's
    function (not "dusuk"), a finding the test was not sure of that no analyst marked as not the item's, or what the rules' check found missing"""
    st = [r[1] for r in run.get('items') or [] if isinstance(r, list) and len(r) > 1]
    res = ('TETKIK_EDILEMEDI' if not st or all(s == 'edilemedi' for s in st) else 'KALDI' if 'kaldi' in st else 'GECTI' if all(s == 'gecti' for s in st) else 'KISMI')
    F = [f for f in run.get('findings') or [] if isinstance(f, dict)]
    if res == 'GECTI' and (run.get('missing') or any(f.get('kapsam', 'madde') == 'madde' and f.get('onem') != 'dusuk' for f in F)
                           or any(f.get('kapsam') == 'belirsiz' and not f.get('ok') for f in F)): res = 'KISMI'
    return res


HAFIZA_DIR = os.path.join(ROOT, 'state', 'bulgu-hafiza')        # <app>.json: the findings analysts marked as not the item's (28.11.2026)
HAFIZA_MAX = 300


def hafiza_yaz(k, app, rid, run, f, ok):
    """the test's memory (user's wish, 28.11.2026: "log the ones the analyst accepts; the tests learn from them"): a finding an analyst marked as
    not the item's is kept per project with the run's screens, the item, who and when (atlas_is.hazir gives the ones of the same screens to the
    next test as hazir.ilgisiz_bulgular); Geri al takes it out. Kept on the server's state, newest last, at most HAFIZA_MAX"""
    p = os.path.join(HAFIZA_DIR, re.sub(r'[^a-z]', '', str(app)) + '.json')
    try:
        with open(p, encoding='utf-8') as fh: L = json.load(fh)
    except (OSError, ValueError): L = []
    L = [x for x in L if not (x.get('madde') == k and x.get('run') == rid and x.get('baslik') == f.get('baslik'))]
    if ok:
        L.append({'madde': k, 'run': rid, 'baslik': f.get('baslik') or '', 'gorulen': f.get('gorulen') or '',
                  'ekranlar': [s[0] for s in run.get('screens') or [] if isinstance(s, list) and s and s[0]][:6],
                  'ad': (f.get('ok') or {}).get('ad', ''), 'tarih': (f.get('ok') or {}).get('tarih', '')})
    write_json(p, L[-HAFIZA_MAX:])


def finding_ok(k, b, auth):
    """POST /test-bulgu/<KEY> {run, i, ok}: Akış's "Tamam" on a finding the test was not sure belongs to the item (kapsam "belirsiz"; user's
    wish, 28.11.2026: the analyst closes it when it is not the item's). ok true marks it (who, when), false takes the mark back; the run's
    result is worked out again (run_result) and the page data rebuilt. Only the Atlas testers and the people who may comment"""
    auth = jira_auth(auth)
    me = jira_me(auth)
    if me['id'] not in atlas_testers(auth) | comment_writers(auth): raise Bad(403, 'Bulguyu onaylamak Atlas ile test edenlere ve ekipte Developer ya da Analist olanlara açıktır.')
    rid, i = txt(b.get('run'), 40, 'run', True), b.get('i')
    if not isinstance(i, int) or isinstance(i, bool): raise Bad(400, 'i bir sayı olmalı.')
    with WRITE, tree_lock():
        rec = read_rec(k) or {}
        run = next((r for r in rec.get('runs') or [] if r.get('id') == rid), None)
        if not run: raise Bad(404, 'Test kaydı bulunamadı.')
        F = run.get('findings') or []
        if not 0 <= i < len(F) or not isinstance(F[i], dict) or F[i].get('kapsam') != 'belirsiz': raise Bad(400, 'Bu bulgu onaylanamaz: yalnız testin emin olmadığı bulgu onaylanır.')
        if b.get('ok') is True: F[i]['ok'] = {'ad': me['ad'], 'tarih': f'{tr_dt():%d.%m.%Y %H:%M}'}
        else: F[i].pop('ok', None)
        old, run['result'] = run.get('result'), run_result(run)
        write_json(rec_path(k), rec); write_page_data()
        hafiza_yaz(k, rec.get('app') or 'cm', rid, run, F[i], b.get('ok') is True)
    log(f'test-bulgu {k} {rid} {i} {"ilgisiz" if b.get("ok") is True else "geri alındı"} by {me["ad"]} ({old} -> {run["result"]})')
    rebuild_soon()
    return {'durum': 'ok', 'result': run['result'], 'findings': F}


def wiki_text(text, people, files):
    """the person's comment as Jira wiki text: special marks escaped, "@Ad Soyad" of a team member a mention, a "[Görsel n]" line the picture
    (files: n -> attached file name; a line whose picture was not chosen is dropped), chosen pictures with no line at the end"""
    rx = re.compile('@(' + '|'.join(re.escape(n) for n in sorted(people, key=len, reverse=True)) + r')(?![\w])') if people else None
    out, used = [], set()
    for line in text.split('\n'):
        m = YORUM_IMG.match(line)
        if m:
            n = int(m.group(1))
            if n in files and n not in used: out.append(f'!{files[n]}|thumbnail!'); used.add(n)
            continue
        s, low, parts, i = line.rstrip(), tr_low(line.rstrip()), [], 0
        if rx and len(low) == len(s):
            for mm in rx.finditer(low):
                parts.append(WIKI_ESC.sub(r'\\\1', s[i:mm.start()])); parts.append(f'[~accountid:{people[mm.group(1)][0]}]'); i = mm.end()
        parts.append(WIKI_ESC.sub(r'\\\1', s[i:]))
        t = ''.join(parts)
        out.append(re.sub(r'^([#*-])', r'\\\1', t))                # a line is never turned into a list or a heading
    out += [f'!{files[n]}|thumbnail!' for n in sorted(files) if n not in used]
    return '\n'.join(out).strip()


def jira_upload(k, name, data, ctype, auth):
    """one file to the item's attachments as the user; the attached file's name"""
    import http.client, urllib.error, urllib.request
    sep = '----atlas' + secrets.token_hex(12)
    body = (f'--{sep}\r\nContent-Disposition: form-data; name="file"; filename="{name}"\r\nContent-Type: {ctype}\r\n\r\n').encode() + data + f'\r\n--{sep}--\r\n'.encode()
    req = urllib.request.Request(f'{jira_site()}/rest/api/3/issue/{k}/attachments', body, method='POST',
                                 headers={'Authorization': auth, 'X-Atlassian-Token': 'no-check', 'Accept': 'application/json',
                                          'Content-Type': f'multipart/form-data; boundary={sep}'})
    try:
        with urllib.request.urlopen(req, timeout=120) as r: out = json.loads(r.read().decode('utf-8') or '[]')
    except urllib.error.HTTPError as e:
        log(f'jira görsel {k}: Jira {e.code}')
        raise Bad(e.code if e.code in JIRA_ATTACH_FAIL else 502, JIRA_ATTACH_FAIL.get(e.code, f'Jira görseli kabul etmedi (kod {e.code}).'), e.code in (401, 404))
    except (OSError, ValueError, http.client.HTTPException) as e:
        log(f'jira görsel {k}: {type(e).__name__}'); raise Bad(502, 'Jira\'ya ulaşılamadı.')
    a = out[0] if isinstance(out, list) and out and isinstance(out[0], dict) else {}
    return a.get('filename') or name


def jira_move(k, b, auth):
    """POST /jira-gecis/<KEY> {hedef}: the read above; {hedef, yap: true, atanan, not}: the transition, then the Assignee, then the note
    as a comment. Each step only after the one before it; a later step that fails says what was already done"""
    auth = jira_auth(auth)
    me = jira_me(auth)                                       # the login checked with Jira first (GET /myself)
    if me['id'] not in atlas_testers(auth): raise Bad(403, 'UAT\'a gönderme ve yazılımcıya geri gönderme yalnız Atlas ile test eden kişilere açıktır.')
    kind = one_of(b.get('hedef'), tuple(MOVE_TO), 'hedef')
    info = jira_move_info(k, kind, auth, me['id'])
    if b.get('yap') is not True: return info
    if not info['izin']: raise Bad(409, info['neden'])
    who = str(b.get('atanan') or '')
    if not who: raise Bad(400, 'Atanacak kişi seçilmeli.')
    if kind == 'uat' and who == me['id']: raise Bad(400, 'Madde düğmeye basan kişinin kendisine atanamaz; listeden başka bir kişi seçilmeli.')
    names = dict(info['kisiler'])
    if who not in names: raise Bad(400, 'Atanacak kişi listede yok: ' + ('maddenin projesinin test ekibinden ya da maddeyi açandan biri.' if kind == 'uat' else 'maddenin yazılımcılarından biri.'))
    note = str(b.get('not') or '').replace('\r', '').strip()[:MAX_YORUM]
    yo = move_draft(k) if kind == 'geri' else None                # the pictures the person ticked: only the ready comment's own
    want = {int(n) for n in b.get('gorseller') or [] if isinstance(n, int) or (isinstance(n, str) and n.isdigit())} if isinstance(b.get('gorseller'), list) else set()
    pics = [g for g in (yo or {}).get('gorseller', []) if g['n'] in want]
    jira_call('POST', f'/rest/api/3/issue/{k}/transitions', auth, {'transition': {'id': info['gecisId']}}, 'geçiş')
    log(f'jira-gecis {k} {kind} -> {info["hedef"]}')
    done = f'Madde {info["hedef"]} aşamasına taşındı'
    try: jira_call('PUT', f'/rest/api/3/issue/{k}/assignee', auth, {'accountId': who}, 'atama')
    except Bad as e: raise Bad(e.code, f'{done}; Assignee değiştirilemedi: {e}')
    if note or pics:
        try: draft_comment(k, note, yo, want, auth)                # pictures in the comment: Jira's wiki text (REST v2)
        except (Bad, OSError) as e: raise Bad(getattr(e, 'code', 502), f'{done}, Assignee {names[who]} oldu; yorum yazılamadı: {e}')
    log(f'jira-gecis {k}: yorum {len(note)} karakter, {len(pics)} görsel' if note or pics else f'jira-gecis {k}: yorumsuz')
    return {'durum': 'ok', 'hedef': info['hedef'], 'atanan': names[who], 'not': bool(note or pics)}


# ---------- Pano: the person moves their own item one stage on (user's decision, 17.11.2026), as on Jira's board: only an item assigned to
# the signed-in person (checked with Jira by accountId), only by a transition Jira opens to that account, to the nearest stage after (ileri) or
# before (geri) the present one in the stage order (jira.js JRST). Nothing else changes: not the Assignee, not Developers
STAGE_ORDER = ['planning', 'in analysis', 'waiting for development', 'in progress', 'code review', 'unit test', 'fail test', 'test', 'uat', 'prelive', 'done']


def jira_step(k, b, auth):
    """POST /jira-asama/<KEY> {yon: ileri | geri}: the read (where it would go, or why not); {yon, yap: true}: the transition"""
    auth = jira_auth(auth)
    me = jira_me(auth)
    yon = one_of(b.get('yon'), ('ileri', 'geri'), 'yon')
    if k not in jira_items()['by']: raise Bad(404, 'Madde Atlas\'ta yok.')
    f = (jira_call('GET', f'/rest/api/3/issue/{k}?fields=status,assignee', auth, what='madde') or {}).get('fields') or {}
    status = (f.get('status') or {}).get('name') or ''
    if ((f.get('assignee') or {}).get('accountId') or '') != me['id']: raise Bad(403, 'Yalnız size atanmış madde taşınabilir; madde Jira\'da başka kişiye atanmış.')
    here = tr_low(status)
    if here not in STAGE_ORDER: raise Bad(409, f'{status} aşaması sıraya göre taşınamaz; Jira\'da taşınmalı.')
    i = STAGE_ORDER.index(here)
    tr = (jira_call('GET', f'/rest/api/3/issue/{k}/transitions', auth, what='geçiş') or {}).get('transitions') or []    # only those open to this account
    cand = [(STAGE_ORDER.index(tr_low((x.get('to') or {}).get('name'))), x) for x in tr if tr_low((x.get('to') or {}).get('name')) in STAGE_ORDER]
    cand = [(j, x) for j, x in cand if (j > i if yon == 'ileri' else j < i)]
    if not cand: raise Bad(409, f'Jira bu maddeyi {status} aşamasından {"sonraki" if yon == "ileri" else "önceki"} bir aşamaya hesabınıza açmıyor.')
    j, pick = min(cand, key=lambda c: c[0]) if yon == 'ileri' else max(cand, key=lambda c: c[0])
    to = (pick.get('to') or {}).get('name') or ''
    if b.get('yap') is not True: return {'key': k, 'durum': status, 'hedef': to, 'gecis': pick.get('name') or ''}
    jira_call('POST', f'/rest/api/3/issue/{k}/transitions', auth, {'transition': {'id': pick['id']}}, 'geçiş')
    log(f'jira-asama {k} {status} -> {to} ({me["ad"]})')
    return {'durum': 'ok', 'onceki': status, 'hedef': to}


# ---------- the page's live view (GET olaylar)

LIVE_MAX = int(S.get('CanliEnFazla', 60))                    # open event streams at a time (each holds a thread)
LIVE_SEM = threading.BoundedSemaphore(LIVE_MAX)
# surum.json of the page people open: the published copy on the server (Publish/<domain>/), else the built map's (a local try-out)
SURUM = os.path.join(S['Publish'], DOMAIN, 'surum.json') if S.get('Publish') else os.path.join(os.path.dirname(MAP_OUT), 'surum.json')


def surum_sig():
    try: st = os.stat(SURUM); return st.st_mtime_ns, st.st_size
    except OSError: return None


def surum():
    try:
        with open(SURUM, encoding='utf-8') as f: d = json.load(f)
        return d if isinstance(d, dict) else None
    except (OSError, ValueError): return None


def live_now(): return {'isler': test_list(), 'akis': akis_live(), **({'surum': surum()} if surum() else {})}


# ---------- HTTP

class H(BaseHTTPRequestHandler):
    server_version = 'CodeMapAPI/1'

    def log_message(self, *a): pass

    def send(self, code, body):
        b = json.dumps(body, ensure_ascii=False).encode()
        self.send_response(code)
        self.send_header('Content-Type', 'application/json; charset=utf-8'); self.send_header('Content-Length', str(len(b)))
        self.send_header('Cache-Control', 'no-store'); self.end_headers(); self.wfile.write(b)

    def body(self, limit):
        n = int(self.headers.get('Content-Length') or 0)
        if n <= 0: raise Bad(400, 'gövde boş')
        if n > limit: raise Bad(413, f'gövde en fazla {limit // 1024} KB')
        return self.rfile.read(n)

    def handle_one(self, method):
        u = urlparse(self.path)
        p = [x for x in u.path.split('/') if x]
        if p == ['api', 'v1', 'test-liste']:                    # the page's Testler tab
            if method != 'GET': raise Bad(405, 'yöntem geçersiz')
            return test_list()
        if p == ['api', 'v1', 'bildir']:                        # the page's Bildir button
            if method == 'GET':                                 # who it goes to, shown in the window (settings.json BildirimAd, else the address)
                return {'kime': (S.get('BildirimAd') or BILDIR_TO) if os.environ.get('BILDIR_SMTP') and BILDIR_TO else ''}
            if method != 'POST': raise Bad(405, 'yöntem geçersiz')
            try: b = json.loads(self.body(MAX_BILDIR).decode('utf-8'))
            except (ValueError, UnicodeDecodeError): raise Bad(400, 'gövde JSON olmalı')
            return report_save(obj(b, 'gövde'), self.headers.get('X-Real-IP') or self.client_address[0])
        if p[:3] == ['api', 'v1', 'jira-ekle'] and len(p) == 4 and KEY_RE.match(p[3]):   # the page's Jira'ya ekle (the user's own Jira login)
            if method != 'POST': raise Bad(405, 'yöntem geçersiz')
            try: b = json.loads(self.body(4 * 1024).decode('utf-8'))
            except (ValueError, UnicodeDecodeError): raise Bad(400, 'gövde JSON olmalı')
            return jira_attach(p[3], obj(b, 'gövde'), self.headers.get('Authorization'))
        if p == ['api', 'v1', 'sor']:                            # the page's Claude'a sor (server/sor.py; the user's Jira login, a limit per account)
            if method != 'POST': raise Bad(405, 'yöntem geçersiz')
            try: b = json.loads(self.body(9 * 1024 * 1024).decode('utf-8'))   # up to 3 pictures of 2 MB (base64)
            except (ValueError, UnicodeDecodeError): raise Bad(400, 'gövde JSON olmalı')
            from server import sor
            return sor.ask(sys.modules[__name__], obj(b, 'gövde'), self.headers.get('Authorization'), S)
        if p == ['api', 'v1', 'sor-kayit']:                      # Claude'a sor's log: the page's own answers in (Jira login); no reading end
            from server import sor
            if method != 'POST': raise Bad(405, 'yöntem geçersiz')
            try: b = json.loads(self.body(8 * 1024).decode('utf-8'))
            except (ValueError, UnicodeDecodeError): raise Bad(400, 'gövde JSON olmalı')
            return sor.page_log(sys.modules[__name__], obj(b, 'gövde'), self.headers.get('Authorization'), S)
        if p[:3] == ['api', 'v1', 'sor'] and len(p) == 4 and re.fullmatch(r'[0-9a-f]{16}', p[3]):   # Claude'a sor's code step: state / stop
            from server import sor
            if method == 'GET': return sor.deep_state(p[3])
            if method == 'POST': return sor.deep_stop(p[3])
            raise Bad(405, 'yöntem geçersiz')
        if p == ['api', 'v1', 'jira-ben']:                       # the page's Jira login check: the person's name from Jira
            if method != 'POST': raise Bad(405, 'yöntem geçersiz')
            return jira_me(self.headers.get('Authorization'))
        if p[:3] == ['api', 'v1', 'jira-yorum'] and len(p) == 4 and KEY_RE.match(p[3]):   # the item card's Yorum ekle
            if method != 'POST': raise Bad(405, 'yöntem geçersiz')
            try: b = json.loads(self.body(32 * 1024).decode('utf-8'))
            except (ValueError, UnicodeDecodeError): raise Bad(400, 'gövde JSON olmalı')
            return jira_comment(p[3], obj(b, 'gövde'), self.headers.get('Authorization'))
        if p == ['api', 'v1', 'jira-varsayilan']:                # the default Assignees on the UAT'a gönder / geri gönder buttons
            if method != 'POST': raise Bad(405, 'yöntem geçersiz')
            try: b = json.loads(self.body(8 * 1024).decode('utf-8'))
            except (ValueError, UnicodeDecodeError): raise Bad(400, 'gövde JSON olmalı')
            return jira_defaults(obj(b, 'gövde'), self.headers.get('Authorization'))
        if p[:3] == ['api', 'v1', 'jira-asama'] and len(p) == 4 and KEY_RE.match(p[3]):  # Pano: the person's own item one stage on or back
            if method != 'POST': raise Bad(405, 'yöntem geçersiz')
            try: b = json.loads(self.body(8 * 1024).decode('utf-8'))
            except (ValueError, UnicodeDecodeError): raise Bad(400, 'gövde JSON olmalı')
            return jira_step(p[3], obj(b, 'gövde'), self.headers.get('Authorization'))
        if p[:3] == ['api', 'v1', 'test-yorum'] and len(p) == 4 and KEY_RE.match(p[3]):  # Akış: the test's ready comment to Jira (22.11.2026)
            if method != 'POST': raise Bad(405, 'yöntem geçersiz')
            try: b = json.loads(self.body(16 * 1024).decode('utf-8'))
            except (ValueError, UnicodeDecodeError): raise Bad(400, 'gövde JSON olmalı')
            return test_comment(p[3], obj(b, 'gövde'), self.headers.get('Authorization'))
        if p[:3] == ['api', 'v1', 'test-bulgu'] and len(p) == 4 and KEY_RE.match(p[3]):  # Akış: a finding the test was not sure of, not the item's (28.11.2026)
            if method != 'POST': raise Bad(405, 'yöntem geçersiz')
            try: b = json.loads(self.body(4 * 1024).decode('utf-8'))
            except (ValueError, UnicodeDecodeError): raise Bad(400, 'gövde JSON olmalı')
            return finding_ok(p[3], obj(b, 'gövde'), self.headers.get('Authorization'))
        if p[:3] == ['api', 'v1', 'jira-gecis'] and len(p) == 4 and KEY_RE.match(p[3]):  # the page's UAT'a gönder / Yazılımcıya geri gönder
            if method != 'POST': raise Bad(405, 'yöntem geçersiz')
            try: b = json.loads(self.body(8 * 1024).decode('utf-8'))
            except (ValueError, UnicodeDecodeError): raise Bad(400, 'gövde JSON olmalı')
            return jira_move(p[3], obj(b, 'gövde'), self.headers.get('Authorization'))
        if p[:3] == ['api', 'v1', 'test-plan'] and len(p) == 4 and KEY_RE.match(p[3]):   # the test plan before Testi başlat (server/test_plan.py)
            if method != 'POST': raise Bad(405, 'yöntem geçersiz')
            from server import test_plan
            return test_plan.make(sys.modules[__name__], p[3], self.headers.get('Authorization'), S)
        if p[:3] == ['api', 'v1', 'test-pdf'] and len(p) == 4 and KEY_RE.match(p[3]):   # a finished test's PDF, when asked for
            if method != 'POST': raise Bad(405, 'yöntem geçersiz')
            rid = None
            if int(self.headers.get('Content-Length') or 0) > 0:
                try: rid = obj(json.loads(self.body(1024).decode('utf-8')), 'gövde').get('id')
                except (ValueError, UnicodeDecodeError): raise Bad(400, 'gövde JSON olmalı')
            return pdf_ask(p[3], self.headers.get('X-Real-IP') or self.client_address[0], rid)
        if p[:2] == ['api', 'v1'] and len(p) == 4 and p[2] in ('test-iste', 'test-durum', 'test-durdur', 'test-akis', 'dok-iste', 'dok-durum', 'dok-durdur', 'dok-akis') and KEY_RE.match(p[3]):   # the page's own calls
            kind, act = p[2].split('-')
            if method == 'GET' and act == 'durum': return test_state(p[3], kind)
            if method == 'GET' and act == 'akis':
                d = akis_read(p[3], kind)
                if kind == 'test' and d.get('son') == 'bitti':        # Akış's analyst comment (22.11.2026): the last run's, masked
                    yo = move_draft(p[3], True)
                    if yo and yo['run'] == d.get('run'): d['yorum'] = masked({x: yo[x] for x in ('metin', 'tur', 'gorseller', 'eklendi') if x in yo})
                return d
            if method == 'POST' and act == 'iste':   # the test and the documentation only with a Jira login (user's decision, 16.11.2026): checked
                ck = self.headers.get('X-Atlas-Claude')                         # the person's own Claude account (optional; never logged)
                if ck is not None:
                    ck = ck.strip()
                    if not CLAUDE_KEY_RE.fullmatch(ck): raise Bad(400, 'Claude anahtarı geçersiz: "claude setup-token" komutunun verdiği anahtarın tamamı yapıştırılmalı.')
                who = jira_me(self.headers.get('Authorization'))['ad'] or 'Atlas'   # with Jira (GET /myself, nothing kept); its name is the starter
                sen = pl = None                                                # (the run's by, the document's Hazırlatan)
                if kind == 'test' and int(self.headers.get('Content-Length') or 0) > 0:   # with the user's scenario and the approved plan
                    try: g = obj(json.loads(self.body(48 * 1024).decode('utf-8')), 'gövde')
                    except (ValueError, UnicodeDecodeError): raise Bad(400, 'gövde JSON olmalı')
                    sen, pl = g.get('senaryo'), g.get('plan')
                return test_ask(p[3], self.headers.get('X-Real-IP') or self.client_address[0], kind, sen, who, pl, ck or None)
            if method == 'POST' and act in ('iste', 'durdur'):
                return (test_ask if act == 'iste' else test_stop)(p[3], self.headers.get('X-Real-IP') or self.client_address[0], kind)
            raise Bad(405, 'yöntem geçersiz')
        key = os.environ.get('CODEMAP_API_KEY', '')
        got = self.headers.get('Authorization', '')
        if len(key) < 24 or not hmac.compare_digest(got.encode(), f'Bearer {key}'.encode()): raise Bad(401, 'anahtar geçersiz')
        if p[:2] != ['api', 'v1'] or len(p) < 3: raise Bad(404, 'yok')
        p, q = p[2:], parse_qs(u.query)
        if method == 'GET' and p == ['saglik']: return health()
        if method == 'POST' and len(p) == 2 and p[0] == 'claude-anahtar' and KEY_RE.match(p[1]):     # the runner takes the person's Claude key once
            if self.headers.get('X-Real-IP') or self.client_address[0] not in ('127.0.0.1', '::1'): raise Bad(403, 'yalnız bu makineden')
            try: g = obj(json.loads(self.body(4096).decode('utf-8')), 'gövde')
            except (ValueError, UnicodeDecodeError): raise Bad(400, 'gövde JSON olmalı')
            return claude_key_take(p[1], 'dok' if g.get('is') == 'dok' else 'test', g.get('jeton'))
        if method == 'GET' and p == ['bul']:
            t = (q.get('q') or [''])[0].strip()
            if len(t) < 3: raise Bad(400, 'q en az 3 harf')
            return find(t, (q.get('tur') or [''])[0], max(1, min(200, int((q.get('cap') or ['30'])[0] or 30))))
        if method == 'GET' and p == ['etki']:
            names = [x.strip() for x in q.get('ad', []) if x.strip()]
            if not names: raise Bad(400, 'ad gerekli (prosedür, tablo, action ya da metot adı)')
            return impact(names)
        if method == 'GET' and p == ['ekran']: return screen_map(q)
        if method == 'GET' and p == ['gezinme']: return nav_map(q)
        if method == 'GET' and p == ['sart']: return cond_map(q)
        if method == 'GET' and p == ['tablo']: return table_map(q)
        if method == 'GET' and p == ['log']: return logs(q)
        if method == 'GET' and p == ['job']: return jobs(q)
        if p[0] != 'madde' or len(p) < 2 or not KEY_RE.match(p[1]): raise Bad(404, 'yok')
        k = p[1]
        if method == 'GET' and len(p) == 2: return read_rec(k) or {'key': k, 'runs': []}
        if method == 'GET' and p[2:] == ['kart']: return item_card(k, q)
        if method == 'POST' and p[2:] == ['test']:
            try: b = json.loads(self.body(MAX_JSON).decode('utf-8'))
            except (ValueError, UnicodeDecodeError): raise Bad(400, 'gövde JSON olmalı')
            return save_run(k, obj(b, 'gövde'))
        if method == 'PUT' and len(p) == 5 and p[2] == 'test' and ID_RE.match(p[3]) and p[4] == 'pdf':
            return save_pdf(k, p[3], self.body(MAX_PDF))
        raise Bad(404, 'yok')

    def user(self):
        """who Merkez calls for (X-Merkez-User): only written to api.log, never used to decide what is allowed"""
        u = (self.headers.get('X-Merkez-User') or '').strip()
        try: u = u.encode('latin-1').decode('utf-8')      # http.server reads header bytes as latin-1; Merkez sends UTF-8
        except UnicodeError: pass
        return ('merkez=' + u if USER_RE.match(u) else 'merkez=?') if u else 'merkez=-'

    def events(self):
        """GET /api/v1/olaylar: the page's live view (Server-Sent Events, each message {name: data}). Every change is sent at once: isler (the
        jobs' states, state/test-durum, as the whole test-liste) and surum (the published version, surum.json: the page's code version and each data file); both are sent
        first on connect, and akis (the running jobs' live progress, state/test-akis) whenever one of them moves. A comment every 15 s keeps the line open; X-Accel-Buffering: no makes nginx pass each event on at once. At most
        LIVE_MAX streams at a time (503 after: the page reads olaylar?tek=1 every 3 s instead). The stream ends after an hour; the browser
        connects again by itself. ?tek=1: the same two as one JSON answer (the page's fallback)"""
        if 'tek=1' in (urlparse(self.path).query or ''): return self.send(200, live_now())
        if not LIVE_SEM.acquire(blocking=False): return self.send(503, {'hata': 'canlı bağlantı sınırı dolu'})
        try:
            self.send_response(200)
            for k, v in (('Content-Type', 'text/event-stream; charset=utf-8'), ('Cache-Control', 'no-cache'), ('X-Accel-Buffering', 'no'), ('Connection', 'keep-alive')): self.send_header(k, v)
            self.end_headers()
            last, ver, ak, beat, end = None, None, None, time.time(), time.time() + 3600
            send = lambda ev, d: (self.wfile.write(('data: ' + json.dumps({ev: d}, ensure_ascii=False) + '\n\n').encode()), self.wfile.flush())   # one message type: {name: data}
            self.wfile.write(b'retry: 2000\n\n'); self.wfile.flush()
            while time.time() < end:
                try: sig = tuple(sorted((e.name, e.stat().st_mtime_ns) for e in os.scandir(TEST_STATE) if e.name.endswith('.json')))
                except OSError: sig = ()
                if sig != last: last, beat, ak = sig, time.time(), None; send('isler', test_list())
                a = akis_sig()                                     # the running jobs' progress (also after a state change: a job began or ended)
                if a != ak: ak, beat = a, time.time(); send('akis', akis_live())
                v = surum_sig()
                if v != ver:
                    ver, beat = v, time.time()
                    d = surum()
                    if d: send('surum', d)
                if time.time() - beat >= 15: beat = time.time(); self.wfile.write(b': nabiz\n\n'); self.wfile.flush()
                time.sleep(0.5)
        except OSError: pass                                       # the page closed
        finally: LIVE_SEM.release()

    def canli(self, k, rol):
        """GET /api/v1/test-canli/<KEY>/<rol>: the running test's live screen of that role as multipart/x-mixed-replace JPEG frames (an <img>
        plays it as a live stream): each new frame tarayici/kayit.cjs writes is sent at once (looked at every 30 ms). Only while the test runs;
        the stream ends with it, after 30 minutes or when the page closes. X-Accel-Buffering: no makes nginx pass each frame on at once"""
        if not re.fullmatch(r'[a-z0-9_]{1,20}', rol) or test_state(k).get('durum') != 'calisiyor': return self.send(404, {'hata': 'canlı ekran yok'})
        if not CANLI_SEM.acquire(blocking=False): return self.send(503, {'hata': 'canlı ekran sınırı dolu'})
        try:
            self.send_response(200)
            for h, v in (('Content-Type', 'multipart/x-mixed-replace; boundary=atlaskare'), ('Cache-Control', 'no-store'), ('X-Accel-Buffering', 'no'),
                         ('X-Content-Type-Options', 'nosniff'), ('Connection', 'close')): self.send_header(h, v)
            self.end_headers()
            son, bak, bitis = None, 0, time.time() + 1800
            while time.time() < bitis:
                x = canli_kare(k, rol)
                if x and x[1] != son:
                    try:
                        with open(x[0], 'rb') as f: data = f.read(4 * 1024 * 1024)
                    except OSError: data = b''
                    if data[:3] == b'\xff\xd8\xff':
                        son = x[1]
                        self.wfile.write(b'--atlaskare\r\nContent-Type: image/jpeg\r\nContent-Length: ' + str(len(data)).encode() + b'\r\n\r\n' + data + b'\r\n')
                        self.wfile.flush()
                if time.time() - bak > 5:                          # the test ended: the stream too
                    bak = time.time()
                    if test_state(k).get('durum') != 'calisiyor': break
                time.sleep(0.03)
        except OSError: pass                                       # the page closed
        finally: CANLI_SEM.release()

    def image(self, kind, k, name):
        """GET /api/v1/test-gorsel/<KEY>/<file> (dok-gorsel, test-video): the file itself, not JSON; not logged (a page asks for several at once)"""
        try: data, ct = akis_video(k, name) if kind == 'video' else akis_image(k, kind, name)
        except Bad as e: return self.send(e.code, {'hata': str(e)})
        self.send_response(200)
        for h, v in (('Content-Type', ct), ('Content-Length', str(len(data))), ('Cache-Control', 'no-store'), ('X-Content-Type-Options', 'nosniff')): self.send_header(h, v)
        self.end_headers(); self.wfile.write(data)

    def run(self, method):
        if method == 'GET' and urlparse(self.path).path.rstrip('/') == '/api/v1/olaylar': return self.events()
        g = [x for x in urlparse(self.path).path.split('/') if x]
        if method == 'GET' and len(g) == 5 and g[:2] == ['api', 'v1'] and g[2] in ('test-gorsel', 'dok-gorsel') and KEY_RE.match(g[3]): return self.image(g[2][:-7], g[3], g[4])
        if method == 'GET' and len(g) == 5 and g[:3] == ['api', 'v1', 'test-canli'] and KEY_RE.match(g[3]): return self.canli(g[3], g[4])
        if method == 'GET' and len(g) == 5 and g[:3] == ['api', 'v1', 'test-video'] and KEY_RE.match(g[3]): return self.image('video', g[3], g[4])
        t0, code = datetime.datetime.now(), 200
        try: self.send(200, self.handle_one(method))
        except ValueError: code = 400; self.send(400, {'hata': 'geçersiz sayı (cap, derinlik, profil ya da Content-Length)'})
        except Bad as e:
            code = e.code
            if e.code == 401: log(f'401 {self.headers.get("X-Real-IP") or self.client_address[0]} {method} {self.path[:120]} {self.user()}')
            self.send(e.code, {'hata': str(e), **({'giris': True} if e.login else {})})
        except Exception as e:
            code = 500
            log(f'ERROR {method} {self.path[:120]} {self.user()}: {type(e).__name__}: {e}'); self.send(500, {'hata': 'sunucu hatası'})
        if code != 401:
            log(f'{method} {self.path[:160]} {code} {self.user()} {(datetime.datetime.now() - t0).total_seconds():.1f}s')

    def do_GET(self): self.run('GET')
    def do_POST(self): self.run('POST')
    def do_PUT(self): self.run('PUT')


def main():
    port = int(S.get('ApiPort', 8770))
    if len(os.environ.get('CODEMAP_API_KEY', '')) < 24: raise SystemExit('CODEMAP_API_KEY (24+ chars) missing in the environment file')
    os.makedirs(TESTS_DIR, exist_ok=True)
    srv = ThreadingHTTPServer(('127.0.0.1', port), H)
    srv.daemon_threads = True                                     # open live views (olaylar) do not hold a restart
    log(f'listening on 127.0.0.1:{port} ({DOMAIN})')
    srv.serve_forever()


if __name__ == '__main__':
    main()
