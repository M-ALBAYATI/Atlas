"""Interactive screen guide: one page for every screen of a project, drawn from each guide's data file.

<app>/guides/source/<key>/kilavuz.json   the guide's data: the screen and every window it opens, each a page of its own
                                         (numbered elements, who sees them, the condition they appear under, the window they open)
<app>/guides/kilavuz.html                the page (web/guide/ template, one file)
<app>/guides/veri/index.js, <key>.js     page index and one data file per guide (loaded when its page is opened)

Usage: python -I codemap.py guide-web [--app cm] [key ...] [--convert]
  kilavuz.json is the source from then on. A guide that has none yet gets it from its user.html (new layout: table.leg rows);
  --convert writes it again from user.html (hand edits in kilavuz.json are lost).
"""
import html, json, os, re, struct, time

from core.config import APP_TITLES, APPS, ROOT_DIR, guides_dir

WEB = os.path.join(ROOT_DIR, 'web', 'guide')
BLK = re.compile(r'<p(?:\s[^>]*)?>(.*?)</p>|<section class="fig[^"]*">(.*?)</section>|<table class="(wrap|scr)">(.*?)</table>', re.S)
ROW = re.compile(r'<tr(?: class="(grp|dr|hm|ort)")?>(.*?)</tr>', re.S)
OPENS = re.compile(r'başlığı.*açılır|açılır.*başlığı', re.S)     # a window's first sentence: the button that opens it and its title
SERVICE = re.compile(r'([A-ZÇĞİÖŞÜ][^.,;(]*?)\s+serv(?:isinde|isi\b|islerinde)')


def low(s): return s.replace('İ', 'i').replace('I', 'ı').lower()
def plain(h): return re.sub(r'\s+', ' ', html.unescape(re.sub(r'<[^>]+>', '', h))).strip()
def cap(s): return ({'i': 'İ', 'ı': 'I'}.get(s[0], s[0].upper()) + s[1:]) if s else s


def slug(s):
    return re.sub(r'[^a-z0-9]+', '_', low(s).translate(str.maketrans('çğıöşü', 'cgiosu'))).strip('_')


def png_size(p):
    try:
        with open(p, 'rb') as f: b = f.read(24)
        return list(struct.unpack('>II', b[16:24])) if b[:8] == b'\x89PNG\r\n\x1a\n' else None
    except OSError: return None


def cond(text):
    """the condition a button or window appears under, read from the guide's own sentence"""
    c, t = {}, plain(text)
    sv = [m.group(1).strip() + (' servisleri' if m.group(0).endswith('lerinde') else '') for m in SERVICE.finditer(t)]
    if re.search(r'çocuk servis', low(t)) and not sv: sv = ['Çocuk Hastalıkları']
    if sv: c['servis'] = sv
    if re.search(r'18 yaşından küçük', t): c['yas'] = '<18'
    m = re.search(r'([A-ZÇĞİÖŞÜ][^.,;]*?) yetkisi', t)
    if m: c['yetki'] = m.group(1).strip()
    return c


def name_text(cell):
    """'<b>Tanı Ekle:</b> tanı seçme penceresini açar.' -> ('Tanı Ekle', 'Tanı seçme penceresini açar.')"""
    m = re.match(r'(.*?):\s*(?:</b>)?\s*(.*)$', cell, re.S)
    if m and '<b>' in m.group(1): return plain(m.group(1)), cap(re.sub(r'^</b>\s*', '', m.group(2)).strip())
    b = re.search(r'<b>(.*?)</b>', cell, re.S)
    return (plain(b.group(1)) if b else plain(cell)[:40]), cell.strip()


def blocks(rest, src):
    out = []
    for m in BLK.finditer(rest):
        if m.group(1) is not None:
            if 'class="roller"' not in m.group(0): out.append({'t': 'p', 'h': m.group(1).strip()})
        elif m.group(2) is not None:
            fig = m.group(2)
            h3 = re.search(r'<h3[^>]*>(.*?)</h3>', fig, re.S); img = re.search(r'<img[^>]*src="([^"]+)"', fig)
            g = {'t': 'gorsel', 'ad': re.sub(r'^Görsel \d+\s*·\s*', '', plain(h3.group(1))) if h3 else '', 'dosya': img.group(1) if img else '', 'ogeler': []}
            size = png_size(os.path.join(src, g['dosya']))
            if size: g['boyut'] = size
            sv = re.match(r'Alt şerit · (.+)$', g['ad'])
            if sv: g['sart'] = {'servis': [sv.group(1)]}
            grp = ''
            for cls, inner in ROW.findall(fig):
                tds = re.findall(r'<td[^>]*>(.*?)</td>', inner, re.S)
                if cls == 'grp': grp = plain(tds[0]); continue
                if not cls or len(tds) < 2: continue
                ad, metin = name_text(tds[-1])
                e = {'no': int(plain(tds[0])), 'rol': cls, 'ad': ad, 'metin': metin}
                if grp: e['grup'] = grp
                g['ogeler'].append(e)
            out.append(g)
        else:
            rows = [(cls, re.findall(r'<t[dh][^>]*>(.*?)</t[dh]>', inner, re.S)) for cls, inner in ROW.findall(m.group(4))]
            out.append({'t': 'scr' if m.group(3) == 'scr' else 'tablo', 'bas': [plain(c) for c in rows[0][1]],
                        'sat': [[c.strip() for c in r] for _, r in rows[1:]], 'rol': [cls for cls, _ in rows[1:]]})
    return out


def convert(key, src):
    body = open(os.path.join(src, 'user.html'), encoding='utf-8').read()
    meta = json.load(open(os.path.join(src, 'meta.json'), encoding='utf-8'))
    m = re.search(r'<p class="sub2">(.*?)</p>', body, re.S)
    main = {'k': key, 'ad': meta['title'], 'tur': 'ekran', 'bloklar': [{'t': 'p', 'h': m.group(1).strip()}] if m else []}
    pages, windows, named = [main], False, {}
    for s in re.split(r'(?=<h2[\s>])', body)[1:]:
        h = re.match(r'<h2(?:\s+id="([^"]*)")?[^>]*>\s*(?:\d+\.\s*)?(.*?)</h2>', s, re.S)
        title, bl = plain(h.group(2)), blocks(s[h.end():], src)
        first = next((b['h'] for b in bl if b['t'] == 'p'), '')
        windows = windows or bool(h.group(1)) or bool(OPENS.search(first))
        scr = [b for b in bl if b['t'] == 'scr']
        if scr:      # "Bu ekrandan açılan diğer ekranlar": windows without an image, each a short page
            for cls, r in zip(scr[0]['rol'], scr[0]['sat']):
                p = {'k': slug(plain(r[0])), 'ad': plain(r[0]), 'tur': 'pencere', 'rol': cls or 'dr', 'bloklar': [{'t': 'p', 'h': r[1]}]}
                c = cond(r[1])
                if c: p['sart'] = c
                pages.append(p)
            continue
        if not windows:
            main['bloklar'].append({'t': 'bas', 'ad': title}); main['bloklar'] += bl
            for b in bl:    # "Düğme | Çıkma şartı": the condition of the named buttons, used for their rows and windows
                if b['t'] == 'tablo' and len(b['bas']) == 2 and 'şart' in low(b['bas'][1]):
                    for r in b['sat']:
                        for n in plain(r[0]).split(','): named[low(n.strip())] = cond(r[1])
            continue
        p = {'k': slug(title), 'ad': title, 'tur': 'pencere', 'bloklar': bl}
        if h.group(1): p['kod'] = h.group(1)
        c = cond(first.split('.')[0])
        if c: p['sart'] = c
        pages.append(p)
    titles = sorted(((low(p['ad']), p['k']) for p in pages[1:]), key=lambda t: -len(t[0]))
    for p in pages:
        if p is not main and not p.get('sart') and named.get(low(p['ad'])): p['sart'] = named[low(p['ad'])]
        for b in p['bloklar']:
            if b['t'] != 'gorsel': continue
            for e in b['ogeler']:
                c = dict(b.get('sart') or {}); c.update(named.get(low(e['ad'])) or {})
                if p is main and c: e['sart'] = c
                nm, tx = low(e['ad']), low(plain(e['metin']))
                menu = 'menü' in tx          # a button that only opens a menu links to no window; the menu's own rows do
                hit = next((k for t, k in titles if (t == nm or (t in nm and not menu)) and k != p['k']), None)
                if not hit and not menu and re.search(r'aç|göster', tx): hit = next((k for t, k in titles if t in tx and k != p['k']), None)
                if hit: e['ac'] = hit
    d = {'k': key, 'ad': meta['title'], 'sayfalar': pages}
    if meta.get('parent'): d['ust'] = meta['parent']
    return d


def build(app, only, force):
    out = guides_dir(app); src = os.path.join(out, 'source')
    if not os.path.isdir(src): print(f'no guide sources for {app}: {src}'); return 0
    os.makedirs(os.path.join(out, 'veri'), exist_ok=True)
    index = {'uyg': app, 'baslik': APP_TITLES.get(app, app), 'kilavuz': [], 'sayfa': {}}; services = set()
    for key in sorted(os.listdir(src)):
        d = os.path.join(src, key); js = os.path.join(d, 'kilavuz.json')
        if key.startswith('_') or not os.path.isfile(os.path.join(d, 'meta.json')): continue
        fresh = 'class="rl"' in open(os.path.join(d, 'user.html'), encoding='utf-8').read() if os.path.isfile(os.path.join(d, 'user.html')) else False
        if (force or not os.path.isfile(js)) and fresh and (not only or key in only):
            json.dump(convert(key, d), open(js, 'w', encoding='utf-8', newline='\n'), ensure_ascii=False, indent=1)
            print('converted', key)
        if not os.path.isfile(js): print('skip', key, '(eski düzen: kilavuz.json yok)'); continue
        g = json.load(open(js, encoding='utf-8'))
        index['kilavuz'].append({'k': key, 'ad': g['ad'], 'ust': g.get('ust', '')})
        for p in g['sayfalar']:
            if p['k'] in index['sayfa']: print('  uyarı: aynı sayfa anahtarı iki kılavuzda:', p['k'])
            rol = sorted({e['rol'] for b in p['bloklar'] if b['t'] == 'gorsel' for e in b['ogeler']})
            index['sayfa'][p['k']] = {'ad': p['ad'], 'g': key, 'tur': p['tur'], **({'sart': p['sart']} if p.get('sart') else {}),
                                      **({'rol': rol} if rol else {})}
        open(os.path.join(out, 'veri', key + '.js'), 'w', encoding='utf-8', newline='\n').write(
            f'KV.yukle({json.dumps(key)},{json.dumps(g, ensure_ascii=False, separators=(",", ":"))});\n')
        figs = [b for p in g['sayfalar'] for b in p['bloklar'] if b['t'] == 'gorsel']
        for c in [p.get('sart') for p in g['sayfalar']] + [b.get('sart') for b in figs] + [e.get('sart') for b in figs for e in b['ogeler']]:
            services.update((c or {}).get('servis') or [])
        n = sum(len(b['ogeler']) for b in figs)
        print('ok', key, f'({len(g["sayfalar"])} sayfa, {n} öğe)')
    index['servis'] = sorted(services, key=slug)
    index['v'] = v = str(int(time.time()))     # the browser keeps the data files otherwise: a rebuilt guide showed the old data
    open(os.path.join(out, 'veri', 'index.js'), 'w', encoding='utf-8', newline='\n').write(
        f'KV.dizin={json.dumps(index, ensure_ascii=False, separators=(",", ":"))};\n')
    rd = lambda n: open(os.path.join(WEB, n), encoding='utf-8').read()
    page = rd('kilavuz.html').replace('/*@css*/', rd('kilavuz.css')).replace('/*@js*/', rd('kilavuz.js')).replace('veri/index.js', 'veri/index.js?v=' + v)
    open(os.path.join(out, 'kilavuz.html'), 'w', encoding='utf-8', newline='\n').write(page)
    print('ok kilavuz.html', f'({len(index["kilavuz"])} kılavuz, {len(index["sayfa"])} sayfa)')
    return 0


def main(argv):
    argv = list(argv); app = 'cm'
    if '--app' in argv:
        i = argv.index('--app'); app = argv[i + 1]; del argv[i:i + 2]
    if app not in APPS: raise SystemExit(f'unknown project {app!r}: one of {", ".join(APPS)}')
    return build(app, [a for a in argv if not a.startswith('--')], '--convert' in argv)
