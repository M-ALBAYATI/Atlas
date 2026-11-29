"""Layout counts of every tab, taken by a headless browser from the built page, compared with the recorded ones.

  python -I tests/layout.py            compare with tests/layout_baseline.json; exit 1 when a count grew
  python -I tests/layout.py record     write the current counts as the new baseline (after looking at the page)
  python -I tests/layout.py show       only print the counts
  python -I tests/layout.py alone      each project counted in a page of its own, with only its own data file loaded: a tab that reads
                                       another project's data fails here (its counts differ from the baseline or it cannot be drawn);
                                       then every tab is compared with a one-file copy of the page (data tables in the page): a tab that
                                       reads a data table while the page loads, before its data file is in, is drawn with fewer elements

Per tab (web/core/core.js, the #…&xaudit=1 hook): cut = texts ending in "…", out = texts spilling out of their own box, small = texts under
11 px, half = texts with a fractional size, page = sideways page scroll in px, fail = the tab could not be drawn. SVG drawings are not counted.

Run `python -I codemap.py map` first: the test reads domains/<domain>/CodeMap.html at 1440x900. cut / out / small move a little with the data
(new items, longer names), so they may grow by a tenth plus two before the test fails; half, page and fail may not grow at all.
Needs Chrome or Edge (CODEMAP_BROWSER names another one). Local only, standard library only: the server never runs it.
"""
import json, os, pathlib, re, shutil, subprocess, sys, tempfile

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)     # -I leaves the checkout off sys.path

from core.config import MAP_OUT

BASE = os.path.join(HERE, 'tests', 'layout_baseline.json')
KEYS = ('cut', 'out', 'small', 'half', 'page', 'fail')
LOOSE = ('cut', 'out', 'small')      # move with the data: a tenth plus two of slack
SIZE = (1440, 900)


def browser():
    names = [os.environ.get('CODEMAP_BROWSER'), 'chrome', 'google-chrome', 'chromium', 'chromium-browser', 'msedge', 'microsoft-edge',
             r'C:\Program Files\Google\Chrome\Application\chrome.exe', r'C:\Program Files (x86)\Google\Chrome\Application\chrome.exe',
             r'C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe', r'C:\Program Files\Microsoft\Edge\Application\msedge.exe',
             '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome']
    for n in names:
        if n and (os.path.isfile(n) or shutil.which(n)): return n if os.path.isfile(n) else shutil.which(n)
    return None


def counts(page=MAP_OUT, only=''):
    """{view: {cut, out, small, half, page, fail}} of the built page; only = a group (jr, gn, cm, en, mm, ad): that project's tabs alone"""
    exe = browser()
    if not exe: raise SystemExit('layout: Chrome ya da Edge bulunamadı (CODEMAP_BROWSER ile gösterilebilir)')
    if not os.path.exists(page): raise SystemExit(f'layout: {page} yok; önce python -I codemap.py map')
    url = pathlib.Path(os.path.abspath(page)).as_uri() + '#v=jyon&xaudit=1' + (f'&xg={only}' if only else '')
    with tempfile.TemporaryDirectory() as prof:
        r = subprocess.run([exe, '--headless=new', '--disable-gpu', '--no-first-run', '--hide-scrollbars', f'--user-data-dir={prof}',
                            f'--window-size={SIZE[0]},{SIZE[1]}', '--virtual-time-budget=120000', '--dump-dom', url],
                           capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=600)
    m = re.search(r'<pre id="xaudit">(.*?)</pre>', r.stdout, re.S)
    if not m: raise SystemExit('layout: sayım alınamadı (sayfa açılmadı ya da betik hata verdi)\n' + (r.stderr or '')[-600:])
    return json.loads(m.group(1).replace('&quot;', '"').replace('&lt;', '<').replace('&gt;', '>').replace('&amp;', '&'))


def one_file(page=MAP_OUT):
    """{view: counts} of a copy of the page with the data files (atlas-<group>.js beside it) put back into the page, ahead of the code"""
    d = os.path.dirname(os.path.abspath(page))
    html = open(page, encoding='utf-8').read()
    m = re.search(r'const DATA_FILES=\{[^\n]*?\};', html)
    if not m: raise SystemExit('layout: sayfada DATA_FILES yok')
    data = '\n'.join(open(os.path.join(d, f), encoding='utf-8').read() for f in sorted(os.listdir(d)) if re.fullmatch(r'atlas-\w+\.js', f))
    html = html[:m.start()] + 'const DATA_FILES={};' + html[m.end():]
    i = html.index('<script')
    html = html[:i] + '<script>' + data.replace('</script', '<\\/script') + '</script>\n' + html[i:]
    with tempfile.TemporaryDirectory() as tmp:
        f = os.path.join(tmp, 'one.html')
        with open(f, 'w', encoding='utf-8') as o: o.write(html)
        return counts(page=f)


def table(R):
    w = max(len(v) for v in R)
    print('sekme'.ljust(w), *(k.rjust(6) for k in KEYS))
    for v, c in R.items():
        print(v.ljust(w), *(str(c.get(k, c.get('err', '?'))).rjust(6) for k in KEYS))
    print('toplam'.ljust(w), *(str(sum(c.get(k, 0) for c in R.values())).rjust(6) for k in KEYS))


def compare(now, base):
    """the lines that make the test fail: a count over its limit, a tab that raised, a tab missing from the page"""
    bad = []
    for v, c in now.items():
        if 'err' in c: bad.append(f'{v}: sayılamadı ({c["err"]})'); continue
        b = base.get(v)
        if b is None:
            if c['fail'] or c['page']: bad.append(f'{v}: yeni sekme, fail {c["fail"]}, page {c["page"]}')
            continue
        for k in KEYS:
            lim = int(b.get(k, 0) * 1.1 + 2) if k in LOOSE else b.get(k, 0)
            if c[k] > lim: bad.append(f'{v}: {k} {b.get(k, 0)} -> {c[k]} (sınır {lim})')
    bad += [f'{v}: sekme sayfada yok' for v in base if v not in now]
    return bad


def main(argv):
    for s in (sys.stdout, sys.stderr):
        if hasattr(s, 'reconfigure'): s.reconfigure(encoding='utf-8', errors='replace')
    if argv[:1] == ['alone']:
        now = {}
        for g in ('jr', 'gn', 'cm', 'en', 'mm', 'ad'): now.update(counts(only=g))
        full = counts()      # a tab drawn with fewer elements alone than with every project loaded is missing another project's data
        less = [f'{v}: tek başına {c.get("n")} öğe, hepsi yüklüyken {full[v].get("n")}' for v, c in now.items() if v in full and c.get('n') != full[v].get('n')]
        if less: print('\n'.join(less), file=sys.stderr); print(f'layout: {len(less)} sekme başka projenin verisini okuyor', file=sys.stderr); return 1
        one = one_file()
        early = [f'{v}: bölünmüş sayfada {full[v].get("n")} öğe, tek dosyalı sayfada {c.get("n")}' for v, c in one.items() if v in full and c.get('n') != full[v].get('n')]
        if early: print('\n'.join(early), file=sys.stderr); print(f'layout: {len(early)} sekme veriyi sayfa yüklenirken okuyor (onData kullanılmalı)', file=sys.stderr); return 1
    else: now = counts()
    if argv[:1] == ['show']: table(now); return 0
    if argv[:1] == ['record']:
        for c in now.values(): c.pop('n', None)      # the element count moves with the data: not part of the baseline
        with open(BASE, 'w', encoding='utf-8', newline='\n') as f: f.write(json.dumps(now, indent=0, sort_keys=True).replace('{\n', '{').replace(',\n"', ', "').replace('\n}', '}').replace('}, "', '},\n"') + '\n')
        table(now); print(f'layout: {len(now)} sekmenin sayımı kaydedildi: {os.path.relpath(BASE, HERE)}'); return 0
    if not os.path.exists(BASE): print('layout: kayıtlı sayım yok; önce  python -I tests/layout.py record', file=sys.stderr); return 2
    base = json.load(open(BASE, encoding='utf-8'))
    bad = compare(now, base)
    new = [v for v in now if v not in base]
    if new: print('layout: kayıtta olmayan sekme (record ile eklenir): ' + ', '.join(new))
    if bad:
        print('\n'.join(bad), file=sys.stderr); print(f'layout: {len(bad)} sayım kötüleşti', file=sys.stderr); return 1
    tot = {k: sum(c.get(k, 0) for c in now.values()) for k in KEYS}
    print(f'layout: {len(now)} sekme, kötüleşen yok (' + ', '.join(f'{k} {tot[k]}' for k in KEYS) + ')')
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
