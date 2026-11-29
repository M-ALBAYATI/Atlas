"""E-Nabız side of the CM <-> E-Nabız bridge (codemap.py export_map -> data['BR']['en']).

rows(db, ctx) -> [[key, kind, name, 'file:line', mode, detail[]]]: the ends E-Nabız (ENabizV3 + ENabizFrontend) offers to or shares with CM.
  HTTP  'HTTP POST /api/incidentdisaster/{}/send261'   S  every API action (kind says whether the Angular app calls it too)
  URL   'URL /auto-login/vaccine-calendar/{}'          S  front-end routes opened from outside (CM opens them with ?username&facilityCode)
  TABLE 'TABLE ENABIZ.E_NABIZ_DIAGNOSIS_103'                W/R EF entities (repository methods) and hand-written SQL; CM schema tables too
  PROC  'PROC KLINIK.PKG_EHR_E_NABIZ_PREPARE.PREPARE_101' C  procedures E-Nabız calls ("BEGIN X(..)")
  SVC   'SVC ATS (Aşı Takip Sistemi)'                  C  services outside DHG (+ r[6]=0, r[7] provider, r[8] host, r[9] login + outgoing body)
Read only: the graph db and the ENabizV3 source files (no network, nothing written)."""
import json, os, re, subprocess
from collections import defaultdict, deque

from core.config import load_screens

EN_REPOS = ('ENabizV3', 'ENabizFrontend')
SQL_RE = re.compile(r'(?i)\b(FROM|JOIN|UPDATE|INTO|DELETE\s+FROM)\s+((?:\{0\}|[A-Za-z_]\w*)\s*\.\s*)?([A-Za-z_][\w$#]*)(@[\w.]+)?')
SQL_WORDS = frozenset('SELECT WHERE SET VALUES DUAL TABLE AND OR ON AS SKIP FIRST NEXT ROWS ONLY WEEKLY DAILY'.split())
PROC_SCHEMA = {'PCK_DEPOPLUS_': 'DEPOPLUS'}      # packages of other schemas called without a schema prefix

def http_key(verb, ctrl, tpl):
    segs = ['api', ctrl.lower()] + [s for s in tpl.strip('/').split('/') if s]
    return f'HTTP {verb.upper()} /' + '/'.join('{}' if '{' in s or s.startswith(':') else s.lower() for s in segs)

def rows(db, ctx):
    base = ctx['meta'](db, 'base')
    fp = {i: os.path.relpath(os.path.join(r, p), base).replace('\\', '/') for i, r, p in db.execute('SELECT id, repo, path FROM files')}
    en_fids = {i for i, f in fp.items() if f.split('/')[0] in EN_REPOS}
    if not en_fids: return []
    kind = {i: (k, n, f, l) for i, k, n, f, l in db.execute('SELECT id, kind, name, file, line FROM nodes')}
    out, up, down = [], defaultdict(list), defaultdict(list)
    for s, d, t in db.execute('SELECT src, dst, type FROM edges'): up[d].append((s, t)); down[s].append((d, t))
    en_node = lambda i: (kind[i][2] or '').split('/')[0] in EN_REPOS or kind[i][0] in ('ng', 'ngsvc')
    short = lambda n: re.sub(r'^ENabiz(?:Web)?(?:\.\w+)?:', '', n)
    # Angular components behind an API action (api <- ngsvc <- ... <- ng), titles from the screens.json preset
    titles = next((p.get('titles') or {} for p in load_screens().values()
                   if isinstance(p, dict) and p.get('app') == 'angular'), {})
    def comps(api):
        seen, q, cs = {api}, deque([api]), set()
        while q and len(seen) < 300:
            for s, t in up[q.popleft()]:
                if s in seen or t not in ('ajax', 'calls'): continue
                seen.add(s)
                if kind[s][0] == 'ng': cs.add(titles.get(kind[s][1], kind[s][1]))
                elif kind[s][0] == 'ngsvc': q.append(s)
        return sorted(cs)
    def apis_of(dal):      # repository method -> API actions (through Application / other repositories)
        seen, q, a = {dal}, deque([dal]), set()
        while q and len(seen) < 300:
            for s, t in up[q.popleft()]:
                if s in seen or t != 'calls': continue
                seen.add(s)
                if kind[s][0] == 'api': a.add(s)
                elif kind[s][0] in ('util', 'dal', 'cs'): q.append(s)
        return a
    def entry_chips(nodes):     # where a code point is reached from (at most 5 chips): Angular screens, Hangfire jobs, API actions
        seen, q, ng, jobs, api = set(nodes), deque(nodes), set(), set(), set()
        while q and len(seen) < 500:
            x = q.popleft()
            k, n = kind[x][0], short(kind[x][1])
            if k == 'ng': ng.add(titles.get(kind[x][1], kind[x][1])); continue
            if k == 'api': api.add(n)
            elif re.search(r'Job$', n.split('.')[0]): jobs.add(n.split('.')[0])
            for s, t in up[x]:
                if s not in seen and t in ('calls', 'ajax'): seen.add(s); q.append(s)
        det = []
        for lab, xs in (('ekran', ng), ('job', jobs), ('API', api)):
            xs = sorted(xs)
            det += [f'{lab}: {x}' for x in xs[:2]] + ([f'+{len(xs) - 2} {lab}'] if len(xs) > 2 else [])
        return det[:5]
    # datasets: endpoint (API controller) -> "103 Muayene Bilgisi"; DatasetType -> table (Constant.DatasetTable)
    ds_ep, ds_tab = {}, {}
    enum = {a: b for a, b in db.execute("SELECT a, b FROM refs WHERE rtype='ngenum'")}
    num2name = {v: k for k, v in enum.items()}
    dstab = dict(db.execute("SELECT name, extra FROM defs WHERE kind='dstable'"))
    for num, ep, info in db.execute("SELECT a, b, c FROM refs WHERE rtype='ngds'"):
        t = json.loads(info).get('title') or num
        lab = t if t.startswith(num) else f'{num} {t}'
        if ep: ds_ep.setdefault(ep.lower(), lab)
        if dstab.get(num2name.get(num, '')): ds_tab[dstab[num2name[num]]] = lab
    tab_short = lambda n: n.split('.')[-1]
    api_ds = lambda ctrl: ds_ep.get(ctrl.lower())
    # --- 1. HTTP: API actions no Angular service calls (their callers are outside the app: CM, jobs, other systems)
    called = {d for d, in db.execute("SELECT DISTINCT e.dst FROM edges e JOIN nodes n ON n.id=e.src WHERE e.type='ajax' AND n.kind='ngsvc'")}
    anon, api_id = set(), {n: i for i, (k, n, f, l) in kind.items() if k == 'api'}
    for fid, cls, name, line, extra in db.execute("SELECT fid, cls, name, line, extra FROM defs WHERE kind='api' AND extra != ''"):
        if fid not in en_fids: continue
        try: ls = ctx['read_text'](os.path.join(base, fp[fid])).splitlines()
        except OSError: ls = []
        j, attrs = line - 2, []      # the attribute block right above the action ([AllowAnonymous] [HttpPost(..)])
        while 0 <= j < len(ls) and ls[j].strip().startswith('['): attrs.append(ls[j]); j -= 1
        if any('AllowAnonymous' in a for a in attrs): anon.add((cls, name))
    for fid, cls, name, line, extra in db.execute("SELECT fid, cls, name, line, extra FROM defs WHERE kind='api' AND extra != ''"):
        if fid not in en_fids: continue
        nid = api_id.get(f'ENabizWeb:{cls}.{name}')
        if nid is None: continue
        verb, _, tpl = extra.partition(' ')
        ctrl = cls[:-10]
        # chips (at most 5, the entry points first): the Angular screens calling it, the dataset and its own table (the shared base
        # service reaches every table; the own one is what this call is about), the ministry send (from the action name), AllowAnonymous
        cs = comps(nid) if nid in called else []
        det = [f'ekran: {c}' for c in cs[:2]] + ([f'+{len(cs) - 2} ekran'] if len(cs) > 2 else [])
        if api_ds(ctrl): det.append('paket ' + api_ds(ctrl))
        t = dstab.get(ctrl)
        if t: det.append(f'tablo {t}')
        if re.search(r'(?i)send|delete', name): det.append('Bakanlığa iletir (SYS)')
        if (cls, name) in anon: det.append('AllowAnonymous')
        path = '/api/' + ctrl.lower() + ''.join('/' + (s if '{' in s else s.lower()) for s in tpl.strip('/').split('/') if s)
        out.append([http_key(verb, ctrl, tpl), 'API aksiyonu (Angular da çağırıyor)' if nid in called else 'API aksiyonu (Angular çağırmıyor)', f'{cls}.{name}',
                    f'{fp[fid]}:{line}', 'S', det[:5], 0, f'{verb.upper()} {path}'])     # r[7]: the path with its value names
    # --- 2. URL: front-end routes CM opens (the auto-login routes: token from ?username&facilityCode, Auth/GenerateToken)
    rmod, mods, byfile = {}, {}, defaultdict(list)
    for fid, rt, a, b, c, ln in db.execute("SELECT fid, rtype, a, b, c, line FROM refs WHERE rtype IN ('ngrmod','ngmod','ngroute')"):
        if fid not in en_fids: continue
        if rt == 'ngrmod': rmod[a] = (fid, b == 'root')
        elif rt == 'ngmod': mods[a] = b
        else: byfile[fid].append((a, b, json.loads(c), ln))
    def walk(fid, prefix, guards, d=0):
        for path, comp, info, ln in byfile.get(fid, ()):
            full = '/'.join(x for x in (prefix, path) if x)
            g = guards + info['guard']
            if info['lazy'] and d < 6 and mods.get(info['lazy']) in rmod: walk(rmod[mods[info['lazy']]][0], full, g, d + 1)
            if comp and not info['lazy'] and 'CreateTokenGuard' in g and path:
                out.append(['URL /' + '/'.join('{}' if s.startswith(':') else s.lower() for s in full.split('/') if s), 'Angular rotası', titles.get(comp, comp),
                            f'{fp[fid]}:{ln}', 'S', [f'ekran: {titles.get(comp, comp)}', 'CreateTokenGuard (?username&facilityCode)']])
    for fid, root in rmod.values():
        if root: walk(fid, '', [])
    # --- 3. TABLE: EF entities -> tables the repository methods read / write (CM schema tables keep their schema in the key)
    tschema = dict(db.execute("SELECT name, proj FROM defs WHERE kind='table'"))
    pc = {n: x for n, x in db.execute("SELECT name, extra FROM defs WHERE kind='pconst' AND cls='Constant'")}
    efloc, efent = {}, defaultdict(set)
    for fid, ent, t, ln, sch in db.execute("SELECT fid, cls, name, line, extra FROM defs WHERE kind='eftable'"):
        raw = dstab.get(t[1:], '') if t.startswith('@') else t
        s = pc.get(sch, sch) if sch else pc.get('Scheme', 'ENABIZ')
        full = f'{s}.{raw}'
        efloc.setdefault(full, f'{fp[fid]}:{ln}'); efent[full].add(ent)
    def tkey(node_name):
        return node_name if '.' in node_name else f'{tschema.get(node_name, "KLINIK")}.{node_name}'
    tabs = defaultdict(lambda: {'W': set(), 'R': set()})
    for i, (k, n, f, l) in kind.items():
        if k != 'table': continue
        for s, t in up[i]:
            if t in ('reads', 'writes') and kind[s][0] == 'dal' and en_node(s): tabs[tkey(n)]['W' if t == 'writes' else 'R'].add(s)
    for full in efloc:
        tabs[full]      # mapped entities nobody reaches directly (read by the generic base repositories)
    def table_rows(full, mode, dals, extra_det=(), where=None):
        apis = set().union(*[apis_of(d) for d in dals]) if dals else set()
        cs = sorted(set().union(*[set(comps(a)) for a in apis])) if apis else []
        # chips (at most 5): the screens behind it first, then the dataset, the main repository method, how many API actions
        det = [f'ekran: {c}' for c in cs[:2]] + ([f'+{len(cs) - 2} ekran'] if len(cs) > 2 else [])
        if full.split('.')[-1] in ds_tab: det.append('paket ' + ds_tab[full.split('.')[-1]])
        reps = sorted({short(kind[d][1]) for d in dals}, key=lambda x: ('Dataset' in x, x))
        if reps: det.append(f'{"yazan" if mode == "W" else "okuyan"}: {reps[0]}' + (f' +{len(reps) - 1}' if len(reps) > 1 else ''))
        if apis: det.append(f'{len(apis)} API')
        det += list(extra_det)
        out.append([f'TABLE {full}', 'tablo (EF)' if full in efloc else 'tablo (SQL)', ', '.join(sorted(efent.get(full, ()))) or full.split('.')[-1],
                    where or efloc.get(full, ''), mode, det[:5]])
    for full in sorted(tabs):
        w, r = tabs[full]['W'], tabs[full]['R']
        if w: table_rows(full, 'W', w)
        if r or not w: table_rows(full, 'R', r, () if r else ('generic taban okur',))
    # hand-written SQL in ENabizV3 (OracleCommand / ExecuteSqlCommand / FromSql texts): tables the EF model does not show
    seen_sql = set()
    for fid in sorted(en_fids):
        f = fp[fid]
        if not f.startswith('ENabizV3/ENabizWeb.Database/') or not f.endswith('.cs'): continue
        meths = sorted((l, kind[i][1]) for i, (k, n, ff, l) in kind.items() if ff == f and k == 'dal' and l)
        try: text = ctx['read_text'](os.path.join(base, f))
        except OSError: continue
        for m in re.finditer(r'@?\$?"((?:[^"]|"")*)"', text):
            s = m.group(1)
            if not re.search(r'(?i)\b(SELECT|UPDATE|DELETE|INSERT)\b', s) or re.search(r'(?i)\bBEGIN\b', s): continue
            ln = text.count('\n', 0, m.start()) + 1
            for t in SQL_RE.finditer(s):
                if t.group(3).upper() in SQL_WORDS: continue
                sch = (t.group(2) or '').replace(' ', '').rstrip('.')
                sch = 'ENABIZ' if not sch or sch == '{0}' else sch.upper()
                sch = 'KLINIK' if sch == 'EHR' else sch       # "ehr." in E-Nabız SQL is the KLINIK schema (V_BEKLEYEN_REQUESTS)
                full = f'{sch}.{t.group(3).upper()}'
                mode = 'R' if t.group(1).upper() in ('FROM', 'JOIN') else 'W'
                if (full, mode) in seen_sql or full in tabs and (tabs[full][mode] or mode == 'R' and full in efloc): continue     # the EF row already says it
                seen_sql.add((full, mode))
                owner = short(max((m for m in meths if m[0] <= ln), default=(0, ''))[1])      # the method the SQL text is in
                out.append([f'TABLE {full}', 'tablo (SQL)', full.split('.')[-1], f'{f}:{ln}', mode,
                            [x for x in ('elle yazılmış SQL' + (f' ({owner})' if owner else ''), f'DB link {t.group(4)[1:]}' if t.group(4) else '') if x]])
    # --- 4. PROC: procedures E-Nabız calls ("BEGIN X(..)"); KLN_DB packages keep their schema (KLINIK.PKG_EHR_E_NABIZ_PREPARE)
    pschema = {n: s for s, n in db.execute("SELECT proj, name FROM defs WHERE kind='proc'")}
    for i, (k, n, f, l) in kind.items():
        if k != 'proc': continue
        callers = [s for s, t in up[i] if t == 'proc' and en_node(s)]
        if not callers: continue
        name = n.replace(' (not in DB repo)', '')
        sch = next((v for k_, v in PROC_SCHEMA.items() if name.startswith(k_)), 'ENABIZ')
        full = f'{pschema[name]}.{name}' if name in pschema else (name if name.count('.') >= 2 or name.startswith(('ENABIZ.', 'DEPOPLUS.')) else f'{sch}.{name}')
        det = entry_chips(callers) or [f'çağıran: {short(kind[callers[0]][1])}']
        c0 = callers[0]
        out.append([f'PROC {full}', 'prosedür çağrısı', name, f'{kind[c0][2]}:{kind[c0][3]}', 'C', det[:5]])
    out += services(db, ctx, base, fp, kind, entry_chips)
    out += jobs(ctx, base)
    return out

# ---------- scheduled work (map tab "Zamanlanmış işler", key 'JOB '): Hangfire RecurringJob registrations in ENabizWeb/Extensions.cs AddJobs
# and the BackgroundService workers; how often and on/off are read from the code, what each does is JOBDESC (read from the job classes, 2026-10-30).
# UAT has no Oracle scheduler job for ENABIZ (dba_scheduler_jobs / dba_jobs, 2026-10-30).
# Row: [key, part, class.method, file:line, 'C', [], 0, how often, what it reaches, what it does, 'çalışıyor' | 'kapalı']
SYS = 'Sağlık-Net e-Nabız SYS (SOAP)'
WIT = 'Witness servisi (DHG içi, SOAP)'
WIT_P = 'V_WITNESS_PATIENT_INFO_{} view\'ındaki hastaların tamamını her turda Witness\'a gönderir (AddOrUpdatePatient, eşi varsa CreatePartnership); gönderildi işareti tutulmaz.'
WIT_A = 'CM DB\'de PM.T_APP\'ten şube {}\'nin önümüzdeki 14 gündeki SPECIALTY_ID=19 randevulu hastalarını alıp V_HASTA_FAMILY_BILGI ile Witness\'a gönderir (eşi varsa CreatePartnership).'
JOBDESC = {     # class or class.method -> (what it reaches, what it does)
    'DailyTransmissionJob.ExecuteAsync': (f'{SYS}, paket 101 + AutoSend paketleri',
        'Şube için dünün iş kaydını E_NABIZ_GUNLUK_TRANSMISSION\'e açar, ENABIZ.PREPARE_101 ile 101\'i hazırlar; o gün geliş/çıkışı olan hasta kayıtlarını 101 ve hastanın AutoSend paketleriyle (102, 103, 105, 201, 244 …) SYS\'e gönderir.'),
    'DailyTransmissionJob.Send103Async': (f'{SYS}, paket 101 + AutoSend paketleri',
        'ENABIZ.PRESCRIPTION_UPD_LAST\'daki hasta kayıtlarını 50 paralel SYS\'e gönderir; adı 103 olsa da 101 ve hastanın tüm AutoSend paketleri gider.'),
    'ReSendUnSentJob': (f'{SYS}, paket 101 + AutoSend paketleri',
        'E_NABIZ_RE_GONDER\'deki IS_SEND=0 kayıtlar için şube DB\'sinde PKG_EHR_E_NABIZ_PREPARE.PREPARE_101 ile 101\'i yeniden hazırlar, SYS\'e gönderir, başarılıysa IS_SEND=1 yapar (son 5 günün patoloji raporlarını atlar).'),
    'ResendingErrorJob': (f'{SYS}, paket 101 + AutoSend paketleri',
        '01.10.2020\'den düne kadar UnSent/Update durumunda ya da hatası E_NABIZ_HATA_LISTE_RE_GONDER\'deki bir mesajı içeren hasta kayıtlarını SYS\'e yeniden gönderir.'),
    'SendEndOfDayJob': (f'{SYS}, paket 407 (gün sonu)',
        'Her şube ve muayenehane hekimi için dün gönderilmiş 101/102 tarihlerini E_NABIZ_TRANSMISSION\'den bulur; PREPARE_407_MUAYANEHANE (hekimde PREPARE_407_FOR_MUAYANEHANE) ile E_NABIZ_DAY_SONU_407\'yi hazırlayıp 407\'yi gönderir. Gönderim sonucu kontrol edilmez.'),
    'SendBedInfoJob': (f'{SYS}, paket 901 · E_NABIZ_BED_INFORMATION_901',
        'Her şube için ENABIZ.PREPARE_901 ile yatak bilgisini hazırlar; klinik, yatak tipi ve yoğun bakım seviyesi başına en son kaydı tek 901 paketiyle SYS\'e gönderir.'),
    'SendCovidJob': (f'{SYS}, paket 244 (+101) · E_NABIZ_COVID_MONITORING_244',
        'Her şube için ENABIZ.PREPARE_244 ile Covid özellikli izlemi hazırlar; dünden beri eklenen, gönderilecek durumdaki (E70 hatası olmayan) kayıtları gerekirse önce 101 ile SYS\'e gönderir.'),
    'SendIncidentDisastersJob': (f'{SYS}, paket 261 (+101, AutoSend) · E_NABIZ_OLAY_AFET_261',
        'Her şube için PREPARE_261\'i çalıştırır, son 5 günde E_NABIZ_OLAY_AFET_261\'e eklenmiş gönderilecek kayıtların hastalarını SYS\'e gönderir. Adı 263 olsa da paket 261; hastanın diğer AutoSend paketleri de gider.'),
    'UpdateIncidentDisastersJob.ExecuteAsync': ('SKRS REST → ENABIZ.S_OLAY_AFETLER',
        'Şubenin kimliğiyle SKRS\'ten bugünden başlayan olay/afet listesini sayfa sayfa çekip S_OLAY_AFETLER\'e ekler ya da günceller.'),
    'UpdateIncidentDisastersJob.Prepare261ForFacility': ('Şube SAHA DB\'si: PKG_EHR_E_NABIZ_PREPARE.PREPARE_261 / PREPARE_261_FOR_SUBE',
        'ENABIZ.GETIR_CONNECTION_STRING ile şubenin SAHA DB\'sine bağlanır; CP 2.0 şubesiyse PREPARE_261, her durumda PREPARE_261_FOR_SUBE\'yi çalıştırır. SYS\'e gönderim yok.'),
    'SendResidentStaffsJob': (f'{SYS}, paket 260 · E_NABIZ_NOBETCI_PERSONNEL_260',
        'Her şube için E_NABIZ_NOBETCI_PERSONNEL_260\'taki UnSent/Update/Error kayıtları tek 260 paketiyle SYS\'e gönderir, sonucu kayıtlara ve E_NABIZ_TRANSMISSION\'e yazar.'),
    'SendVaccinesJob': ('ATS (SOAP) + ' + SYS + ', paket 207 · E_NABIZ_VACCINE_207_ATS',
        'E_NABIZ_VACCINE_207_ATS\'deki aktif UnSent/Update aşıları 1 sn arayla işler: E_NABIZ_ATS_UYGULAMA\'da başarılı kayıt yoksa ATS\'ye uygulama bildirir, sonra gerekirse 101\'i ve 207\'yi SYS\'e gönderir.'),
    'SendDepoplusVaccinesJob': ('ATS kullanılabilirlik sorgusu + ' + SYS + ', paket 101 · E_NABIZ_VACCINE_207_ATS',
        'V_DEPOPLUS_VACCINE\'deki DepoPlus aşılarının karekodunu çözer, gerekirse PREPARE_101 ile hasta kaydını hazırlar, ATS\'ye sorar, 101\'i gönderir ve aşıyı E_NABIZ_VACCINE_207_ATS\'ye yazar. 207\'yi bu job değil 207 - AŞI GÖNDERİMİ gönderir.'),
    'Clean201PathologyReports': (f'{SYS}, paket 201 · E_NABIZ_PATHOLOGY_201_REPORT',
        '"20mb" hatası alan patoloji kayıtlarının E_NABIZ_PATHOLOGY_201_REPORT eklerini siler, kaydı UnSent\'e çeker ve 201\'i eksiz yeniden gönderir.'),
    'Send276ICEvaluationGeneralJob': (f'{SYS}, paket 276 (+101, 102, 502, 277)',
        'E_NABIZ_INTENSIVE_CARE_GENEL_276\'da son 1 günün UnSent/Update kayıtlarının gelişleri için 101\'i hazırlar, sonra 276, 102, 502 ve 277\'yi sırayla gönderir.'),
    'Send277ICEvaluationMonitorScoreJob': (f'{SYS}, paket 277 (+276, 102)',
        'E_NABIZ_YB_MONITORING_SCORE_277\'de son 2 günün UnSent/Update/Error kayıtlarının gelişleri için 276, 102 ve 277\'yi gönderir; yoğun bakım tipine ve yaşa göre bazı skorları boşaltır.'),
    'Send278ICMeasurementInfoJob': (f'{SYS}, paket 278 · E_NABIZ_INTENSIVE_CARE_DEVICE_278',
        'E_NABIZ_INTENSIVE_CARE_DEVICE_278\'de son 1 günün UnSent cihaz ölçümlerini geliş başına parçalara bölerek 278 paketiyle gönderir.'),
    'SkrsUpdateForBakanlikIlac': ('SKRS REST → ENABIZ.T_BAKANLIK_DRUG_LISTING',
        'T_BAKANLIK_DRUG_LISTING\'ni boşaltıp SKRS\'ten Bakanlık ilaç listesini sayfa sayfa çekerek yeniden doldurur. Silme SKRS çağrısından önce yapıldığından servis hata verirse tablo boş kalır.'),
    'SkrsUpdateForCmAdminMinistryDrugTemp': ('SKRS REST → KLINIK_ADM.T_BAKANLIK_DRUG_LISTING_GECICI',
        'SKRS\'ten Bakanlık ilaç listesini çekip KLINIK_ADM.T_BAKANLIK_DRUG_LISTING_GECICI\'e barkoda göre ekler ya da günceller; silmez.'),
    'SkrsUpdateForCmAdminRationalTestRequest': ('SKRS REST → KLINIK_ADM.AKILCI_TETKIK_REQUEST',
        'SKRS\'ten Akılcı Test İstem listesini çekip KLINIK_ADM.AKILCI_TETKIK_REQUEST\'e SUT koduna göre ekler, günceller; pasifleri ve SKRS\'te artık olmayanları siler.'),
    'SkrsUpdateForCmAdminRationalTestRequestReason': ('SKRS REST → KLINIK_ADM.AKILCI_TETKIK_REQUEST_REASON',
        'SKRS\'ten Akılcı Test İstem gerekçelerini çekip KLINIK_ADM.AKILCI_TETKIK_REQUEST_REASON\'a ekler ya da günceller; silmez.'),
    'PatientSenderWorker': (f'{SYS} · kuyruk ENABIZ.E_NABIZ_GONDERILECEKLER',
        'E_NABIZ_GONDERILECEKLER kuyruğundan son 1 günün bekleyen en çok 100 kaydını kilitleyip paketine göre (101 ya da ilgili paket) SYS\'e gönderir, sonucu kuyruğa yazar. Hata ve durmada MIRTH.T_EMAIL\'e uyarı maili ekler.'),
}
for _k, _n in (('Brs', 'BRS'), ('Ats', 'ATS'), ('Esk', 'ESK'), ('Kys', 'KYS'), ('Koz', 'KOZ')):
    JOBDESC[f'Send{_k}PatientToWitnessJob'] = (f'{WIT} · {_n}', WIT_P.format(_n))
for _k, _n, _f in (('Brs', 'BRS', 40), ('Ats', 'ATS', 48), ('Esk', 'ESK', 26), ('Kys', 'KYS', 25), ('Koz', 'KOZ', 30)):
    JOBDESC[f'Send{_k}AppointmentPatientToWitnessJob'] = (f'{WIT} · {_n}', WIT_A.format(_f))
# what the job is for (one short sentence after the technical one: "Ne işe yarar:", "Ne işe yarardı:" when it is off)
PURPOSE = {
    'DailyTransmissionJob.ExecuteAsync': 'şubenin günlük hasta kayıtları ve muayene, tanı, reçete gibi verileri, kimse elle göndermeden Bakanlığa bildirilir; hastalar bunları e-Nabız\'da görür.',
    'DailyTransmissionJob.Send103Async': 'reçetesi güncellenen hastaların bilgisi gün sonunu beklemeden saatlik olarak Bakanlığa gider.',
    'ReSendUnSentJob': 'sonuçları sonradan çıkan hastaların kayıtları yeniden hazırlanıp e-Nabız\'a eksiksiz giderdi.',
    'ResendingErrorJob': 'gönderilemeyen ya da hata alan kayıtlar elle uğraşmadan yeniden denenirdi.',
    'SendEndOfDayJob': 'Bakanlığa günün kapandığı (407 gün sonu) bildirilir; o günün gönderimleri tamamlanmış sayılır.',
    'SendBedInfoJob': 'Bakanlık hastanenin boş ve dolu yatak, yoğun bakım kapasitesini neredeyse anlık görür.',
    'SendCovidJob': 'Covid özellikli izlem bildirimi Bakanlığa saatlik ve zamanında yapılır.',
    'SendIncidentDisastersJob': 'olay/afet kapsamında gelen hastalar Bakanlığa bildirilir.',
    'UpdateIncidentDisastersJob.ExecuteAsync': 'Bakanlığın ilan ettiği güncel olay/afet listesi sistemde hazır olur; hasta kaydında seçilebilir (olası).',
    'UpdateIncidentDisastersJob.Prepare261ForFacility': 'şubedeki olay/afet hastalarının bildirim verisi gönderimden önce hazır olur.',
    'SendResidentStaffsJob': 'Bakanlığa hastanenin nöbetçi personel bilgisi düzenli bildirilir.',
    'SendVaccinesJob': 'yapılan aşılar ATS\'ye ve e-Nabız\'a bildirilir; aşı Bakanlık kayıtlarına ve hastanın aşı geçmişine işlenir.',
    'SendDepoplusVaccinesJob': 'DepoPlus\'dan (eczane/depo) çıkan aşılar e-Nabız aşı gönderimine hazırlanır, elle kayıt girilmesi gerekmez.',
    'Clean201PathologyReports': '20 MB sınırına takılan patoloji sonuçları eksiz yeniden gönderilir; bildirim takılı kalmaz.',
    'Send276ICEvaluationGeneralJob': 'yoğun bakım hastalarının genel değerlendirme bildirimi Bakanlığa saatlik gider.',
    'Send277ICEvaluationMonitorScoreJob': 'yoğun bakım izlem ve skorlama (APACHE II vb.) bildirimi Bakanlığa günde iki kez yapılır.',
    'Send278ICMeasurementInfoJob': 'yoğun bakımda cihazlardan alınan ölçümler Bakanlığa yarım saatte bir bildirilir.',
    'SkrsUpdateForBakanlikIlac': 'E-Nabız\'daki Bakanlık ilaç listesi haftalık güncel kalır.',
    'SkrsUpdateForCmAdminMinistryDrugTemp': 'CM\'deki Bakanlık ilaç listesi (barkod, ATC, aktiflik) güncel kalır; hekim güncel ilaçları seçer (olası).',
    'SkrsUpdateForCmAdminRationalTestRequest': 'CM\'deki Akılcı Test İstem listesi Bakanlığın güncel listesiyle aynı kalır.',
    'SkrsUpdateForCmAdminRationalTestRequestReason': 'hekimin test isterken seçtiği gerekçe listesi Bakanlığınkiyle aynı kalır.',
    'PatientSenderWorker': 'hastaya ait veriler kayıt anında kuyruğa düşer ve gün sonunu beklemeden saniyeler içinde e-Nabız\'a gider.',
}
for _k, _n in (('Brs', 'BRS'), ('Ats', 'ATS'), ('Esk', 'ESK'), ('Kys', 'KYS'), ('Koz', 'KOZ')):
    PURPOSE[f'Send{_k}PatientToWitnessJob'] = f'{_n} şubesindeki hastalar (ve eşleri) Witness sisteminde güncel kalır (olası: tüp bebek laboratuvarında hasta ve örnek eşleştirmesi).'
    PURPOSE[f'Send{_k}AppointmentPatientToWitnessJob'] = f'{_n} şubesinde randevusu olan hastalar gelmeden Witness\'ta hazır olur (olası: tüp bebek, branş 19).'
DAYS = {'0': 'pazar', '1': 'pazartesi', '2': 'salı', '3': 'çarşamba', '4': 'perşembe', '5': 'cuma', '6': 'cumartesi', '7': 'pazar',
        'SUN': 'pazar', 'MON': 'pazartesi', 'TUE': 'salı', 'WED': 'çarşamba', 'THU': 'perşembe', 'FRI': 'cuma', 'SAT': 'cumartesi'}

def cron_text(c):
    """a Hangfire cron (5 fields) or Cron.X(..) call -> '10 dakikada bir', 'her gün 23:00'."""
    m = re.match(r'Cron\.(\w+)\(([^)]*)\)', c)
    if m:
        a = [int(x) for x in re.findall(r'\d+', m.group(2))]
        f = {'Daily': lambda h=0, mi=0: f'her gün {h:02}:{mi:02}', 'Hourly': lambda mi=0: f'saatte bir (:{mi:02})', 'Minutely': lambda: 'dakikada bir',
             'MinuteInterval': lambda n: f'{n} dakikada bir', 'HourInterval': lambda n: f'{n} saatte bir'}.get(m.group(1))
        return f(*a) if f else c
    p = c.split()
    if len(p) != 5 or p[2:4] != ['*', '*']: return c
    mi, h, dw = p[0], p[1], p[4]
    if h == '*' and dw == '*':
        if mi.startswith('*/'): return 'dakikada bir' if mi == '*/1' else f'{mi[2:]} dakikada bir'
        if mi.isdigit(): return f'saatte bir (:{int(mi):02})'
    if mi.isdigit() and h.startswith('*/') and dw == '*': return f'{h[2:]} saatte bir' + (f' (:{int(mi):02})' if mi != '0' else '')
    if mi.isdigit() and re.fullmatch(r'\d+(,\d+)*', h):
        at = ' ve '.join(f'{int(x):02}:{int(mi):02}' for x in h.split(','))
        if dw == '*': return f'her gün {at}'
        if dw.upper() in DAYS: return f'her {DAYS[dw.upper()]} {at}'
    return c

def closed_by(root, text, rel='ENabizWeb/Extensions.cs'):
    """the first local commit that added `text` (the commented / removing line): ' Kapatan: <kişi>, <tarih>, <hash> "<mesaj>".'"""
    try:
        r = subprocess.run(['git', '-C', root, 'log', '--reverse', '--date=short', '--format=%h|%ad|%an|%s', '-S', text, '--', rel],
                           capture_output=True, text=True, encoding='utf-8', timeout=20)
    except (OSError, subprocess.SubprocessError): return ''
    first = r.stdout.splitlines()[:1]
    if not first: return ''
    h, d, who, msg = first[0].split('|', 3)
    return f' Kapatan: {who}, {".".join(reversed(d.split("-")))}, commit {h} "{msg}".'

def jobs(ctx, base):
    root = os.path.join(base, 'ENabizV3')
    rd = lambda rel: ctx['read_text'](os.path.join(root, rel)) if os.path.exists(os.path.join(root, rel)) else ''
    ext, startup, cfg = rd('ENabizWeb/Extensions.cs'), rd('ENabizWeb/Startup.cs'), rd('ENabizWeb/AppSettings.json')
    live = lambda pat, text: any(re.search(pat, l) and not l.strip().startswith('//') for l in text.splitlines())
    on = live(r'\.AddJobs\(', startup) and live(r'UseHangfireSchulder\(', startup)
    out = []
    def row(name, cls, meth, ln, every, status, why='', rel='ENabizWeb/Extensions.cs'):
        tgt, desc = JOBDESC.get(f'{cls}.{meth}') or JOBDESC.get(cls, ('?', ''))
        p = PURPOSE.get(f'{cls}.{meth}') or PURPOSE.get(cls)
        if p: desc += f' Ne işe {"yarardı" if status == "kapalı" else "yarar"}: {p}'
        out.append([f'JOB {name}', 'ENabizWeb (Hangfire)' if 'Worker' not in cls else 'ENabizWeb (arka plan servisi)', f'{cls}.{meth}',
                    f'ENabizV3/{rel}:{ln}', 'C', [], 0, every, tgt, desc + (f' {why}' if why else ''), status])
    # facilities: one registration per facility in transmissionSettings.facilities, skipping "facility != N"
    fac = re.search(r'"facilities"\s*:\s*\[([^\]]*)\]', cfg)
    fac = re.findall(r'\d+', fac.group(1)) if fac else []
    skip = re.findall(r'facility\s*!=\s*(\d+)', ext)
    nfac = len([f for f in fac if f not in skip])
    d0 = re.search(r'new DateTime\(\d+,\s*\d+,\s*\d+,\s*(\d+),\s*(\d+)', ext)
    step = re.search(r'date\s*=\s*date\.AddMinutes\((\d+)\)', ext)
    pcron = re.search(r'var cron\s*=\s*"([^"]*)"', ext)
    a = ext.find('void AddJobs')
    regs = list(re.finditer(r'(?m)^[ \t]*(//[ \t]*)?RecurringJob\.(AddOrUpdate<(\w+)>|RemoveIfExists)\(\s*(?:string\.Format\(\s*)?"([^"]+)"', ext[a:] if a >= 0 else ''))
    names = {m.group(4) for m in regs if not m.group(1)}
    for m in regs:
        if m.group(1) and m.group(4) in names: continue      # a commented old line of a live registration
        ln = ext.count('\n', 0, a + m.start()) + 1
        name, cls, off = m.group(4).replace('{0}', '<şube>'), m.group(3), m.group(1) is not None
        if not cls:
            out.append([f'JOB {name}', 'ENabizWeb (Hangfire)', 'RecurringJob.RemoveIfExists', f'ENabizV3/ENabizWeb/Extensions.cs:{ln}', 'C', [], 0, '—', '—',
                        'Eski kayıt; her açılışta Hangfire\'dan silinir (RemoveIfExists). Yerine şube bazlı WITNESS SERVICE ... HASTA GONDERIMI job\'ları kuruldu.'
                        ' Ne işe yarardı: hastaları tek job\'la Witness sistemine gönderirdi; bu iş artık şube başına ayrı job\'larla yapılıyor.'
                        + closed_by(root, f'RemoveIfExists("{m.group(4)}")'), 'kapalı'])
            continue
        rest = ext[a + m.end():a + m.end() + 600]
        meth = re.search(r's\s*=>\s*s\.(\w+)\(', rest)
        c = re.search(r'Cron\.\w+\([^)]*\)|"([0-9*/,\- A-Za-z]{5,})"|\+\s*cron\b', rest)
        every = '?'
        if c and c.group(0).startswith('+') and pcron:
            mins = sorted({(int(d0.group(2)) + int(step.group(1)) * k) % 60 for k in range(4)}) if d0 and step else []
            every = cron_text('0' + pcron.group(1)).split(' (')[0] + (' (şubeye göre :' + ', :'.join(f'{x:02}' for x in mins) + ')' if mins else '')
        elif c: every = cron_text(c.group(1) or c.group(0))
        if '<şube>' in name: name += f' ({nfac} şube)' if nfac else ''
        if off: row(name, cls, meth.group(1) if meth else '?', ln, every, 'kapalı',
                    'Kapalı: kaydı Extensions.cs\'te yorum satırında.' + closed_by(root, f'//RecurringJob.AddOrUpdate<{cls}>'))
        else: row(name, cls, meth.group(1) if meth else '?', ln, every, 'çalışıyor' if on else 'kapalı', '' if on else 'Kapalı: Startup AddJobs çağırmıyor.')
    # BackgroundService workers
    for dp, dn, fn in os.walk(os.path.join(root, 'ENabizWeb')):
        dn.sort(); fn.sort()   # same order on Windows and Linux
        if SVC_SKIP.search(dp + os.sep): dn[:] = []; continue
        for f in fn:
            if not f.endswith('.cs'): continue
            rel = os.path.relpath(os.path.join(dp, f), root).replace('\\', '/')
            t = rd(rel)
            w = re.search(r'class (\w+)\s*:\s*BackgroundService', t)
            if not w: continue
            ln = t.count('\n', 0, t.find('protected override async Task ExecuteAsync')) + 1
            loop = re.search(r'Task\.Delay\(TimeSpan\.From(Seconds|Minutes)\((\d+)\)', t)
            idle = re.search(r'Task\.Delay\((\d+),', t)
            every = (f'{loop.group(2)} {"saniyede" if loop.group(1) == "Seconds" else "dakikada"} bir' if loop else '?') + \
                    (f' (bekleyen yoksa {int(idle.group(1)) // 1000} sn bekler)' if idle else '')
            reg = live(rf'AddHostedService<{w.group(1)}>', startup)
            row(w.group(1), w.group(1), 'ExecuteAsync', ln, every, 'çalışıyor' if reg else 'kapalı',
                '' if reg else 'Kapalı: Startup AddHostedService ile kaydetmiyor.', rel)
    # on demand: BackgroundJob.Enqueue from an API action
    for dp, dn, fn in os.walk(os.path.join(root, 'ENabizWeb.Application')):
        dn.sort(); fn.sort()   # same order on Windows and Linux
        if SVC_SKIP.search(dp + os.sep): dn[:] = []; continue
        for f in fn:
            if not f.endswith('.cs'): continue
            rel = os.path.relpath(os.path.join(dp, f), root).replace('\\', '/')
            t = rd(rel)
            for m in re.finditer(r'BackgroundJob\.Enqueue<(\w+)>\(\s*s\s*=>\s*s\.(\w+)', t):
                ln = t.count('\n', 0, m.start()) + 1
                row(f'{m.group(1)} (elle tetiklenen)', m.group(1), m.group(2), ln, 'istek üzerine (API)', 'çalışıyor',
                    f'Zamanlanmış değil: {f[:-3]} isteği gelince Hangfire kuyruğuna bir kez atılır.', rel)
    return out

# ---------- services outside DHG (the "Dış servis" group): the ministry's e-Nabız SYS web service, ATS, USS, e-Rapor, Reçetem, HSYS, SKRS, OGN
# names shared with domains/medical/cm/code/bridge.py EXTSVC meet CM on one row; DHG's own hosts (*.ornek.com, 10.x, localhost), libraries and docs do not count
EXTSVC = [('sagliknet.saglik.gov.tr', 'Sağlık Bakanlığı', 'Sağlık-Net (SOAP, SKRS)'),       # sys / systest.sagliknet: e-Nabız SYS veri gönderimi
          ('wsats.saglik.gov.tr', 'Sağlık Bakanlığı', 'ATS (Aşı Takip Sistemi)'),
          ('testwsats.saglik.gov.tr', 'Sağlık Bakanlığı', 'ATS (Aşı Takip Sistemi)'),
          ('ussservis.saglik.gov.tr', 'Sağlık Bakanlığı', 'USS (Ulusal Sağlık Sistemi)'),
          ('erapor.saglik.gov.tr', 'Sağlık Bakanlığı', 'e-Rapor'),
          ('recetem.enabiz.gov.tr', 'Sağlık Bakanlığı', 'Reçetem'),
          ('hsysservices.saglik.gov.tr', 'Sağlık Bakanlığı', 'HSYS (Halk Sağlığı Yönetim Sistemi)'),
          ('skrs.saglik.gov.tr', 'Sağlık Bakanlığı', 'SKRS (Sağlık Kodlama Referans Sunucusu, REST)'),
          ('ogn.saglik.gov.tr', 'Sağlık Bakanlığı', 'Bakanlık kimlik servisi (OGN token)'),
          ('enabiz.gov.tr', 'Sağlık Bakanlığı', 'e-Nabız portalı (bakanlık)'),
          ('sgk.gov.tr', 'SGK', 'Medula (diğer / test)')]
# r[9] of a service row: how E-Nabız logs in, what it sends and what comes back, read from the code (Infra/*Service, ElectronicReportApplicationService, the request / response models).
# Sections split on "Kimlik:", "Giden body:", "Gelen cevap:", "Dikkat:"; the body and the answer are short examples (JSON for REST, pretty-printed and valid; short XML for SOAP) kept line by line.
# Secret values (passwords, application / company codes) never go in: '***' and where they come from.
CRED = 'şube başına ENABIZ.SS_SO_SUBE_USERNAME_PASS tablosundan (USS_KULLANICI_ADI / USS_SIFRE)'

J = lambda o: json.dumps(o, ensure_ascii=False, indent=2)     # a JSON example, pretty-printed and valid
USS_HDR = {'KullaniciAdi': '<şube kullanıcı adı>', 'Sifre': '***', 'UygulamaKodu': '***'}

def svc(how, who, body, answer, warn=''):
    return f'{how} Kimlik: {who} Giden body:\n{body.strip()}\nGelen cevap:\n{answer.strip()}' + (f'\nDikkat: {warn}' if warn else '')

SVC_INFO = {
    'Sağlık-Net (SOAP, SKRS)': svc(
        'SOAP 1.1, ENabizService.RequestToEnabiz; adres AppSettings transmissionSettings → ENabizUrl (canlı / test), SOAPAction .../ISYSWS/SYSSendMessage. Zaman aşımı 10 sn.',
        f'SOAP başlığında WS-Security UsernameToken: kullanıcı adı ve düz metin şifre (PasswordText), {CRED}.', """
<soap:Envelope>
  <soap:Header>
    <wsse:Security>
      <wsse:UsernameToken>
        <wsse:Username>{şube kullanıcı adı}</wsse:Username>
        <wsse:Password>***</wsse:Password>
      </wsse:UsernameToken>
    </wsse:Security>
  </soap:Header>
  <soap:Body>
    <SYSSendMessage xmlns="https://sys.sagliknet.saglik.gov.tr/SYS/">
      <input>  <!-- SYSMessage XML'i metin olarak -->
        <SYSMessage>
          <messageGuid value="{her gönderimde yeni GUID}"/>
          <messageType value="{paket adı}" code="101" codeSystemGuid="..."/>
          <documentGenerationTime value="{şimdi}"/>
          <author>
            <healthcareProvider value="ATLAS SAĞLIK HİZMETLERİ VE TİCARET A.Ş." code="{şube kullanıcı adı}"/>
          </author>
          <firmaKodu value="***"/>
          <recordData>
            <PATIENT_FOLLOW_INFORMATION>
              <SYSTakipNo value="{SYS takip no}"/>
            </PATIENT_FOLLOW_INFORMATION>
            <!-- ... paketin alanları (Kolon anlamları sekmesi) -->
          </recordData>
        </SYSMessage>
      </input>
    </SYSSendMessage>
  </soap:Body>
</soap:Envelope>""", """
<SYSSendMessageResponse>
  <SYSSendMessageResult>  <!-- yine metin olarak SYSMessage -->
    <SYSMessage>
      <recordData>
        <KayitCevabi>
          <sonucKodu value="S0000"/>  <!-- S0000 başarılı; E8001 ya da cevapsızsa 3 kez yeniden dener -->
          <sonucMesaji value="{mesaj}"/>
          <SYSTakipNo value="{takip no}"/>  <!-- 101'de dönen takip no, sonraki paketlere yazılır -->
          <SGKBildirimKontrol value="{SGK kontrol}"/>
        </KayitCevabi>
      </recordData>
    </SYSMessage>
  </SYSSendMessageResult>
</SYSSendMessageResponse>""",
        'sunucu sertifikası doğrulanmıyor (ServerCertificateCustomValidationCallback hep true).'),
    'ATS (Aşı Takip Sistemi)': svc(
        'WCF SOAP (Connected Services ATSLive; ATSTest referansı da duruyor), AtsService.',
        f'her isteğin gövdesinde KullaniciBilgisi: KullaniciAdi ve Parola; Parola şifrenin kendisi değil CryptoHelper.Hash ile özeti. Değerler {CRED}.', """
<!-- 1) AsiKullanilabilirlikSorgusu: aşı bu hastaya yapılabilir mi -->
<AsiKullanilabilirlikSorgusu>
  <KullaniciBilgisi>
    <KullaniciAdi>{şube kullanıcı adı}</KullaniciAdi>
    <Parola>{şifre özeti, CryptoHelper.Hash}</Parola>
  </KullaniciBilgisi>
  <SorguBilgisi>
    <AsiKodu>{aşı kodu}</AsiKodu>
    <AsininSaglandigiKaynak>{kaynak tipi}</AsininSaglandigiKaynak>
    <DozBilgisi>{doz}</DozBilgisi>
    <KirilimBilgisi>{kırılım}</KirilimBilgisi>
    <UygulanacakKisiId>{hasta TCKN}</UygulanacakKisiId>
    <UygulanacakKisiTipi>{kişi tipi}</UygulanacakKisiTipi>
    <DogumTarihi>{doğum tarihi}</DogumTarihi>
    <HekimKimlikNo>{hekim TCKN}</HekimKimlikNo>
    <SaglikCalisani>{true / false}</SaglikCalisani>
    <GeziciHizmetMi>false</GeziciHizmetMi>
    <StokBarkod>{barkod}</StokBarkod>
    <StokPartiNo>{parti no}</StokPartiNo>
    <StokSeriNo>{seri no}</StokSeriNo>
    <SonKullanmaTarihi>{son kullanma tarihi}</SonKullanmaTarihi>
  </SorguBilgisi>
</AsiKullanilabilirlikSorgusu>

<!-- 2) AsiUygulama: sorgu uygunsa aşı yapıldı bildirimi -->
<AsiUygulama>
  <KullaniciBilgisi>
    <KullaniciAdi>{şube kullanıcı adı}</KullaniciAdi>
    <Parola>{şifre özeti}</Parola>
  </KullaniciBilgisi>
  <UygulamaSorguBilgisi>
    <SorguNumarasi>{1. adımda dönen sorgu no}</SorguNumarasi>
    <UygulamaZamani>{uygulama zamanı}</UygulamaZamani>
  </UygulamaSorguBilgisi>
</AsiUygulama>""", """
<!-- 1) AsiKullanilabilirlikSorgusu cevabı -->
<AsiKullanilabilirlikSorgusuResult>
  <SorguNumarasi>{sorgu no}</SorguNumarasi>
  <SorguKullanilabilirlikDurumu>{uygun / uygun değil / giriş hatası}</SorguKullanilabilirlikDurumu>
  <Bilgi>{açıklama}</Bilgi>
</AsiKullanilabilirlikSorgusuResult>

<!-- 2) AsiUygulama cevabı; "daha önceden uygulama kaydı oluşturulmuştur" da başarılı sayılır -->
<AsiUygulamaResult>
  <SorguNumarasi>{sorgu no}</SorguNumarasi>
  <UygulamaDurum>{başarılı / başarısız}</UygulamaDurum>
  <Bilgi>{açıklama}</Bilgi>
</AsiUygulamaResult>"""),
    'USS (Ulusal Sağlık Sistemi)': svc(
        'REST (RestSharp), UssService; taban adres https://ussservis.saglik.gov.tr/api, zaman aşımı 70 sn. Body yok, üç uç da GET; cevapların hepsi {durum, mesaj, sonuc} zarfında gelir, durum = 1 başarılı. '
        'GetHastaTemasDurumu boş sonuc dönerse "Temas riski yoktur." sayılır. USSServiceMonitor ayrıca kimliksiz GET ile servisin ayakta olduğuna bakar.',
        f'HTTP başlıkları KullaniciAdi, Sifre (düz metin) ve UygulamaKodu (kodda sabit), UssAuthenticator; kullanıcı ve şifre {CRED}.',
        'Başlıklar\n' + J(USS_HDR) + '\n\n'
        'GET kurum/GunSonuListeleme?healthcareProvider=<şube kullanıcı adı>&tanimKodu=<tanım kodu>&tarih=<yyyyMMdd>\n'
        'GET OzellikliIzlem/GetHastaTemasDurumu?TcKimlikNo=<hasta TCKN>&HekimKimlikNo=<hekim TCKN>\n'
        'GET asi/GetKisiyeAitAsiListesi?tcKimlikNo=<hasta TCKN>',
        'GunSonuListeleme\n' + J({'durum': 1, 'mesaj': '', 'sonuc': {'toplamKayit': 12, 'liste': [{'sysTakipNo': '<SYS takip no>', 'referansNo': '<referans no>'}]}}) + '\n\n'
        'GetHastaTemasDurumu\n' + J({'durum': 1, 'mesaj': '', 'sonuc': {'durum': '<temas durumu>', 'temasRiskiBaslamaZamani': '<tarih>', 'temasRiskiBitisZamani': '<tarih>'}}) + '\n\n'
        'GetKisiyeAitAsiListesi\n' + J({'durum': 1, 'mesaj': '', 'sonuc': {'hasta': {}, 'asiKisi': [{'asiAdi': '<aşı>', 'asiDurumu': '<durum>', 'yapilmaTarihi': '<tarih>',
                                                                                              'kurumAdi': '<kurum>', 'hekimAdSoyad': '<hekim>', 'sysTakipNo': '<SYS takip no>'}]}}),
        'hasta ve hekim TCKN adres satırında (query string) gidiyor.'),
    'SKRS (Sağlık Kodlama Referans Sunucusu, REST)': svc(
        'REST (RestSharp), SkrsService; taban adres https://skrs.saglik.gov.tr/api/SkrsService, zaman aşımı 20 sn. Body yok, GET. GetSkrsObject sayfa sayfa okunur (sonrakiSayfa 0 olana kadar); '
        'olay/afet listesinde ayrıca baslangicTarihi gider. Hasta verisi gitmez.',
        f'USS ile aynı başlıklar (UssAuthenticator): KullaniciAdi, Sifre, UygulamaKodu; {CRED}.',
        'Başlıklar\n' + J(USS_HDR) + '\n\n'
        'GET GetSkrsList\n'
        'GET GetSkrsObject?skrsCodeSystemGuid=<kod sistemi GUID>&page=1',
        'GetSkrsList\n' + J({'durum': 1, 'mesaj': '', 'sonuc': [{'kodu': '<kod>', 'adi': '<ad>', 'aciiklama': '<açıklama>', 'olusturmaTarihi': '<tarih>', 'guncellemeTarihi': '<tarih>'}]}) + '\n\n'
        'GetSkrsObject\n' + J({'durum': 1, 'mesaj': '', 'sonuc': {'kayit': [{'kodu': '<kod>', 'adi': '<ad>', 'aktif': 1, 'kodtipiadi': '<kod tipi>'}], 'sonrakiSayfa': 2}})),
    'e-Rapor': svc(
        'REST (RestSharp), ElectronicReportService; taban adres https://erapor.saglik.gov.tr/authapi. Body boş, her şey adres satırında. '
        'Dönen access_token, ElectronicReportMenu ile e-Rapor menü adresine ?Authorization=<token> diye eklenip tarayıcıda açılır.',
        'POST connect/token; şube kullanıcı adı ve şifresi (SS_SO_SUBE_USERNAME_PASS), applicationCode (kodda sabit), hekim TCKN ve rol sorgu parametresi olarak gider.',
        'POST connect/token?username=<şube kullanıcı adı>&password=***&grant_type=&applicationCode=***&identityNumber=<hekim TCKN>&role=<rol>',
        J({'Result': True, 'Message': '', 'data': {'token_type': 'Bearer', 'access_token': '<token>', 'exprires_in': 3600}}),
        'şube şifresi ve hekim TCKN adres satırında (query string) gidiyor; sunucu ya da vekil sunucu loglarına düşebilir.'),
    'Reçetem': svc(
        "Sunucudan Reçetem'e istek atılmaz; ElectronicReportApplicationService.EPrescriptionLinkAsync aşağıdaki JSON'u RenkliEncryptor ile şifreleyip bir giriş linki üretir, tarayıcı açar. "
        "Sunucuya cevap gelmez; tarayıcı bu linkle Reçetem'e giriş yapar.",
        'AppSettings electronicPrescriptionSettings → username / password + şube kullanıcı adı.',
        J({'kullaniciKodu': '***', 'parola': '***', 'kullaniciTipi': '<rol>', 'tesisKodu': '<şube kullanıcı adı>', 'tcKimlikNo': '<hekim TCKN>'}) + '\n\n'
        'GET https://recetem.enabiz.gov.tr/Auth/HospitalExternalApiLogin?<şifreli metin>',
        '(sunucuya cevap gelmez)',
        'kullanıcı ve parola şifreli de olsa linkin içinde tarayıcıya gidiyor.'),
    'HSYS (Halk Sağlığı Yönetim Sistemi)': svc(
        "HttpClient, ElectronicReportApplicationService.GetHsysVaccineUrl; E-Nabız API'sinde GET /api/auth/HsysToken üzerinden çağrılır. Dönen Token Angular'a verilir; başarısızsa Message ya da cevabın kendisi hata olarak döner.",
        'applicationcode başlığı (kodda sabit) + body içinde şube şifresi (SS_SO_SUBE_USERNAME_PASS).',
        'POST https://hsysservices.saglik.gov.tr/api/covid19asi/GetHbysAsieToken\n'
        'applicationcode: ***\n\n'
        + J({'DoktorTckn': '<hekim TCKN>', 'KurumKodu': '<şube kullanıcı adı (sayı)>', 'ESaglikPassword': '***', 'Ad': '<hekim adı>', 'Soyad': '<hekim soyadı>'}),
        J({'State': 'BASARILI', 'Message': '', 'Result': {'Token': '<token>'}}),
        "/api/auth/HsysToken [AllowAnonymous]; API'ye erişen biri şube ve personel koduyla oturum açmadan HSYS token alabilir."),
    'Bakanlık kimlik servisi (OGN token)': svc(
        "Sunucu bağlanmaz; protokol defteri ekranı (Angular) OGN giriş sayfasını yeni sekmede açar (window.open). Body yok, E-Nabız'a cevap gelmez; giriş sonrası tarayıcı e-Rapor'a yönlenir.",
        'kullanıcı kendi bakanlık hesabıyla girer; E-Nabız kimlik bilgisi göndermez.',
        'GET https://ogn.saglik.gov.tr/Account/Login?ReturnUrl=/connect/authorize/callback\n'
        '    ?client_id=eRapor-openId\n'
        '    &redirect_uri=https://erapor.saglik.gov.tr/LoginWeb/Login/Index\n'
        '    &response_type=code&code_challenge_method=S256\n'
        '    &scope=openid profile email erapor.login',
        '(E-Nabız\'a cevap gelmez)'),
}

SVC_SKIP = re.compile(r'(?i)[\\/](bin|obj|node_modules|dist|\.git|\.vs|\.claude|wwwroot[\\/]lib)[\\/]')
SVC_EXT = ('.cs', '.ts', '.html', '.json', '.config')
URLRE = re.compile(r'(?i)https?://([a-z0-9.\-]+)')

def section(f):
    """the part of E-Nabız a file belongs to (the map's "Bölüm"): the ENabizV3 project, or Angular."""
    if f.startswith('ENabizFrontend/'): return 'Angular'
    p = f.split('/')
    return p[1] if len(p) > 2 else p[0]

def services(db, ctx, base, fp, kind, entry_chips):
    rows, seen = [], set()
    meth = defaultdict(list)          # file -> [(line, node id)] for the method around a hit
    for i, (k, n, f, l) in kind.items():
        if f and l and k in ('api', 'util', 'dal', 'cs', 'ng', 'ngsvc'): meth[f].append((l, i))
    for v in meth.values(): v.sort()
    for repo in EN_REPOS:
        root = os.path.join(base, repo)
        for dp, dn, fn in os.walk(root):
            dn.sort(); fn.sort()   # same order on Windows and Linux
            if SVC_SKIP.search(dp + os.sep): dn[:] = []; continue
            for f in fn:
                if not f.endswith(SVC_EXT) or f in ('ConnectedService.json', 'package.json', 'package-lock.json'): continue
                p = os.path.join(dp, f)
                try: text = ctx['read_text'](p)
                except OSError: continue
                if 'http' not in text: continue
                rel = os.path.relpath(p, base).replace('\\', '/')
                for m in URLRE.finditer(text):
                    host = m.group(1).lower().strip('.')
                    hit = next((s for s in EXTSVC if host == s[0] or host.endswith('.' + s[0])), None)
                    if not hit: continue
                    ls = text.rfind('\n', 0, m.start()) + 1
                    before = text[ls:m.start()]
                    if re.search(r'(//|^\s*\*|<!--)', before.replace('://', '')) or 'Namespace' in before: continue    # a comment, an XML namespace
                    ln = text.count('\n', 0, m.start()) + 1
                    d = max((x for x in meth.get(rel, []) if x[0] <= ln), default=None)
                    if 'Connected Services' in rel: name = f'Servis referansı {rel.split("/")[-2]}'
                    elif f.endswith('.json'): name = f'{f} ({re.sub(r"[^A-Za-z]", "", before)[:20] or "adres"})'
                    else: name = re.sub(r'^ENabiz(?:Web)?(?:\.\w+)?:', '', kind[d[1]][1]) if d else f
                    key = f'SVC {hit[2]}'
                    if (key, rel, name) in seen: continue
                    seen.add((key, rel, name))
                    if f.endswith('.json'): det = ['ayar dosyası']
                    elif 'Connected Services' in rel: det = ['WCF servis referansı (SOAP)']
                    elif not d: det = []
                    else:       # an address in a field / constructor: the entry points of the class's own methods
                        cls = kind[d[1]][1].rsplit('.', 1)[0] + '.'
                        det = entry_chips([d[1]]) or entry_chips([x for _, x in meth[rel] if kind[x][1].startswith(cls)])
                    rows.append([key, section(rel), name, f'{rel}:{ln}', 'C', det, 0, hit[1], host, SVC_INFO.get(hit[2], '')])
    return rows
