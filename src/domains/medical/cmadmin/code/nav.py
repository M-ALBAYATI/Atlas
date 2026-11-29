"""CM Admin UI map: the Angular UI map plus its menu (Menu.constants.ts) and its own display conditions."""
import os, re
from collections import defaultdict, deque

from domains.medical.cmadmin.code.facts import ad_title
from core.config import AD_REPOS
from core.db import meta
from core.text import read_text
from core.views.angular import NgApp, NgNav
from core.views.nav import NAV_TYPES


# kullanıcı -> menü grubu (Menu.constants.ts MenuGroupNames) -> sayfa (app-routing.module.ts) -> MatDialog pencereleri (ekleme / düzenleme,
# silme ve kaydet onayı); no permission per page: every route has AuthGuardService (a valid access_token cookie)
TR_KEY = str.maketrans({'ç': 'c~', 'ğ': 'g~', 'ı': 'h~', 'ö': 'o~', 'ş': 's~', 'ü': 'u~'})
def tr_key(s): return s.replace('İ', 'i').replace('I', 'ı').lower().translate(TR_KEY)      # Turkish order (localeCompare 'tr')

class AdApp(NgApp):
    """NgApp of the CM Admin front end, plus its menu (Menu.constants.ts: { route, title, icon, group: MenuGroupNames.X[, permission] }, grouped and sorted
    the way the page does it) and the titles of its pages (menu title, list <h1>) and dialogs (<app-dialog-header [title]>)."""
    def __init__(self, db, titles=None):
        super().__init__(db, AD_REPOS[0], titles)
        self.groups, self.menu, self.dtitle = [], [], {}
        base = meta(db, 'base') or ''
        for comp, c in self.comps.items():        # a dialog's own fixed title: <app-dialog-header [title]="'DHG İlaç ' + (..)"> / title="Kaydı Sil"
            try: src = read_text(os.path.join(base, AD_REPOS[0], c['tpl']) if c['tpl'] else os.path.join(base, c['f']))
            except OSError: continue
            hm = re.search(r'''<app-dialog-header\b[^>]*?(?:\[title\]\s*=\s*"\s*('[^"]*)"|(?<![\w\[.-])title\s*=\s*"([^"]+)")''', src)
            if hm: self.dtitle[comp] = ad_title(hm.group(1)) if hm.group(1) else hm.group(2)
        row = db.execute("SELECT repo, path FROM files WHERE path LIKE '%constants/Menu.constants.ts'").fetchall()
        row = next((r for r in row if os.path.basename(r[0]) == AD_REPOS[0]), None)
        try: text = read_text(os.path.join(*row)) if row else ''
        except OSError: text = ''
        at = lambda p: f'{AD_REPOS[0]}/{row[1]}:{text.count(chr(10), 0, p) + 1}'
        gm = re.search(r'\bMenuGroupNames\s*=\s*\{([^}]*)\}', text)
        names = [(k, v, gm.start(1) + m.start()) for m in re.finditer(r"(\w+)\s*:\s*'([^']+)'", gm.group(1)) for k, v in [m.groups()]] if gm else []
        items = defaultdict(list)
        for m in re.finditer(r"\{\s*route\s*:\s*'([^']+)'\s*,\s*title\s*:\s*'([^']+)'\s*,\s*icon\s*:\s*'([^']*)'\s*,\s*group\s*:\s*MenuGroupNames\.(\w+)\s*(?:,[^{}]*)?\}", text):      # a later field (permission) may follow the group
            if not re.search(r'//', text[text.rfind('\n', 0, m.start()) + 1:m.start()]): items[m.group(4)].append((m.group(2), m.group(1), at(m.start())))
        for k, v, p in names:
            if items.get(k): self.groups.append((v, sorted(items[k], key=lambda x: tr_key(x[0])), at(p)))
        self.menu = [(t, link, g, a) for g, its, _ in self.groups for t, link, a in its]
        self.mtitle = {}
        for t, link, _, _ in self.menu:
            r = self.route_of(link)
            if r: self.mtitle.setdefault(r['comp'], t)

    def own_title(self, comp):
        """a title the code gives (dialog header, menu, list <h1>), else ''."""
        return self.dtitle.get(comp) or self.titles.get(comp) or self.mtitle.get(comp) or next((x[1] for x in self.ui(comp) if x[0] == 'nghead' and not re.search(r'[{}]', x[1])), '')

    def titles_all(self): return {c: self.dtitle.get(c) or self.title(c) for c in self.comps}

class AdNav(NgNav):
    def __init__(self, db, name, p, depth=5):
        self.db, self.p, self.depth, self.profile = db, p, depth, None
        self.app = AdApp(db, p.get('titles'))
        self.nodes, self.owner, self.q = [], {}, deque()

    def screen(self, parent, comp, kind, title, depth, **kw):
        """a dialog with a fixed header is named by it (DHG İlaç Ekleme / Düzenleme); the buttons that open it stay as its labels."""
        return super().screen(parent, comp, kind, self.app.dtitle.get(comp) or title if kind == 'popup' else title, depth, **kw)

    def build(self):
        A = self.app
        self.add(None, 'kok', self.p.get('title') or 'CM Admin kullanıcısı')
        home = next((r for r in A.routes if r['path'] == ''), None)
        if home: self.screen(0, home['comp'], 'ekran', A.own_title(home['comp']) or 'Ana sayfa', 1, u='/', f=home['at'], g=home['guard'], ra=home['at'],
                             o='açılış sayfası; menüdeki sayfaların kutucukları ve arama')
        for g, items, gat in A.groups:
            gi = self.add(0, 'menu', g, l=[g], f=gat, d=1, o='sol menü grubu')['i']
            for t, link, at in items:
                r = A.route_of(link)
                if not r: self.add(gi, 'dis', t, l=[t], u=link, f=at, d=2); continue
                self.screen(gi, r['comp'], 'ekran', t, 2, l=[t], u=link, f=at, g=r['guard'], pm=r['perm'], ra=r['at'])
        self.run()
        rest = [r for r in A.routes if r['comp'] not in self.owner]
        if rest:
            h = self.add(0, 'bolum', 'Menüde olmayan sayfalar (adresle açılır)', d=1, tab=True, o='menüde yok; adres çubuğundan ya da başka bir sayfadaki bağlantıyla açılır')['i']
            for r in rest: self.screen(h, r['comp'], 'ekran', A.own_title(r['comp']) or A.title(r['comp']), 2, u='/' + r['path'], f=r['at'], g=r['guard'], pm=r['perm'], ra=r['at'])
            self.run()
        for n in self.nodes:          # opened only from a method nothing calls (its button left in a comment: Bakanlık / Medula lists)
            m = re.search(r'kod içinden: (\w+)\(\)', n.get('o') or '')
            c = n.get('cc')
            if not m or not c or m.group(1) in ('ngOnInit', 'ngAfterViewInit', 'constructor'): continue
            fn = m.group(1)
            used = any(rt == 'ngui' and f'f:{fn}' in tg.split() for rt, _, tg, *_ in A.ui(c)) or \
                   any(x[0] == 'ngself' and x[1] == fn for fs in A.mf.get(c, {}).values() for x in fs)
            if not used: n['o'] += ' · çağıran yok (şablonda butonu yok ya da yorum satırında)'
        return self

    def guard(self, g, at):
        return {'k': 'yetki', 'v': g, 'e': f'canActivate: [{g}]', 's': f'Giriş: {g}', 'at': at, 'df': self.app.svcm.get((g, 'canActivate'), ''), 'm': '', 'ch': [], 'p': [], 'tb': [],
                't': f'Rota koruması {g}: tarayıcıda süresi dolmamış access_token çerezi olmalı (AuthServiceService.isAuthenticated); yoksa giriş sayfasına '
                     'yönlendirir (login-url.ts). Sayfa bazında yetki yok: her sayfa oturum açmış her CM Admin kullanıcısına açık; WebApi de yalnız [Authorize] '
                     '(Core Token.API ile doğrulanan JWT) ister.'}

    def atom(self, comp, e, neg, raw):
        if re.match(r'records\.isDeletedView\b', e):       # RecordActions: the status filter's "Silinmiş" choice swaps the row's buttons
            return {'k': 'veri', 'v': 'statusFilter', 'e': raw, 's': 'Durum: Silinmiş' + (' değil' if neg else ''), 'at': '', 'm': '', 'ch': [], 'p': [], 'tb': [],
                    'df': self.app.svcm.get(('RecordActions', 'isDeletedView'), ''),
                    't': "Durum filtresinde 'Silinmiş' seçili değilse (Tümü / Aktif / Pasif): satırda İşlemler menüsü (Düzenle / Sil)." if neg else
                         "Durum filtresinde 'Silinmiş' seçiliyse (ListStatus.Deleted = 3): satırda yalnız Geri getir butonu."}
        return super().atom(comp, e, neg, raw)

NAV_TYPES['ad'] = AdNav
