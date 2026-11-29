"""Screen guides (user guide + technical document) built from their sources, as PDF and Word.

<app>/guides/source/<key>/     user.html, tech.html (body fragments), images, meta.json
  meta.json: {"title": "...", "order": 3}  or, for a sub-part, {"title": "...", "parent": "ehr_medicalcard", "order": 1}
    "data": [{"section": "Gebelik Planı", "action": "Maternity/Maternity", "image": "x.jpg"}, {"section": "...", "manual": "<html>"}]
      adds a "Veri kaynakları" table to the technical document: action -> API -> procedure -> tables, rebuilt from the
      code map (codemap.py down) on every run; "manual" for a place the map does not see.
<app>/guides/source/_style/   user.css, tech.css

Outputs (<app>/guides/ of the project):
  <key>.pdf / .docx                the screen's user guide (K icon on the map)
  <key>.tech.pdf / .docx           its technical document (P icon on the map)
  User-Guide.pdf / .docx           every screen in one file, chapters numbered
  Technical-Guide.pdf / .docx      every screen's technical document (with data sources)

Usage: python -I codemap.py guides [--app cm|enabiz|mm|cmadmin] [key ...] [--pdf|--docx]   (default --app cm)
The document text is Turkish (the readers' language); only names and paths are English.
"""
import json, os, pathlib, re, shutil, subprocess, sys, tempfile

from core.config import APP_TITLES, APPS, ROOT_DIR, guides_dir

APP = 'cm'                # the project whose guides are built (--app NAME); use() sets the folders
OUT = SRC = BUILD = ''


def use(app):
    global APP, OUT, SRC, BUILD
    if app not in APPS: raise SystemExit(f'unknown project {app!r}: one of {", ".join(APPS)}')
    APP, OUT = app, guides_dir(app)
    SRC = os.path.join(OUT, 'source'); BUILD = os.path.join(SRC, '_build')
EDGE = r'C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe'
MASTER = {'user': ('User-Guide', 'Kullanım Kılavuzu', 'Ekranlar, nasıl kullanıldıkları ve açtıkları pencereler', 'K'),
          'tech': ('Technical-Guide', 'Teknik Doküman', 'Görünme şartları, kod yerleri ve her bölümün verisinin geldiği yer (action → API → prosedür → tablo)', 'P')}
DOCX_IMG_W = 640   # image width in Word (px)
CODEMAP = os.path.join(ROOT_DIR, 'codemap.py')
SKIP_PROC = {'PREPARE_EXCEPTION_LISTE', 'PREPARE_EXCEPTION_DML', 'GETIR_RESOURCE_YAZI', 'SP_PERS_NAME_AL', 'EHR_TO_SAYI'}
SKIP_API = {'NurseAPIController.GetPatientInfo'}   # every screen's patient header: noise in the table
MAX_ROWS = 10


def chain(action):
    """from codemap down: the first-level APIs, the main procedures the DAL calls and their tables"""
    out = subprocess.run([sys.executable, '-I', CODEMAP, 'down', action, '--tables', '--cm-only'],
                         capture_output=True, text=True, encoding='utf-8', timeout=120).stdout
    rows, api, web, stack, cur, plv = [], None, None, [], None, 0
    for line in out.splitlines():
        m = re.match(r'^( *)(?:-> )?(web|api|util|dal|proc|table) (\S+)(?: \[(\w+)\])?', line)
        if not m:
            continue
        lvl, kind, name, rw = len(m.group(1)) // 2, m.group(2), m.group(3), m.group(4)
        stack = stack[:lvl] + [(kind, name)]
        if cur and lvl <= plv:
            cur = None
        if kind == 'web' and web is None:
            web = name
        elif kind == 'api':
            api = None if name in SKIP_API else name
        elif kind == 'proc' and api and lvl >= 1 and stack[lvl - 1][0] == 'dal' and name.split('.')[-1] not in SKIP_PROC:
            cur, plv = {'api': api, 'proc': name, 'tables': [], 'subs': []}, lvl
            rows.append(cur)
        elif cur and kind == 'table' and not name.startswith('T_UI_RESOURCE'):
            t = name + (' (W)' if rw == 'W' else '')       # tables of the procedure and of the procedures it calls
            if t not in cur['tables']:
                cur['tables'].append(t)
        elif cur and kind == 'proc' and lvl == plv + 1 and name.split('.')[-1] not in SKIP_PROC:
            cur['subs'].append(name)
    seen, uniq = set(), []
    for r in rows:
        if r['proc'] not in seen:
            seen.add(r['proc']); uniq.append(r)
    return web, uniq


def data_html(meta):
    items = meta.get('data') or []
    if not items:
        return ''
    h = ['<h2>Veri kaynakları (geliştirici için)</h2>',
         '<p>Her bölümün verisi: ekranı yükleyen web action → WebAPI → DAL\'ın çağırdığı prosedür → okuduğu / yazdığı tablolar '
         '((W) = yazar). Tablo her derlemede kod haritasından yeniden çıkarılır; ortak yardımcılar (hata listesi, kaynak metni, personel adı) gösterilmez.</p>']
    for it in items:
        h.append(f'<h3>{it["section"]}</h3>')
        if it.get('image'):   # the user guide's image: when the screen changes one file is renewed, both documents use it
            h.append(f'<img class="shot" src="{it["image"]}">')
        if it.get('manual'):
            h.append(it['manual'])
            continue
        web, rows = chain(it['action'])
        h.append(f'<p class="sub2">Yükleyen: <code>{web or it["action"]}</code></p>')
        if not rows:
            h.append('<p>Kod haritasında prosedüre inen zincir yok.</p>')
            continue
        h.append('<table><tr><th>API</th><th>Prosedür</th><th>Tablolar</th></tr>')
        for r in rows[:MAX_ROWS]:
            sub = (f'<br><small>çağırdığı: {", ".join(dict.fromkeys(s.split(".")[-1] for s in r["subs"]))}</small>') if r['subs'] else ''
            h.append(f'<tr><td><code>{r["api"]}</code></td><td><code>{r["proc"]}</code>{sub}</td>'
                     f'<td>{", ".join(r["tables"]) or "-"}</td></tr>')
        h.append('</table>')
        if len(rows) > MAX_ROWS:
            h.append(f'<p><small>… ve {len(rows) - MAX_ROWS} prosedür daha (tamamı: <code>codemap.py down {it["action"]} --tables</code>).</small></p>')
    return '\n'.join(h)


def parts():
    res = {}
    for k in os.listdir(SRC):
        m = os.path.join(SRC, k, 'meta.json')
        if not k.startswith('_') and os.path.isfile(m):
            res[k] = json.load(open(m, encoding='utf-8'))
    return res


def css(kind):
    return open(os.path.join(SRC, '_style', kind + '.css'), encoding='utf-8').read()


_DATA = {}


# Page breaks. The browser does not keep a heading with the image after it ("break-after: avoid" is lost when the image does
# not fit): the image's title stayed at the foot of a page, the image went to the next one. prep() puts the section heading,
# the sentences right before the image, the image's title and the image into one block the browser cannot split
# (an inline-block moves to the next page whole); the numbered list after it may continue on the next page.
FIG_HEAD = re.compile(r'((?:<h2[^>]*>(?:(?!</h2>).)*</h2>\s*)?(?:<p(?:\s[^>]*)?>(?:(?!</p>).)*</p>\s*){0,3})'
                      r'(<section class="fig[^"]*">)\s*(<h3[^>]*>(?:(?!</h3>).)*</h3>\s*(?:<img[^>]*>\s*)+)', re.S)
KEEP_CSS = ('\n.figbas{display:inline-block;width:100%;vertical-align:top}\n.figbas>h2:first-child{margin-top:4px}\n'
            '.keep{display:inline-block;width:100%;vertical-align:top}\n')


def prep(body):
    body = FIG_HEAD.sub(lambda m: f'{m.group(2)}<div class="figbas">{m.group(1)}{m.group(3)}</div>', body)
    # a short table (class "wrap") stays on one page with the sentence that introduces it
    return re.sub(r'((?:<p(?:\s[^>]*)?>(?:(?!</p>).)*</p>\s*)?<table class="wrap">.*?</table>)', r'<div class="keep">\1</div>', body, flags=re.S)


def frag(key, kind):
    p = os.path.join(SRC, key, kind + '.html')
    body = prep(open(p, encoding='utf-8').read()) if os.path.isfile(p) else ''
    if kind == 'tech' and body:
        if key not in _DATA:
            _DATA[key] = data_html(json.load(open(os.path.join(SRC, key, 'meta.json'), encoding='utf-8')))
        body += '\n' + _DATA[key]
    return body


def page(title, style, body, base):
    return (f'<!doctype html>\n<html lang="tr"><head><meta charset="utf-8"><title>{title}</title>\n'
            f'<base href="{uri(base)}/">\n<style>\n{style}{KEEP_CSS}</style></head><body>\n{body}\n</body></html>')


def uri(p): return pathlib.Path(os.path.abspath(p)).as_uri()   # file:///C:/... on Windows, file:///opt/... on Linux


def browser():
    """the headless browser that prints the PDFs: Edge on Windows, Chromium / Chrome on the Linux server"""
    for b in (EDGE, shutil.which('chromium'), shutil.which('chromium-browser'), shutil.which('google-chrome'), shutil.which('microsoft-edge')):
        if b and os.path.exists(b): return b
    raise SystemExit('PDF için tarayıcı yok: Edge, chromium ya da google-chrome kurulu olmalı')


def docx_imgs(html, base):
    """cap image width for Word (images shrunk by CSS in HTML open full size in Word); without Pillow the sizes stay as they are"""
    try: from PIL import Image
    except ImportError: return html
    def fix(m):
        src = m.group(1)
        try:
            w, h = Image.open(os.path.join(base, src)).size
        except Exception:
            return m.group(0)
        nw = min(w, DOCX_IMG_W)
        return f'<img src="{src}" width="{nw}" height="{round(h * nw / w)}"'
    return re.sub(r'<img[^>]*?src="([^"]+)"', fix, html)


def to_pdf(html_path, pdf_path):
    if os.path.exists(pdf_path):
        os.remove(pdf_path)
    url = os.environ.get('ATLAS_PDF_URL')           # the server has no browser: the Atlas browser container prints (server/tarayici/pdf.mjs)
    if url:
        import urllib.request
        q = urllib.request.Request(url, open(html_path, 'rb').read(), {'Content-Type': 'text/html; charset=utf-8'})
        with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(q, timeout=300) as r: b = r.read()
        if b[:5] != b'%PDF-': raise SystemExit('PDF üretilemedi: ' + pdf_path)
        open(pdf_path, 'wb').write(b)
        return
    extra = ['--no-sandbox'] if os.name == 'posix' and os.geteuid() == 0 else []   # Chromium refuses to run as root otherwise
    p = subprocess.Popen([browser(), '--headless=new', '--disable-gpu', '--no-pdf-header-footer', *extra,
                          f'--user-data-dir={os.path.join(BUILD, "edge")}',
                          f'--print-to-pdf={pdf_path}', uri(html_path)])
    p.wait(timeout=90)
    import time
    last, t0 = -1, time.time()          # Edge may finish writing in another process: wait until the size settles
    while time.time() - t0 < 90:
        size = os.path.getsize(pdf_path) if os.path.exists(pdf_path) else -1
        if size > 0 and size == last:
            break
        last = size
        time.sleep(1.5)
    if not os.path.exists(pdf_path):
        raise SystemExit('PDF üretilemedi: ' + pdf_path)


def to_docx(jobs):
    """jobs: [(html, docx)]: Word on Windows (opens it once, embeds the images); elsewhere LibreOffice (soffice --headless)"""
    if not jobs:
        return
    if os.name != 'nt':
        so = shutil.which('soffice') or shutil.which('libreoffice')
        if not so: raise SystemExit('Word çıktısı için LibreOffice (soffice) kurulu olmalı; yalnız PDF için --pdf verin')
        for h, d in jobs:
            out = tempfile.mkdtemp(dir=BUILD)
            subprocess.run([so, '--headless', f'-env:UserInstallation={uri(os.path.join(BUILD, "lo"))}', '--convert-to',
                            'docx:MS Word 2007 XML', '--outdir', out, h], check=True, timeout=600, capture_output=True)
            produced = os.path.join(out, os.path.splitext(os.path.basename(h))[0] + '.docx')
            if not os.path.exists(produced): raise SystemExit('Word çıktısı üretilemedi: ' + d)
            if os.path.exists(d): os.remove(d)
            shutil.move(produced, d); shutil.rmtree(out, ignore_errors=True)
        return
    lines = ['$ErrorActionPreference="Stop"', '$w=New-Object -ComObject Word.Application', '$w.Visible=$false',
             '$w.DisplayAlerts=0', 'try {']
    for h, d in jobs:
        lines += [f'$d=$w.Documents.Open("{h}", $false, $true)',
                  # replace linked images (type 4) with an embedded copy in the same place
                  'foreach($s in @($d.InlineShapes)){ if($s.Type -eq 4){ $p=$s.LinkFormat.SourceFullName; $wd=$s.Width; $ht=$s.Height; $r=$s.Range; $s.Delete(); $n=$d.InlineShapes.AddPicture($p,$false,$true,$r); $n.Width=$wd; $n.Height=$ht } }',
                  '$d.PageSetup.PaperSize=7; $d.PageSetup.TopMargin=45; $d.PageSetup.BottomMargin=45; $d.PageSetup.LeftMargin=43; $d.PageSetup.RightMargin=43',
                  f'if(Test-Path "{d}"){{Remove-Item "{d}"}}', f'$d.SaveAs2("{d}", 16)', '$d.Close($false)']
    lines += ['} finally { $w.Quit() }']
    ps = os.path.join(BUILD, 'docx.ps1')
    open(ps, 'w', encoding='utf-8-sig').write('\n'.join(lines))
    subprocess.run(['powershell', '-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', ps], check=True, timeout=600)


def number(body, n):
    """numbers the screen's content as chapter n of the master document"""
    body = re.sub(r'<h1([^>]*)>(.*?)(?: · Kullanım Kılavuzu)?</h1>',      # the heading may carry the screen's key (id): the map links to it
                  lambda m: f'<h1 class="ch"{m.group(1)}>{n}{"" if "." in str(n) else "."} {m.group(2)}</h1>', body, count=1)
    body = re.sub(r'(<h[23][^>]*>)(\d+(?:\.\d+)*)\.?\s', lambda m: f'{m.group(1)}{n}.{m.group(2)} ', body)
    body = re.sub(r'Görsel (\d+)((?:\s*[–,-]\s*\d+)*)',
                  lambda m: 'Görsel ' + re.sub(r'\d+', lambda x: f'{n}.{x.group(0)}', m.group(1) + m.group(2)), body)
    return body


def rebase(body, key):
    return re.sub(r'(<img[^>]*?src=")(?!https?:|file:|data:|\.\./)([^"]+)"', lambda m: f'{m.group(1)}../{key}/{m.group(2)}"', body)


def main(argv):
    argv = list(argv)
    if '--app' in argv:
        i = argv.index('--app')
        if i + 1 >= len(argv): raise SystemExit(f'--app needs a project: {", ".join(APPS)}')
        app = argv[i + 1]; del argv[i:i + 2]
    else: app = next((a.split('=', 1)[1] for a in argv if a.startswith('--app=')), 'cm')
    argv = [a for a in argv if not a.startswith('--app=')]
    use(app)
    if not os.path.isdir(SRC): print(f'no guide sources for {app}: {SRC}'); return 0
    only = [a for a in argv if not a.startswith('--')]
    want_pdf, want_docx = '--docx' not in argv, '--pdf' not in argv
    os.makedirs(BUILD, exist_ok=True)
    P = parts()
    if only:   # a screen's opened windows have their own guide (parent = that screen): built with it
        only += [k for k, m in P.items() if m.get('parent') in only and k not in only]
    docx_jobs = []
    for key, meta in sorted(P.items(), key=lambda kv: kv[1].get('order', 99)):
        if only and key not in only:
            continue
        base = os.path.join(SRC, key)
        for kind, suffix in (('user', ''), ('tech', '.tech')):
            body = frag(key, kind)
            if not body:
                continue
            title = meta['title'] + (' - Kullanım Kılavuzu' if kind == 'user' else ' - Teknik')
            h = os.path.join(BUILD, f'{key}{suffix}.html')
            open(h, 'w', encoding='utf-8').write(page(title, css(kind), body, base))
            if want_pdf:
                to_pdf(h, os.path.join(OUT, f'{key}{suffix}.pdf'))
            if want_docx:
                hd = os.path.join(BUILD, f'{key}{suffix}.word.html')
                open(hd, 'w', encoding='utf-8').write(page(title, css(kind), docx_imgs(body, base), base))
                docx_jobs.append((hd, os.path.join(OUT, f'{key}{suffix}.docx')))
            print('ok', key + suffix)

    # master documents (user + technical): every screen, chapters numbered.
    # A sub-part (e.g. Poliklinik > Muayene Ekle) follows its parent screen's numbered headings: 3.6, 3.7 ...
    tops = sorted([k for k, m in P.items() if not m.get('parent')], key=lambda k: P[k].get('order', 99))
    for kind, (fname, label, sub, icon) in MASTER.items():
        toc, chapters, n = [], [], 0
        for k in tops:
            body = frag(k, kind)
            if not body:
                continue
            n += 1
            toc.append(f'<li><b>{n}. {P[k]["title"]}</b></li>')
            chapters.append(f'<section class="chap">{rebase(number(body, n), k)}</section>')
            base = len(re.findall(r'<h2[^>]*>\d+\.', frag(k, 'user')))   # the same number in both documents
            subs = sorted([s for s, m in P.items() if m.get('parent') == k], key=lambda s: P[s].get('order', 99))
            for i, s in enumerate((s for s in subs if frag(s, kind)), base + 1):
                toc.append(f'<li style="margin-left:18px">{n}.{i} {P[s]["title"]}</li>')
                chapters.append(f'<section class="chap">{rebase(number(frag(s, kind), f"{n}.{i}"), s)}</section>')
        cover = (f'<h1>{APP_TITLES.get(APP, APP)} · {label}</h1>\n<p class="sub">{sub}</p>\n'
                 '<h2>İçindekiler</h2>\n<ul class="toc">' + '\n'.join(toc) + '</ul>\n'
                 f'<p>Her bölüm ayrıca kendi dosyası olarak da vardır (Kod Haritası\'nda ekranın üstündeki {icon} simgesi).</p>')
        mstyle = css(kind) + '\n.chap{page-break-before:always}\n.toc{list-style:none;padding-left:0}\n.toc li{margin:3px 0}\n'
        title = f'{APP_TITLES.get(APP, APP)} - {label}'
        h = os.path.join(BUILD, fname + '.html')
        open(h, 'w', encoding='utf-8').write(page(title, mstyle, cover + '\n' + '\n'.join(chapters), BUILD))
        if want_pdf:
            to_pdf(h, os.path.join(OUT, fname + '.pdf'))
        if want_docx:
            hd = os.path.join(BUILD, fname + '.word.html')
            brk = '<br clear="all" style="page-break-before:always">'   # Word does not break pages on a CSS class
            mword = cover + '\n' + '\n'.join(brk + docx_imgs(c, BUILD) for c in chapters)
            open(hd, 'w', encoding='utf-8').write(page(title, mstyle, mword, BUILD))
            docx_jobs.append((hd, os.path.join(OUT, fname + '.docx')))
        print('ok', fname, f'({n} bölüm)')
    if want_docx:
        to_docx(docx_jobs)
        print('ok docx', len(docx_jobs))
