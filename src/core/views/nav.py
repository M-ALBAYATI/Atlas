"""UI navigation map: which screens, popups and tabs a user reaches from the main menu, per service (no procs / tables).

Apps with their own kind of UI (Angular, CM Admin) add their Nav class to NAV_TYPES."""
import os, re
from collections import defaultdict, deque

from core.db import meta
from core.parsers.razor_js import HEAD_RE, ui_text
from core.queries import lookup, node_row
from core.text import humanize, read_text
from core.views.screen import Screen, load_presets


# every service code -> KLINIK.SERVICES.SERVISADI (UAT, read once by hand 2026-11-04; codemap never connects to a DB)
SERVICES = {'01': 'Çocuk Hematolojisi', '02': 'Çocuk Rehabilitasyon', '03': 'Çene ve eklemi hastalıkları', '04': 'Çocuk Cerrahisi', '05': 'Aile Hekimliği',
            '06': 'Ağrı Tedavisi', '07': 'Çocuk ve Ergen Ruh Sağlığı', '08': 'Tüp Bebek ve Üreme Sağlığı Merkezi', '09': 'Hematoloji', '10': 'Çocuk Endokrinolojisi',
            '11': 'Maksillofasiyal Cerrahi', '12': 'Çocuk Romatolojisi', '13': 'Koroner Yoğun Bakım', '14': 'Romatoloji', '15': 'Nefroloji',
            '16': 'Göğüs Cerrahisi', '17': 'El Cerrahisi', '18': 'Tıbbi Onkoloji', '19': 'Check-Up Merkezi', '20': 'Yenidoğan Yoğun Bakım',
            '21': 'Genel Yoğun Bakım', '22': 'Kardiyovasküler Cerrahi Yoğun Bakım', '23': 'Acil Servis', '24': 'Çocuk Nörolojisi', '25': 'Anesteziyoloji ve Reanimasyon',
            '26': 'Podoloji', '27': 'Çocuk Kardiyolojisi', '28': 'Odyoloji', '29': 'Hücre Laboratuarı ve Kordon Kanı Bankası', '30': 'Perinatoloji ve Yüksek Riskli Gebelikler Merkezi',
            '31': 'Çocuk Nöroşirürjisi', '32': 'Çocuk Nefrolojisi', '33': 'Kardiyoloji', '34': 'Ortopedi ve Travmatoloji', '35': 'Üroloji',
            '36': 'Genel Cerrahi', '37': 'Nöroloji', '38': 'Gastroenteroloji', '39': 'Deri Hastalıkları', '40': 'Beyin ve Sinir Cerrahisi',
            '41': 'Kulak Burun Boğaz', '42': 'Kardiyovasküler Cerrahi', '43': 'Kadın Hastalıkları ve Doğum', '44': 'Göğüs Hastalıkları', '45': 'İç Hastalıkları',
            '46': 'Çocuk Hastalıkları', '47': 'Endokrinoloji', '48': 'Beslenme ve Diyet', '49': 'Ağız ve Diş Sağlığı', '50': 'Göz Hastalıkları',
            '51': 'Plastik, Rekonstrüktif ve Estetik Cerrahi', '52': 'Psikiyatri', '53': 'Fizik Tedavi ve Rehabilitasyon', '54': 'Klinik Laboratuvar', '55': 'Endoskopi',
            '56': 'Nükleer Tıp', '57': 'Uyku Bozuklukları Polikliniği', '58': 'Baş Ağrısı Kliniği', '59': 'Masaj Terapisi', '60': 'Dil ve Konuşma Patolojisi Kliniği',
            '61': 'Büyüme ve İştah Bozuklukları Merkezi', '62': 'Çocuk Göğüs Hastalıkları', '63': 'Radyoloji', '64': 'Saç Ekim Merkezi', '65': 'Gıda Kontrol Laboratuvarı',
            '66': 'Çocuk Enfeksiyon Hastalıkları', '67': 'Kat Hekimliği', '68': 'Obezite Tedavisi', '69': 'Menopoz Polikliniği', '70': 'Solunum Tedavi',
            '71': 'Pedagoji', '72': 'Genetik Tanı Merkezi', '73': 'Anti-aging Polikliniği', '74': 'Alerjik Hastalıklar', '75': 'Karaciğer Nakli Merkezi',
            '76': 'Çocuk Genetik Hastalıkları', '77': 'Crohn ve Kolit Merkezi', '78': 'Çocuk Ürolojisi', '79': 'Diyaliz', '80': 'Ağız Diş ve Çene Cerrahisi',
            '81': 'Jinekolojik Onkoloji', '82': 'Çocuk Yoğun Bakım', '83': 'Cinsel İşlev Bozuklukları Merkezi', '84': 'Kozmetik Dermatoloji', '85': 'İşyeri Hekimi',
            '86': 'Spastik Çocuk Polikliniği', '87': 'Çocuk Gastroenterolojisi', '88': 'Çocuk Onkolojisi', '89': 'Karaciğer, Pankreas ve Safra Yolları Cerrahisi', '90': 'Patoloji',
            '91': 'Yönetim', '92': 'Psikoloji', '93': 'Spor Hekimliği', '94': 'Sigarasız Yaşam Polikliniği', '95': 'Radyasyon Onkolojisi',
            '96': 'Çocuk Allerjisi', '97': 'Diyabet Kliniği', '98': 'Enfeksiyon Hastalıkları ve Klinik Mikrobiyoloji', '99': 'Meme Kliniği', 'A0': 'Varis ve Damar Cerrahisi',
            'A1': 'HLA Tiplendirme ve Doku Laboratuarı', 'A2': 'Evde Sağlık Hizmetleri', 'A3': 'Omurga Sağlığı Merkezi', 'A4': 'Aile ve Evlilik Danışmanlığı', 'A5': 'Böbrek Nakli Merkezi',
            'A6': 'Çocuk El Cerrahisi', 'A7': 'Damar Cerrahisi', 'A8': 'Organ Nakli Böbrek - G.Cerrahi', 'A9': 'Böbrek Nakli Nefroloji', 'B0': 'Üretra Hastalıkları Merkezi',
            'B1': 'İdrar Kaçırma ve Mesane Sağlığı Merkezi', 'B2': 'Dışardan Servis', 'B3': 'Dış Servis', 'B4': 'Hemoroid ve Anorektal Hastalıklar Merkezi', 'B5': 'Çocuk Ortopedisi',
            'B6': 'Gastroenteroloji ve Koloproktoloji Cerrahisi', 'B7': 'Endokrin Cerrahisi', 'B8': 'Girişimsel Radyoloji', 'B9': 'Geleneksel ve Tamamlayıcı Tıp Uygulamaları Merkezi', 'C0': 'Omuz ve Dirsek Cerrahisi Merkezi',
            'C1': 'Ayak ve Ayak Bileği Cerrahisi', 'C2': 'Akciğer Nakli Merkezi', 'C3': 'Havacılık Tıp Merkezi (A M C)', 'C4': 'Tiroid Kliniği', 'C5': 'İnme Merkezi',
            'C6': 'Kemik İliği Nakli Merkezi (Erişkin)', 'C7': 'Kemik İliği Nakli Merkezi (Pediyatrik)', 'C8': 'Wellness CR', 'C9': 'Nöropsikoloji', 'D0': 'Yürüme Analizi Merkezi',
            'D1': 'Sindirim Sistemi Hastalıkları ve Cerrahisi', 'D2': 'Kardiyopulmoner Rehabilitasyon Merkezi', 'D3': 'Migren Tedavi Merkezi', 'D4': 'Hücresel Tedavi Merkezi', 'D5': 'Endometriozis Merkezi',
            'D6': 'Lenfödem Tedavi Merkezi', 'D7': 'Ürojinekoloji Merkezi', 'D8': 'Androloji', 'D9': 'Çocuk Metabolizma Hastalıkları', 'E0': 'Prostat Hastalıkları Tanı ve Tedavi Merkezi',
            'E1': 'Demans, Alzheimer, Parkinson ve Yaşlanma', 'E2': 'Pelvik Ağrı Merkezi', 'E3': 'Büyüme ve Ergenlik Merkezi', 'E4': 'Çocuk ve Adolesan Sağlığı Merkezi', 'E5': 'Bağımlılık Merkezi',
            'E6': 'Yara Bakım Servisi', 'E7': 'Çocuk Kalp ve Damar Cerrahisi', 'E8': 'Fonksiyonel Tıp', 'E9': 'Ortopedik Onkoloji', 'F0': 'Spor ve Diz Yaralanmaları',
            'F1': 'Kalça ve Diz Protezi Cerrahisi', 'F2': 'Ürolojik Onkoloji', 'F3': 'Ağız, Yüz ve Çene Cerrahisi', 'F4': 'Atlas Life', 'F5': 'Hipofiz Hastalıklarının Tedavisi',
            'F6': 'Böbrek Nakli Merkezi - İç Hastalıkları', 'F7': 'Obezite Cerrahisi', 'F8': 'Nörooftalmoloji', 'F9': 'Kas-Sinir Hastalıkları', 'G1': 'COVID-19 Sonrası İzlem',
            'G2': 'Girişimsel Nöroradyoloji', 'G3': 'Robotik Rehabilitasyon', 'G4': 'İleri Uzuv Rekonstrüksiyonu', 'G5': 'Obezite Merkezi', 'G6': 'Ürtiker Tedavisi',
            'G7': 'Pedodonti', 'G8': 'Hareket Bozuklukları Tedavisi', 'G9': 'Baş Boyun Cerrahisi', 'H1': 'FTR - Ağrı Tedavisi', 'H2': 'Periodontoloji',
            'H3': 'Çocuk Hematolojisi ve Onkolojisi', 'H4': 'Manuel Terapi', 'H5': 'Geriatri', 'H6': 'Multiple Skleroz Polikliniği', 'H7': 'Yapay Pankreas',
            'H8': 'Gastrointestinal Onkoloji', 'H9': 'Kornea Nakli Merkezi'}
# the logged-in user's services (patient / complaint service, e.g. ViewBag.ServiceId, is not the user's and is left out)
SVC_RE = re.compile(r'''(!?)[\w.]*Service(?:Id)?List\.(?:IndexOf|Contains|includes)\(\s*["'](\w+)["']\s*\)\s*(?:(>=|>|==|!=|<)\s*(-?\d+))?|\bLoginDoctorService\s*(==|!=)\s*["'](\w+)["']''', re.I)
# controller / login flags that stand for a set of the user's services (EhrController ~2400 / ~23268, AccountAPIController 194, EhrController 5896)
SVC_FLAGS = {'enfeksiyon': ['66', '98'], 'isdietician': ['48'], 'isdietitiandoctor': ['48'], 'docserviceincludesic': ['13', '20', '21', '22', '25', '82'],
             'isfloordoctor': ['67'], 'isemergencyservicedoctor': ['23'],
             'iscardiolog': ['13', '33', '42'], 'checkvasc': ['13', '22', '33', '42'], 'iscardioservice': ['42']}     # Epicrisis.cshtml helpers
SVC_FLAG_RE = re.compile(r'''(!?)[\w.@"']*?\b(Enfeksiyon|IsDietician|IsDietitianDoctor|DocServiceIncludesIC|isFloorDoctor|isEmergencyServiceDoctor|IsCardiolog|CheckVasc|IsCardioService)\b(?:\(\))?["']?(?:\.ToString\(\)(?:\.ToLower\(\))?)?\s*(?:(==|!=)\s*["']?(\w+)["']?)?''', re.I)
NAV_KINDS = {'kok': 'kök', 'menu': 'ana menü', 'ekran': 'ekran', 'bolum': 'sekme-bölüm', 'popup': 'popup', 'rapor': 'rapor', 'dis': 'CM dışı', 'islem': 'işlem'}
OPENERS = [('popup', re.compile(r'(?i)fancy|\bOpenPopup|\bshowPopup|kendoWindow|\.dialog\s*\(|\.modal\s*\(|<iframe|\biframe\b|bootbox')),
           ('pencere', re.compile(r'window\.open\s*\(|target\s*=\s*["\']_blank')),
           ('ekran', re.compile(r'location(?:\.href)?\s*=(?!=)|location\.(?:replace|assign)\s*\(')),
           ('bolum', re.compile(r'\.load\s*\(|\.html\s*\(|\.append\s*\(')),
           ('veri', re.compile(r'\.ajax\s*\(|\$\.(?:get|post)\s*\(|\bPost(?:FormData|Sync)?\s*\('))]     # json / save call: not a screen
URL_LINE = re.compile(r'''urlApplicationPath|Url\.Action\(|GetAppPath|["'](?:/cm)?/\w+/\w+''')
URL_LINE_MM = re.compile(r'''Url\.Action\(|["'](?:\.\.|/Inv)?/\w+/\w+''')        # MM: '../Ctrl/Action/'
FN_START = re.compile(r'^\s*(?:function\s+[\w$]+|(?!(?:success|error|complete|done|beforeSend)\b)[\w$.]+\s*[:=]\s*function\b|\$\(\s*["\'][#.][\w-]+["\']\s*\)\s*\.\s*(?:on|click|change)\b)')
NOISE_LAB = re.compile(r'(?i)(?:kapat|kaydet|iptal|tamam|vazgeç|sil|ara|yenile|\+|-|x)(?: \(#[\w-]+\))?')

def svc_of(cond):
    """the user's services an element needs (any of) and, as '!XX', the ones it is hidden for; [] = every service.
    LoginDoctorServiceList.IndexOf("25") > -1, MedicalServiceIdList.Contains("52"), ViewBag.DocServiceIncludesIC == "T" (flag -> services)."""
    out, negs, free = set(), set(), False
    alts = [a for alt in (cond or '').split(' | ') for a in or_parts(alt)]
    for alt in alts:
        pos = set()
        for m in SVC_RE.finditer(alt):
            if m.group(2):
                neg = m.group(1) == '!' or (m.group(3) in ('==', '<') and m.group(4) in ('-1', '0'))
                (negs if neg else pos).add(m.group(2))
            else: (pos if m.group(5) == '==' else negs).add(m.group(6))
        for m in SVC_FLAG_RE.finditer(alt):
            v = (m.group(4) or 'true').lower()
            yes = v in ('t', 'true', '1')
            if m.group(3) == '!=': yes = not yes
            if m.group(1) == '!': yes = not yes
            (pos if yes else negs).update(SVC_FLAGS[m.group(2).lower()])
        if not pos: free = True
        out |= pos
    res = [] if free else sorted(out)
    if len(alts) == 1: res += ['!' + c for c in sorted(negs - out)]
    return res

def or_parts(c):
    """split a condition on its top-level || (a || b inside parentheses stays together)"""
    out, d, cur, i = [], 0, '', 0
    while i < len(c):
        ch = c[i]
        if ch == '(': d += 1
        elif ch == ')': d -= 1
        if d == 0 and c.startswith('||', i): out.append(cur); cur = ''; i += 2; continue
        cur += ch; i += 1
    return out + [cur]

def svc_ok(svcs, svc):
    """is a node with these service marks shown for the chosen service"""
    pos = [c for c in svcs if c[0] != '!']
    return (not pos or svc in pos) and '!' + svc not in svcs

class Nav:
    """UI navigation tree for a preset: Hekim -> main menu modules -> screens -> the screens/popups/tabs their elements open."""
    def __init__(self, db, name, p, profile=None, depth=5, with_ops=False):
        self.app = p.get('app') if p.get('app') == 'mm' else None
        self.db, self.sc, self.p, self.depth, self.ops = db, Screen(db, self.app), p, depth, with_ops
        self.url_line = URL_LINE_MM if self.app else URL_LINE
        self.profile = profile if profile is not None else p.get('profile') or (1 if re.search(r'(?i)doktor|hekim', name) else None)
        self.base, self.lines, self.titles = meta(db, 'base'), {}, {}
        self.nodes, self.owner, self.q = [], {}, deque()

    def src(self, rel):
        if rel not in self.lines:
            try: self.lines[rel] = read_text(os.path.join(self.base, rel)).splitlines()
            except OSError: self.lines[rel] = []
        return self.lines[rel]

    def opener(self, rel, line, after=14, before=5):
        """how the url at rel:line is opened, from the code around it: popup / pencere (window.open) / ekran (location) / bolum (ajax)."""
        ls, win = self.src(rel), []
        vm = re.match(r'\s*(?:var|let|const)?\s*([\w$]+)\s*=(?!=)', ls[line - 1]) if 0 < line <= len(ls) else None
        if vm and after:          # var url = "/ehr/medicalcard?.."; $.ajax(..check..); window.open(url): how the variable is opened later in the function
            x = re.escape(vm.group(1))
            uses = [('pencere', re.compile(r'window\.open\s*\(\s*' + x + r'\b')), ('ekran', re.compile(r'location(?:\.href)?\s*=\s*' + x + r'\b|location\.(?:replace|assign)\s*\(\s*' + x + r'\b')),
                    ('popup', re.compile(r'(?i)(?:fancy\w*|OpenPopup|showPopup)\s*\([^)]*\b' + x + r'\b|href\s*:\s*' + x + r'\b')), ('bolum', re.compile(r'\.load\s*\(\s*' + x + r'\b'))]
            for j in range(line, min(len(ls), line + 60)):
                if FN_START.match(ls[j]) and not re.match(r'\s*(?:success|error|complete|done)\b', ls[j]): break
                k = next((k for k, rx in uses if rx.search(ls[j])), None)
                if k: return k
        for j in range(line - 1, min(len(ls), line + after)):
            if j > line - 1 and (FN_START.match(ls[j]) or self.url_line.search(ls[j]) and not ls[j].lstrip().startswith('+')): break     # next function / next url
            win.append(ls[j])
        for j in range(min(line - 2, len(ls) - 1), max(-1, line - 2 - before), -1):     # the file may be shorter than the graph remembers
            win.append(ls[j])
            if FN_START.match(ls[j]): break
        w = '\n'.join(win)
        k = next((k for k, rx in OPENERS if rx.search(w)), None)
        f = re.search(r'onclick\s*=\s*["\']\s*(?:return\s+)?([\w$]+)\(', ls[line - 1] if 0 < line <= len(ls) else '')
        if k in (None, 'veri') and f and after:         # <a data-url=".." onclick="openLink(this)">: how openLink opens it
            j = next((j for j, s in enumerate(ls) if re.match(r'\s*function\s+' + re.escape(f.group(1)) + r'\s*\(', s)), None)
            if j is not None: k = self.opener(rel, j + 2, 8, 0) or k
        return k

    def view_title(self, vid):
        if vid not in self.titles and self.app:       # MM: titles from the preset (view file name -> Turkish)
            t = (self.p.get('titles') or {}).get(os.path.basename(node_row(self.db, vid)[2]).replace('.cshtml', ''))
            if t: self.titles[vid] = t
        if vid not in self.titles:
            r = node_row(self.db, vid)
            t = '\n'.join(self.src(r[3])[:400]) if r and r[3] else ''
            m = re.search(r'ViewBag\.Title\s*=\s*(?:"([^"@]{3,})"|@?(?:\w+\.)*Resources\.(\w+))', t)
            s = (m.group(1) or self.sc.res.get(m.group(2).lower(), '')) if m else ''
            if not s:
                h = re.sub(r'(?is)<script\b.*?</script\s*>|<style\b.*?</style\s*>', ' ', t)
                for hm in HEAD_RE.finditer(h):
                    s = self.sc.text(ui_text(hm.group(2) if hm.group(1) else hm.group(4)))
                    if len(s) >= 3 and '{R:' not in s and not re.search(r'[@(){}]', s): break
                    s = ''
            s = s.strip()
            self.titles[vid] = (humanize(s) if re.fullmatch(r'[A-Za-z]+[a-z][A-Z]\w*', s) else s)[:60]
        return self.titles[vid]

    def add(self, parent, kind, title, **kw):
        n = {'i': len(self.nodes), 'p': parent, 'k': kind, 't': title, 'l': [], 'v': '', 'f': '', 's': '', 'c': '', 'svc': [], 'y': [], 'pr': '',
             'r': -1, 'd': self.nodes[parent]['d'] if parent is not None else 0, 'u': '', 'o': '', 'x': [], 'b': ''}
        n.update(kw); self.nodes.append(n)
        return n

    def screen(self, parent, vid, kind, title, depth, noref=False, **kw):
        """a node that shows view vid; the first (shallowest, BFS) one owns it and is expanded, later ones point back to it
        (noref: same view with another query, e.g. NewReportPopup?Type=X, a sibling leaf rather than a repeat)."""
        r = node_row(self.db, vid)
        n = self.add(parent, kind, title, v=r[2], d=depth, vi=vid, **kw)
        if vid not in self.owner: self.owner[vid] = n['i']; self.q.append((n['i'], vid))
        elif not noref: n['r'] = self.owner[vid]
        return n

    def build(self):
        root = self.add(None, 'kok', 'Hekim' if self.profile == 1 else 'Hemşire' if self.profile == 2 else self.p.get('title') if self.app else 'Kullanıcı')
        dbi = [it for it in self.p.get('db_items', []) if isinstance(it, dict)]
        late = []
        for it in dbi:
            if not (it.get('section') or '').startswith('Ana Menü'): continue
            a = self.sc.web_of(it.get('url') or '')
            vs = self.sc.rend.get(a, []) if a else []
            if len(vs) > 1:        # Dental.Query renders NoPermission or Query: the view named like the action is the screen
                an = self.sc.kind[a][1].rsplit('.', 1)[-1].lower()
                vs = sorted(vs, key=lambda v: os.path.basename(self.sc.kind[v][1]).lower().replace('.cshtml', '') != an)
            kw = {'l': [it.get('label', '')], 'u': it.get('url', ''), 'c': it.get('note', ''), 'src': it.get('source', ''), 'd': 1, **({'act': a} if self.app and a else {})}
            if not vs: self.add(0, 'dis', it.get('label', ''), **kw)
            elif 'IS_MENU=0' in (it.get('note') or ''): late.append((it, vs[0], kw))
            else: self.screen(0, vs[0], 'menu', it.get('label', ''), 1, **{k: v for k, v in kw.items() if k != 'd'})
        self.run()
        for it, vid, kw in late:              # not in the menu (Medikal Kart): only if no screen opened it
            if vid not in self.owner: self.screen(0, vid, 'menu', it.get('label', ''), 1, **{k: v for k, v in kw.items() if k != 'd'}); self.run()
        for rn in self.p.get('roots', []):    # preset roots nothing reached
            rows = [r for r in lookup(self.db, 'view:' + rn) if r[1] == 'view']
            if rows and min(rows, key=lambda r: len(r[2]))[0] not in self.owner:
                v = min(rows, key=lambda r: len(r[2]))[0]
                self.screen(0, v, 'menu', self.view_title(v) or humanize(rn), 1); self.run()
        return self

    def run(self):
        while self.q:
            ni, vid = self.q.popleft()
            if self.nodes[ni]['d'] < self.depth: self.expand(ni, vid)

    def expand(self, ni, vid):
        n, p = self.nodes[ni], self.p
        up = n['p']               # the screen that opened this one (an ajax list like _patientList uses that page's helpers)
        while up is not None and not self.nodes[up].get('vi'): up = self.nodes[up]['p']
        host = self.nodes[up]['vi'] if up is not None and self.nodes[up].get('vi') != vid else None
        sd = self.sc.build([vid], p.get('db_items', []), p.get('hide_cond', []), self.profile or None, deep=False, host=host)
        if not sd['roots']: return
        ro = sd['roots'][0]
        n['pc'] = ro['page_cond']          # condition on (nearly) every element of the screen: its content's condition
        if ro['page_cond'] and not n['c']: n['c'], n['cpc'] = ro['page_cond'], 1
        scope = ro['scope']
        sids = {v for v, *_ in scope}
        byname = {self.sc.kind[v][1]: v for v, *_ in scope}
        parent_of = {v: next((u for u, *_ in scope if (v, 'partial') in self.sc.down[u]), vid) for v, *_ in scope[1:]}
        holders = {vid: ni}
        def holder(v):           # partial view / DB menu group -> its "sekme-bölüm" node, made when it first gets a child
            if v not in holders:
                if isinstance(v, str):
                    holders[v] = self.add(ni, 'bolum', re.sub(r'\s*\(.*\)$', '', v), s=v, d=n['d'])['i']
                else:
                    _, _, sec, cond = next(x for x in scope if x[0] == v)
                    r = node_row(self.db, v)
                    t = self.sc.text(sec) or self.view_title(v) or humanize(r[2])
                    holders[v] = self.add(holder(parent_of.get(v, vid)), 'bolum', humanize(t) if re.fullmatch(r'_?[A-Za-z]\w*', t) else t,
                                          v=r[2], f=f'{r[3]}:1', c=cond, svc=svc_of(cond), d=n['d'], cv=r[3], rv=vid)['i']
            return holders[v]
        edges = {}               # (holder, target view | title, query) -> node
        def edge(hv, tv, kind, lab, it, note, rel, line, q='', direct=True, act=None):
            h = holder(hv)
            cond = it.get('c', '') if not it.get('db') else ''
            if not lab and it.get('k') == 'load' and rel and line:        # kendo/JS template menu: <a onclick="OpenPopup('..')">Plandan Sil</a> on the url line
                m = re.search(r'>([^<>]{3,60})</a>', (self.src(rel)[line - 1:line] or [''])[0])
                lab = self.sc.text(ui_text(m.group(1))) if m else ''
                if re.search(r'[#"\'+]|\{R:', lab): lab = ''
            good = direct and lab and not NOISE_LAB.fullmatch(lab) and len(lab) >= 3
            many = len(set(self.sc.rend.get(act, []))) > 1        # one action, several views (CreateReportDirectly?TemplateName=X): the view is a guess
            tgood = good and lab != 'Satıra tıkla'        # a row click names the click, not the screen
            title = it.get('title') or (re.sub(r' \(#[\w-]+\)$', '', lab) if tgood else ('Çıktı (yazdır)' if re.search(r'(?i)print|report', self.sc.kind[act][1]) else humanize(self.sc.kind[act][1].split('.')[-1]))
                                        if many and act else self.view_title(tv) or humanize(self.sc.kind[tv][1]))
            if not it.get('title') and not tgood and not (many and act) and tv in self.owner: title = self.nodes[self.owner[tv]]['t']    # the same screen keeps one name (EMR -> Tıbbi Kart)
            svc = svc_of(cond) if not it.get('db') else re.findall(r'servisi (\w\w)\b', it.get('c') or '')
            sk = ','.join(svc)       # a service-only button (Adli Vaka Muayenesi, Acil) stays apart from the general one (Muayene Ekle)
            e = edges.get((h, tv, q, sk)) or (None if q else edges.get((h, title.lower(), '', sk)))
            if e:
                if lab and direct and lab not in e['l']: e['l'].append(lab)
                if self.sc.kind[tv][1] != e['v'] and self.sc.kind[tv][1] not in e['x']: e['x'].append(self.sc.kind[tv][1])
                return
            kw = dict(l=[lab] if lab else [], f=f'{rel}:{line}' if rel and line else rel or '', s=it.get('s', ''), c=cond or (it.get('c') if it.get('db') else ''),
                      b=f'{it["f"]}:{it["ln"]}' if it.get('f') and it.get('ln') and it.get('k') != 'load' else '', svc=svc, y=re.findall(r'(?<!!)Yetki\("(\w+)"\)', cond or ''), o=note, u=it.get('url', ''), src=it.get('src', ''),
                      cv=it.get('f') or '', rv=vid, **({'act': act} if self.app and act else {}))
            if it.get('db') and not kw['y']: kw['y'] = re.findall(r'SC_SAYFA_OBJECT\.\d+ (\w+)', it.get('src') or '')
            pm = re.search(r'GetProfileTypeId\(\) ([=!])= (\d+)', cond or '')
            if pm: kw['pr'] = ('yalnız ' if pm.group(1) == '=' else 'değil: ') + {'1': 'hekim', '2': 'hemşire'}.get(pm.group(2), pm.group(2))
            e = self.screen(h, tv, kind, title, n['d'] + 1, noref=bool(q), tab=kind == 'bolum', **kw)
            edges[(h, tv, q, sk)] = e
            if not q: edges.setdefault((h, title.lower(), '', sk), e)
        links = [dict(it, db=1, s=it.get('section', ''), l=it.get('label', ''), c=it.get('note', ''), src=it.get('source', ''), a=[], k='db', ln=0, f='')
                 for it in p.get('nav_links', []) if isinstance(it, dict) and (it.get('from') or '').lower() in ro['view'].lower()]
        items = [it for it in ro['items'] + links if not it.get('h')]
        dbsec, codesec = defaultdict(int), {it['s'] for it in items if not it.get('db')}
        for it in items:          # a DB menu with its own section (Yeni Rapor types) gets a group node; one matching a code section merges there
            if it.get('db') and it.get('s', '') not in codesec: dbsec[it.get('s', '')] += 1
        for it, rnd in [(it, rnd) for rnd in (0, 1) for it in items]:    # direct openers first, so a helper's later popup does not take their labels
            if it.get('db') and rnd or it.get('db') and (it.get('s', '').startswith(('Ana Menü', 'Sayfa erişimi')) or not it.get('url')): continue
            v = byname.get(it['v'], vid) if not it.get('db') else it['s'] if dbsec[it.get('s', '')] >= 3 else vid
            lab = self.sc.text(it.get('l') or '') if it.get('db') else it['l']
            if lab.startswith(('(ikon)', '#')) or re.search(r'@|[{}]|==', lab) or it.get('k') == 'load': lab = ''    # icon-only / razor-generated text: no readable label
            if lab and not re.search(r'[^\W\d_]{2}', lab): lab = ''        # "( )": razor if/else leftovers, no words
            if not lab and not it.get('db') and it.get('f') and re.search(r'<t[dr]\b[^>]*\bonclick', (self.src(it['f'])[it['ln'] - 1:it['ln']] or [''])[0]): lab = 'Satıra tıkla'    # list row click (hasta listesi)
            acts = it['a'] or ([[self.sc.web_of(it['url']), 0, '']] if it.get('db') and self.sc.web_of(it['url']) else [])
            disp = {how[1:] for a, d, how in acts if how.startswith('~')}     # UpdateLink(this,'X'): only X, not every url of UpdateLink
            for a, d, how in acts:
                if how in disp or (d >= 2) != rnd: continue
                vs = [x for x in self.sc.rend.get(a, []) if x not in sids]
                if not vs:
                    if self.ops and d <= 1 and not self.sc.rend.get(a) and it.get('k') != 'load':
                        h = holder(v)
                        if (h, 'op', a) not in edges:
                            edges[(h, 'op', a)] = self.add(h, 'islem', lab or humanize(self.sc.kind[a][1].split('.')[-1]), l=[lab] if lab else [],
                                                           o=self.sc.kind[a][1], f=f'{it["f"]}:{it["ln"]}' if it.get('f') else '', d=n['d'] + 1)
                    continue
                tv = vs[0]
                if it.get('db'):
                    q = (it.get('url') or '').partition('?')[2]
                    kind = {'pencere': 'ekran'}.get(it.get('kind'), it.get('kind')) or ('rapor' if 'T_RAPOR_TIP' in (it.get('src') or '') else 'popup' if 'popup' in self.sc.kind[tv][1].lower() else 'ekran')
                    edge(v, tv, kind, lab, it, 'yeni sekme / pencere' if it.get('kind') == 'pencere' else '', it.get('src') if ':' in (it.get('src') or '') else '', '', q, act=a if self.app else None)
                    continue
                if d == 0:
                    rel, line = it['f'], it['ln']
                    ls = self.src(rel)          # the whole tag: <a href=".."\n data-..\n class="fancy-popup">
                    ok = self.opener(rel, line, max(2, next((j for j in range(line - 1, min(len(ls), line + 5)) if '>' in ls[j]), line - 1) - line + 2), 0)
                    if ok in (None, 'veri'): ok = 'bolum' if it['k'] == 'tab' else 'ekran'
                else:
                    us = [(fid, l) for u, fid, l in ro['url'].get(how.lstrip('~') if how else '', []) if u[0] != '?' and self.sc.web_of(u) == a]
                    rel, line = (self.sc.fpath[us[0][0]], us[0][1]) if us else (it['f'], it['ln'])
                    ok = self.opener(rel, line) if us else None
                    if ok is None and us and it.get('k') == 'load': ok = 'ekran' if re.search(r'<a\b[^>]*\bhref', (self.src(rel)[line - 1:line] or [''])[0]) else 'bolum'      # page-open load via a helper (GetExaPartial(url, "Tab")): tab content
                    if d == 1 and it.get('f') and self.opener(it['f'], it['ln'], 1, 0) == 'popup': ok = 'popup'     # <a class="fancy-popup" onclick="X()">
                    if ok == 'veri' or d >= 2 and ok not in ('popup', 'pencere', 'ekran'): continue    # save / json call, or a helper's html load: not a screen
                if ok == 'bolum' and it.get('k') not in ('tab', 'load') and 'popup' in self.sc.kind[tv][1].lower(): ok = 'popup'
                inpage = ok == 'bolum' and it.get('k') not in ('tab', 'load')          # ajax html into the page's own content area
                kind = 'ekran' if inpage else {'pencere': 'ekran', None: 'popup' if 'popup' in self.sc.kind[tv][1].lower() else 'ekran'}.get(ok, ok)
                note = ' · '.join(x for x in ('yeni sekme / pencere' if ok == 'pencere' else 'sayfanın içinde açılır' if inpage else '',
                                              'sayfa açılışı / adsız JS olayı' if it.get('k') == 'load' else '',
                                              f'ara adım: {how}()' if d >= 2 and how else '') if x)
                edge(v, tv, kind, lab, it, note, rel, line, direct=d <= 1, act=a)

NAV_TYPES = {}   # screens.json preset "app" -> its own Nav class; each such class adds itself below its definition

def nav_build(db, target, depth=5, profile=None, with_ops=False):
    pre = load_presets()
    key = next((k for k in pre if k.lower() == (target or '').lower()), None)
    if key and isinstance(pre[key], dict) and pre[key].get('app') in NAV_TYPES:
        nv = NAV_TYPES[pre[key]['app']](db, key, pre[key], depth).build()
        nav_prune(nv)
        return nv
    p = pre[key] if key else {'roots': [target], 'db_items': []}
    if not key and any(r[2].startswith('DepoPlus.Web/') for r in lookup(db, 'view:' + target)): p['app'] = 'mm'     # an MM view
    nv = Nav(db, key or '', p, profile, depth, with_ops)
    if not key:              # a single view: it is the root
        rows = [r for r in lookup(db, 'view:' + target) if r[1] == 'view']
        if not rows: print(f'view not found: {target}'); return None
        v = min(rows, key=lambda r: len(r[2]))[0]
        nv.add(None, 'kok', nv.view_title(v) or humanize(rows[0][2]), v=rows[0][2])
        nv.nodes[0]['k'] = 'ekran'; nv.owner[v] = 0; nv.q.append((0, v)); nv.run()
    else: nv.build()
    nav_prune(nv)
    return nv

def nav_prune(nv):
    """drop "sekme-bölüm" nodes that only hold repeats (shared widgets like _TextBox → Patient Key Data); renumber."""
    nodes, kids = nv.nodes, defaultdict(list)
    for n in nodes:
        if n['p'] is not None: kids[n['p']].append(n['i'])
    keep = {}
    def walk(i):
        n = nodes[i]
        k = [c for c in kids[i] if walk(c)]
        keep[i] = n['k'] != 'bolum' or bool(n['u']) or n.get('tab') and n['r'] < 0 or any(nodes[c]['r'] < 0 for c in k) or any(nodes[c]['k'] == 'bolum' for c in k)
        return keep[i]
    walk(0)
    alive = {i for i in keep if keep[i] and all(keep.get(a, True) for a in nv_anc(nodes, i))}
    new = {o: j for j, o in enumerate(sorted(alive))}
    out = []
    for o in sorted(alive):
        n = dict(nodes[o]); n['i'] = new[o]; n['p'] = new.get(n['p']) if n['p'] is not None else None
        n['r'] = new.get(n['r'], -1) if n['r'] >= 0 else -1
        out.append(n)
    nv.nodes = out
    for n in reversed(out):      # a section whose every child needs a service needs one of those services too (else it stays empty for others)
        ch = [c for c in out if c['p'] == n['i']]
        if n['k'] == 'bolum' and not n['svc'] and ch and all(c['svc'] and all(x[0] != '!' for x in c['svc']) for c in ch):
            n['svc'] = sorted({x for c in ch for x in c['svc']})

def nv_anc(nodes, i):
    while nodes[i]['p'] is not None:
        i = nodes[i]['p']; yield i

def nav_visible(nodes, svc=None):
    """service filter: a node needing services shows only for one of them; its subtree goes with it."""
    vis = [True] * len(nodes)
    for n in nodes:
        par = n['p']
        vis[n['i']] = (par is None or vis[par]) and (not svc or svc_ok(n['svc'], svc))
    return vis
NOISE_PROCS = frozenset(('PKG_ADM_BASE_GLOBAL.PREPARE_EXCEPTION_LISTE', 'SP_GLB_KAYDET_DEVELOPER_LOG'))
