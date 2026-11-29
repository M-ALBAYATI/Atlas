"""Atlas's own page jobs: an item's test ("Testi başlat") and its documentation ("Dokümantasyon"), run by codemap_server.py test-queue.

What Claude would otherwise look up turn by turn is prepared here before it starts (madde.json "hazir": the request with its comments in order, each
screen's name in the interface, role, menu path, button and display condition, the neighbours to open); Claude runs no codemap.py or git command.
The result is checked here (every expectation has a state, every untested one a reason, a "passed" one without a screenshot is not a pass, the overall
result is computed) and the report is built here from sonuc.json, so every report has the same shape and Claude writes no HTML for it.

One table (PROJE) holds what differs between the projects; one prompt per job (is-test.md, is-dok.md) with project sections.
codemap_server.py binds itself as `srv` (its settings, browser, Claude runner, state files)."""
import copy, glob, html, json, os, re, shutil, sys, tempfile, threading, time

srv = None                                                        # codemap_server, set by it on import

# what differs between the projects. roller: the browser roles a job may use (None: every role that is not another project's own);
# nav: the interface map's presets the item's screens are looked up in, with the role that reaches them; kayit: the test saves, updates and
# deletes (CM: on the test patient; MM and CM Admin: on UAT, its own "ATLAS TEST" records, undone at the end: user's decision, 16.11.2026);
# test: Atlas tests it (E-Nabız only items are documented, not tested: user's decision, 15.11.2026)
PROJE = {
    'cm': {'ad': 'CM', 'roller': None, 'nav': {'Doktor': 'doktor', 'Hemşire': 'hemsire'}, 'kayit': True, 'test': True},
    'mm': {'ad': 'MM', 'roller': ('depo',), 'nav': {'MM': 'depo'}, 'kayit': True, 'test': True},            # TESTDEPO1 only (16.11.2026; was TESTDEPO2)
    'ad': {'ad': 'CM Admin', 'roller': ('admin',), 'nav': {'CM Admin': 'admin'}, 'kayit': True, 'test': True},  # TESTADMIN1 only (15.11.2026)
    'en': {'ad': 'E-Nabız', 'roller': (), 'nav': {}, 'kayit': False, 'test': False},
}
OWN = {r for p in PROJE.values() for r in (p['roller'] or ())}   # roles that belong to one project and are never used by another

NEDEN = {'veri_yok': 'Test verisi yok', 'yetki_yok': 'Kullanıcının yetkisi yok', 'ortamda_yok': "Değişiklik UAT'ta görünmüyor",
         'kural_geregi': 'Test kuralı gereği yapılmadı', 'tarayici_kesti': 'Tarayıcı yanıt vermedi ya da istek kesildi',
         'arac_hatasi': 'Test aracı hatası', 'belirsiz_istek': 'İstek belirsiz', 'kapsam_disi': 'Test kapsamı dışında', 'sure_doldu': 'Test takıldı, durduruldu',
         'kanit_yok': 'Kanıt görseli yok', 'denenmedi': 'Denenmedi', 'belirtilmedi': 'Neden yazılmadı'}
DURUM = {'gecti': 'Geçti', 'kaldi': 'Kaldı', 'kismi': 'Kısmi', 'edilemedi': 'Test edilemedi'}
SONUC = {'GECTI': 'Geçti', 'KALDI': 'Kaldı', 'KISMI': 'Kısmi', 'TETKIK_EDILEMEDI': 'Test edilemedi'}
EN_NOTE = ('Bu madde CM ve E-Nabız maddesidir: yalnız CM tarafı test edilir. E-Nabız ekranları (Angular E-Nabız uygulaması) test dışıdır; '
           'onlara ait beklentileri neden "kapsam_disi" ile yaz.')   # user's decision, 15.11.2026
KEY = re.compile(r'[A-Z][A-Z0-9]{1,15}-\d{1,7}')


def api():
    if srv.HERE not in sys.path: sys.path.insert(0, srv.HERE)
    import codemap_api
    return codemap_api


def apps_of(x):
    a = x.get('app')
    return [p for p in (a if isinstance(a, list) else [a]) if p]


def proje_of(apps):
    """the project a job runs as: MM or CM Admin when the item is one of theirs, CM when it has CM, E-Nabız when it is E-Nabız only"""
    return next((p for p in ('mm', 'ad', 'cm', 'en') if p in apps), 'cm')


def roles_for(p, B):
    """the signed-in roles this project's job may use: {role: port}"""
    own = PROJE[p]['roller']
    return {r: v['port'] for r, v in (B.get('roller') or {}).items()
            if v.get('hazir') and srv.port_open(v.get('port')) and (r in own if own is not None else r not in OWN)}


def roles_needed(p, hz, card=None, sen='', prep=False):
    """the roles a job signs in (only these: user's decision, 16.11.2026): MM and CM Admin their own; CM the roles of the prepared screens,
    else the ones the item's text names (hemşire, eczane), else doktor. prep (a CM test): doktor and hemşire both, the item's own role first:
    the test patient's data is entered on the other role's screen (DEMO-2183: isolation is the nurse's, the item's screen the doctor's)"""
    if PROJE[p]['roller'] is not None: return list(PROJE[p]['roller'])
    need = [r for r in ('doktor', 'hemsire', 'eczane') if r in {e.get('rol') for e in (hz or {}).get('ekranlar', [])}]
    if not need:
        ist = (hz or {}).get('istek') or {}
        t = ' '.join(str(v) for v in ((card or {}).get('baslik'), (card or {}).get('kisaca'), ist.get('aciklama'), sen) if v).lower()
        need = [r for r, w in (('hemsire', ('hemşire', 'hemsire')), ('eczane', ('eczane', 'eczacı'))) if any(x in t for x in w)] or ['doktor']
    # yetkili (21.11.2026, user's wish: a test must not stop at "no permission"): a CM test also signs in the all-permissions user (CM Admin's,
    # tarayici.env ATLAS_KULLANICI_YETKILI) for a screen the doctor and the nurse cannot open; the same patient rules hold for it
    return need + [r for r in ('doktor', 'hemsire') if prep and r not in need] + (['yetkili'] if prep and p == 'cm' else [])


def wait_roles(p, parts, need, wait=90):
    """waits, at most `wait` seconds, until every needed role has signed in and its browser answers, or its sign-in failed
    (the launcher marks each role bekliyor, then hazir or hata). Returns (state, {role: port} of the ready ones)"""
    end = time.time() + wait
    while True:
        B = srv.browser_state(parts)
        R = roles_for(p, B)
        V = B.get('roller') or {}
        if not [r for r in need if r not in R and not (V.get(r) or {}).get('hata')] or time.time() > end:
            return B, {r: R[r] for r in need if r in R}
        time.sleep(3)


def no_role(p, B, need):
    """why a needed role is not there, for the page's "Test yapılamadı": what each one's sign-in said"""
    V = (B or {}).get('roller') or {}
    out = []
    for r in need:
        v = V.get(r)
        if not v: out.append(f'{r} rolünün tarayıcısı 90 saniyede açılmadı')
        elif v.get('hata'): out.append(f"{r} rolü giriş yapamadı ({v['hata']})")
        elif v.get('bekliyor'): out.append(f'{r} rolü 90 saniyede giriş yapamadı')
        else: out.append(f'{r} rolünün tarayıcısı yanıt vermedi')
    return '; '.join(out) or 'tarayıcı açılmadı'


def adres(p, B):
    """the prompt's addresses"""
    core = (B.get('core') or '').rstrip('/')
    if p == 'mm': return {'INV': core + '/Inv', 'MMANA': core + '/Inv/Home/MasterIndex'}
    if p == 'ad': return {'ADMIN': core + '/cmadminpresentation/'}
    h = B.get('hasta') or ['']
    return {'CM': B.get('cm', ''), 'HASTA': ', '.join(h), 'KART': f"{B.get('cm', '')}/ehr/medicalcard?patientId={h[0]}"}


def bolum(t, on):
    """keeps the <!--a,b-->…<!--/a,b--> sections one of whose names is in on, drops the others (nested sections: outer first)"""
    rx = re.compile(r'<!--([a-z]+(?:,[a-z]+)*)-->(.*?)<!--/\1-->', re.S)
    while True:
        n = rx.sub(lambda m: m.group(2) if set(m.group(1).split(',')) & on else '', t)
        if n == t: return t
        t = n


def doldur(t, d):
    t = re.sub(r'^<!--.*?-->\s*', '', t, flags=re.S)               # the file's own header note
    for a, v in d.items(): t = t.replace('{{' + a + '}}', str(v))
    return t


def roller_metni(roles, hz):
    """the prompt's role lines: which tools and, from the prepared screens, what each role is for"""
    use = {}
    for e in hz.get('ekranlar', []):
        if e.get('rol'): use.setdefault(e['rol'], []).append(e['ad'])
    return '\n'.join(f'- {r}: `mcp__tarayici_{r}__…` araçları' + (' (bütün yetkileri olan kullanıcı: doktor ya da hemşirenin açamadığı ekran ve giriş için)' if r == 'yetkili' else f"({', '.join(use[r][:4])})" if use.get(r) else ' (veri hazırlama ve isteğin andığı karşılaştırma ekranı için; kendi başına test konusu değil)' if use else '')
                     for r in roles)


# ---------- prepared knowledge (madde.json "hazir")

_NAV, _NAV_LOCK = {}, threading.Lock()


def _nav(A, preset):
    """a preset's interface map with its display conditions: built once per graph (a CM preset takes 5-20 s), kept on disk beside the state
    (nav-cache/<preset>.pkl, keyed by the graph database's time) and in memory for the runner process"""
    import pickle
    with _NAV_LOCK:
        key = os.path.getmtime(A.DB_PATH) if os.path.exists(A.DB_PATH) else 0
        if preset in _NAV and _NAV[preset][0] == key: return _NAV[preset][1]
        f = os.path.join(srv.STATE, 'nav-cache', re.sub(r'[^a-z0-9]+', '_', preset.lower()) + '.pkl')
        try:
            with open(f, 'rb') as fh: k2, v = pickle.load(fh)
            if k2 == key: _NAV[preset] = (key, v); return v
        except (OSError, ValueError, EOFError, pickle.PickleError, AttributeError): pass
        from core.views.conditions import nav_conds
        try:
            with A.db() as c:
                _, _, nv, _, vis, kn = A.nav_of({'ad': [preset], 'derinlik': ['7']}, c)
                v = (nv.nodes, vis, nav_conds(nv))
        except Exception as e:
            srv.log(f'hazir: {preset} haritası okunamadı ({type(e).__name__}: {e})'); return None
        _NAV[preset] = (key, v)
        try:
            os.makedirs(os.path.dirname(f), exist_ok=True)
            with open(f + '.tmp', 'wb') as fh: pickle.dump((key, v), fh, protocol=pickle.HIGHEST_PROTOCOL)
            os.replace(f + '.tmp', f)
        except (OSError, pickle.PickleError, TypeError) as e: srv.log(f'hazir: {preset} önbelleği yazılamadı ({e})')
        return v


def _base(f): return re.sub(r'^_|\.(cshtml|js|component\.(ts|html)|html)$', '', str(f).split('/')[-1].split(':')[0]).lower().replace('-', '')


def _yer(A, p, ad, dosya):
    """where a screen is in the interface: the nodes of the project's presets whose view / file / url is the screen's file or whose title is its
    name (without a "(hekim)" kind of suffix); the first preset's shallowest one first, with its path,
    button, conditions (its own and its parents') and the preset's role; up to two other ways to it"""
    from core.views.nav import nv_anc
    b = _base(dosya) if dosya else ''
    an = re.sub(r'\s*\(.*?\)\s*$', '', (ad or '')).strip().lower()
    hits = []
    for pi, (preset, rol) in enumerate(PROJE[p]['nav'].items()):
        N = _nav(A, preset)
        if not N: continue
        nodes, vis, table = N
        for n in nodes:
            if not vis[n['i']] or n.get('r', -1) >= 0: continue
            if (b and len(b) > 3 and any(_base(x) == b for x in (n.get('v'), n.get('f'), n.get('b'), n.get('u')) if x)) or (an and n['t'].strip().lower() == an):
                anc = list(reversed(list(nv_anc(nodes, n['i']))))
                own = [table[j]['s'] for j in n.get('ca', []) + n.get('cp', [])]
                up = [table[j]['s'] for a in anc for j in nodes[a].get('ca', []) + nodes[a].get('cp', [])]
                hits.append((pi, n['d'], len(set(own + up)), {'yol': ' › '.join([nodes[a]['t'] for a in anc] + [n['t']]), 'dugme': [x for x in n['l'] if x and x != n['t']][:3],
                             'rol': rol, 'sart': list(dict.fromkeys(own + up))[:6] or ['her zaman']}))
    if not hits: return {}
    hits.sort(key=lambda h: h[:3])                              # the preset's order (Doktor before Hemşire), then the shallowest, then the fewest conditions
    best = dict(hits[0][3])
    other = list(dict.fromkeys(h[3]['yol'] for h in hits[1:] if h[3]['yol'] != best['yol']))[:2]
    if other: best['diger_yollar'] = other
    rl = list(dict.fromkeys(h[3]['rol'] for h in hits))
    if len(rl) > 1: best['diger_roller'] = rl[1:]                 # the screen is in another role's interface too (its path there: diger_yollar)
    return best


SEKME_UL = re.compile(r'<ul\b[^>]*\bclass\s*=\s*"[^"]*\bnav-(?:tabs|pills)\b[^"]*"[^>]*>(.*?)</ul>', re.S | re.I)
SEKME_A = re.compile(r'<a\b[^>]*>(.*?)</a>', re.S | re.I)
SEKME_RES = re.compile(r'^@(?:PlusLocal\.)?Resources\.(\w+)$')


def sekmeler(c, dosya):
    if not str(dosya or '').lower().endswith('.cshtml'): return []
    r = c.execute('SELECT repo, path FROM files WHERE lower(path) = lower(?) OR lower(path) LIKE lower(?) ORDER BY length(path) LIMIT 1', (dosya, '%/' + dosya)).fetchone()
    if not r: return []
    try: t = open(os.path.join(r[0], *r[1].split('/')), encoding='utf-8-sig', errors='replace').read()
    except OSError: return []
    out = []
    for u in SEKME_UL.findall(t):
        for a in SEKME_A.findall(u):
            s = html.unescape(re.sub(r'\s+', ' ', re.sub(r'<[^>]+>', ' ', a))).strip()
            m = SEKME_RES.match(s)
            if m: s = (c.execute('SELECT v FROM res WHERE k = ?', (m.group(1).lower(),)).fetchone() or [''])[0]
            if s and '@' not in s and s not in out: out.append(s)
    return out[:10] if len(out) > 1 else []


SEKME_PANE = re.compile(r'<div\b[^>]*\bclass\s*=\s*"[^"]*\b(?:tab-pane|tabContainer)\b[^"]*"', re.I)
SEKME_SORU = re.compile(r'Questions\[(\d{4,})\]|\bname\s*=\s*"(\d{4,})_', re.I)


def sekme_sorulari(c, dosya, n):
    """the question keys (KEYNO) of each tab of a question form, in the tabs' order: the view's tab panes (tab-pane / tabContainer), when
    there are as many as tabs; [] otherwise (28.11.2026: a test read the record back only when it was told where the answers are)"""
    if n < 2 or not str(dosya or '').lower().endswith('.cshtml'): return []
    r = c.execute('SELECT repo, path FROM files WHERE lower(path) = lower(?) OR lower(path) LIKE lower(?) ORDER BY length(path) LIMIT 1', (dosya, '%/' + dosya)).fetchone()
    if not r: return []
    try: t = open(os.path.join(r[0], *r[1].split('/')), encoding='utf-8-sig', errors='replace').read()
    except OSError: return []
    at = [m.start() for m in SEKME_PANE.finditer(t)]
    if len(at) != n: return []
    out = []
    for i, a in enumerate(at):
        ks = [int(x or y) for x, y in SEKME_SORU.findall(t[a:at[i + 1] if i + 1 < n else len(t)])]
        out.append(list(dict.fromkeys(ks)))
    return out if all(out) else []


KAYIT_DUGME = re.compile(r'<(a|button)\b[^>]*>(.*?)</\1>|<input\b[^>]*\btype\s*=\s*"(?:button|submit)"[^>]*\bvalue\s*=\s*"([^"]*)"', re.S | re.I)
KAYIT_AD = {'kaydet': 'Kaydet', 'guncelle': 'Güncelle', 'sil': 'Sil', 'iptal et': 'İptal et', 'kaydi sil': 'Sil', 'kaydi iptal et': 'İptal et'}


def kayit_dugmeleri(c, dosya):
    """the record buttons of a screen's view (Kaydet, Güncelle, Sil, İptal et), in this order; [] when it has none (28.11.2026: a test saved a form
    once and never tried the update or the delete the view offers)"""
    if not str(dosya or '').lower().endswith('.cshtml'): return []
    r = c.execute('SELECT repo, path FROM files WHERE lower(path) = lower(?) OR lower(path) LIKE lower(?) ORDER BY length(path) LIMIT 1', (dosya, '%/' + dosya)).fetchone()
    if not r: return []
    try: t = open(os.path.join(r[0], *r[1].split('/')), encoding='utf-8-sig', errors='replace').read()
    except OSError: return []
    var = set()
    for _, a, b in KAYIT_DUGME.findall(t):
        s = html.unescape(re.sub(r'\s+', ' ', re.sub(r'<[^>]+>', ' ', a or b))).strip()
        m = SEKME_RES.match(s)
        if m: s = (c.execute('SELECT v FROM res WHERE k = ?', (m.group(1).lower(),)).fetchone() or [''])[0]
        d = KAYIT_AD.get(_fold(s).strip())
        if d: var.add(d)
    return [d for d in ('Kaydet', 'Güncelle', 'Sil', 'İptal et') if d in var]


def hazir(k, x, card, p):
    """what the job's Claude needs before it starts, so that it looks nothing up"""
    A = api()
    cm = [{'tarih': c[1], 'metin': c[2]} for c in x.get('cmt') or [] if len(c) > 2]
    if cm: cm[-1]['en_yeni'] = True
    ist = {'aciklama': x.get('desc') or '', 'yorumlar': cm,
           'not': 'Yorumlar tarih sırasıyladır; istek yorumlarla değiştiyse son hali en yeni yorumlara göredir.'}
    ekr, seen = [], set()
    for s in x.get('screens') or []:
        if len(s) < 1 or s[0] in seen or (len(s) > 4 and s[4] == 0 and not (len(s) > 3 and s[3])): continue
        seen.add(s[0])
        e = {'ad': s[0], 'not': s[1] if len(s) > 1 and s[1] not in ('yeni', 'değişti', 'silindi', 'etkilenir') else '', 'dosya': s[2] if len(s) > 2 else ''}
        y = _yer(A, p, s[0], e['dosya']) if PROJE[p]['nav'] else {}
        if not y and len(s) > 3 and s[3]: y = {'yol': s[3]}
        e.update(y or {'yol': '', 'bulunamadi': 'ekran arayüz haritasında yok'})
        with A.db() as c:
            sk = sekmeler(c, e['dosya'])
            sq = sekme_sorulari(c, e['dosya'], len(sk))
            kd = kayit_dugmeleri(c, e['dosya'])
        if sk: e['sekmeler'] = sk
        if kd: e['kayit_dugmeleri'] = kd
        if sq: e['sekme_sorulari'] = {s: q for s, q in zip(sk, sq)}
        t = tarif_oku(p, s[0])
        if t: e['tarif'] = t
        ekr.append(e)
    kom = []
    for s in (card.get('etkilenebilecek_diger_ekranlar') or {}).get('ekranlar') or []:
        if len(kom) >= 3: break
        if s.get('adi_bilinen') and s['ad'] not in seen: kom.append({'ad': s['ad'], 'yol': s.get('yol') or ''})
    tf = tarif_diger(p, ' '.join([x.get('title') or '', ist['aciklama']] + [c['metin'] for c in cm]) + json.dumps(card, ensure_ascii=False),
                     {_fold(e['ad']) for e in ekr})
    ig = ilgisiz_bulgular(p, [e['ad'] for e in ekr])
    return {'istek': ist, 'ekranlar': ekr, 'komsular': kom, **({'tarifler': tf} if tf else {}), **({'ilgisiz_bulgular': ig} if ig else {})}


# ---------- the result: checked and completed here

def _txt(v, n=1500):
    """a field's text whatever Claude wrote there: an object or a list is flattened to its texts (a report never shows Python's repr of one;
    a Merkez report once showed "[object Object]" as a note)"""
    if isinstance(v, dict): v = ' · '.join(x for x in (_txt(y, n) for y in v.values()) if x)
    elif isinstance(v, (list, tuple)): v = '; '.join(x for x in (_txt(y, n) for y in v) if x)
    return str(v or '').strip()[:n]


def _list(v): return v if isinstance(v, list) else [] if v in (None, '') else [v]


# a finding's weight as the record takes it (codemap_api.SEVERITY), from what a model may write instead; an unknown one counts as "onemli"
ONEM = {'kritik': 'kritik', 'cok kritik': 'kritik', 'blocker': 'kritik', 'onemli': 'onemli', 'yuksek': 'onemli', 'orta': 'onemli', 'major': 'onemli',
        'dusuk': 'dusuk', 'kozmetik': 'dusuk', 'minor': 'dusuk', 'onemsiz': 'dusuk'}
ONEM_AD = {'kritik': 'kritik', 'onemli': 'önemli', 'dusuk': 'düşük'}
# (22.11.2026, user's decision) a test's writes on UAT need not be undone: the write list is shown as it is, with no "not undone" warning


def kapsam_of(v):
    """a finding's scope as the record takes it: "disi", "belirsiz" (the test is not sure it is the item's; 28.11.2026) or "madde" (unsaid)"""
    v = _fold(_txt(v, 40)).strip()
    return 'disi' if v.startswith(('dis', 'kapsam dis')) else 'belirsiz' if v.startswith(('belirsiz', 'emin')) else 'madde'


def sonuc_oku(f):
    """Claude's result file as an object: the JSON itself, else the outermost {…} in it (a weak model wraps it in a code fence or adds a line
    before it); ValueError when it holds no object"""
    t = open(f, encoding='utf-8-sig').read()
    try: b = json.loads(t)
    except ValueError:
        i, j = t.find('{'), t.rfind('}')
        if i < 0 or j <= i: raise
        b = json.loads(t[i:j + 1])
    if not isinstance(b, dict): raise ValueError('sonuc.json tek bir nesne değil')
    return b


def duzelt(b, g, cut=None):
    """every expectation gets a state and, when not passed, a reason; a pass without a screenshot on disk is "kismi" (kanıt yok); the overall result is
    computed from the expectations (never Claude's own word). cut: why the run ended early (the expectations left open get it as their reason).
    Every field Claude wrote is brought to the type the record takes (codemap_api.run_shape refuses the whole run for one list where a text
    should be). From Merkez's past runs (21.11.2026; TEST-README.md): a finding in what the item changed keeps the result from being "Geçti"
    (DEMO-9162: all passed, the defect was a side note, the analyst failed the item), and a write not said to be undone is told to the analyst"""
    imgs = {os.path.splitext(f)[0] for f in os.listdir(g)} if os.path.isdir(g) else set()
    var = lambda names: list(dict.fromkeys(x for x in (os.path.splitext(str(n).split('/')[-1])[0] for n in names) if x in imgs))   # the screenshots on disk among the named
    M = [m for m in _list(b.get('maddeler')) if isinstance(m, dict) and _txt(m.get('madde'))]
    for a, c in (('rol', 40), ('ozet', 2000)): b[a] = _txt(b.get(a), c)
    b['istek'] = [x for x in (_txt(i, 500) for i in _list(b.get('istek'))) if x][:12]
    for m in M:
        for a, c in (('madde', 400), ('ekran', 200), ('neden_aciklama', 600), ('kayit', 300)): m[a] = _txt(m.get(a), c)   # kayit: the record it was tried on
        d = m.get('durum') if m.get('durum') in DURUM else 'edilemedi'
        names = _list(m.get('gorseller')) or re.findall(r'(?<![a-z0-9_])([a-z]\d{2}_[a-z0-9_]+)', str(m.get('kanit') or ''))   # an older result: the names in its evidence text
        m['gorseller'] = var(names)
        if d == 'gecti' and not m['gorseller']: d, m['neden'] = 'kismi', 'kanit_yok'
        if d in ('kismi', 'edilemedi'):
            if m.get('neden') == 'sure_doldu' and cut != 'sure_doldu': m['neden'] = cut or 'denenmedi'   # the placeholder of a run that ended in time: not tried
            if m.get('neden') not in NEDEN: m['neden'] = cut or 'belirtilmedi'
        else: m.pop('neden', None)
        m['durum'] = d
        if m.get('neden'): m['neden_etiket'] = 'Kalan kısmı denenmedi' if d == 'kismi' and m['neden'] == 'denenmedi' else NEDEN[m['neden']]   # the reason and the screenshots stay in their own fields (not in the evidence); a half-tried one says which half (28.11.2026)
        m['kanit'] = _txt(m.get('kanit'), 600)
        if m.get('kaynak') not in ('madde', 'senaryo', 'plan'): m['kaynak'] = 'madde'
    b['maddeler'] = M
    st = [m['durum'] for m in M]
    b['sonuc'] = ('TETKIK_EDILEMEDI' if not st or all(s == 'edilemedi' for s in st) else 'KALDI' if 'kaldi' in st
                  else 'GECTI' if all(s == 'gecti' for s in st) else 'KISMI')
    for f in ('ekranlar', 'komsular'):
        b[f] = [e for e in _list(b.get(f)) if isinstance(e, dict) and _txt(e.get('ad'))]
        for e in b[f]: e.update(ad=_txt(e['ad'], 200), durum=e.get('durum') if e.get('durum') in DURUM else 'edilemedi', **{'not': _txt(e.get('not'), 400)})
    for e in b['komsular']:                                        # a neighbour's one screenshot (the smoke test; 21.11.2026), only one on disk
        e['gorsel'] = (var(_list(e.get('gorsel')) + _list(e.get('gorseller'))) or [''])[0]
        e.pop('gorseller', None)
        if e['durum'] == 'kismi': e['durum'] = 'kaldi'
    b['ekranlar'] = b['ekranlar'] + [dict(e, ad=e['ad'] + ' (komşu ekran)') for e in b['komsular']]   # the record keeps one screen list
    b['gorseller'] = [x for x in _list(b.get('gorseller')) if isinstance(x, dict) and os.path.splitext(str(x.get('ad', '')))[0] in imgs]
    used = {os.path.splitext(str(x['ad']))[0] for x in b['gorseller']}
    b['gorseller'] += [{'ad': n, 'ekran': '', 'aciklama': ''} for n in sorted(imgs - used) if re.match(r't\d', n)]
    b['gorseller'].sort(key=lambda x: str(x['ad']))                 # in the order they were taken (t01, t02, …)
    notes = [_txt(n, 400) for n in _list(b.get('analisteNotlar')) if _txt(n)]
    # findings: a text title, a weight the record knows, and whether it is in what the item changed (kapsam "madde"; unsaid counts as that)
    # or beside it ("disi": a general check the request does not name, another field or screen) or the test cannot tell ("belirsiz": the analyst
    # marks it as not the item's in Akış, codemap_api.finding_ok; user's wish, 28.11.2026)
    F = []
    for f in _list(b.get('bulgular')):
        f = f if isinstance(f, dict) else {'baslik': f}
        d = {a: _txt(f.get(a), c) for a, c in (('baslik', 300), ('adimlar', 2000), ('beklenen', 800), ('gorulen', 800), ('yorum', 400))}
        d['baslik'] = d['baslik'] or d['gorulen'][:200]
        if not d['baslik']: continue
        d.update(onem=ONEM.get(_fold(_txt(f.get('onem'), 40)), 'onemli'), kapsam=kapsam_of(f.get('kapsam')),
                 gorseller=var(_list(f.get('gorseller')))[:4])     # a finding is reported with its marked screenshot, as the analysts do in Jira
        F.append(d)
    b['bulgular'] = F[:40]
    ic = [f for f in b['bulgular'] if f['kapsam'] == 'madde' and f['onem'] != 'dusuk']
    bs = [f for f in b['bulgular'] if f['kapsam'] == 'belirsiz']
    b.pop('sonuc_notu', None)
    if b['sonuc'] == 'GECTI' and ic:                                # never "Geçti" beside such a finding; not "Kaldı" either: the analyst decides
        b['sonuc'] = 'KISMI'
        b['sonuc_notu'] = f"Beklentiler geçti; maddenin değiştirdiği işlevde {len(ic)} bulgu olduğu için sonuç Kısmi sayıldı. Bulgu analistçe değerlendirilir."
    elif b['sonuc'] == 'GECTI' and bs:                              # nor beside one the test could not place: Kısmi until the analyst says it is not the item's
        b['sonuc'] = 'KISMI'
        b['sonuc_notu'] = f"Beklentiler geçti; {len(bs)} bulgunun maddeyle ilgisi belirsiz olduğu için sonuç Kısmi sayıldı. Analist Akış'ta ilgisiz bulguyu onaylayınca sonuç yeniden hesaplanır."
    b['veri'] = [_txt(n, 300) for n in _list(b.get('veri')) if _txt(n)][:30]          # what the test wrote on UAT (MM test data, MM / CM Admin saves) and whether it was undone
    gsiz = sum(1 for f in b['bulgular'] if not f['gorseller'])
    if gsiz: notes.insert(0, f"{gsiz} bulgunun kanıt görseli yok; bulgu ekranda yeniden görülmelidir.")
    if cut: notes.insert(0, f"Test erken bitti: {NEDEN.get(cut, cut)}. Açık kalan beklentiler test edilemedi sayıldı.")
    b['analisteNotlar'] = notes
    if not _txt(b.get('ozet')): b['ozet'] = f"{len(M)} beklentiden {st.count('gecti')} geçti, {st.count('kaldi')} kaldı, {st.count('kismi')} kısmi, {st.count('edilemedi')} test edilemedi."
    return b


# ---------- the binding rules (user's decision, 22.11.2026: "we write so much for the test and it still leaves things out"): test-kurallar.md goes
# at the very top of the test's and the documentation's prompt, and what of it can be checked is checked from the result (denetle). A test with
# something missing gets one more Claude round with the list while the browsers are open; still missing, the result says so ("Eksik test")
# and is never "Geçti"
EKSIK_ORTAK = ('ortak', 'ayar', 'diger kullanici', 'baska kullanici', 'herkesi etkile', 'kullanicilari etkile')
EKSIK_HASTA = ('baska hasta', 'diger hasta', 'salt okunur', 'test hastasi disi')   # 22.11.2026: another UAT patient is allowed
EKSIK_HATA = ('tanimli degil', 'undefined', 'null', 'error', 'exception', 'hata ver', 'hata mesaj', 'hata cikti')
EKSIK_HATA_YOK = ('hata yok', 'hata gorulmedi', 'hata vermedi', 'hata cikmadi')
EKSIK_ENGEL = ('ortamda_yok', 'tarayici_kesti', 'arac_hatasi', 'kapsam_disi', 'belirsiz_istek')   # a real block: not "left early"
PDF_YOK = re.compile(r'pdf\w*\s+(inmedi|indirilmedi|acilmadi|olusmadi|gelmedi|alinmadi|yok)')   # "no PDF came": no picture of one (26.11.2026)
EKSIK_TUR = 3                                                     # extra rounds with what the check found missing
TAKILMA_DK = 120                                                   # a Claude round past this is taken as hung and ended; the test has no time limit (28.11.2026)


SORU_SAYI = re.compile(r'(?:\d+|\b(?:bir|iki|uc|dort|bes|alti|yedi|sekiz|dokuz|on))\s*(?:soru|cevap|alan)')               # a tab's expectation says how many of its questions were answered (28.11.2026)
VT_META = re.compile(r'\b(?:all|user|dba)_[a-z_]+|\bfrom\s+dual\b', re.I)   # a query that looks for a table or column, not the record


def sekme_anahtar(s):
    """the forms a tab's name is written in a result: its name without the number, the part before the brackets, the bracketed part, "N. sekme" """
    ad = re.sub(r'^\s*\d+\s*[.)-]?\s*', '', s)
    no = re.match(r'^\s*(\d+)', s)
    keys = [x for x in (re.sub(r'[^a-z0-9]', '', _fold(y)) for y in [ad, ad.split('(')[0]] + re.findall(r'\(([^)]*)\)', ad)) if len(x) >= 4]
    if no: keys.append(no.group(1) + 'sekme')
    return keys


def vt_kayit(vtk):
    """the proving queries of the run (<vtk>/vt.jsonl) that read a record: a query on the data dictionary (all_objects, all_tab_columns) or
    on dual proves no save (DEMO-1856, 28.11.2026: the only two "proofs" looked for the table)"""
    out = []
    try: F = open(os.path.join(vtk, 'vt.jsonl'), encoding='utf-8').read().splitlines()
    except OSError: return out
    for x in F:
        try: o = json.loads(x)
        except ValueError: continue
        if isinstance(o, dict) and _txt(o.get('ne')) and not VT_META.search(str(o.get('sql') or '')): out.append(o)
    return out


def kurallar(is_):
    """the rules of test-kurallar.md for the job ('test' or 'dok'), header note dropped"""
    return doldur(bolum(open(os.path.join(srv.HERE, 'test-kurallar.md'), encoding='utf-8').read(), {is_}), {}).strip()


def _dolu(f):
    try: return os.path.getsize(f) > 0
    except OSError: return False


def denetle(b, hz=None, pl=None, g=None, vtk=None):
    """what of the binding rules the result breaks, one Turkish line each (the rule's number in brackets); [] when nothing.
    b: the result (Claude's own or duzelt's), hz: the prepared facts (komsular), pl: the approved plan, g: the screenshot folder,
    vtk: the folder the proving queries are kept in (only where the test can query and its
    screen is recorded; asked in the extra rounds, never held against the final result)"""
    imgs = {os.path.splitext(f)[0] for f in os.listdir(g)} if g and os.path.isdir(g) else set()
    has = lambda names: any(os.path.splitext(str(n).split('/')[-1])[0] in imgs for n in names)
    M = [m for m in _list(b.get('maddeler')) if isinstance(m, dict) and _txt(m.get('madde'))]
    if not M: return ['Sonuçta beklenti yok (kural 3).']
    out = []
    n = len(_list((pl or {}).get('adimlar')))
    if n and len(M) != n: out.append(f'Planda {n} adım var, sonuçta {len(M)} beklenti var; her plan adımı için tam bir beklenti yazılmalı (kural 2).')
    acik = []
    for i, m in enumerate(M, 1):
        d, ad, why = m.get('durum'), f'{i}. beklenti', _fold(_txt(m.get('neden_aciklama')) + ' ' + _txt(m.get('kanit')))
        if not _txt(m.get('kanit')): out.append(f'{ad}: kanıt cümlesi yok (kural 3).')
        if d in ('gecti', 'kaldi', 'kismi') and not has(_list(m.get('gorseller'))): out.append(f'{ad}: görsel yok (kural 3).')
        if d in ('gecti', 'kaldi') and 'pdf' in _fold(_txt(m.get('kanit'))) and not PDF_YOK.search(_fold(_txt(m.get('kanit')))) and imgs \
                and not any(os.path.splitext(str(n).split('/')[-1])[0].startswith('pdf') for n in _list(m.get('gorseller'))):
            out.append(f"{ad}: PDF'e bakıldı ama PDF'in görseli yok; pdf_gorsel ile kanıtın yeri kutulu olarak alınır ve gorseller'e yazılır (kural 3).")
        if d in ('kismi', 'edilemedi'):
            if not m.get('neden') or not _txt(m.get('neden_aciklama')): out.append(f'{ad}: neden ve açıklaması yazılmamış (kural 3).')
            if m.get('neden') == 'kural_geregi' and any(w in why for w in EKSIK_ORTAK):
                out.append(f'{ad}: "ortak ayar" diye atlandı; ayar değiştirilip o haldeyken denenmeli (kural 6, 7).')
            if m.get('neden') == 'veri_yok':
                out.append(f'{ad}: "test verisi yok" diye bırakıldı. Senaryonun işlemi (ör. teslim alma, transfer) kendi ekranından '
                           'arayüzle yapılır ya da ekranın değeri okuduğu tablo `kaynak` ile bulunup oraya yazılır; denenen her yol yazılır (kural 9).')
            if m.get('neden') == 'kural_geregi' and any(w in why for w in EKSIK_HASTA):
                out.append(f'{ad}: "başka hasta" diye atlandı; başka UAT hastası açılabilir ve kayıt yapılabilir (kural 7, 17).')
            if m.get('neden') not in EKSIK_ENGEL: acik.append(i)
    if acik:
        out.append(f"Bitirilmeden bırakıldı: {', '.join(map(str, acik))}. beklenti kısmi ya da test edilemedi; test süre sınırı yoktur, bu beklentiler sonuna kadar denenmeli (kural 5, 14).")
    yazdi = bool(_list(b.get('veri')))
    vt = vt_kayit(vtk) if vtk and yazdi else []
    if vtk and yazdi and not vt:                                    # 28.11.2026: a test saved and filled a form, the video had no query to show
        out.append('Kayıt yapıldı ama veritabanından geri okunmadı: yazdığın kaydı `sorgu` ile geri oku ve sorguya `dogrulama` ver '
                   '(neyi doğruladığın, kısa; en çok 5 satır ve 8 kolon). Sorgu kaydın kendi satırlarını okur; tablo ya da kolon arayan sorgu '
                   '(all_objects, all_tab_columns) kanıt sayılmaz. Sorgu ve sonucu test videosunda gösterilir (kural 16).')
    K = {_fold(_txt(e.get('ad'))): e for e in _list(b.get('komsular')) if isinstance(e, dict)}
    for e in (hz or {}).get('komsular') or []:
        ad = _txt(e.get('ad') if isinstance(e, dict) else e)
        r = K.get(_fold(ad))
        if ad and (not r or not has(_list(r.get('gorsel')) + _list(r.get('gorseller'))) and r.get('durum') != 'edilemedi'):
            out.append(f'Komşu ekran "{ad}" açılıp görseliyle yazılmadı (kural 15).')
    if any(m.get('durum') in ('gecti', 'kaldi', 'kismi') for m in M):
        duz = lambda t: re.sub(r'[^a-z0-9]', '', _fold(t))
        metin = duz(' '.join(_txt(m.get(a)) for m in M for a in ('madde', 'ekran', 'kanit', 'kayit')))
        vtne = [duz(_txt(o.get('ne'))) for o in vt]
        for e in (hz or {}).get('ekranlar') or []:
            yok, sayisiz, sorgusuz = [], [], []
            for s in e.get('sekmeler') or []:
                keys = sekme_anahtar(s)
                if not yazdi:                                       # tabs that are lists, not a form: the tab's name anywhere in the result
                    if not any(x in metin for x in keys): yok.append(s)
                    continue
                bk = [m for m in M if any(x in duz(_txt(m.get('madde'))) for x in keys)]   # a saved form: the tab has its own expectation
                if not bk: yok.append(s); continue
                if not any(m.get('durum') not in ('gecti', 'kaldi', 'kismi') or SORU_SAYI.search(_fold(_txt(m.get('kanit')))) for m in bk): sayisiz.append(s)
                if vtk and vt and not any(x in ne for ne in vtne for x in keys): sorgusuz.append(s)
            if yok:
                out.append(f'"{_txt(e.get("ad"), 120)}" ekranının şu sekmeleri sonuçta yok: {", ".join(yok)}. Form birkaç sekmeliyse her sekme sırayla açılır, '
                           'soruları doldurulur ve Kaydet ile kaydedilir; Vazgeç\'e basılmaz. '
                           + ('Sekmenin adını ve sonucunu ilgili plan adımının kanıtına yaz (kural 2, 5).' if n else
                              "Her sekme için bir beklenti yaz; beklentinin `madde`si sekmenin adıyla başlar (kural 5)."))
            if sayisiz:
                out.append(f'Şu sekmelerin beklentisinde kaç sorunun cevaplandığı yazmıyor: {", ".join(sayisiz)}. Sekmenin bütün soruları tek tek '
                           'cevaplanır ve kaydedilir; kanıtta "sekmedeki 7 sorunun 7\'si cevaplandı, kaydedildi" gibi sayı yazılır (kural 5).')
            if sorgusuz:
                out.append(f'Şu sekmelerin kaydı veritabanından geri okunmadı: {", ".join(sorgusuz)}. Her sekmeyi kaydettikten sonra o kaydın cevap '
                           'satırlarını `sorgu` ile oku; `dogrulama` sekmenin adıyla başlar (ör. "2.Son Kontrol (Time Out) cevapları") (kural 5, 16).')
    E = (hz or {}).get('ekranlar') or []
    kayitli = any(e.get('kayit_dugmeleri') for e in E) or not any(str(e.get('dosya') or '').lower().endswith('.cshtml') for e in E)
    if yazdi and not n and kayitli:                                 # a saved record is also updated, checked for side effects and deleted (28.11.2026)
        bas = [re.sub(r'^[\s\d.)-]+', '', _fold(_txt(m.get('madde')))) for m in M]
        sil = [d for e in (hz or {}).get('ekranlar') or [] for d in e.get('kayit_dugmeleri') or [] if d in ('Sil', 'İptal et')]
        for w, ad, ne in (('guncelleme', 'Güncelleme', 'kaydı yeniden aç, her sekmede ya da bölümde birkaç cevabı değiştir, kaydet; yeniden açınca ve veritabanında yeni değeri gör'),
                          ('bozulma', 'Bozulma kontrolü', 'güncellemeden sonra değiştirmediğin alanların, öbür sekmelerin ve kitlemenin eski değerinde kaldığına ekranda ve veritabanında bak'),
                          ('silme', 'Silme', f'ekrandaki {sil[0] if sil else "Sil"} düğmesiyle kaydı sil ya da iptal et; listeden kalktığını ve veritabanında aktif olmadığını gör')):
            if w == 'silme' and not sil: continue
            bk = [m for m, x in zip(M, bas) if x.startswith(w) or (w == 'silme' and x.startswith('iptal'))]
            if not bk:
                out.append(f'Kayıt yapıldı ama "{ad}" beklentisi yok: {ne}. Beklentinin `madde`si "{ad}:" ile başlar (kural 16).')
            elif w in ('guncelleme', 'bozulma'):                    # every tab is updated and checked, not only the one the request names
                yz = re.sub(r'[^a-z0-9]', '', _fold(' '.join(_txt(m.get(a)) for m in bk for a in ('madde', 'kanit'))))
                yok = [s for e in E for s in e.get('sekmeler') or [] if not any(x in yz for x in sekme_anahtar(s))]
                if yok: out.append(f'"{ad}" beklentisi şu sekmeleri anmıyor: {", ".join(yok)}. '
                                   + ('Her sekmede en az iki cevabı değiştir, kaydet; kanıtta her sekmeyi adıyla yaz (kural 16).' if w == 'guncelleme' else
                                      'Güncellemeden sonra her sekmenin değiştirilmeyen cevaplarına bak; kanıtta her sekmeyi adıyla yaz (kural 16).'))
        if vtk and vt and any(x.startswith('guncelleme') for x in bas) and not any(re.sub(r'^[\s\d.)-]+', '', _fold(_txt(o.get('ne')))).startswith('guncelleme') for o in vt):
            out.append('Güncellemeden sonra kayıt veritabanından geri okunmadı: değiştirdiğin cevapların satırlarını `sorgu` ile oku; `dogrulama` "Güncelleme" ile başlar (kural 16).')
    F = [f for f in _list(b.get('bulgular')) if isinstance(f, dict)]
    ic = [f for f in F if not _fold(_txt(f.get('kapsam'))).startswith('dis')]
    for f in ic:
        if not _txt(f.get('yorum')): out.append(f'Bulgu "{_txt(f.get("baslik") or f.get("gorulen"), 80)}": tek cümlelik yorum yok (kural 12).')
    if not ic:
        for t in _list(b.get('analisteNotlar')):
            v = _fold(_txt(t))
            if any(w in v for w in EKSIK_HATA) and not any(w in v for w in EKSIK_HATA_YOK):
                out.append(f'Notta ekran hatası var ama bulgu yazılmadı: "{_txt(t, 120)}" (kural 10).'); break
    return out


def eksik_metni(eks, run):
    return ('\n\n## Eksik kalanlar (Atlas denetimi)\n\nSonucun zorunlu kurallara göre denetlendi; aşağıdakiler eksik. Tarayıcılar ve test hastası '
            f"aynı, önceki görseller `{run}/g` altında duruyor. Yalnız bunları tamamla ve `sonuc.json`'u güncelle; var olan beklentileri silme, "
            'yalnız düzelt. Süre sınırı yoktur.\n\n' + '\n'.join(f'- {x}' for x in eks) + '\n')


# ---------- the comment "Yazılımcıya geri gönder" brings ready (user's decision, 21.11.2026): short and in the analysts' own way of writing
# (yorum-dili.md, from the team's Jira comments): the place on the first line, one or two sentences per finding in the item's function (the
# test Claude's bulgular[].yorum), its screenshot under it, one question at the end. Nothing of the long report goes in. The person sees and
# edits it before it goes to Jira (codemap_api.jira_move); it stays in the run's folder (yorum.json), never in the record or on the page's data
YORUM_SORU = 'Kontrol edebilir misin?'
YORUM_EN_FAZLA = 4                                                # findings in one comment; the rest are in the report
SQL_RE = re.compile(r'(?i)\b(select|insert|update|delete)\b.*\b(from|into|set|where)\b')


def yorum_dili():
    """the comment's rules for the test Claude's prompt (the file without its header note)"""
    return re.sub(r'^<!--.*?-->\s*', '', open(os.path.join(srv.HERE, 'yorum-dili.md'), encoding='utf-8').read(), flags=re.S).strip()


def yorum_kes(t, n):
    """t cut to n characters at a sentence's end where one is late enough, else at a word (a cut inside a parenthesis read broken, 22.11.2026)"""
    if len(t) <= n: return t
    c = t[:n]; k = max(c.rfind('. '), c.rfind('.)'), len(c) - 1 if c.endswith('.') else -1)
    if k > n // 3: return c[:k + (2 if c[k:k + 2] == '.)' else 1)].rstrip()
    c = c.rsplit(' ', 1)[0]
    if c.count('(') > c.count(')'): c = c[:c.rfind('(')]
    return c.rstrip(' ,;:') + '.'


def yorum_temiz(t, n=240):
    """one finding's sentence as the comment takes it: no markdown, no list mark, no "Beklenen:" label, one line, no SQL; '' when nothing is left"""
    t = re.sub(r'[*_`#]+', '', _txt(t, 2 * max(400, n)))
    t = re.sub(r'(?i)^\s*(?:[-•]\s+|\d{1,2}[.)]\s+)?(?:beklenen|görülen|gorulen|bulgu)\s*:\s*', '', t)
    t = re.sub(r'^\s*(?:[-•]\s+|\d{1,2}[.)]\s+)', '', t)
    t = re.sub(r'\s+', ' ', t).strip()
    if SQL_RE.search(t): return ''
    return yorum_kes(t, n)


def jira_yorum(b, p, hasta='', mask=None, g=None):
    """the ready comment from the checked result: {'metin', 'gorseller': [{'n', 'ad', 'dosya'}], 'tur'}; a run with no finding in what the
    item changed gets the result's own comment (jira_yorum_sonuc), None only when it has no expectation. hasta: the test patient (only that number is written; a read-only patient's number is starred). g: the screenshot folder"""
    mask = mask or (lambda s: s)
    F = [f for f in b.get('bulgular') or [] if isinstance(f, dict) and f.get('kapsam') == 'madde']
    files = {os.path.splitext(n)[0]: n for n in (os.listdir(g) if g and os.path.isdir(g) else [])}
    gizli = set(re.findall(r'\d{6,}', ' '.join(v for v in b.get('veri') or [] if any(w in _fold(v) for w in ('salt okunur', 'acilan hasta', 'baska hasta'))))) - {str(hasta)}
    S, G = [], []
    if not F: return jira_yorum_sonuc(b, p, hasta, mask, files, gizli)
    for f in F[:YORUM_EN_FAZLA]:
        t = yorum_temiz(f.get('yorum')) or yorum_temiz(re.split(r'(?<=[.!?])\s', _txt(f.get('gorulen')))[0]) or yorum_temiz(f.get('baslik'))
        for n in gizli: t = t.replace(n, '***')
        t = mask(t).rstrip()
        if not t: continue
        if t[-1] not in '.?!': t += '.'
        ims = []
        for x in (f.get('gorseller') or [])[:2]:
            if x in files and x not in [y['ad'] for y in G]:
                G.append({'n': len(G) + 1, 'ad': x, 'dosya': files[x]}); ims.append(len(G))
        S.append((t, ims))
    if not S: return None
    L = ['UAT' + (f' - test hastası {hasta}' if p == 'cm' and hasta else '')]
    if len(S) == 1:
        t, ims = S[0]
        L.append(t if t.endswith('?') else f'{t} {YORUM_SORU}')
        L += [f'[Görsel {n}]' for n in ims]
    else:                                                          # several faults: "• " lines, as the analysts write them (22.11.2026)
        for t, ims in S: L += [f'• {t}'] + [f'[Görsel {n}]' for n in ims]
        L.append(YORUM_SORU)
    return {'metin': '\n'.join(L), 'gorseller': G, 'tur': 'hata'}


# a run with no finding in what the item changed also gets its comment (user's wish, 22.11.2026: Akış shows the analyst's comment and adds it
# to the item with one press). Written the way the CM test analyst writes in Jira (read from her ~1240 comments, 22.11.2026; the user: "human,
# not like an AI"): one or two plain sentences, no heading line, no "kısmi", no numbered list, no tool words. A pass: "UAT de test edilmiştir.
# Sorun gözükmemektedir."; a part left: "<that part> hariç UAT de test edilmiştir. Sorun gözükmemektedir. (<why, in plain words>)"; nothing
# tried: "UAT de test edilemedi (<why>)." The test Claude's own sentence (sonuc.json jira_yorum, yorum-dili.md) comes first when it wrote one.
# tur: hata | gecti | kismi | edilemedi (only "hata" is Yazılımcıya geri gönder's draft)
YORUM_GORSEL = 3
YORUM_NEDEN = {'veri_yok': 'UAT de uygun veri bulunamadı', 'yetki_yok': 'UAT de yetki olmadığı için açılamadı', 'ortamda_yok': 'değişiklik UAT de görünmüyor',
               'tarayici_kesti': 'UAT de bu ekran açılamadı', 'arac_hatasi': 'UAT de bu ekran açılamadı', 'kural_geregi': 'imza ya da dış gönderim gerektiriyor',
               'belirsiz_istek': 'isteğin netleşmesi gerekiyor', 'kapsam_disi': 'kapsam dışı', 'sure_doldu': 'henüz denenmedi', 'denenmedi': 'henüz denenmedi',
               'belirtilmedi': 'henüz denenmedi', 'kanit_yok': 'ekran görüntüsü alınamadı'}


def jira_yorum_sonuc(b, p, hasta, mask, files, gizli):
    M = [m for m in b.get('maddeler') or [] if isinstance(m, dict)]
    if not M: return None
    st = b.get('sonuc')
    def temiz(t, n=200):
        t = mask(yorum_temiz(t, n)).rstrip(' .')
        for x in gizli: t = t.replace(x, '***')
        return yorum_kes(t, n)
    G = []
    for m in M:                                                    # the photos: each passed expectation's first, at most YORUM_GORSEL
        x = next((x for x in m.get('gorseller') or [] if x in files), None)
        if m.get('durum') == 'gecti' and x and len(G) < YORUM_GORSEL and x not in [y['ad'] for y in G]: G.append({'n': len(G) + 1, 'ad': x, 'dosya': files[x]})
    if st == 'KALDI':                                              # failed with no finding written: the failed expectations, then the question
        L, G = ['UAT' + (f' - test hastası {hasta}' if p == 'cm' and hasta else '')], []
        K = [m for m in M if m.get('durum') == 'kaldi'][:YORUM_EN_FAZLA]
        for m in K:
            t = temiz(m.get('kanit')) or temiz(m.get('madde'))
            x = next((x for x in m.get('gorseller') or [] if x in files), None)
            if x: G.append({'n': len(G) + 1, 'ad': x, 'dosya': files[x]})
            L += [('• ' if len(K) > 1 else '') + t + '.'] + ([f'[Görsel {len(G)}]'] if x else [])
        return {'metin': '\n'.join(L + [YORUM_SORU]), 'gorseller': G, 'tur': 'hata'}
    acik = [m for m in M if m.get('durum') in ('kismi', 'edilemedi')]
    nd = lambda m: YORUM_NEDEN.get(m.get('neden'), 'henüz denenmedi')
    tur = 'gecti' if st == 'GECTI' else 'edilemedi' if st == 'TETKIK_EDILEMEDI' or not any(m.get('durum') == 'gecti' for m in M) else 'kismi'
    own = temiz(b.get('jira_yorum'), 400)                         # the test Claude's own sentence in her way of writing
    if own and not SQL_RE.search(own): t = own + ('' if own[-1:] in '.?!)' else '.')
    elif tur == 'gecti' or not acik: t = 'UAT de test edilmiştir. Sorun gözükmemektedir.'   # Kısmi only from the rules' check: every expectation passed
    elif tur == 'edilemedi':
        ws = list(dict.fromkeys(nd(m) for m in acik)) or ['henüz denenmedi']
        t = f"UAT de test edilemedi ({ws[0]})."
    else:
        parts = [temiz(m.get('madde'), 200) for m in acik[:3]]
        ws = list(dict.fromkeys(nd(m) for m in acik))
        kisa = all(x and len(x) <= 45 and '→' not in x and ':' not in x for x in parts)   # a short name reads well before "hariç"; a long step sentence does not
        t = (f"{', '.join(parts)} hariç UAT de test edilmiştir. Sorun gözükmemektedir. ({'; '.join(ws)}.)" if kisa
             else f"UAT de test edilen kısımlarda sorun gözükmemektedir. Bazı kısımlar denenemedi ({'; '.join(ws)}).")
    if tur == 'edilemedi': G = []
    return {'metin': '\n'.join([t] + [f'[Görsel {x["n"]}]' for x in G]), 'gorseller': G, 'tur': tur}


# ---------- the neighbours' smoke test (user's choice A, 21.11.2026): the other screens that call the changed code (from the code map, at most 3,
# hazir.komsular) are opened once each, one screenshot; the report has them in their own table (screen, path, opened / fault / not opened)
KOMSU = {'gecti': 'Açıldı', 'kaldi': 'Hata var', 'kismi': 'Hata var', 'edilemedi': 'Açılmadı'}


def komsu_tamamla(b, hz):
    """each neighbour the test was given, in the map's order, with its path; one the result does not name is "Açılmadı" (not tried)"""
    got = {_fold(e['ad']): e for e in b.get('komsular') or []}
    out = []
    for h in (hz or {}).get('komsular') or []:
        e = got.pop(_fold(h['ad']), None) or {'ad': h['ad'], 'durum': 'edilemedi', 'not': 'Denenmedi.', 'gorsel': ''}
        out.append(dict(e, yol=_txt(h.get('yol'), 300)))
    b['komsular'] = out + [dict(e, yol=e.get('yol', '')) for e in got.values()]
    names = {_fold(e['ad']) for e in b['komsular']}
    b['ekranlar'] = [e for e in b.get('ekranlar') or [] if not (e['ad'].endswith(' (komşu ekran)') and _fold(e['ad'][:-14]) in names)] \
        + [{'ad': e['ad'] + ' (komşu ekran)', 'durum': e['durum'], 'not': e.get('not', '')} for e in b['komsular']]   # the record's one screen list
    return b


def bos_sonuc(why, card):
    """the result when Claude wrote none (or was not run): every expectation the card names is untested with the reason"""
    exp = (card.get('test_icin') or [])[:8] or ['Maddenin değişikliği']
    return {'rol': '', 'istek': [], 'ozet': '', 'maddeler': [{'madde': e, 'durum': 'edilemedi', 'neden': why} for e in exp], 'ekranlar': [], 'analisteNotlar': []}


def tr_onay(t):
    """the API's time (Turkey's, 'YYYY-MM-DD HH:MM') as the report writes it"""
    t = str(t or '')
    return f'{t[8:10]}.{t[5:7]}.{t[:4]} {t[11:16]}' if len(t) >= 16 else t


def tr_saat(t, fmt='%d.%m.%Y %H:%M'):
    """a moment (epoch seconds) in Turkey's time (UTC+3 all year), whatever the server's own time zone is"""
    return time.strftime(fmt, time.gmtime(t + 3 * 3600))


def rapor(k, b, run, dk=None, kim=None, basla=None, bitis=None):
    """the report body (rapor.html) from the checked result: who started it, request, result, expectations, untested with reasons, screens,
    screenshots, findings. It is the PDF attached under the Jira item: the test's own working notes stay out (UAT writes, notes to the analyst,
    the rules' check; user's decision, 23.11.2026); they stay in sonuc.json and on the page. kim: the name of the person who asked for the test (their Jira sign-in, checked by the server);
    basla, bitis: when the test started and ended (epoch seconds), written in Turkey's time"""
    e = lambda s: html.escape(str(s or ''))
    M = b['maddeler']
    bitis = bitis or time.time()
    gun = lambda t: tr_saat(t, '%d%m%Y')
    zaman = tr_saat(bitis) if not basla else tr_saat(basla) + ' – ' + tr_saat(bitis, '%H:%M' if gun(basla) == gun(bitis) else '%d.%m.%Y %H:%M')
    L = [f'<h1>{e(k)} test raporu</h1>',
         f"<p>{zaman} · UAT{' · rol: ' + e(b.get('rol')) if b.get('rol') else ''}{f' · {dk} dk' if dk is not None else ''}"
         f" · sonuç: <b>{SONUC[b['sonuc']]}</b> ({sum(m['durum'] == 'gecti' for m in M)} / {len(M)} beklenti geçti)</p>"]
    # who: the person who started the test (shown only when known) and the one who did it (always Atlas; user's wish, 16.11.2026)
    L.append('<div class="dk-is">' + (f'<div class="dk-l">Testi başlatan</div><div>{e(kim)}' + (f' · {tr_saat(basla, "%H:%M")}' if basla else '') + '</div>' if kim else '')
             + '<div class="dk-l">Testi yapan</div><div>Atlas</div>'
             + ''.join(f'<div class="dk-l">{n}</div><div>{v}</div>' for n, v in ortam_satirlari(b.get('test_ortami'))) + '</div>')
    if b.get('istek'): L += ['<h2>İstenen (son hali)</h2><ul>'] + [f'<li>{e(i)}</li>' for i in b['istek'] if _txt(i)] + ['</ul>']
    L.append(f"<h2>Sonuç</h2><p>{e(b.get('ozet'))}</p>" + (f"<p><b>{e(b['sonuc_notu'])}</b></p>" if b.get('sonuc_notu') else '') + '<!--tekrar-->')
    pl = b.get('plan')
    if pl:                                                         # the plan the analyst approved before the test (test_plan.py; 16.11.2026)
        L.append('<h2>Onaylanan plan</h2><div class="dk-is">' + (f"<div class=\"dk-l\">Onaylayan</div><div>{e(pl.get('onaylayan'))} · {e(tr_onay(pl.get('onay')))}</div>" if pl.get('onaylayan') else '')
                 + (f"<div class=\"dk-l\">Rol</div><div>{e(pl['rol'])}</div>" if pl.get('rol') else '')
                 + (f"<div class=\"dk-l\">Ekran</div><div>{e(pl.get('ekran'))}{' · ' + e(pl['yol']) if pl.get('yol') else ''}</div>" if pl.get('ekran') or pl.get('yol') else '') + '</div>')
        L.append('<table><tr><th>#</th><th>Yapılacak</th><th>Beklenen</th></tr>' + ''.join(f"<tr><td>{i}</td><td>{e(a.get('is'))}</td><td>{e(a.get('beklenen'))}</td></tr>" for i, a in enumerate(pl.get('adimlar') or [], 1)) + '</table>')
        if pl.get('edilemez'): L += ['<h3>Test edilemeyecek</h3><ul>'] + [f"<li>{e(a.get('kisim'))}{': ' + e(a['neden']) if a.get('neden') else ''}</li>" for a in pl['edilemez']] + ['</ul>']
        if pl.get('veri'): L += ['<h3>Test verisi</h3><ul>'] + [f'<li>{e(v)}</li>' for v in pl['veri']] + ['</ul>']
    if M:                                                          # one card per check (layout D, user's choice 15.11.2026): the result badge, the expectation and
        gd = os.path.join(run, 'g'); have = {os.path.splitext(n)[0]: n for n in (os.listdir(gd) if os.path.isdir(gd) else [])}
        def card(m):                                               # its screen on top, the evidence, the reason as a faint line, the first screenshot small on the right
            ims = [x for x in dict.fromkeys(os.path.splitext(str(x))[0] for x in m.get('gorseller') or []) if x in have]
            nd = ': '.join(x for x in (m.get('neden_etiket') or NEDEN.get(m.get('neden'), ''), m.get('neden_aciklama') or '') if x)
            num = ''.join(f'<span class="tc-g">Görsel {int(x[1:3])}</span>' for x in ims if x[1:3].isdigit())
            return (f'<div class="tc {m["durum"]}-k"><div class="tc-m"><div class="tc-h"><span class="tc-b {m["durum"]}">{DURUM[m["durum"]]}</span>'
                    f'<b>{e(m["madde"])}</b></div>' + (f'<span class="tc-e">{e(m.get("ekran"))}</span>' if m.get('ekran') else '') + f'<p>{e(m.get("kanit"))}</p>'
                    + (f'<p class="tc-n">Neden: {e(nd)}</p>' if nd and m['durum'] != 'gecti' else '')
                    + (f'<p class="tc-n">Kayıt: {e(m["kayit"])}</p>' if m.get('kayit') else '') + (f'<div>{num}</div>' if num else '') + '</div>'
                    + (f'<img class="tc-i" src="g/{e(have[ims[0]])}">' if ims else '<div class="tc-x">görsel yok</div>') + '</div>')
        # the item's expectations, then the user's scenario steps (kaynak "senaryo") under the scenario's own text
        for title, part in (('Plan adımları', [m for m in M if m.get('kaynak') == 'plan']), ('Beklentiler', [m for m in M if m.get('kaynak') == 'madde']),
                            ('Senaryo', [m for m in M if m.get('kaynak') == 'senaryo'])):
            if not part and not (title == 'Senaryo' and b.get('senaryo')): continue
            L.append(f'<h2>{title}</h2>')
            if title == 'Senaryo' and b.get('senaryo'): L.append(f'<div class="tc-s">{e(b["senaryo"])}</div>')
            L += [card(m) for m in part]
    own = [s for s in b.get('ekranlar') or [] if not (b.get('komsular') and s['ad'].endswith(' (komşu ekran)'))]
    if own:
        L.append('<h2>Ekranlar</h2><table><tr><th>Ekran</th><th>Sonuç</th><th>Not</th></tr>')
        L += [f"<tr><td>{e(s['ad'])}</td><td class=\"{s['durum']}\">{DURUM[s['durum']]}</td><td>{e(s.get('not'))}</td></tr>" for s in own]
        L.append('</table>')
    if b.get('komsular'):                                          # the neighbours' smoke test: their own table, a small screenshot each
        gd = os.path.join(run, 'g'); have = {os.path.splitext(n)[0]: n for n in (os.listdir(gd) if os.path.isdir(gd) else [])}
        L.append('<h2>Komşu ekranlar</h2><p class="tc-n">Değişen kodu çağıran diğer ekranlar; her biri için kısa bir açılış denemesi yapıldı.</p>'
                 '<table class="km"><tr><th>Ekran</th><th>Yol</th><th>Sonuç</th><th>Not</th><th>Görsel</th></tr>')
        im = lambda s: f'<img class="km-i" src="g/{e(have[s["gorsel"]])}">' if s.get('gorsel') in have else ''
        L += [f"<tr><td>{e(s['ad'])}</td><td>{e(s.get('yol'))}</td><td class=\"{s['durum']}\">{KOMSU.get(s['durum'], '')}</td><td>{e(s.get('not'))}</td>"
              f"<td>{im(s)}</td></tr>" for s in b['komsular']]
        L.append('</table>')
    G = b.get('gorseller') or []
    if G:
        L.append('<h2>Görseller</h2>')
        last = None
        for x in G:
            if x.get('ekran') and x['ekran'] != last: L.append(f"<h3>{e(x['ekran'])}</h3>"); last = x['ekran']
            f = next((n for n in os.listdir(os.path.join(run, 'g')) if os.path.splitext(n)[0] == os.path.splitext(x['ad'])[0]), None)
            if f: L.append(f'<figure><img src="g/{e(f)}"><figcaption>{e(x.get("aciklama") or x["ad"])}</figcaption></figure>')
    if b.get('bulgular'):
        L.append('<h2>Bulgular</h2>')
        for f in b['bulgular']:
            if not isinstance(f, dict): continue
            L.append(f"<h3>{e(f.get('baslik'))} ({e(ONEM_AD.get(f.get('onem'), f.get('onem')))}{', istek dışı' if f.get('kapsam') == 'disi' else ', maddeyle ilgisi belirsiz' if f.get('kapsam') == 'belirsiz' else ''})</h3><p><b>Adımlar:</b> {e(f.get('adimlar'))}</p>"
                     f"<p><b>Beklenen:</b> {e(f.get('beklenen'))}</p><p><b>Görülen:</b> {e(f.get('gorulen'))}</p>")
            for x in f.get('gorseller') or []:                     # the finding's own screenshots, under it
                n = next((n for n in (os.listdir(os.path.join(run, 'g')) if os.path.isdir(os.path.join(run, 'g')) else []) if os.path.splitext(n)[0] == x), None)
                if n: L.append(f'<figure><img src="g/{e(n)}"><figcaption>{e(f.get("baslik"))}</figcaption></figure>')
    p = os.path.join(run, 'rapor.html')
    with open(p, 'w', encoding='utf-8') as f: f.write('\n'.join(L))
    return p


# ---------- the jobs

def _setting(name, default): return srv.S.get(name, default)


def yazma_ac(k, p, roles):
    """MM and CM Admin tests save on UAT (user's decision, 16.11.2026): the browser's guard (tarayici/engel.cjs) lets a role's write requests
    through while its output folder holds a yazma-acik-<KEY> file (one per job; older than 45 minutes it no longer counts). In CM every test
    role gets one (22.11.2026, user's decision; the yetkili browser only, earlier the same day): a save with no patient number (a filter, a
    personal setting, Özellik Aç / Kapat) passes and is restored by the test. External systems stay cut. The documentation job never writes
    one. Returns the files, removed by yazma_kapat when the job ends"""
    if not PROJE[p]['kayit']: return []
    out = []
    for r in roles:
        d = os.path.join(srv.GORSEL, r); os.makedirs(d, exist_ok=True)
        f = os.path.join(d, f'yazma-acik-{k}')
        with open(f, 'w', encoding='utf-8') as h: h.write(time.strftime('%Y-%m-%d %H:%M:%S'))
        out.append(f)
    if out: srv.log(f"test {k}: tarayıcıda yazma açık ({', '.join(roles)})")
    return out


def yazma_kapat(files):
    for f in files:
        try: os.remove(f)
        except OSError: pass


def kayit_ac(k, roles, temiz=None):
    """the test's screen recording and live stream (27.11.2026): while a role's output folder holds kayit-acik-<KEY>, the browser's page
    script (tarayici/kayit.cjs) records each tab it opens into kayit-<KEY>/ and writes its live frame there. One file per Claude round:
    removed (yazma_kapat) when the round ends, so the recordings stop and are saved. temiz (the job's start): an earlier job's folder goes.
    Returns the files"""
    out = []
    for r in roles:
        d = os.path.join(srv.GORSEL, r); os.makedirs(d, exist_ok=True)
        if temiz: shutil.rmtree(os.path.join(d, f'kayit-{k}'), ignore_errors=True)
        f = os.path.join(d, f'kayit-acik-{k}')
        with open(f, 'w', encoding='utf-8') as h: h.write(time.strftime('%Y-%m-%d %H:%M:%S'))
        out.append(f)
    return out


def hasta_serbest(k, roles):
    """test and documentation jobs may open and save on any UAT patient (user's decision, 22.11.2026: UAT patients are not real): the
    browser's guard (tarayici/engel.cjs hastaSerbest) lifts its single test patient rule while the role's output folder holds a
    hasta-serbest-<KEY> file. Returns the files, removed by yazma_kapat when the job ends. A guide job never writes one.
    (The read-only patient mode of 16.11.2026, hasta_sec and okuma-hasta-<KEY>, is gone.)"""
    out = []
    for r in roles:
        d = os.path.join(srv.GORSEL, r); os.makedirs(d, exist_ok=True)
        try: os.remove(os.path.join(d, f'okuma-hasta-{k}'))     # an older run's read-only patient file
        except OSError: pass
        f = os.path.join(d, f'hasta-serbest-{k}')
        with open(f, 'w', encoding='utf-8') as h: h.write(time.strftime('%Y-%m-%d %H:%M:%S'))
        out.append(f)
    return out


# ---------- recipes: what a test learnt about a screen, for the next job on that screen (state/tarifler/<project>/<screen>.json, not in git)

def _fold(s): return str(s or '').lower().translate(str.maketrans('ıİçÇğĞöÖşŞüÜ', 'iiccggoossuu'))


def _tarif_f(p, ad): return os.path.join(srv.STATE, 'tarifler', p, (re.sub(r'[^a-z0-9]+', '_', _fold(ad)).strip('_') or 'ekran')[:80] + '.json')


def ilgisiz_bulgular(p, ekranlar):
    """the findings analysts marked as not the item's on these screens in earlier tests (codemap_api.hafiza_yaz; 28.11.2026), newest first,
    at most 10: the test writes the same one as "disi", not as "belirsiz" """
    try:
        with open(os.path.join(srv.STATE, 'bulgu-hafiza', p + '.json'), encoding='utf-8') as fh: L = json.load(fh)
    except (OSError, ValueError): return []
    E = {_fold(e) for e in ekranlar if e}
    out = []
    for x in reversed(L if isinstance(L, list) else []):
        if isinstance(x, dict) and E & {_fold(e) for e in x.get('ekranlar') or []}:
            out.append({'baslik': _txt(x.get('baslik'), 300), 'gorulen': _txt(x.get('gorulen'), 400), 'madde': _txt(x.get('madde'), 20), 'tarih': _txt(x.get('tarih'), 20)})
        if len(out) >= 10: break
    return out


def tarif_oku(p, ad):
    try: t = json.load(open(_tarif_f(p, ad), encoding='utf-8'))
    except (OSError, ValueError): return None
    return t if isinstance(t, dict) else None


def tarif_diger(p, text, skip):
    """the recipes of screens the item's text names but its prepared screens do not have (MM and CM Admin items often have no prepared screen;
    a screen the data is entered on): at most 5"""
    d, t, out = os.path.dirname(_tarif_f(p, 'x')), _fold(text), []
    for f in sorted(os.listdir(d)) if os.path.isdir(d) else []:
        try: r = json.load(open(os.path.join(d, f), encoding='utf-8'))
        except (OSError, ValueError): continue
        ad = _fold(r.get('ekran')) if isinstance(r, dict) else ''
        if len(ad) >= 5 and ad not in skip and ad in t: out.append(r)
        if len(out) == 5: break
    return out


def tarif_yaz(A, k, p, b):
    """keeps Claude's recipes (masked, cut) of the screens on which an expectation passed and, when the run had a pass, of the screens it only
    went through (the screen the data was entered on); a screen none of whose expectations passed keeps its older recipe"""
    M = b.get('maddeler') or []
    ok = {_fold(m.get('ekran')) for m in M if m.get('durum') == 'gecti'}
    bad = {_fold(m.get('ekran')) for m in M} - ok
    n = 0
    for t in (b.get('tarif') or []) if ok else []:
        ad = _txt(t.get('ekran'), 120) if isinstance(t, dict) else ''
        d = {a: _txt(t.get(a), c) for a, c in (('rol', 40), ('yol', 400), ('veri', 500), ('ipucu', 500)) if _txt(t.get(a))} if ad and _fold(ad) not in bad else {}
        if not d: continue
        d = dict(A.masked(d), ekran=ad, madde=k, tarih=srv.tr_now('%d.%m.%Y'))
        f = _tarif_f(p, ad)
        try:
            os.makedirs(os.path.dirname(f), exist_ok=True)
            with open(f + '.tmp', 'w', encoding='utf-8') as h: json.dump(d, h, ensure_ascii=False, indent=1)
            os.replace(f + '.tmp', f); n += 1
        except OSError as e: srv.log(f'test {k}: tarif yazılamadı ({e})')
    if n: srv.log(f'test {k}: {n} ekranın tarifi saklandı')


ROL_AD = {'doktor': 'Doktor', 'hemsire': 'Hemşire', 'eczane': 'Eczane', 'depo': 'Depo', 'admin': 'CM Admin', 'yetkili': 'Yetkili'}


def test_ortami(p, B, roles, oku=None):
    """the test's users for the report's top box (user's wish, 16.11.2026): role and user name of each role used, the facility and, in CM, the
    test patient. From the browser's state (baslat.mjs writes the user name and the facility; never a password)"""
    R = (B or {}).get('roller') or {}
    kul = [R[r]['kullanici'] if (R.get(r) or {}).get('kullanici') else ROL_AD.get(r, r) for r in roles]     # only the user code (user's decision, 16.11.2026)
    kurum = next((R[r]['kurum'] for r in roles if (R.get(r) or {}).get('kurum')), '')
    out = {'kullanici': ', '.join(kul), 'kurum': kurum}
    if p == 'cm' and (B or {}).get('hasta'): out['hasta'] = ', '.join(B['hasta'])
    if oku: out['okuma'] = ', '.join(oku) + ' (yalnız bakıldı, kayıt yapılmadı)'      # an older record's read-only patients (mode removed 22.11.2026)
    return {a: v for a, v in out.items() if v}


def ortam_satirlari(o):
    """the rows of test_ortami for a report box: (label, html)"""
    e = lambda s: html.escape(str(s or ''))
    return [(n, e(o[a])) for a, n in (('kullanici', 'Test kullanıcısı'), ('kurum', 'Kurum'), ('hasta', 'Test hastası'),
                                      ('okuma', 'Salt okunur açılan hasta')) if (o or {}).get(a)]


def _mcp(run, g, roles, vt, video=False):
    """the job's MCP config: one browser per role (through gorsel_mcp.py: numbered screenshots into g/) and the read-only database when on.
    video: a test's frames after each action go to <run>/video/ (the live view and the test's video; 27.11.2026)"""
    m = os.path.join(run, 'mcp.json')
    json.dump({'mcpServers': {**{f'tarayici_{r}': {'command': srv.PY, 'args': ['-I', os.path.join(srv.HERE, 'gorsel_mcp.py'), '--url', f'http://127.0.0.1:{p}/mcp',
                                                                             '--dir', os.path.join(srv.GORSEL, r), '--out', g]
                                                                    + (['--video', os.path.join(run, 'video')] if video else [])}
                                 for r, p in roles.items()},
                              **(vt.mcp() if vt else {})}}, open(m, 'w', encoding='utf-8'))
    return m


def _vt(what, yaz=None):
    """the job's UAT database broker; yaz (the run folder) also lets Claude write MM test data (MM items only; user's decision, 16.11.2026)"""
    K = getattr(srv, 'MerkezAraci', None)
    return K.opened(what, yaz) if K else None


# ---------- the job's live progress (the page's Testler > Akış; 21.11.2026): state/test-akis/<KEY>[.dok].json, written here while the job
# runs, read by the API (olaylar: akis; test-akis/<KEY>; test-gorsel/<KEY>/<file>). What it holds is kept narrow on purpose (KVKK):
#   - the phases are the runner's own (ASAMA), with the second each began;
#   - an event is a tool call turned into a kind (OLAY): never an address, an element's text, a query or a patient number;
#   - the steps are sonuc.json's expectations as the record will take them (cut, masked); before Claude wrote any, the approved plan's steps;
#   - a screenshot is listed as showable ("ok") only once the job's own output names it (sonuc.json, dokuman.html): the picture the model
#     takes, looks at and retakes because a name could be read is not shown in between. The API serves only the listed, showable files.
#   - the test's live screen (user's decision, 27.11.2026: the testers want to watch the form being filled, smooth as a live stream):
#     canli names the roles whose browser streams now (tarayici/kayit.cjs writes kayit-<KEY>/canli.jpg up to 8 times a second) and the
#     last action ("Tıklandı: Kaydet"); the API streams the frames (test-canli, MJPEG) only while the job runs. When the test ends its
#     screen recordings are listed for the player (video_topla; video: "hazirlaniyor", then {parca, sn, kb} or "yok").

ASAMA = {'test': ('hazirlik', 'tarayici', 'istek', 'adimlar', 'kapanis', 'rapor'), 'dok': ('hazirlik', 'tarayici', 'yazim', 'rapor')}
GORSEL_DOSYA = re.compile(r'[A-Za-z0-9][\w.-]{0,79}\.(?:png|jpe?g|gif|webp)')
OLAY = {'browser_navigate': 'git', 'browser_navigate_back': 'git', 'browser_click': 'tikla', 'browser_type': 'yaz', 'browser_fill_form': 'yaz',
        'browser_select_option': 'yaz', 'browser_press_key': 'yaz', 'browser_snapshot': 'oku', 'browser_hover': 'uzerine', 'browser_wait_for': 'bekle',
        'browser_console_messages': 'konsol', 'gorsel_al': 'gorsel', 'pdf_al': 'pdf', 'pdf_oku': 'pdf', 'pdf_gorsel': 'gorsel', 'hasta_sec': 'hasta',
        'sorgu': 'sorgu', 'nesne_ara': 'sozluk', 'tablo_yapisi': 'sozluk', 'kaynak': 'kaynak', 'veri_yaz': 'veriyaz'}
OLAY_EN_FAZLA = 60


def olay_turu(name, a):
    """a tool call as the live view's event: (kind, role, name) or None. Only the kind, the browser's role and, for a screenshot, its own short
    name ([a-z0-9_]); nothing else of the call is kept"""
    a = a if isinstance(a, dict) else {}
    m = re.fullmatch(r'mcp__tarayici_([a-z]{1,12})__(\w+)', str(name or ''))
    if m:
        tur = OLAY.get(m.group(2), 'tarayici')
        ad = a.get('ad') if tur == 'gorsel' and isinstance(a.get('ad'), str) and re.fullmatch(r'[a-z0-9_]{1,40}', a['ad']) else ''
        if tur == 'hasta': tur = 'hasta_test' if a.get('hasta') == 'test' else 'hasta_oku'
        return tur, m.group(1), ad
    m = re.fullmatch(r'mcp__veritabani__(\w+)', str(name or ''))
    if m: return OLAY.get(m.group(1), 'sorgu'), '', ''
    f = str(a.get('file_path') or '').replace('\\', '/').lower()
    if name == 'Read':
        if f.endswith('/madde.json'): return 'madde', '', ''
        if f.endswith('.pdf'): return 'pdfoku', '', ''
        if '/jira/' in f: return 'resim', '', ''
        if f.endswith(('.png', '.jpg', '.jpeg')): return 'bak', '', ''
        return None
    if name in ('Write', 'Edit'):
        return ('sonuc', '', '') if f.endswith('/sonuc.json') else ('belge', '', '') if f.endswith(('/dokuman.html', '/ozet.txt')) else None
    if name in ('Bash', 'PowerShell') and 'codemap.py' in str(a.get('command') or ''): return 'harita', '', ''
    return None


class Akis:
    """one job's live progress file. asama(): the runner's phase; olay(): Claude's stream events (codemap_server.claude_stream); bitir(): the
    end. A failed write is logged once and never stops the job"""

    def __init__(self, k, kind, run, g, ts0, plan=None, masked=None):
        self.k, self.kind, self.run, self.g, self.t0 = k, kind, run, g, ts0
        self.masked = masked or (lambda v: v)
        self.f = os.path.join(srv.STATE, 'test-akis', k + ('.dok' if kind == 'dok' else '') + '.json')
        self.d = {'key': k, 'is': kind, 'run': os.path.basename(run), 'bas_ts': int(ts0), 'asama': '', 'gecis': [], 'adimlar': [], 'olaylar': [],
                  'gorseller': [], 'tur': 0, 'plan': bool(plan)}
        self.kare_sig, self.son_islem, self.kayit = None, None, False
        self.plan = [{'madde': ' → '.join(x for x in (_txt(a.get('is'), 300), _txt(a.get('beklenen'), 300)) if x), 'durum': 'bekliyor', 'kaynak': 'plan'}
                     for a in (plan or {}).get('adimlar') or [] if isinstance(a, dict)]
        self.d['adimlar'] = list(self.plan)
        self.sig, self.yazildi, self.hata, self.claude, self.okundu, self.adlar, self.mesaj = None, 0, False, False, False, set(), set()
        self.yaz(True)

    def sn(self): return max(0, int(time.time() - self.t0))

    def yaz(self, simdi=False):
        """the file, at most once a second (simdi: now)"""
        if not simdi and time.time() - self.yazildi < 1: return
        try:
            os.makedirs(os.path.dirname(self.f), exist_ok=True)
            with open(self.f + '.tmp', 'w', encoding='utf-8') as h: json.dump(self.d, h, ensure_ascii=False)
            os.replace(self.f + '.tmp', self.f)
            self.yazildi = time.time()
        except OSError as e:
            if not self.hata: self.hata = True; srv.log(f'{self.kind} {self.k}: canlı akış yazılamadı ({e})')

    def asama(self, ad, simdi=True):
        """a phase begins (only forward: a later phase is never left for an earlier one)"""
        A = ASAMA[self.kind]
        if ad not in A or (self.d['asama'] in A and A.index(ad) <= A.index(self.d['asama'])): return
        self.d['asama'] = ad; self.d['gecis'].append([ad, self.sn()])
        self.claude = ad in ('istek', 'adimlar', 'kapanis', 'yazim')
        self.yaz(simdi)

    def olay(self, ev):
        """one stream event of the job's Claude: a turn is counted (one per message), a tool call becomes an event (the same kind in a row is
        counted, not repeated); after each message and each tool result the result file and the screenshot folder are looked at"""
        if ev.get('type') not in ('assistant', 'user'): return
        if ev['type'] == 'assistant':
            msg = ev.get('message') or {}
            if msg.get('id') not in self.mesaj: self.mesaj.add(msg.get('id')); self.d['tur'] += 1
            for c in msg.get('content') or []:
                if not isinstance(c, dict) or c.get('type') != 'tool_use': continue
                o = olay_turu(c.get('name'), c.get('input'))
                if not o: continue
                L = self.d['olaylar']
                if L and L[-1][1:4] == list(o) and not o[2]: L[-1][0] = self.sn(); L[-1][4] += 1
                else: L.append([self.sn(), *o, 1])
                del L[:-OLAY_EN_FAZLA]
        self.tara(); self.yaz()

    def tara(self, son=None):
        """the steps from sonuc.json (when it changed and can be read) and the screenshots on disk. son: the checked result (duzelt) at the end"""
        b = son
        if b is None and self.kind == 'test':
            p = os.path.join(self.run, 'sonuc.json')
            try: st = os.stat(p); sig = (st.st_mtime_ns, st.st_size)
            except OSError: sig = None
            if sig and sig != self.sig:
                try: b = sonuc_oku(p); self.sig = sig; self.okundu = True
                except (OSError, ValueError): b = None              # half written: the next look takes it
        adlar = None
        if isinstance(b, dict):
            eski = {(i, a.get('madde')): a for i, a in enumerate(self.d['adimlar'])}
            A = []
            for i, m in enumerate(x for x in _list(b.get('maddeler')) if isinstance(x, dict) and _txt(x.get('madde'))):
                d = m.get('durum') if m.get('durum') in DURUM else 'edilemedi'
                if son is None and d == 'edilemedi' and m.get('neden') in ('sure_doldu', None, ''): d = 'bekliyor'   # the placeholder written first
                a = {'madde': _txt(m.get('madde'), 400), 'durum': d, 'ekran': _txt(m.get('ekran'), 200), 'kanit': _txt(m.get('kanit'), 400) if d != 'bekliyor' else '',
                     'kaynak': m.get('kaynak') if m.get('kaynak') in ('madde', 'senaryo', 'plan') else 'madde',
                     'gorsel': [x for x in (os.path.splitext(str(n).split('/')[-1])[0] for n in _list(m.get('gorseller'))) if re.fullmatch(r'[a-z0-9_]{1,60}', x)][:10]}
                if d in ('kismi', 'edilemedi') and m.get('neden') in NEDEN: a['neden'] = 'Kalan kısmı denenmedi' if d == 'kismi' and m['neden'] == 'denenmedi' else NEDEN[m['neden']]
                if son is None and m.get('neden') == 'sure_doldu': a['neden'] = 'Deneniyor'   # a partly tried step: the placeholder is not "time ran out" while the run goes on (22.11.2026)
                a = self.masked({x: v for x, v in a.items() if v})
                o = eski.get((i, a.get('madde')))
                if d != 'bekliyor': a['t'] = o['t'] if o and o.get('durum') == d and 't' in o else self.sn()
                A.append(a)
            if A or son is not None: self.d['adimlar'] = A
            adlar = {x for a in A for x in a.get('gorsel', [])} | {os.path.splitext(str(x.get('ad', '')))[0] for x in _list(b.get('gorseller')) if isinstance(x, dict)} \
                | {x for f in _list(b.get('bulgular')) if isinstance(f, dict) for x in _list(f.get('gorseller')) if isinstance(x, str)} \
                | {os.path.splitext(str(x))[0] for e in _list(b.get('komsular')) if isinstance(e, dict) for x in _list(e.get('gorsel')) if isinstance(x, str)}
        elif self.kind == 'dok':
            try: adlar = {os.path.splitext(n)[0] for n in re.findall(r'<img\b[^>]*?\bsrc=["\']g/([\w.-]+)["\']', open(os.path.join(self.run, 'dokuman.html'), encoding='utf-8').read(), re.I)}
            except OSError: adlar = None
        if adlar is not None: self.adlar = adlar
        ok, eski = self.adlar, {x['dosya']: x for x in self.d['gorseller']}
        G = []
        for n in sorted(os.listdir(self.g)) if os.path.isdir(self.g) else []:
            if not GORSEL_DOSYA.fullmatch(n): continue
            try: m = int(os.stat(os.path.join(self.g, n)).st_mtime)
            except OSError: continue
            o = eski.get(n) or {}
            G.append({'ad': os.path.splitext(n)[0], 'dosya': n, 'm': m, 't': o.get('t', self.sn()), **({'ok': 1} if os.path.splitext(n)[0] in ok else {})})
        self.d['gorseller'] = G
        if self.kind == 'test' and son is None and self.claude: self.canli()
        if self.claude and self.kind == 'test' and self.okundu and self.d['adimlar']:     # Claude wrote its expectations: the steps, then the closing
            self.asama('kapanis' if all(a['durum'] != 'bekliyor' for a in self.d['adimlar']) else 'adimlar', False)

    def canli(self):
        """the live screen: canli {roller: the roles whose stream moved in the last 30 s, r: the one to show (the last action's, else the
        newest), y / yr / t: the last action, its role and second}. The frames themselves stay in the role's folder (API test-canli)"""
        R, G = [], getattr(srv, 'GORSEL', '')
        for r in (os.listdir(G) if G and os.path.isdir(G) else []):
            try: m = os.stat(os.path.join(G, r, f'kayit-{self.k}', 'canli.jpg')).st_mtime
            except OSError: continue
            if time.time() - m < 30 and re.fullmatch(r'[a-z0-9_]{1,20}', r): R.append((m, r))
        if not R: return
        self.kayit = True
        try: sig = tuple(sorted((e.name, e.stat().st_size) for e in os.scandir(os.path.join(self.run, 'video')) if e.name.endswith('.jsonl')))
        except OSError: sig = ()
        if sig != self.kare_sig:
            self.kare_sig = sig
            L = [x for x in video_satirlari(self.run) if not x.get('g')]
            self.son_islem = L[-1] if L else None
            self.d['kare'] = len(L)
        R.sort(reverse=True)
        x, roller = self.son_islem, [r for _, r in R]
        c = {'roller': roller, 'r': x['r'] if x and x.get('r') in roller else roller[0]}
        if x: c.update(y=_txt(x.get('y'), 120), yr=x.get('r', ''), t=max(0, int(x['t'] / 1000 - self.t0)))
        self.d['canli'] = self.masked(c)

    def bitir(self, son='bitti', sonuc=None, b=None):
        """the job ended (bitti / hata / durduruldu): the last steps and screenshots (b: the checked result), its length and overall result"""
        try:
            if b is not None or self.kind == 'dok': self.tara(b)
        except Exception as e: srv.log(f'{self.kind} {self.k}: canlı akışın son hali okunamadı ({type(e).__name__}: {e})')
        self.claude = False
        self.d.pop('canli', None)
        self.d.update(son=son, sure=self.sn(), **({'sonuc': sonuc} if sonuc else {}))
        if self.kind == 'test' and son == 'bitti' and self.kayit: self.d['video'] = 'hazirlaniyor'
        self.yaz(True)


def test_one(k):
    if not KEY.fullmatch(k): raise RuntimeError('madde anahtarı geçersiz')
    claude = shutil.which('claude')
    if not claude: raise RuntimeError('claude komutu yok')
    A = api()
    local = bool(srv.S.get('TarayiciYerel'))                      # a local try-out: the working copy is not pulled, the page is not published
    if not local: srv.update_tool()
    x = A.jira_items()['by'].get(k) or {}
    apps = apps_of(x); p = proje_of(apps)
    if not PROJE[p]['test']: raise RuntimeError('yalnız E-Nabız olan madde test edilmez (yalnız dokümantasyonu yazılır)')
    ts0 = time.time()                                              # the test's start, for the report's time line (Turkey's time)
    rid = srv.tr_now('%Y%m%d-%H%M%S', ts0)
    run = os.path.join(srv.TEST_RUNS, k, rid); g = os.path.join(run, 'g'); os.makedirs(g, exist_ok=True)
    srv.test_status(k, durum='calisiyor', basla=srv.tr_now(t=ts0), bas_ts=int(ts0), bekliyor=None, hata=None)
    card = A.item_card(k, {})
    sen = senaryo(k)
    who = senaryo(k, 'baslatan', 80) or 'Atlas'
    pl = onay_plan(k)
    t0 = time.time()
    ak = Akis(k, 'test', run, g, ts0, pl, A.masked)                # the page's live view of this run
    ak.asama('hazirlik')
    use = srv.BrowserUse(f'test {k}')
    try: _test(k, A, x, apps, p, run, g, card, sen, who, ts0, t0, use, local, claude, pl, ak)
    except BaseException as e: ak.bitir('durduruldu' if isinstance(e, srv.Stopped) else 'hata'); raise
    finally: use.close()                                           # the roles' sessions and containers close when no other job uses them


def _test(k, A, x, apps, p, run, g, card, sen, who, ts0, t0, use, local, claude, pl=None, ak=None):
    use.add(list(PROJE[p]['roller'] or ()))                       # MM and CM Admin sign in while the item is prepared
    hz = hazir(k, x, card, p)
    srv.log(f'test {k}: hazır bilgi {time.time() - t0:.0f} sn ({len(hz.get("ekranlar", []))} ekran)')
    item = {'kart': card, 'hazir': hz, 'onceki_testler': onceki(A, k)}
    try: jimg = [] if local else srv.jira_images(k, os.path.join(run, 'jira'), last=4)   # read by Claude only: not evidence, not in the report
    except Exception as e: jimg = []; srv.log(f'test {k}: Jira resimleri alınamadı ({type(e).__name__}: {e})')   # the test goes on without them
    if jimg: item['jira_resimleri'] = ['jira/' + n for n in jimg]
    if 'en' in apps and p == 'cm': item['test_disi'] = EN_NOTE
    if sen: item['senaryo'] = sen
    if pl: item['plan'] = pl
    with open(os.path.join(run, 'madde.json'), 'w', encoding='utf-8') as f: json.dump(item, f, ensure_ascii=False, indent=1)
    cut, rc = None, 0
    ist = hz.get('istek') or {}
    if not hz['ekranlar'] and not (card.get('teknik') or {}).get('commitler') and not card.get('test_icin') and not sen and not pl and len(_txt(ist.get('aciklama'))) < 40 and not ist.get('yorumlar'):
        # nothing to test from: no screen, no commit, no test step, no request text. Claude is not run (it only found this out in 1-2
        # minutes before). An item with a written request is tested from it (DEMO-7460: CM Admin screens described, no commit found)
        b = bos_sonuc('belirsiz_istek', card)
        b['ozet'] = 'Maddede test edilecek ekran, commit ya da test adımı yok: test edilemedi.'
        b['analisteNotlar'] = ["Hangi ekranların test edileceği ve değişikliğin UAT'a çıkıp çıkmadığı maddeye yazılmalı."]
    else:
        need = roles_needed(p, hz, card, ' '.join(x for x in (sen, (pl or {}).get('rol'), (pl or {}).get('yol')) if x), prep=True)
        use.add(need)
        if ak: ak.asama('tarayici')
        B, roles = wait_roles(p, use.parts, need)
        if not roles: raise RuntimeError(no_role(p, B, need))
        srv.log(f"test {k}: tarayıcı hazır ({', '.join(roles)}, {time.time() - t0:.0f} sn)")
        if p == 'cm' and not B.get('hasta'): raise RuntimeError('tarayıcıda test hastası tanımlı değil (ATLAS_HASTA)')
        vt, yaz, oku = _vt(f'test {k}', run if p == 'mm' else None), [], []
        serbest = hasta_serbest(k, roles)
        try:
            on = {p, 'vt' if vt else 'vtyok', 'vtyaz' if vt and vt.yaz else 'vtyazyok', 'plan' if pl else 'planyok'} | ({'senaryo'} if sen else set()) | ({'resim'} if jimg else set())
            t = bolum(open(os.path.join(srv.HERE, 'is-test.md'), encoding='utf-8').read(), on)
            # a local try-out on Windows: the prompt names the command as "python" (measured 21.11.2026: PowerShell asks for approval of
            # & "<full path>" -I codemap.py … whatever the allowed pattern is, and the expectation that needed the map went untested)
            t = doldur(t, {'KEY': k, 'RUN': run, 'PY': 'python' if os.name == 'nt' else srv.PY, 'PROJE': PROJE[p]['ad'], 'ROLLER': roller_metni(roles, hz), **adres(p, B),
                           'SENARYO': sen.replace('```', "'''"), 'YORUM_DILI': yorum_dili()})
            if item.get('test_disi'): t += '\n\n## E-Nabız\n\n' + EN_NOTE + '\n'
            t = kurallar('test') + '\n\n' + t                     # the binding rules first (22.11.2026)
            srv.S.setdefault('TestModel', 'sonnet'); srv.S.setdefault('TestEffort', 'high')
            yaz = yazma_ac(k, p, roles)
            if ak: ak.asama('istek')
            t1 = time.time()
            vid = bool(_setting('TestVideo', True))
            kay = kayit_ac(k, roles, True) if vid else []
            if vt and vid: vt.kayit = os.path.join(run, 'video')   # the queries that prove a save are kept for the video's window (vt_satirlari)
            rc = srv.run_claude(claude, t, f'test {k}', mcp=_mcp(run, g, roles, vt, vid),
                                tools=[f'mcp__tarayici_{r}' for r in roles] + (['mcp__veritabani'] if vt else []),
                                turns=_setting('TestMaxTurns', 120), pre='Test', limit=TAKILMA_DK * 60, izle=ak.olay if ak else None)
            yazma_kapat(kay)                                       # the round's recordings end (tarayici/kayit.cjs stops and saves them)
            if rc != 124 and not (rc and srv.claude_why()):        # the rules' check, and one more round with what is missing (22.11.2026); not when the account stopped Claude
                try: eks = denetle(duzelt(copy.deepcopy(sonuc_oku(os.path.join(run, 'sonuc.json'))), g), hz, pl, g, vt.kayit if vt else None)   # as the final check sees it (24.11.2026)
                except (OSError, ValueError): eks = ['sonuc.json yazılmadı ya da geçerli bir JSON nesnesi değil (kural 19).']
                tur = 0
                while eks and tur < EKSIK_TUR:                     # again, with no time limit (28.11.2026: a run was cut at 15 minutes with three half-tried expectations)
                    tur += 1
                    srv.log(f'test {k}: eksik {len(eks)}, Claude bir kez daha ({tur}. ek tur)')
                    kay = kayit_ac(k, roles) if vid else []
                    rc = srv.run_claude(claude, t + eksik_metni(eks, run), f'test {k} (eksikler {tur})', mcp=_mcp(run, g, roles, vt, vid),
                                        tools=[f'mcp__tarayici_{r}' for r in roles] + (['mcp__veritabani'] if vt else []),
                                        turns=_setting('TestMaxTurns', 120), pre='Test', limit=TAKILMA_DK * 60, izle=ak.olay if ak else None)
                    yazma_kapat(kay)
                    if rc == 124: rc = 0; break                    # the earlier result stands; this round hung
                    if rc and srv.claude_why(): break
                    try: eks = denetle(duzelt(copy.deepcopy(sonuc_oku(os.path.join(run, 'sonuc.json'))), g), hz, pl, g, vt.kayit if vt else None)   # as the final check sees it (24.11.2026)
                    except (OSError, ValueError): eks = ['sonuc.json yazılmadı ya da geçerli bir JSON nesnesi değil (kural 19).']
        finally:
            if vt: vt.close()
            yazma_kapat(yaz + serbest + locals().get('kay', []))
        cut = 'sure_doldu' if rc == 124 else None
        res = os.path.join(run, 'sonuc.json')
        try: b = sonuc_oku(res)
        except (OSError, ValueError) as e:
            bozuk = os.path.isfile(res)                            # written, but not a JSON object
            if bozuk: srv.log(f'test {k}: sonuc.json okunamadı ({type(e).__name__}: {e})')
            if rc and rc != 124 and srv.claude_why(): raise RuntimeError(srv.claude_why())    # the account stopped Claude: the reason, no record (24.11.2026)
            b, cut = bos_sonuc('sure_doldu' if rc == 124 else 'arac_hatasi', card), cut or ('arac_hatasi' if rc or bozuk else None)
            b['ozet'] = ('Test sonucu okunamadı: sonuç dosyası geçerli değil' if bozuk else 'Test sonucu yazılamadan bitti') + (' (takıldı, durduruldu)' if rc == 124 else f' (Claude çıkış {rc})' if rc else '') + '.'
    if ak: ak.asama('rapor')
    b = duzelt(b, g, cut)
    if locals().get('t1'):                                         # Claude ran: what is still missing is said in the result, never "Geçti"
        b['eksik'] = denetle(b, hz, pl, g)[:20]
        if not b['eksik']: b.pop('eksik')
        elif b['sonuc'] == 'GECTI':
            b['sonuc'] = 'KISMI'
            b['sonuc_notu'] = (b['sonuc_notu'] + ' ' if b.get('sonuc_notu') else '') + f"Test zorunlu kuralların {len(b['eksik'])} denetiminde eksik kaldığı için sonuç Kısmi sayıldı."
    komsu_tamamla(b, hz)
    if locals().get('roles'): b['test_ortami'] = test_ortami(p, B, roles, locals().get('oku'))
    try: tarif_yaz(A, k, p, b)
    except Exception as e: srv.log(f'test {k}: tarif saklanamadı ({type(e).__name__}: {e})')
    b.pop('tarif', None)
    if sen: b['senaryo'] = sen
    if pl: b['plan'] = pl
    dk = srv.job_minutes(k)
    with open(os.path.join(run, 'sonuc.json'), 'w', encoding='utf-8') as f: json.dump(b, f, ensure_ascii=False, indent=1)
    b.update(ortam='UAT', baslatan=who, kaynak='atlas', sure_dk=dk, **({'hesap': 'kisi'} if srv.own_claude() else {}))   # only that: never the key
    rec = A.save_run(k, b)                                         # shape check and mask, as for Merkez's runs; asks for a map rebuild
    # the test ends without a PDF (user's decision, 21.11.2026): the report body stays in the run's folder with the record's id, and the
    # PDF is printed from it when the page asks (pdf_one)
    rapor(k, b, run, dk, kim=b.get('baslatan') if b.get('baslatan') not in (None, '', 'Atlas') else None, basla=ts0, bitis=time.time())
    with open(os.path.join(run, 'kayit.json'), 'w', encoding='utf-8') as f: json.dump({'id': rec['id']}, f)
    try:                                                           # the comment Yazılımcıya geri gönder brings ready (a failure never fails the test)
        yo = jira_yorum(b, p, ((locals().get('B') or {}).get('hasta') or [''])[0] if p == 'cm' else '', A.mask, g)
        if yo:
            with open(os.path.join(run, 'yorum.json'), 'w', encoding='utf-8') as f: json.dump(yo, f, ensure_ascii=False)
    except Exception as e: srv.log(f'test {k}: Jira yorumu hazırlanamadı ({type(e).__name__}: {e})')
    if ak: ak.bitir('bitti', b['sonuc'], b)                         # before the state: the page asks for the finished run's steps at once
    srv.test_status(k, durum='bitti', bitis=srv.tr_now(), sonuc=b['sonuc'], id=rec['id'], pdf=None, pdf_is=None, dk=dk)
    srv.log(f"test {k} {rec['id']} {b['sonuc']} ({time.time() - t0:.0f} sn)")
    srv.map_publish(None)                                          # the page takes the run now (the API's own rebuild found the lock taken)
    if ak and ak.d.get('video') == 'hazirlaniyor':                 # the test's video, after the record: the page shows "hazırlanıyor" until then
        v = None
        try: v = video_topla(k, run, ts0, b, A.mask)
        except Exception as e: srv.log(f'video {k}: hazırlanamadı ({type(e).__name__}: {e})')
        ak.d['video'] = v or 'yok'; ak.yaz(True)
        if v and _setting('TestAnlatim', True):                    # then its narration (28.11.2026): the video plays meanwhile, the sentences come when ready
            v['anlatim'] = 'hazirlaniyor'; ak.yaz(True)
            ok = False
            try: ok = video_anlat(k, run, v, b, claude, A.mask)
            except (Exception, srv.Stopped) as e: srv.log(f'anlatım {k}: yazılamadı ({type(e).__name__}: {e})')
            v['anlatim'] = 'var' if ok else 'yok'
            try: bu = json.load(open(ak.f, encoding='utf-8')).get('run') == ak.d['run']   # a new test of the item began meanwhile: its progress is not overwritten
            except (OSError, ValueError, AttributeError): bu = True
            if bu: ak.yaz(True)


# ---------- the test's replay (user's choice A, 21.11.2026): a few seconds of GIF from the run's showable screenshots, each with a short step
# under it; the PDF has its first frame, "Jira'ya ekle" adds the GIF beside the PDF. Made with the PDF (the browser container is open then)
TEKRAR_EN_FAZLA, TEKRAR = 6, 'tekrar.gif'


def tekrar_kareler(b, g, mask=None):
    """[(screenshot path, step text)]: each expectation's first screenshot in order, then the first finding's, at most TEKRAR_EN_FAZLA;
    only screenshots the result names (Akış's showable rule), each once"""
    mask = mask or (lambda s: s)
    files = {os.path.splitext(n)[0]: n for n in (os.listdir(g) if os.path.isdir(g) else []) if GORSEL_DOSYA.fullmatch(n)}
    M = [m for m in b.get('maddeler') or [] if isinstance(m, dict) and m.get('gorseller')]
    out, seen = [], set()
    for m in M:
        x = next((x for x in m['gorseller'] if x in files and x not in seen), None)
        if not x: continue
        seen.add(x)
        t = re.split(r'\s*→\s*', _txt(m.get('madde'), 300))[0]
        if len(t) > 64: t = t[:64].rsplit(' ', 1)[0].rstrip(',;:')
        out.append([os.path.join(g, files[x]), f"{mask(t)} · {DURUM.get(m.get('durum'), '')}"])
    for f in b.get('bulgular') or []:
        x = next((x for x in f.get('gorseller') or [] if x in files and x not in seen), None) if isinstance(f, dict) else None
        if x: seen.add(x); out.append([os.path.join(g, files[x]), 'Hata: ' + mask(_txt(f.get('baslik'), 64))]); break
    out = out[:TEKRAR_EN_FAZLA]
    return [(p, f'{i}/{len(out)}  {t}') for i, (p, t) in enumerate(out, 1)]


def tekrar_yap(k, run, B, mask=None):
    """the run's GIF and its first frame (g/tekrar_ilk.png) when it has two or more steps with screenshots; the report's <!--tekrar--> mark
    becomes the first frame. Never fails the PDF: a failure is logged"""
    if os.path.isfile(os.path.join(run, TEKRAR)): return True
    try:
        K = tekrar_kareler(sonuc_oku(os.path.join(run, 'sonuc.json')), os.path.join(run, 'g'), mask)
        if len(K) < 2: return False
        tmp = tempfile.mkdtemp(prefix='atlas-gif-')
        try: gif, ilk = srv.html_gif(K, B, tmp)
        finally: shutil.rmtree(tmp, ignore_errors=True)
        with open(os.path.join(run, TEKRAR), 'wb') as f: f.write(gif)
        if ilk:
            with open(os.path.join(run, 'g', 'tekrar_ilk.png'), 'wb') as f: f.write(ilk)
            p = os.path.join(run, 'rapor.html')
            t = open(p, encoding='utf-8').read()
            fig = (f'<figure class="tk"><img src="g/tekrar_ilk.png"><figcaption><b>Hareketli tekrar</b> · {len(K)} adım; GIF\'in tamamı maddenin '
                   'Jira ekindedir (Jira\'ya ekle).</figcaption></figure>')
            with open(p, 'w', encoding='utf-8') as f: f.write(t.replace('<!--tekrar-->', fig, 1))
        srv.log(f'tekrar {k}: {len(K)} kare, {len(gif) // 1024} KB')
        return True
    except Exception as e:
        srv.log(f'tekrar {k}: GIF hazırlanamadı ({type(e).__name__}: {e})')
        return False


# ---------- the test's video (user's decision, 27.11.2026: "video olsun"; the testers fill a form in several ways: the form opening, each
# field filled one by one, the choices, Kaydet). The browser's page script (tarayici/kayit.cjs) records each tab of each role while the
# round's kayit-acik-<KEY> file is there (Playwright's own screen recording: the whole tab, never cut or blurred, the cursor going to each
# action); gorsel_mcp.py writes every action's time into <run>/video/<rol>.jsonl. The time Claude spent thinking is cut while recording
# (28.11.2026 user's decision: the video plays straight, like someone using the screen): kayit.jsonl gives each recorded stretch's real time
# and its place in the video, and the steps to write under the picture are put on the video's time with it. Nothing is encoded again here.
# The screens are UAT's test screens (KVKK: UAT patients are not real, user's decision of 22.11.2026); the step texts go through the mask
VIDEO_EN_FAZLA = 400 * 1024 * 1024


def video_satirlari(run):
    """every action line of the run's video folder (gorsel_mcp.py: t, y, r; an evidence picture g), all roles, in time order"""
    v, L = os.path.join(run, 'video'), []
    for f in glob.glob(os.path.join(v, '*.jsonl')):
        try:
            for x in open(f, encoding='utf-8'):
                try: o = json.loads(x)
                except ValueError: continue
                if isinstance(o, dict) and isinstance(o.get('t'), int) and (o.get('y') or GORSEL_DOSYA.fullmatch(str(o.get('g', '')))): L.append(o)
        except OSError: continue
    return sorted(L, key=lambda o: o['t'])


VT_SATIR, VT_KOLON = 5, 8


def vt_satirlari(run, mask=None):
    """the run's queries that proved a save (codemap_server.MerkezAraci: <run>/video/vt.jsonl, only a sorgu given dogrulama), each with its
    answer as a small table: [{t, ne, sql, kolon, satir, n}], masked, at most VT_SATIR rows and VT_KOLON columns (28.11.2026, user's wish:
    the select after a save is shown under the test's video)"""
    mask = mask or (lambda x: x)
    out = []
    try: F = open(os.path.join(run, 'video', 'vt.jsonl'), encoding='utf-8').read().splitlines()
    except OSError: return out
    for x in F:
        try: o = json.loads(x)
        except ValueError: continue
        if not isinstance(o, dict) or type(o.get('t')) is not int or not _txt(o.get('ne')) or not isinstance(o.get('metin'), str): continue
        if VT_META.search(str(o.get('sql') or '')): continue          # looking for the table is not shown as the record
        L = o['metin'].split('\n')
        kolon, satir = [], []
        if len(L) >= 2 and L[1].strip() and not L[1].strip('-'):  # "A | B", "-----", the rows, a blank line, "(n rows)"
            kolon = [mask(c.strip()[:30]) for c in L[0].split(' | ')][:VT_KOLON]
            for y in L[2:]:
                if not y.strip(): break
                satir.append([mask(c.strip()[:60]) for c in y.split(' | ')][:VT_KOLON])
        m = re.search(r'\((\d+) rows?\)', o['metin'])
        out.append({'t': o['t'], 'ne': mask(_txt(o['ne'], 120)), 'sql': mask(re.sub(r'\s+', ' ', _txt(o.get('sql'), 1500)))[:700],
                    'kolon': kolon, 'satir': satir[:VT_SATIR], 'n': int(m.group(1)) if m else len(satir)})
    return sorted(out, key=lambda o: o['t'])[:30]


def video_topla(k, run, ts0, b=None, mask=None, bekle=40):
    """the run's screen recordings (tarayici/kayit.cjs, one per tab the role opened in each Claude round) moved from the roles' folders into
    <run>/video/<rol>-<start ms>.webm and listed as the page plays them: {parca: [{dosya, rol, kb, sn, adim: [[video s, text]]}], sn, kb}
    or None. Waits up to bekle seconds for every recording to be saved (its son line)"""
    mask = mask or (lambda x: x)
    v = os.path.join(run, 'video'); os.makedirs(v, exist_ok=True)
    K = []                                                         # (role, folder, start ms, file, end ms)
    son = time.time() + bekle
    while True:
        K, eksik = [], False
        for r in (os.listdir(srv.GORSEL) if os.path.isdir(srv.GORSEL) else []):
            d = os.path.join(srv.GORSEL, r, f'kayit-{k}')
            if not re.fullmatch(r'[a-z0-9_]{1,20}', r) or not os.path.isdir(d): continue
            bas, bit, kes = {}, {}, {}
            try:
                for x in open(os.path.join(d, 'kayit.jsonl'), encoding='utf-8'):
                    try: o = json.loads(x)
                    except ValueError: continue
                    if isinstance(o, dict) and isinstance(o.get('s'), list) and len(o['s']) == 3 and all(type(n) is int for n in o['s']):
                        kes.setdefault(str(o.get('f')), []).append(o['s']); continue
                    if not isinstance(o, dict) or not re.fullmatch(r'\d{10,14}\.webm', str(o.get('v') or o.get('son') or '')): continue
                    if o.get('v') and o['t'] >= ts0 * 1000: bas[o['v']] = o['t']
                    elif o.get('son'): bit[o['son']] = o['t']
            except OSError: continue
            for f, t in bas.items():
                if f not in bit or not os.path.isfile(os.path.join(d, f)): eksik = True
                K.append((r, d, t, f, bit.get(f), sorted(kes.get(f, []))))
        if not eksik or time.time() > son: break
        time.sleep(2)
    if not K: return None
    L = video_satirlari(run)
    adim = {}                                                      # an evidence picture -> the step it proves
    for i, m in enumerate((b or {}).get('maddeler') or [], 1):
        if not isinstance(m, dict): continue
        ne = re.split(r'\s*→\s*', _txt(m.get('madde'), 200))[0]
        for x in m.get('gorseller') or []:
            adim.setdefault(os.path.splitext(str(x).split('/')[-1])[0], f"Adım {i}: {ne} · {DURUM.get(m.get('durum'), '')}")
    P, Z, toplam, kb = [], [], 0.0, 0                              # Z: each part's start, end, action times, time function and length
    for r, d, t, f, z, ks in sorted(K, key=lambda x: x[2]):
        hedef = f'{r}-{f}'
        try:
            if os.path.getsize(os.path.join(d, f)) < 1024: continue
            os.replace(os.path.join(d, f), os.path.join(v, hedef))
        except OSError: continue
        boy = os.path.getsize(os.path.join(v, hedef))
        if kb * 1024 + boy > VIDEO_EN_FAZLA: os.remove(os.path.join(v, hedef)); continue
        A = [x for x in L if x.get('r') == r and t <= x['t'] <= (z or 1e15)]
        if not A and boy < 200 * 1024: os.remove(os.path.join(v, hedef)); continue   # a tab nothing was done in (a blank page that opened and closed)
        def yer(T, t=t, ks=ks):                                    # a real time -> the video's time (s): in a cut stretch, where the next one starts
            if not ks: return (T - t) / 1000
            o_ = 0
            for a_, z_, v_ in ks:
                if T < a_: return o_ / 1000
                if T <= z_: return (v_ + T - a_) / 1000
                o_ = v_ + z_ - a_
            return o_ / 1000
        sure = (ks[-1][2] + ks[-1][1] - ks[-1][0]) / 1000 if ks else ((z - t) / 1000 if z else 0)
        S = [(yer(x['t']), mask(adim.get(os.path.splitext(x['g'])[0]) or 'Kanıt görseli') if x.get('g') else mask(_txt(x.get('y'), 120))) for x in A]
        P.append({'dosya': hedef, 'rol': r, 'kb': boy // 1024, 'sn': round(sure, 1), 'adim': [[round(s_, 1), y] for s_, y in S if y]})
        Z.append((t, z or 1e15, [x['t'] for x in A], yer, sure))
        toplam += sure; kb += boy // 1024
    for r, d, *_ in K: shutil.rmtree(d, ignore_errors=True)
    if not P: return None
    for q in vt_satirlari(run, mask):                             # the queries that proved a save: on the part whose action came last before them
        i = max((i for i, (t, z, T, _, _) in enumerate(Z) if t <= q['t'] <= z + 60000), key=lambda i: max([x for x in Z[i][2] if x <= q['t']] or [Z[i][0]]), default=None)
        if i is None: continue
        s_ = round(max(0, min(Z[i][3](q['t']), Z[i][4] - 1)), 1)   # a second before the part's end at the latest: the window shows it as the video passes it
        P[i].setdefault('vt', []).append([s_, {x: q[x] for x in ('ne', 'sql', 'kolon', 'satir', 'n')}])
        P[i]['adim'] = sorted(P[i]['adim'] + [[s_, f"Veritabanı kontrolü: {q['ne']} · {q['n']} satır"]], key=lambda x: x[0])
    srv.log(f'video {k}: {len(P)} parça, {int(toplam)} sn, {kb} KB')
    return {'parca': P, 'sn': int(toplam), 'kb': kb}


# ---------- the video's narration (28.11.2026, user's wish: the analysts watch the test from the video, so under it Claude tells what is being
# done, in plain sentences: "Ek Değerlendirme menüsü açılıyor; ardından formun soruları doldurulacak."). Written after the test, from the
# action log video_topla put on the video's time (parca[].adim) and the result's steps: one short Claude call with no browser and no database
# (is-anlat.md; AnlatModel / AnlatEffort, haiku / low unless set: measured 28.11.2026, ~$0.02 and 36 s against sonnet's ~$0.37), so the test itself is no slower. Claude writes <run>/video/anlat.json; what
# it wrote is checked here (times inside the part, rising; each sentence short, masked, no long number). No narration never fails the test:
# the video plays with its action log under it
ANLAT_EN_FAZLA, ANLAT_UZUN, ANLAT_ROL = 80, 200, {'doktor': 'Doktor', 'hemsire': 'Hemşire', 'yetkili': 'Yetkili', 'eczane': 'Eczane', 'depo': 'Depo', 'admin': 'CM Admin'}


def anlat_oku(f, P, mask=None):
    """the narration file as Claude wrote it, checked: {part index: [[video s, sentence]]} for the parts that got at least one sentence"""
    mask = mask or (lambda x: x)
    try: d = json.load(open(f, encoding='utf-8'))
    except (OSError, ValueError): return {}
    out = {}
    for o in (d.get('parcalar') if isinstance(d, dict) else None) or []:
        if not isinstance(o, dict) or type(o.get('n')) is not int or not 1 <= o['n'] <= len(P) or not isinstance(o.get('anlat'), list): continue
        sn, L = P[o['n'] - 1].get('sn') or 0, []
        for x in o['anlat']:
            if not isinstance(x, (list, tuple)) or len(x) != 2 or type(x[0]) not in (int, float) or not isinstance(x[1], str): continue
            y = mask(re.sub(r'\s+', ' ', x[1]).strip())[:ANLAT_UZUN]
            if len(y) < 3 or re.search(r'\d{6,}', y) or not 0 <= x[0] <= sn + 1: continue
            L.append([round(min(float(x[0]), sn), 1), y])
        L.sort(key=lambda x: x[0])
        L = [x for i, x in enumerate(L) if not i or x[0] > L[i - 1][0]][:ANLAT_EN_FAZLA]
        if L: out[o['n'] - 1] = L
    return out


def video_anlat(k, run, v, b, claude, mask=None):
    """the narration of the run's video written by Claude and put on its parts (parca[].anlat: [[video s, sentence]]); True when at least
    one part got its sentences"""
    mask = mask or (lambda x: x)
    P = v.get('parca') or []
    if not P or not claude: return False
    M = [{'n': i, 'madde': mask(_txt(m.get('madde'), 300)), 'sonuc': DURUM.get(m.get('durum'), ''), 'gorulen': mask(_txt(m.get('kanit'), 400)),
          **({'neden': mask(_txt(m.get('neden_aciklama') or m.get('neden'), 200))} if m.get('durum') != 'gecti' and (m.get('neden_aciklama') or m.get('neden')) else {})}
         for i, m in enumerate((b or {}).get('maddeler') or [], 1) if isinstance(m, dict)]
    girdi = {'sonuc': SONUC.get((b or {}).get('sonuc'), ''), 'ozet': mask(_txt((b or {}).get('ozet'), 600)), 'adimlar': M, 'parcalar': [{'n': i, 'rol': ANLAT_ROL.get(p.get('rol'), 'Pencere'), 'sn': p.get('sn'), 'islemler': p.get('adim') or []} for i, p in enumerate(P, 1)]}
    f = os.path.join(run, 'video', 'anlat.json')
    try: os.remove(f)
    except OSError: pass
    t = doldur(open(os.path.join(srv.HERE, 'is-anlat.md'), encoding='utf-8').read(),
               {'KEY': k, 'RUN': run.replace(os.sep, '/'), 'GIRDI': json.dumps(girdi, ensure_ascii=False).replace('`', "'")})
    srv.S.setdefault('AnlatModel', 'haiku'); srv.S.setdefault('AnlatEffort', 'low')
    srv.run_claude(claude, t, f'anlatım {k}', turns=_setting('AnlatMaxTurns', 8), pre='Anlat', limit=int(_setting('AnlatMaxSeconds', 240)))
    N = anlat_oku(f, P, mask)
    for i, L in N.items(): P[i]['anlat'] = L
    srv.log(f'anlatım {k}: {len(N)} / {len(P)} parça, {sum(len(L) for L in N.values())} cümle')
    return bool(N)


def kosu_bul(k, rid=None):
    """the folder of the item's test run whose record is rid (the newest run with a record when rid is not given) and that record's id;
    (None, None) when no run folder has it (a run from before 21.11.2026, a pruned one)"""
    for f in sorted(glob.glob(os.path.join(srv.TEST_RUNS, k, '*', 'kayit.json')), reverse=True):
        try: i = json.load(open(f, encoding='utf-8')).get('id')
        except (OSError, ValueError, AttributeError): continue
        if i and (not rid or i == rid) and os.path.isfile(os.path.join(os.path.dirname(f), 'rapor.html')): return os.path.dirname(f), i
    return None, None


def pdf_one(k, rid=None):
    """a finished test's PDF, made when the page asks for it (test-pdf; user's decision, 21.11.2026): the run's own report body printed by
    the PDF service and stored with the run's record. Claude is not run. Returns the PDF's path as the record has it"""
    if not KEY.fullmatch(k): raise RuntimeError('madde anahtarı geçersiz')
    run, rid = kosu_bul(k, rid)
    if not run: raise RuntimeError('Bu testin rapor dosyaları sunucuda yok; PDF için test yeniden çalıştırılmalı.')
    A = api()
    local = bool(srv.S.get('TarayiciYerel'))
    t0 = time.time()
    use = srv.BrowserUse(f'pdf {k}')
    try:
        use.add(['pdf'])
        B = srv.browser_state(use.parts, wait=90)
        if not (B.get('pdf') or local): raise RuntimeError('PDF basıcısı 90 saniyede açılmadı')
        tekrar_yap(k, run, B, A.mask)                              # the replay first: the PDF shows its first frame
        pdf =A.save_pdf(k, rid, srv.html_pdf(os.path.join(run, 'rapor.html'), run, f'{k} test raporu', B, srv.TEST_CSS))['pdf']
    finally: use.close()
    srv.log(f'pdf {k} {rid} ({time.time() - t0:.0f} sn)')
    return rid, pdf


def onceki(A, k):
    """the item's last three runs (Atlas's and Merkez's) for the next one: result and summary, why its expectations could not be tested
    ({reason code: count}) and its findings' titles: a retest looks first at what stopped the last one and at whether its findings are gone"""
    out = []
    for r in (A.read_rec(k) or {}).get('runs', [])[-3:]:
        nd = {}
        for it in r.get('items') or []:
            kod = it[3].get('kod') if isinstance(it, list) and len(it) > 3 and isinstance(it[3], dict) else None
            if kod: nd[kod] = nd.get(kod, 0) + 1
        bl = [f['baslik'] for f in r.get('findings') or [] if isinstance(f, dict) and f.get('baslik')][:6]
        out.append({'tarih': r.get('date'), 'sonuc': r.get('result'), 'ozet': r.get('summary'), **({'nedenler': nd} if nd else {}), **({'bulgular': bl} if bl else {})})
    return out


def senaryo(k, what='senaryo', n=3000):
    """the user's own test scenario for this run (the page's "Senaryo" box; masked and cut by the API), '' when none.
    what='baslatan': who started it (the Jira name the API checked; 16.11.2026)"""
    try: return str(json.load(open(os.path.join(srv.TEST_QUEUE, k + '.json'), encoding='utf-8')).get(what) or '').strip()[:n]
    except (OSError, ValueError, AttributeError): return ''


def onay_plan(k):
    """the plan the analyst approved for this run (the page's plan window; checked, masked and signed by the API: onaylayan, onay), None when the
    test was started without one ("Planı atla")"""
    try: v = json.load(open(os.path.join(srv.TEST_QUEUE, k + '.json'), encoding='utf-8')).get('plan')
    except (OSError, ValueError, AttributeError): return None
    return v if isinstance(v, dict) and v.get('adimlar') else None


def last_test(k):
    """the item's newest Atlas test run that has screenshots, whatever its result (its images and sonuc.json)"""
    for f in sorted(glob.glob(os.path.join(srv.TEST_RUNS, k, '*', 'sonuc.json')), reverse=True):
        d = os.path.dirname(f)
        if glob.glob(os.path.join(d, 'g', '*.png')): return d
    return None


def is_bilgisi(k, x):
    """the work's facts for the document's cover (user's wish, 16.11.2026): who asked for it (Business Unit and Jira's Request User), who opened
    it and when (Reporter, created), the work logged per person and in all, and the dates each stage was first reached (the status changelog).
    Read from Jira with the server's user (never given to Claude); without it only what the pulled data has. Texts through the Jira mask"""
    import base64, urllib.request
    from core.tools.jira import SITE
    out = {'birim': x.get('bu') or '', 'log': [[n, m] for n, m in x.get('log') or [] if m]}
    if os.environ.get('JIRA_USER') and os.environ.get('JIRA_TOKEN'):
        tok = base64.b64encode(f"{os.environ['JIRA_USER']}:{os.environ['JIRA_TOKEN']}".encode()).decode()
        try:
            req = urllib.request.Request(f'{SITE}/rest/api/3/issue/{k}?fields=reporter,created,customfield_10453,customfield_10468&expand=changelog',
                                         headers={'Authorization': 'Basic ' + tok, 'Accept': 'application/json'})
            with urllib.request.urlopen(req, timeout=30) as resp: j = json.load(resp)
            f = j.get('fields') or {}
            rq = f.get('customfield_10453')
            out.update(talep=(rq.get('displayName') or rq.get('value') or '') if isinstance(rq, dict) else str(rq or ''),
                       birim=((f.get('customfield_10468') or {}).get('value') or out['birim']), acan=(f.get('reporter') or {}).get('displayName') or '',
                       acilis=(f.get('created') or '')[:10])
            out['tarihce'] = [[it['toString'], h['created'][:10]] for h in sorted((j.get('changelog') or {}).get('histories', []), key=lambda h: h['created'])
                              for it in h.get('items', []) if it.get('field') == 'status' and it.get('toString')]   # every stage change in order (a stage may come again)
        except (OSError, ValueError) as e: srv.log(f'is bilgisi {k}: {e}')
    return api().masked(out)


def is_html(b):
    """the work's facts as the box under the cover band: a row per fact, empty facts left out"""
    e = lambda s: html.escape(str(s or ''))
    tr = lambda d: '.'.join(reversed(d.split('-'))) if re.fullmatch(r'\d{4}-\d\d-\d\d', d or '') else d
    sure = lambda m: (f'{m // 60} sa ' if m >= 60 else '') + (f'{m % 60} dk' if m % 60 or m < 60 else '')
    R = []
    if b.get('birim') or b.get('talep'): R.append(('Talep eden', ' · '.join(e(v) for v in (b.get('birim'), b.get('talep')) if v)))
    if b.get('hazirlatan'): R.append(('Hazırlatan', e(b['hazirlatan'])))           # the person who asked for this document (their Jira sign-in), if signed in
    if b.get('test_eden'): R.append(('Test eden', e(b['test_eden'])))
    R += ortam_satirlari(b.get('test_ortami'))                       # the browser users the screenshots were taken with
    # the person's own Claude account is kept in the record (hesap: kisi) but not written in the PDF (user's decision, 16.11.2026)             # who started the Atlas test whose screenshots the document uses
    if b.get('acan'): R.append(('Maddeyi açan', e(b['acan']) + (f' · {tr(b.get("acilis"))}' if b.get('acilis') else '')))
    if b.get('log'):
        R.append(('Log', ' · '.join(f'{e(n)} <b>{sure(m)}</b>' for n, m in b['log']) + (f' · toplam <b>{sure(sum(m for _, m in b["log"]))}</b>' if len(b['log']) > 1 else '')))
    # the stages in short: opened, development started (first In Progress), then the last time the item entered Test, UAT, PRELIVE and Done,
    # and how many times it came back from test (Fail Test)
    T = b.get('tarihce') or []
    first = lambda s: next((d for x, d in T if x.upper() == s), None)
    last = lambda s: next((d for x, d in reversed(T) if x.upper() == s), None)
    H = [(n, d) for n, d in (('Açıldı', b.get('acilis')), ('Geliştirme', first('IN PROGRESS')), ('Test', last('TEST')), ('UAT', last('UAT')),
                             ('PRELIVE', last('PRELIVE')), ('Done', last('DONE'))) if d]
    nf = sum(x.upper() == 'FAIL TEST' for x, _ in T)
    if H: R.append(('Tarihçe', '<span class="dk-ar">→</span>'.join(f'<span class="dk-st">{e(s)} <i>{tr(d)}</i></span>' for s, d in H)
                    + (f' <span class="dk-st"><i>· {nf} kez Fail Test</i></span>' if nf else '')))
    return ('<div class="dk-is">' + ''.join(f'<div class="dk-l">{l}</div><div>{v}</div>' for l, v in R) + '</div>') if R else ''


def dok_duzelt(k, h, g):
    """Claude's document made safe to print: no script, style or frame, and no figure or image whose file is not in g/ (a broken picture in
    the PDF)"""
    d = open(h, encoding='utf-8').read()
    var = lambda s: bool((m := re.search(r'<img\b[^>]*?\bsrc=["\']g/([\w.-]+)["\']', s, re.I)) and os.path.isfile(os.path.join(g, m.group(1))))
    n = re.sub(r'(?is)<(script|style|iframe|object|embed)\b.*?</\1\s*>|<(?:script|style|iframe|object|embed|link|meta)\b[^>]*>', '', d)
    n = re.sub(r'(?is)<figure\b.*?</figure\s*>', lambda m: m.group(0) if var(m.group(0)) else '', n)
    n = re.sub(r'(?i)<img\b[^>]*>', lambda m: m.group(0) if var(m.group(0)) else '', n)
    if n != d:
        open(h, 'w', encoding='utf-8').write(n)
        srv.log(f'dokuman {k}: belgeden dosyası olmayan görsel ya da betik çıkarıldı ({len(d) - len(n)} karakter)')


def dok_one(k):
    """the documentation of the work done in an item, written by Claude from the prepared item with screenshots: those of the item's newest Atlas
    test when it has any (no browser then), an E-Nabız only item's Jira images, else Claude takes them on the test environment itself"""
    if not KEY.fullmatch(k): raise RuntimeError('madde anahtarı geçersiz')
    claude = shutil.which('claude')
    if not claude: raise RuntimeError('claude komutu yok')
    A = api()
    local = bool(srv.S.get('TarayiciYerel'))
    if not local: srv.update_tool()
    x = A.jira_items()['by'].get(k) or {}
    apps = apps_of(x); p = proje_of(apps)
    src = last_test(k)
    hazirlatan = A.test_state(k, 'dok').get('baslatan') or ''        # who asked for this document (their Jira sign-in, when they sent one)
    test_eden = ''                                                  # who started the Atlas test whose screenshots the document uses
    if src:
        r_ = next((r for r in (A.read_rec(k) or {}).get('runs', []) if r.get('source') == 'atlas' and str(r.get('id', '')) >= os.path.basename(src)), {})
        test_eden = r_.get('by') if r_.get('by') not in (None, '', 'Atlas') else ''
    kind = 'test' if src else 'jira' if p == 'en' else 'tarayici'
    t0 = time.time()
    run = os.path.join(srv.DOK_RUNS, k, srv.tr_now('%Y%m%d-%H%M%S')); os.makedirs(run, exist_ok=True)
    g = os.path.join(run, 'g')
    if src:
        shutil.copytree(os.path.join(src, 'g'), g)                 # Claude works in its own folder; the images are the test's
        for n in ('sonuc.json', 'rapor.html'):
            if os.path.isfile(os.path.join(src, n)): shutil.copy(os.path.join(src, n), os.path.join(run, 'test-' + n))
    else: os.makedirs(g)
    srv.test_status(k, 'dok', durum='calisiyor', basla=srv.tr_now(), bas_ts=int(time.time()), bekliyor=None, hata=None)
    ak = Akis(k, 'dok', run, g, t0, None, A.masked)
    ak.asama('hazirlik')
    use = srv.BrowserUse(f'dokuman {k}')
    try:
        jimg = srv.jira_images(k, g) if kind == 'jira' else []
        card = A.item_card(k, {})
        _dok(k, A, x, p, run, g, src, kind, jimg, card, hazirlatan, test_eden, t0, use, local, claude, ak)
    except BaseException as e: ak.bitir('durduruldu' if isinstance(e, srv.Stopped) else 'hata'); raise
    finally: use.close()


def _dok(k, A, x, p, run, g, src, kind, jimg, card, hazirlatan, test_eden, t0, use, local, claude, ak=None):
    use.add(['pdf'] + (list(PROJE[p]['roller'] or ()) if kind == 'tarayici' else []))
    hz = hazir(k, x, card, p)
    roles, B = {}, {}
    if kind == 'tarayici':                                          # no test to take screenshots from: only the roles this item needs sign in
        need = roles_needed(p, hz, card)
        use.add(need)
        if ak: ak.asama('tarayici')
        B, roles = wait_roles(p, use.parts, need)
        if not roles: raise RuntimeError('geçmiş test yok ve ' + no_role(p, B, need))
        if p == 'cm' and not B.get('hasta'): raise RuntimeError('tarayıcıda test hastası tanımlı değil (ATLAS_HASTA)')
    item = {'kart': card, 'hazir': hz, 'baslik': x.get('title'), 'yayin': x.get('publish'),
            'kisiler': {'developer': x.get('dev') or [], 'analist': x.get('analyst') or ''}}
    with open(os.path.join(run, 'madde.json'), 'w', encoding='utf-8') as f: json.dump(item, f, ensure_ascii=False, indent=1)
    vt = _vt(f'dokuman {k}', run if p == 'mm' and kind == 'tarayici' else None)
    try:
        t = bolum(open(os.path.join(srv.HERE, 'is-dok.md'), encoding='utf-8').read(), {kind, p, 'vt' if vt else 'vtyok', 'vtyaz' if vt and vt.yaz else 'vtyazyok'})
        t = kurallar('dok') + '\n\n' + doldur(t, {})              # the binding rules first (22.11.2026); is-dok.md's own header note dropped here
        jr = ('Görseller maddenin Jira eklerindeki resimlerdir: ' + ', '.join(f'`g/{n}`' for n in jimg) + '. Yalnız yapılan işi gösterenleri kullan; '
              'resimde görünen hasta bilgisi metne geçirilmez.') if jimg else "Maddenin Jira'da resmi yoktur: belge görselsiz yazılır."
        t = doldur(t, {'KEY': k, 'RUN': run, 'PROJE': PROJE[p]['ad'], 'JIRA_RESIM': jr, 'ROLLER': roller_metni(roles, hz), **(adres(p, B) if roles else {})})
        br = kind == 'tarayici'
        pre = 'Dok' if br else 'DokYazim'                          # writing only (no browser): a lighter effort is enough
        srv.S.setdefault('DokModel', 'sonnet'); srv.S.setdefault('DokEffort', 'medium')
        srv.S.setdefault('DokYazimModel', srv.S['DokModel']); srv.S.setdefault('DokYazimEffort', 'low')
        serbest = hasta_serbest(k, roles)
        if ak: ak.asama('yazim')
        rc = srv.run_claude(claude, t, f'dokuman {k} ({kind})', mcp=_mcp(run, g, roles, vt), tools=[f'mcp__tarayici_{r}' for r in roles] + (['mcp__veritabani'] if vt else []),
                            turns=_setting('DokMaxTurns', 60) if br else _setting('DokYazimMaxTurns', 25), pre=pre, limit=int(_setting('DokMaxMinutes', 8)) * 60, izle=ak.olay if ak else None)
    finally:
        if vt: vt.close()
        yazma_kapat(locals().get('serbest') or [])
    h = os.path.join(run, 'dokuman.html')
    if not os.path.isfile(h):
        if rc and rc != 124 and srv.claude_why(): raise RuntimeError(srv.claude_why())
        raise RuntimeError('Claude dokümantasyonu yazmadı' + (' (süre doldu)' if rc == 124 else f' (çıkış {rc})' if rc else ''))
    if ak: ak.asama('rapor')
    dok_duzelt(k, h, g)
    to = test_ortami(p, B, roles) if roles else {}
    if not to and src:                                             # the screenshots are the test's: its users
        try: to = json.load(open(os.path.join(src, 'sonuc.json'), encoding='utf-8')).get('test_ortami') or {}
        except (OSError, ValueError): to = {}
    ib = is_html({**is_bilgisi(k, x), 'hazirlatan': hazirlatan, 'test_eden': test_eden, 'test_ortami': to, **({'hesap': 'kisi'} if srv.own_claude() else {})})                                 # the work's facts, written in by Atlas under the cover band (not by Claude)
    if ib:
        d = open(h, encoding='utf-8').read(); i = d.find('<h2')
        open(h, 'w', encoding='utf-8').write(d[:i] + ib + '\n' + d[i:] if i >= 0 else ib + d)
    oz = open(os.path.join(run, 'ozet.txt'), encoding='utf-8').read().strip() if os.path.isfile(os.path.join(run, 'ozet.txt')) else ''
    B = srv.browser_state(use.parts, wait=90)
    if not (B.get('pdf') or local): raise RuntimeError('PDF basıcısı 90 saniyede açılmadı')
    dk = srv.job_minutes(k, 'dok')
    pdf = A.save_doc(k, srv.html_pdf(h, run, f'{k} dokümantasyon', B, srv.DOK_CSS), oz, os.path.basename(src) if src else '', dk, by=hazirlatan, own=srv.own_claude())['pdf']
    if ak: ak.bitir('bitti')
    srv.test_status(k, 'dok', durum='bitti', bitis=srv.tr_now(), pdf=pdf, dk=dk)
    srv.log(f'dokuman {k} + PDF ({kind}, {time.time() - t0:.0f} sn)')
    srv.map_publish(None)
