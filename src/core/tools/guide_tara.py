"""Guide from a crawl: the screens the crawler collected and the texts written for them become the guide's data file.

<app>/guides/source/<key>/tara/<rol>/tara.json, *.png   the crawl of one sign-in (server/tarayici/tara.mjs; rol: doktor, hemsire): each screen,
                                                         window and menu with its clean image and the name and place of every element
<app>/guides/source/<key>/metin.json                    the texts (written by hand or by Claude from the code; the layout is in server/kilavuz.md)
<app>/guides/source/<key>/kilavuz.json, *.png           the guide's data and the images it names (guide-web draws the page from it)
<app>/guides/source/<key>/tara/ogeler.md                --liste: every crawled element with what it matched, for whoever writes metin.json
<app>/guides/source/<key>/tara/gorseller.md             the images the guide names (the ones that are published), for whoever checks them

Usage: python -I codemap.py guide-tara [--app cm] <key> [--liste]
  An element with no text in metin.json is left out of the guide and counted ("eşleşmeyen"); nothing is made up for it.
  Who sees an element comes from the crawls: seen in both sign-ins = ort, otherwise the sign-in it was seen in (metin.json may say otherwise).
"""
import json, os, re, shutil, sys

from core.config import APPS, guides_dir

ROL = {'doktor': 'dr', 'hemsire': 'hm'}
SIMGE = {'times': 'Sil (×)', 'remove': 'Sil (×)', 'trash': 'Sil', 'trash-o': 'Sil', 'print': 'Yazdır', 'star': 'Yıldız', 'star-o': 'Yıldız', 'calendar': 'Takvim',
         'history': 'Saat simgesi', 'clock-o': 'Saat simgesi', 'list': 'Liste simgesi', 'bars': 'Liste simgesi', 'list-alt': 'Liste simgesi', 'list-ul': 'Liste simgesi',
         'microphone': 'Mikrofon', 'pencil': 'Düzenle', 'edit': 'Düzenle', 'pencil-square-o': 'Düzenle', 'search': 'Ara', 'plus': 'Ekle', 'eye': 'Göster',
         'info': 'Bilgi', 'info-circle': 'Bilgi', 'refresh': 'Yenile', 'user': 'Hasta simgesi', 'copy': 'Kopyala', 'file-text': 'Belge', 'file-text-o': 'Belge',
         'download': 'İndir', 'chevron-down': 'Aç / kapat', 'angle-down': 'Aç / kapat', 'expand': 'Genişlet', 'compress': 'Daralt', 'comment': 'Not', 'question-circle': 'Yardım'}
# buttons that do the same thing on every screen; metin.json's own text for the name comes first
ORTAK = {'vazgeç': 'Kaydetmeden kapatır.', 'kapat (×)': 'Pencereyi kapatır.', 'kapat': 'Pencereyi kapatır.', 'takvim': 'Tarih seçmek için takvimi açar.',
         'mikrofon': 'Metni sesle yazdırır.', 'genişlet': 'Metin kutusunu büyütür; ardından <b>Daralt</b> görünür.'}


def low(s): return str(s or '').replace('İ', 'i').replace('I', 'ı').lower().strip()
def slug(s): return re.sub(r'[^a-z0-9]+', '_', low(s).translate(str.maketrans('çğıöşü', 'cgiosu'))).strip('_')
def norm(s): return re.sub(r'\s*\d+$', '', low(s)).strip()


def name(o):
    s = re.sub(r'^(fa|glyphicon|icon|mdi)-', '', o.get('simge') or '')
    return o.get('ad') or o.get('ipucu') or SIMGE.get(s) or (f'Simge ({s})' if s else '')


def tidy(e):
    """a dropdown box is not a button; the rows of a tree / list / box set become one element (5 rows or more, on 3 lines or more)"""
    og = [o for o in e['ogeler'] if o.get('gizli') or o.get('ek') or ('s2id_' not in o.get('yol', '') and not re.search(r'seçiniz', low(o.get('ad')))
          and not (o.get('tik') == 'javascript:void(0)' and not o.get('simge')))]
    sig = lambda o: re.sub(r'#[^>]+>', '#>', re.sub(r':nth-of-type\(\d+\)', '', o.get('yol', '')))
    grp = {}
    for o in og:
        if not o.get('simge') and not o.get('tik') and not o.get('acar') and not o.get('dugme') and not o.get('ek') and '>' in o.get('yol', '') \
                and re.search(r'>(a|li|span|div)$', sig(o)): grp.setdefault(sig(o), []).append(o)
    for g in grp.values():
        if len(g) < 5 or len({o['k'][1] // 10 for o in g}) < 3: continue
        x0, y0 = min(o['k'][0] for o in g), min(o['k'][1] for o in g)
        x1, y1 = max(o['k'][0] + o['k'][2] for o in g), max(o['k'][1] + o['k'][3] for o in g)
        og = [o for o in og if o not in g] + [{'ad': 'Liste satırları', 'k': [x0, y0, x1 - x0, y1 - y0], 'adet': len(g)}]
    for o in og:
        if low(o.get('ad')) == 'close' or (not o.get('ad') and low(o.get('ipucu')) == 'close'): o['ad'], o['ipucu'] = 'Kapat (×)', ''
    e['ogeler'] = og


class Guide:
    def __init__(self, app, key):
        self.key, self.src = key, os.path.join(guides_dir(app), 'source', key)
        self.meta = json.load(open(os.path.join(self.src, 'meta.json'), encoding='utf-8'))
        mf = os.path.join(self.src, 'metin.json')
        M = json.load(open(mf, encoding='utf-8')) if os.path.isfile(mf) else {}
        self.M = M
        self.oge = {sid: {low(k) if not k.startswith(('tik:', 'simge:')) else k: v for k, v in d.items()} for sid, d in (M.get('oge') or {}).items()}
        self.once = set(M.get('birkez') or [])
        self.crawl = {}                                             # role -> {screen id: screen}, in crawl order
        t = os.path.join(self.src, 'tara')
        for r in sorted(os.listdir(t) if os.path.isdir(t) else [], key=lambda r: (list(ROL).index(r) if r in ROL else 9, r)):
            f = os.path.join(t, r, 'tara.json')
            if not os.path.isfile(f): continue
            d = json.load(open(f, encoding='utf-8'))
            for e in d['ekranlar']: tidy(e)
            self.crawl[r] = {e['id']: e for e in d['ekranlar']}
        self.missing, self.seen = [], {}                            # elements with no text; role -> {(screen id, name)}
        for r, scr in self.crawl.items():
            self.seen[r] = {(e['id'], (self.find(e, o) or {}).get('ad') or name(o)) for e in scr.values() for o in e['ogeler'] if self.find(e, o)}

    def ids(self, e):
        out = [e['id']]
        if e.get('servis'):                                         # a window crawled again for one service: the texts of the plain window apply
            s = '_' + slug(e['servis'][0])[:8]
            if e['id'].endswith(s): out.append(e['id'][:-len(s)])
        if e.get('tur') in ('ekran', 'gorunum'): out.append('form')
        return out + ['*']

    def find(self, e, o):
        ad, tik = norm(name(o)), o.get('tik') or ''
        for sid in self.ids(e):
            soz = self.oge.get(sid) or {}
            for k, v in soz.items():
                if k.startswith('tik:') and tik.startswith(k[4:]): return v
            if o.get('gizli') and 'gizli' in soz: return soz['gizli']
            if ad in soz: return soz[ad]
            for k, v in soz.items():
                if ad and len(k) > 3 and not k.startswith(('tik:', 'simge:')) and ad.startswith(k): return v
            if o.get('simge') and 'simge:' + o['simge'] in soz: return soz['simge:' + o['simge']]
        if ad in ORTAK: return {'metin': ORTAK[ad]}
        return None

    def figure(self, role, e, title, link, shown=None):
        """one screen of one crawl as a figure: its image and its elements in reading order (lines of 16 px, left to right; by group when
        metin.json orders the groups). shown: the names the main figure already lists (a view of the same screen repeats only `tekrar`)"""
        other = [r for r in self.crawl if r != role]
        cut = e.get('kes', 0)
        og = e['ogeler'] + [dict(x, elle=True) for x in (self.M.get('elle') or {}).get(e['id'], [])]
        line, rows = None, []
        for o in sorted(og, key=lambda o: o['k'][1]):
            if line is None or o['k'][1] > line + 16: line = o['k'][1]; rows.append([])
            rows[-1].append(o)
        og = [o for r in rows for o in sorted(r, key=lambda o: o['k'][0])]
        order = next((self.M['grup'][i] for i in self.ids(e) if i in (self.M.get('grup') or {})), [])
        out, at, again = [], set(), set((self.M.get('tekrar') or {}).get(e['id'], []))
        cand = []
        for o in og:
            x, y, w, h = o['k']
            if x < 0 or y < cut or x >= e['boyut'][0] or y >= e['boyut'][1]: continue
            m = dict(o, ad=o['ad']) if o.get('elle') and o.get('metin') else self.find(e, o)
            if not m: self.missing.append((role, e['id'], name(o), o.get('simge', ''), (o.get('tik') or '')[:50])); continue
            if m.get('atla'): continue
            cand.append((order.index(m['grup']) if m.get('grup') in order else len(order), o, m))
        for _, o, m in sorted(cand, key=lambda c: c[0]):
            x, y, w, h = o['k']; y -= cut
            ad = m.get('ad') or name(o)
            if shown is not None and ad in shown and ad not in again: continue
            if (ad, x // 12, y // 12) in at or (ad in self.once and any(d['ad'] == ad for d in out)): continue
            at.add((ad, x // 12, y // 12))
            both = any((e['id'], ad) in self.seen[r] or (e['id'] in self.crawl[r] and (m.get('veri') or ad in self.once or o.get('elle'))) for r in other)
            d = {'no': len(out) + 1, 'rol': m.get('rol') or ('ort' if both else ROL.get(role, 'ort')), 'ad': ad,
                 'metin': (m.get('metin') or '').strip(), 'k': [x, y, w, h]}
            if m.get('grup') and shown is None: d['grup'] = m['grup']          # a view lists the few elements that differ: no group headings
            c = dict(m.get('sart') or {})
            if o.get('servis') or e.get('servis'): c['servis'] = o.get('servis') or e['servis']
            if c: d['sart'] = c
            to = link.get(m.get('ac') or o.get('acar') or '')
            if to: d['ac'] = to
            out.append(d)
        pre = '' if role == next(iter(self.crawl)) else ROL.get(role, role) + '_'
        shutil.copyfile(os.path.join(self.src, 'tara', role, e['dosya']), os.path.join(self.src, pre + e['dosya']))
        g = {'t': 'gorsel', 'ad': title, 'dosya': pre + e['dosya'], 'boyut': [e['boyut'][0], e['boyut'][1] - cut], 'temiz': True, 'ogeler': out}
        if e.get('servis'): g['sart'] = {'servis': e['servis']}
        return g

    def build(self):
        M, first = self.M, next(iter(self.crawl))
        S = M.get('sayfa') or {}
        wins = []                                                   # (role, screen): windows and tabs, each a page of its own
        for r, scr in self.crawl.items():
            for e in scr.values():
                if e['tur'] in ('pencere', 'sekme') and not (S.get(e['id']) or {}).get('atla') and not any(e['id'] == x[1]['id'] for x in wins): wins.append((r, e))
        link = {}
        for r, e in wins:
            k = self.key + '-' + slug(re.sub(r'^p_', '', e['id']))
            while k in link.values(): k += '_2'
            link[e['id']] = k
        title = lambda e: (S.get(e['id']) or {}).get('ad') or e.get('ad') or e.get('acan') or e['id']
        main_ad = M.get('ad') or self.meta['title']
        main = {'k': self.key, 'ad': main_ad, 'tur': 'ekran', 'bloklar': [{'t': 'p', 'h': h} for h in ([M['giris']] if isinstance(M.get('giris'), str) else M.get('giris') or [])]}
        base = self.crawl[first]
        views = M.get('gorunum') or [[e['id'], main_ad + (' · ' + e['servis'][0] if e.get('servis') else '')] for e in base.values() if e['tur'] == 'ekran']
        shown = None
        for i, (sid, ad) in enumerate(views):
            r, sid = sid.split(':', 1) if ':' in sid else (first, sid)
            e = self.crawl.get(r, {}).get(sid)
            if not e: print(f'  uyarı: görünüm taramada yok: {sid}'); continue
            g = self.figure(r, e, ad, link, shown if e['tur'] == 'gorunum' else None)
            if i == 0: shown = {o['ad'] for o in g['ogeler']}
            if not g['ogeler'] and i: continue                      # a view or a service's screen that adds nothing: no figure, no heading
            if e.get('servis') and not M.get('gorunum'): main['bloklar'].append({'t': 'bas', 'ad': f'Yalnız {e["servis"][0]} servisinde çıkan düğmeler', 'sart': {'servis': e['servis']}})
            main['bloklar'].append(g)
        used = {v[0].split(':')[-1] for v in views}
        menus = [e for e in base.values() if e['tur'] == 'menu' and e['id'] not in used and not (S.get(e['id']) or {}).get('atla')]
        menus = [g for g in (self.figure(first, e, (S.get(e['id']) or {}).get('ad') or (e.get('acan') or e['ad']) + ' menüsü', link) for e in menus) if g['ogeler']]
        if menus: main['bloklar'] += [{'t': 'bas', 'ad': 'Açılır menüler'}] + menus
        main['bloklar'] += M.get('bolum') or []
        pages = [main]
        for r, e in wins:
            s, up = S.get(e['id']) or {}, self.crawl[r].get(e.get('ust') or '')
            where = f'<b>{title(up)}</b> içindeki ' if up else ''
            intro = s.get('giris') or (f'{where}<b>{e.get("acan") or e["ad"]}</b> düğmesiyle {"yeni sekmede " if e["tur"] == "sekme" else ""}açılır'
                                       + (f'; başlığı <b>{e["ad"]}</b>\'dir.' if e.get('ad') and low(e['ad']) != low(e.get('acan')) else '.'))
            p = {'k': link[e['id']], 'ad': title(e), 'tur': 'pencere', 'bloklar': [{'t': 'p', 'h': intro}, self.figure(r, e, title(e), link)] + (s.get('bolum') or [])}
            c = dict(s.get('sart') or {})
            if e.get('servis'): c['servis'] = e['servis']
            if c: p['sart'] = c
            pages.append(p)
        names = {low(p['ad']): p['k'] for p in pages[1:]}          # a button named like a window opens it, even where the crawl did not click it
        for p in pages:
            for b in p['bloklar']:
                for o in b.get('ogeler') or []:
                    if not o.get('ac') and names.get(low(o['ad'])) and names[low(o['ad'])] != p['k']: o['ac'] = names[low(o['ad'])]
        return {'k': self.key, 'ad': main_ad, 'sayfalar': pages}

    def listing(self):
        """tara/ogeler.md: what the crawl saw, screen by screen, and the text each element matched (for whoever writes metin.json)"""
        L = ['# Taramada görülen öğeler', '', 'Satır: ad | simge | ipucu | tıklama | açtığı ekran | metin.json eşleşmesi (yoksa EŞLEŞMEDİ).', '']
        for r, scr in self.crawl.items():
            for e in scr.values():
                L.append(f'## {r} · `{e["id"]}` · {e["tur"]} · {e.get("ad") or ""}' + (f' · açan: {e["acan"]}' if e.get('acan') else '')
                         + (f' · üst: {e["ust"]}' if e.get('ust') else '') + (f' · servis: {e["servis"][0]}' if e.get('servis') else '') + f' · görsel: tara/{r}/{e["dosya"]}')
                for o in sorted(e['ogeler'], key=lambda o: (o['k'][1] // 16, o['k'][0])):
                    m = self.find(e, o)
                    L.append(f'- {name(o)} | {o.get("simge") or ""} | {o.get("ipucu") or ""} | {(o.get("tik") or "")[:60]} | {o.get("acar") or ""} | '
                             + (('atla' if m.get('atla') else (m.get('ad') or name(o))) if m else 'EŞLEŞMEDİ') + (f' | {o["adet"]} yerde' if o.get('adet') else ''))
                L.append('')
        open(os.path.join(self.src, 'tara', 'ogeler.md'), 'w', encoding='utf-8', newline='\n').write('\n'.join(L))


def main(argv):
    argv = list(argv); app = 'cm'
    if hasattr(sys.stdout, 'reconfigure'): sys.stdout.reconfigure(errors='replace')     # a crawled name may hold a sign the console cannot print
    if '--app' in argv:
        i = argv.index('--app'); app = argv[i + 1]; del argv[i:i + 2]
    if app not in APPS: raise SystemExit(f'unknown project {app!r}: one of {", ".join(APPS)}')
    keys = [a for a in argv if not a.startswith('--')]
    if len(keys) != 1 or not re.fullmatch(r'[a-z0-9_]+', keys[0]): raise SystemExit('usage: guide-tara [--app cm] <key> [--liste]')
    g = Guide(app, keys[0])
    if not g.crawl: print(f'no crawl for {keys[0]}: {os.path.join(g.src, "tara")}'); return 1
    d = g.build()
    figs = [b for p in d['sayfalar'] for b in p['bloklar'] if b['t'] == 'gorsel']
    miss = sorted(set(g.missing))
    if '--liste' in argv:
        g.listing(); print('ok', os.path.join('tara', 'ogeler.md'))
        for m in miss: print('  eşleşmeyen:', ' | '.join(m))
    json.dump(d, open(os.path.join(g.src, 'kilavuz.json'), 'w', encoding='utf-8', newline='\n'), ensure_ascii=False, indent=1)
    L = ['# Kılavuzun görselleri', '', 'Satır: dosya | sayfa | görsel | öğe sayısı. Yayınlanan görseller yalnız bunlardır.', '']
    L += [f'- {b["dosya"]} | {p["ad"]} | {b["ad"]} | {len(b["ogeler"])}' for p in d['sayfalar'] for b in p['bloklar'] if b['t'] == 'gorsel']
    open(os.path.join(g.src, 'tara', 'gorseller.md'), 'w', encoding='utf-8', newline='\n').write('\n'.join(L) + '\n')
    print(f'ok {keys[0]}: {len(d["sayfalar"])} sayfa, {len(figs)} görsel, {sum(len(b["ogeler"]) for b in figs)} öğe, {len(miss)} eşleşmeyen'
          f' ({", ".join(g.crawl)})')
    return 0
