"""CM side of the CM <-> E-Nabız bridge (map tab "E-Nabız köprüsü"). Called by codemap.py export_map: rows(db, ctx).

Python stdlib only, read-only (codemap.db + source files). Each row: [key, kind, name, 'file:line', mode, screens[]]
  key   'HTTP POST /api/incidentdisaster/{}/send261' | 'TABLE ENABIZ.E_NABIZ_DIAGNOSIS_103' | 'PROC ENABIZ.X' | 'URL /auto-login/vaccine-calendar/{}'
        | 'EXT SAGLIK-NET SOAP'
  mode  W writes, R reads, C calls
  screens  CM web actions (main web project) whose call chain reaches this code, at most 12
The E-Nabız side (domains/medical/enabiz/code/bridge.py) uses the same keys; the map joins the two on the key.
"""
import os, re
from collections import defaultdict, deque
from . import calls as CALLS_MOD    # the outside API calls one by one (r[9]: address, headers, token, body)

SVC = 'CM/AtlasPlus.Layer.Utility/ExternalServices/ENabiz/ENabizService.cs'     # RestClient(ENabizApiService + "api")
LEGACY = ('CM/AtlasPlus.ENabizService/SendNabiz.cs', 'CM/AtlasPlus.ENabiz/SendNabiz.cs')   # old Windows service / tool: SOAP straight to the ministry
# other applications' schemas CM's PL/SQL reaches: E-Nabız (ENABIZ, over the RAPORDB link) and MM (DEPOPLUS, STK_DEPO, STK_KALEM ...)
REF = re.compile(r'(?i)\b(?:(ENABIZ|DEPOPLUS|MM_[A-Z]+)\.([A-Z0-9_$#]+)(?:\.([A-Z0-9_$#]+))?|(E_NABIZ_[A-Z0-9_$#]+))\s*(@\s*[A-Z0-9_.]+)?')
WRITE_BEFORE = re.compile(r'(?is)(?:INSERT\s+INTO|UPDATE|DELETE\s+FROM|DELETE|MERGE\s+INTO)\s*$')
UP = ('ajax', 'action', 'api', 'calls', 'proc')


def _screens(db):
    # reverse walk to the main CM web actions ('web' nodes without a project prefix)
    kind = {i: (k, n) for i, k, n in db.execute('SELECT id, kind, name FROM nodes')}
    up = defaultdict(list)
    for s, d, t in db.execute('SELECT src, dst, type FROM edges'):
        if t in UP and s != d: up[d].append(s)
    memo = {}
    def screens(i):
        if i in memo: return memo[i]
        out, seen, q = set(), {i}, deque([i])
        while q and len(out) < 40:
            for s in up[q.popleft()]:
                if s in seen: continue
                seen.add(s)
                k, n = kind[s]
                if k == 'web' and ':' not in n: out.add(n)
                elif k not in ('view', 'js', 'ng', 'ngsvc'): q.append(s)
        memo[i] = r = sorted(out)[:12]
        return r
    return screens


def _node_at(db):
    at = {(f, l): i for i, f, l in db.execute('SELECT id, file, line FROM nodes')}
    return lambda f, l: at.get((f, l))


def _http(db, ctx, node_at, screens):
    rows = []
    repo = next(r for r in ctx['REPOS'] if os.path.basename(r) == 'CM')
    path = os.path.join(repo, SVC.split('/', 1)[1])
    if not os.path.exists(path): return rows
    text = ctx['read_text'](path)
    lines = text.split('\n')
    defs = [(l, n) for n, l in db.execute("SELECT d.name, d.line FROM defs d JOIN files f ON f.id=d.fid WHERE d.kind='util' AND f.path=?",
                                           (SVC.split('/', 1)[1],))]
    defs.sort()
    def owner(ln):
        best = None
        for l, n in defs:
            if l <= ln: best = (l, n)
        return best
    for m in re.finditer(r'new\s+RestRequest\(\s*(.+?)\s*,\s*Method\.(\w+)\s*\)', text):
        ln = text.count('\n', 0, m.start()) + 1
        parts = [p.strip() for p in re.split(r'\+', m.group(1))]
        res = ''.join(p[1:-1] if p.startswith('"') and p.endswith('"') else '{}' for p in parts)
        res = re.sub(r'/+', '/', res).strip('/').lower()
        key = f'HTTP {m.group(2).upper()} /api/{res}'
        # the same path for people: the value's own name in place of {} ("IncidentDisaster/" + patientRegistryId -> {patientRegistryId})
        disp = ''.join(p[1:-1].lower() if p.startswith('"') and p.endswith('"') else '{' + (re.findall(r'\w+', p) or ['?'])[-1] + '}' for p in parts)
        disp = f'{m.group(2).upper()} /api/' + re.sub(r'/+', '/', disp).strip('/')
        o = owner(ln)
        if not o: continue
        l0, name = o
        if name == 'ExecuteIncidentDisasterRequest': continue
        # the public method the request is built in; ExecuteIncidentDisasterRequest(new RestRequest(..)) is built by its caller
        nid = node_at(SVC, l0)
        row = [key, 'util', f'ENabizService.{name}', f'{SVC}:{ln}', 'C', screens(nid) if nid else [], 0, disp]
        c = next((c for c in CALLS_MOD.CALLS if c.get('m') == name), None)
        if c: row += ['', _info(c)]
        rows.append(row)
    return rows


def _db(db, ctx, node_at, screens):
    # PL/SQL bodies in KLN_DB that touch the ENABIZ (over the RAPORDB db link) or MM schemas: tables / views read or written, procs called
    rows, seen = [], set()
    repo = next(r for r in ctx['REPOS'] if os.path.basename(r) == 'KLN_DB')
    byfile = defaultdict(list)
    for fp, name, line, schema in db.execute("SELECT f.path, d.name, d.line, d.proj FROM defs d JOIN files f ON f.id=d.fid "
                                             "WHERE d.kind='proc' AND f.repo=?", (repo,)):
        byfile[fp].append((line, name, schema))
    for fp, procs in byfile.items():
        try: text = ctx['read_text'](os.path.join(repo, fp))
        except OSError: continue
        up = text.upper()
        if 'ENABIZ' not in up and 'E_NABIZ' not in up and 'DEPOPLUS.' not in up and 'MM_' not in up: continue
        procs.sort()
        starts = [p[0] for p in procs]
        nl = [m.start() for m in re.finditer('\n', text)]
        def line_of(pos):
            lo, hi = 0, len(nl)
            while lo < hi:
                mid = (lo + hi) // 2
                if nl[mid] < pos: lo = mid + 1
                else: hi = mid
            return lo + 1
        for m in REF.finditer(text):
            sch, a, b, bare, link = (m.group(1) or 'ENABIZ').upper(), m.group(2), m.group(3), m.group(4), m.group(5)
            pre = text[max(0, m.start() - 40):m.start()]
            if re.search(r'(?i)--[^\n]*$', pre): continue                     # in a line comment
            if pre[-1:] in ('.', '/', ':', '-'): continue                     # part of an address (recetem.enabiz.gov.tr), not a schema
            ln = line_of(m.start())
            i = max((k for k, s in enumerate(starts) if s <= ln), default=None)
            if i is None: continue
            pline, pname, schema = procs[i]
            if bare:
                if not link: continue                                         # a CM-local name that only looks like E-Nabız
                tab = bare.upper()
            else:
                tab = a.upper()
                if tab.startswith('SQ_') or tab.endswith('_SEQ'): continue    # sequences
                # SCHEMA.PACKAGE.PROC is a call; SCHEMA.TABLE.COLUMN is the table
                if b and not link and (re.match(r'(?i)(PCK|PACK|PKG)', tab) or re.match(r'\s*\(', text[m.end():])):
                    key, mode = f'PROC {sch}.{tab}.{b.upper()}', 'C'
                    nid = node_at('KLN_DB/' + fp, pline)
                    k2 = (key, pname, mode)
                    if k2 not in seen:
                        seen.add(k2); rows.append([key, 'proc', f'{schema}.{pname}', f'KLN_DB/{fp}:{ln}', mode, screens(nid) if nid else []])
                    continue
            mode = 'W' if WRITE_BEFORE.search(pre) else 'R'
            if not bare and re.match(r'\s*\(', text[m.end():]) and not re.search(r'(?is)(FROM|JOIN|INTO|UPDATE)\s*$', pre):
                key, mode = f'PROC {sch}.{tab}', 'C'
            else:
                key = f'TABLE {sch}.{tab}'
            k2 = (key, pname, mode)
            if k2 in seen: continue
            seen.add(k2)
            nid = node_at('KLN_DB/' + fp, pline)
            rows.append([key, 'proc', f'{schema}.{pname}', f'KLN_DB/{fp}:{ln}', mode, screens(nid) if nid else []])
    # a write and a read of the same table by the same proc: keep the write only
    w = {(r[0], r[2]) for r in rows if r[4] == 'W'}
    return [r for r in rows if not (r[4] == 'R' and (r[0], r[2]) in w)]


def _urls(db, ctx):
    # E-Nabız web pages CM opens in a new window: http://e-nabiz.../auto-login/<route>/<id>?username=..&facilityCode=..
    # (E-Nabız logs the user in with CreateTokenGuard). Key: path in lower case, every value part {}, no host, no query.
    rows, seen = [], set()
    repo = next(r for r in ctx['REPOS'] if os.path.basename(r) == 'CM')
    for (rel,) in db.execute("SELECT path FROM files WHERE repo=? AND path LIKE 'AtlasPlus.Web/%' AND (path LIKE '%.cshtml' OR path LIKE '%.js')", (repo,)):
        try: text = ctx['read_text'](os.path.join(repo, rel))
        except OSError: continue
        if 'auto-login/' not in text: continue
        for m in re.finditer(r'auto-login/([^"\'?\s>]*)', text):
            path = re.sub(r'@\(?[\w.]+(?:\[[^\]]*\])?\)?', '{}', m.group(1))      # Razor values: @Model.PatientId, @Request.QueryString["x"]
            path = re.sub(r'\{\}[^/]*', '{}', path)                           # the rest of a value cut at its quote (QueryString[)
            if path.endswith('/') and text[m.end():m.end() + 1] in ('"', "'"): path += '{}'   # ".../patient-transfer/" + patientId + "?..."
            key = 'URL /auto-login/' + re.sub(r'/+', '/', path.strip('/')).lower()
            # for people: the value's name in place of {} (@Model.PatientId -> {PatientId}, QueryString["patientId"] -> {patientId},
            # "…/" + patientId + "?…" -> {patientId})
            q = re.match(r'[^"\'\s]*@Request\.QueryString\["(\w+)"\]', text[m.start() + len('auto-login/'):m.start() + 200])
            nm = q.group(1) if q else (re.findall(r'@\(?([\w.]+)', m.group(1)) or [''])[-1].split('.')[-1]
            if not nm:
                c = re.match(r'["\']\s*\+\s*([\w.]+)', text[m.end():m.end() + 80])
                nm = c.group(1).split('.')[-1] if c else 'değer'
            disp = '/auto-login/' + re.sub(r'/+', '/', path.strip('/')).lower().replace('{}', '{' + nm + '}')
            f = 'CM/' + rel
            if (key, f) in seen: continue
            seen.add((key, f))
            rows.append([key, 'view', rel.replace('AtlasPlus.Web/', ''), f'{f}:{text.count(chr(10), 0, m.start()) + 1}', 'C', [], 0, disp])
    return rows


# services outside DHG that CM code talks to: host (or host suffix) -> (provider, service). Only these count, so library / document
# links and DHG's own hosts (*.ornek.com, 10.x) never show up.
EXTSVC = [('servisler.ws.eczane.gss.sgk.gov.tr', 'SGK', 'Medula Eczane / e-Reçete servisi'), ('medeczane.sgk.gov.tr', 'SGK', 'Medula e-Reçete (web)'),
       ('servisler.ws.so.gss.sgk.gov.tr', 'SGK', 'Medula Sağlık Ödeme'), ('servisler.ws.optik.gss.sgk.gov.tr', 'SGK', 'Medula Optik'),
       ('servisler.ws.gss.sgk.gov.tr', 'SGK', 'Medula Hastane (provizyon, fatura, rapor)'), ('dvo.gss.sgk.gov.tr', 'SGK', 'SGK DVO / biyometrik doğrulama'),
       ('medsahis.sgk.gov.tr', 'SGK', 'Medula SAHİS'), ('sgk.gov.tr', 'SGK', 'Medula (diğer / test)'),
       ('erapor.saglik.gov.tr', 'Sağlık Bakanlığı', 'e-Rapor'), ('sagliknet.saglik.gov.tr', 'Sağlık Bakanlığı', 'Sağlık-Net (SOAP, SKRS)'),
       ('saglik-net.saglik.gov.tr', 'Sağlık Bakanlığı', 'Sağlık-Net (SOAP, SKRS)'), ('ussservis.saglik.gov.tr', 'Sağlık Bakanlığı', 'USS (Ulusal Sağlık Sistemi)'),
       ('api.teletip.saglik.gov.tr', 'Sağlık Bakanlığı', 'Teletıp'), ('ogn.saglik.gov.tr', 'Sağlık Bakanlığı', 'Bakanlık kimlik servisi (OGN token)'),
       ('recetem.enabiz.gov.tr', 'Sağlık Bakanlığı', 'Reçetem'), ('enabiz.gov.tr', 'Sağlık Bakanlığı', 'e-Nabız portalı (bakanlık)'),
       ('kbs.egm.gov.tr', 'Emniyet', 'KBS Kimlik Bildirim Sistemi'),
       ('biznet.tr', 'e-İmza firması', 'Biznet mSign e-imza'), ('biznet.com.tr', 'e-İmza firması', 'Biznet mSign e-imza'),
       ('ayyildizimza.com.tr', 'e-İmza firması', 'Ayyıldız e-imza'), ('onaylarim.com', 'e-İmza firması', 'Onaylarım yerel imza'),
       ('surat.com.tr', 'Diğer firma', 'Surat e-Sağlık'), ('vademecumonline.com.tr', 'Diğer firma', 'Vademecum ilaç bilgisi'),
       ('diyalogo.com.tr', 'Diğer firma', 'Diyalogo')]
SVC_SKIP = re.compile(r'(?i)[\\/](bin|obj|packages|node_modules|\.git|\.vs|\.claude|TestResults)[\\/]')
SVC_EXT = ('.cs', '.cshtml', '.js', '.config', '.svcmap', '.PKB', '.PRC', '.FNC', '.TRG', '.pkb', '.prc', '.fnc', '.trg')
URLRE = re.compile(r'(?i)https?://([a-z0-9.\-]+)')


def section(f):
    # the part of the system a file belongs to (map filter "Bölüm"): DB for KLN_DB, else the CM project without "AtlasPlus."
    if f.startswith('KLN_DB'): return 'DB'
    p = f.split('/')[1] if f.startswith('CM/') and f.count('/') > 1 else f.split('/')[0]
    return p.replace('AtlasPlus.', '') or 'CM'


def _services(db, ctx, node_at, screens):
    rows, seen = [], set()
    defs = defaultdict(list)                  # file -> [(line, kind, name)] for the method around a hit
    for rel, line, kind, proj, cls, name in db.execute("SELECT f.path, d.line, d.kind, d.proj, d.cls, d.name FROM defs d JOIN files f ON f.id=d.fid "
                                                        "WHERE d.kind IN ('web','api','util','dal','cs','proc')"):
        defs[rel.replace('\\', '/')].append((line, kind, f'{cls}.{name}' if cls and kind != 'proc' else name))
    for v in defs.values(): v.sort()
    for repo in ctx['REPOS'][:2]:
        base = os.path.basename(repo)
        for dp, dn, fn in os.walk(repo):
            dn.sort(); fn.sort()   # same order on Windows and Linux
            if SVC_SKIP.search(dp + os.sep): dn[:] = []; continue
            for f in fn:
                if not f.endswith(SVC_EXT): continue
                p = os.path.join(dp, f)
                try: text = ctx['read_text'](p)
                except OSError: continue
                if 'http' not in text: continue
                rel = os.path.relpath(p, repo).replace('\\', '/')
                for m in URLRE.finditer(text):
                    host = m.group(1).lower().strip('.')
                    hit = next((s for s in EXTSVC if host == s[0] or host.endswith('.' + s[0])), None)
                    if not hit: continue
                    ls = text.rfind('\n', 0, m.start()) + 1
                    before = text[ls:m.start()]
                    if re.search(r'(//|--|^\s*\*|<!--)', before.replace('://', '')): continue      # a comment line
                    ln = text.count('\n', 0, m.start()) + 1
                    d = max((x for x in defs.get(rel, []) if x[0] <= ln), default=None)
                    f2 = f'{base}/{rel}'
                    name = (f'Servis referansı {os.path.basename(dp)}' if f.endswith('.svcmap') else
                            d[2] if d else rel.split('/')[-1])
                    key = f'SVC {hit[2]}'
                    if (key, f2, name) in seen: continue
                    seen.add((key, f2, name))
                    nid = node_at(f2, d[0]) if d else None
                    rows.append([key, section(f2), name, f'{f2}:{ln}', 'C', screens(nid) if nid else [], 0, hit[1], host])
    return rows


def _api(db, ctx):
    # actions of CM's ExternalAPI (IIS app /Cm/WebApi/ExternalAPI, route {controller}/{action}) that other apps call: S rows, shown only
    # where a caller (MM, E-Nabız) has the same key
    rows, repo = [], next(r for r in ctx['REPOS'] if os.path.basename(r) == 'CM')
    cdir = os.path.join(repo, 'AtlasPlus.ExternalAPI', 'Controllers')
    if not os.path.isdir(cdir): return rows
    for f in sorted(os.listdir(cdir)):
        if not f.endswith('Controller.cs'): continue
        text = ctx['read_text'](os.path.join(cdir, f)); ctrl = f[:-len('Controller.cs')]
        for m in re.finditer(r'\[Http(Get|Post|Put|Delete)\]\s*(?:\[[^\]]*\]\s*)*public\s+[\w<>\[\],\s]+?\s+(\w+)\s*\(', text):
            ln = text.count(chr(10), 0, m.start(2)) + 1
            rel = f'CM/AtlasPlus.ExternalAPI/Controllers/{f}'
            rows.append([f'HTTP {m.group(1).upper()} /{ctrl.lower()}/{m.group(2).lower()}', 'api', f'{ctrl}Controller.{m.group(2)}', f'{rel}:{ln}', 'S', ['ExternalAPI'], 0,
                         f'{m.group(1).upper()} /{ctrl.lower()}/{m.group(2).lower()}'])
    return rows


# CM's scheduled work (map group "Zamanlanmış iş"). UAT has no Oracle scheduler job for the CM schemas (dba_scheduler_jobs / dba_jobs,
# 2026-10-30), so these are the ones in the code. (file, anchor regex, how often: regex on the file or the config, what it reaches, what it does)
# Row: [key, part, class, file:line, 'C', [], 0, how often, what it reaches, what it does, 'çalışıyor' | 'kapalı']
JOBS = [
    ('MultipleDose Watch Charge', 'EF.Api.Project (Hangfire)', 'AtlasPlus.EF.Api.Project/Infrastructure/StartUpExtensions/HangfireStartUp.cs',
     r'RecurringJob\.AddOrUpdate', ('re', r'Cron\.MinuteInterval\((\d+)\)', '{} dakikada bir'), 'PATIENT_DRUG (CM tablosu)',
     'Son 1 günde yazılan, çoklu doz işaretli (OFFERINGS_SWC.MultipleDoseSwc = T) ilaç ücretlerinden (ana grup 13) PATIENT_DRUG\'ta karşılığı '
     'olmayanları "hastanın kendi ilacı" olarak PATIENT_DRUG\'a ekler (TempScheduleJobManager.MultipleDoseWatch).'),
    ('Reçetem yoklama', 'EF.Api.Project (arka plan servisi)', 'AtlasPlus.EF.Api.Project/WebApi/BackgroundServices/RecetemPollingWorker.cs',
     r'protected override async Task ExecuteAsync', ('re', r'Interval\s*=\s*TimeSpan\.FromSeconds\((\d+)\)', '{} saniyede bir'), 'Reçetem / USS (Sağlık Bakanlığı)',
     'Açık Reçetem oturumlarını (hekimin Reçetem\'den reçete aldığı geliş) en çok 16 dakika boyunca yoklar, aynı anda en çok 4 oturum işler; '
     'Reçetem\'den gelen reçeteleri alıp rapora çevirir.'),
    ('E-Nabız acil gönderim (SaglikNetOnline)', 'ENabizService (Windows servisi)', 'AtlasPlus.ENabizService/SaglikNetOnline.cs',
     r'acilDurumTimer = new System\.Timers\.Timer', ('re', r'TimeSpan\.FromMinutes\((\d+)\)', '{} dakikada bir'), 'Sağlık-Net (SOAP, bakanlık)',
     'Eski yol: şube listesindeki her şube için (StartNabiz) acil servis e-Nabız verisini (AcilGonder) SOAP ile doğrudan Sağlık-Net\'e gönderir; '
     'E-Nabız uygulamasına uğramaz. Şube kodları kodda sabit.'),
    ('Rapor servisi', 'Report.WindowsService (Windows servisi)', 'AtlasPlus.Report.WindowsService/AtlasPlusReportService.cs',
     r'timer\.Interval = serviceRunInterval', ('cfg', 'AtlasPlus.Report.WindowsService/app.config', r'"ServiceRunInterval"\s+value="(\d+)"'), 'Rapor kuyruğu (CM)',
     'Rapor kuyruğundaki (Reports.GetReportList, servisin şubesi) raporları sırayla üretip kayıt adresine yazar (GenerateReport).'),
    ('SPSS zamanlayıcısı (kapalı)', 'Web', 'AtlasPlus.Web/Common/SpssJob/SpssScheduler.cs', r'class SpssScheduler', ('fix', 'çalışmıyor'), '—',
     'Quartz ile şube bazlı SPSS işi kurmak için yazılmış; kodun tamamı yorum satırında, çalışmıyor.'),
]
# what each job is for, in plain words (shown after the technical description: "Ne işe yarar: …")
JOB_WHY = {
    'MultipleDose Watch Charge': 'çoklu doz kullanılan ilaç faturalanınca hastanın ilaç listesine de düşer; elle kayıt gerekmeden ilacın hastada görünüp takip edilmesini sağlar.',
    'Reçetem yoklama': "hekimin Reçetem'de yazdığı reçete, hekim ekranda beklemeden CM'ye gelir ve kayıt altına alınır.",
    'E-Nabız acil gönderim (SaglikNetOnline)': 'acil servis kayıtlarının bakanlığa (e-Nabız) zorunlu bildirimi düzenli aralıkla, kimse elle göndermeden yapılır.',
    'Rapor servisi': 'uzun süren raporlar arka planda hazırlanır; kullanıcı ekranda beklemez, rapor hazır olunca kayıt yerinde bulunur.',
    'SPSS zamanlayıcısı (kapalı)': "SPSS istatistik verisini her gün 23:58'de güncellemek (açık olsaydı).",
}
# closed jobs: the line that switched them off; the first local commit that added it (git log -S, read-only) names who and when
JOB_OFF = {'SPSS zamanlayıcısı (kapalı)': '//public static async Task StartAsyncNow()'}


def _closed_by(repo, rel, needle):
    import subprocess
    try:
        out = subprocess.run(['git', '-C', repo, 'log', '-S', needle, '--reverse', '--date=short', '--format=%h|%an|%ad|%s', '--', rel],
                             capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=60).stdout.strip().splitlines()
        first = subprocess.run(['git', '-C', repo, 'log', '--reverse', '--format=%h', '--', rel],
                               capture_output=True, text=True, timeout=60).stdout.split()
    except (OSError, subprocess.SubprocessError): return ''
    if not out: return ''
    h, who, when, msg = (out[0].split('|', 3) + ['', '', ''])[:4]
    if first and first[0] == h:
        return f' Kapatan: dosya repoya eklendiği ilk commit\'te ({h}, {who}, {when}, "{msg}") zaten kapalıydı.'
    return f' Kapatan: {who}, {when}, commit {h} "{msg}".'


def _jobs(ctx):
    rows, repo = [], next(r for r in ctx['REPOS'] if os.path.basename(r) == 'CM')
    for name, part, rel, anchor, how, target, desc in JOBS:
        p = os.path.join(repo, rel)
        if not os.path.exists(p): continue
        text = ctx['read_text'](p)
        a = re.search(anchor, text)
        ln = text.count(chr(10), 0, a.start()) + 1 if a else 1
        every = '?'
        if how[0] == 're':
            m = re.search(how[1], text); every = how[2].format(m.group(1)) if m else '?'
        elif how[0] == 'cfg':
            cp = os.path.join(repo, how[1])
            m = re.search(how[2], ctx['read_text'](cp)) if os.path.exists(cp) else None
            if m:
                ms = int(m.group(1)); every = f'{ms // 1000} saniyede bir' if ms < 60000 else f'{ms // 60000} dakikada bir'
        else: every = how[1]
        if name in JOB_WHY: desc += (' Ne işe yarardı: ' if how[0] == 'fix' else ' Ne işe yarar: ') + JOB_WHY[name]
        if name in JOB_OFF: desc += _closed_by(repo, rel, JOB_OFF[name])
        rows.append([f'JOB {name}', part, rel.split('/')[-1].replace('.cs', ''), f'CM/{rel}:{ln}', 'C', [], 0, every, target, desc,
                     'kapalı' if how[0] == 'fix' else 'çalışıyor'])
    return rows


def _legacy(ctx):
    rows = []
    repo = next(r for r in ctx['REPOS'] if os.path.basename(r) == 'CM')
    for rel in LEGACY:
        p = os.path.join(repo, rel.split('/', 1)[1])
        if os.path.exists(p):
            rows.append(['EXT SAGLIK-NET SOAP', 'cs', rel.split('/')[1] + ' (eski Windows servisi / araç)', f'{rel}:1', 'C', []])
    return rows


INFO_KEYS = ('n', 'v', 'u', 'p', 'hs', 'H', 't', 'tk', 'b', 'j', 'ct')


def _info(c):
    """r[9] of a call row, in MM's format (k = the config key, shown as "Ayar"; hs = where the host comes from)."""
    i = {k: c[k] for k in INFO_KEYS if c.get(k) is not None}
    i.setdefault('j', '')
    m = re.match(r'(?:web\.config|EF API appsettings|KLINIK\.T_APP_CONFIG, KEY =)\s+(\w+)', c.get('hs', ''))
    i['k'] = m.group(1) if m else ''
    return i


def _defs(db):
    """file (path under its repo) -> [(line, kind, name)]: the method around a line."""
    defs = defaultdict(list)
    for rel, line, kind, proj, cls, name in db.execute("SELECT f.path, d.line, d.kind, d.proj, d.cls, d.name FROM defs d JOIN files f ON f.id=d.fid "
                                                        "WHERE d.kind IN ('web','api','util','dal','cs','proc')"):
        defs[rel.replace('\\', '/')].append((line, kind, f'{cls}.{name}' if cls and kind != 'proc' else name))
    for v in defs.values(): v.sort()
    return defs


def _calls(db, ctx, node_at, screens):
    """one row per outside call in calls.CALLS: SVC rows (joined with the service's address rows on the key) and the HSYS HTTP row."""
    import sys
    rows, defs = [], _defs(db)
    repos = {os.path.basename(r): r for r in ctx['REPOS']}
    for c in CALLS_MOD.CALLS:
        if 'f' not in c: continue
        repo, rel = c['f'].split('/', 1)
        if repo not in repos: continue
        p = os.path.join(repos[repo], rel)
        try: text = ctx['read_text'](p)
        except OSError: print(f'cm calls: {c["f"]} yok ({c["n"]})', file=sys.stderr); continue
        m = re.search(c['a'], text)
        if not m: print(f'cm calls: {c["f"]} içinde {c["a"]!r} bulunamadı ({c["n"]})', file=sys.stderr); continue
        ln = text.count('\n', 0, m.start()) + 1
        d = max((x for x in defs.get(rel, []) if x[0] <= ln), default=None)
        nid = node_at(c['f'], d[0]) if d else None
        name = d[2] if d else rel.split('/')[-1]
        # the call's own web action counts as its screen (screens() only walks up from it)
        sc = (screens(nid) if nid else []) or ([name] if d and d[1] == 'web' else []) or c.get('sc', [])
        if 'key' in c:
            rows.append([c['key'], 'view', rel.replace('AtlasPlus.Web/', '').replace('Views/', ''), f'{c["f"]}:{ln}', 'C', sc, 0, c['disp'], '', _info(c)])
        else:
            host = (URLRE.match(c['u']) or [None, ''])[1]
            rows.append([f'SVC {c["s"]}', section(c['f']), name, f'{c["f"]}:{ln}', 'C', sc, 0, c['pv'], host, _info(c)])
    return rows


def _ext_calls(ctx):
    """CM ExternalAPI's endpoints as calls coming in (one card per controller): route, how the caller is checked, the parameters."""
    rows, repo = [], next(r for r in ctx['REPOS'] if os.path.basename(r) == 'CM')
    cdir = os.path.join(repo, 'AtlasPlus.ExternalAPI', 'Controllers')
    if not os.path.isdir(cdir): return rows
    for f in sorted(os.listdir(cdir)):
        if not f.endswith('Controller.cs'): continue
        text = ctx['read_text'](os.path.join(cdir, f)); ctrl = f[:-len('Controller.cs')]
        tk, how = CALLS_MOD.EXT_AUTH.get(ctrl, ('?', CALLS_MOD.CX))
        for m in re.finditer(r'\[Http(Get|Post|Put|Delete)\]\s*(?:\[[^\]]*\]\s*)*public\s+[\w<>\[\],\s]+?\s+(\w+)\s*\(([^)]*)\)', text):
            ln = text.count(chr(10), 0, m.start(2)) + 1
            ps = [re.sub(r'\[\w+\]\s*', '', x).strip() for x in m.group(3).split(',') if x.strip()]
            verb = m.group(1).upper()
            body = ('Parametreler:\n' + '\n'.join(f'  {x.split()[-1]}: {" ".join(x.split()[:-1])}' for x in ps)) if ps else 'Parametre yok.'
            info = dict(n=f'{ctrl}/{m.group(2)}', v=verb, u='{{cmExternalApi}}/', p=f'{ctrl}/{m.group(2)}', hs='IIS uygulaması /Cm/WebApi/ExternalAPI (route {controller}/{action}); adres ortama göre',
                        H=[['Authorization', 'Basic {{externalApiBasic}}']] if tk == 'Basic' else [], tk=tk, k='',
                        t=f'Gelen çağrı: CM bu ucu sunar.\n{how}', b=body, j='{}' if verb != 'GET' and ps else '', ct='application/json' if verb != 'GET' and ps else None)
            info = {k: v for k, v in info.items() if v is not None}
            rel = f'CM/AtlasPlus.ExternalAPI/Controllers/{f}'
            rows.append([f'SVC CM ExternalAPI · {ctrl}', 'ExternalAPI', f'{ctrl}Controller.{m.group(2)}', f'{rel}:{ln}', 'C', [], 0, 'CM ExternalAPI (gelen)', 'ExternalAPI', info])
    return rows


def rows(db, ctx):
    screens, node_at = _screens(db), _node_at(db)
    return (_http(db, ctx, node_at, screens) + _db(db, ctx, node_at, screens) + _urls(db, ctx) + _api(db, ctx) + _jobs(ctx) + _legacy(ctx)
            + _services(db, ctx, node_at, screens) + _calls(db, ctx, node_at, screens) + _ext_calls(ctx))


def main(argv=None):                # quick look: python -I codemap.py bridge-cm
    import sqlite3, sys
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    from core.config import DB_PATH, REPOS
    from core.db import meta
    from core.text import read_text
    r = rows(sqlite3.connect(DB_PATH), {'read_text': read_text, 'REPOS': REPOS, 'meta': meta})
    from collections import Counter
    print(len(r), Counter(x[0].split()[0] + ' ' + x[4] for x in r))
    for x in r[:12]: print(x)
