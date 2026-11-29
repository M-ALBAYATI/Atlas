"""Kılavuz görseli Claude'unun "tarayici" MCP'si: Claude ile Atlas tarayıcı konteynerindeki Playwright MCP arasında duran stdio vekili.

  python3 -I server/gorsel_mcp.py --url http://127.0.0.1:8931/mcp --dir <rolün çıktı klasörü> --out <görsellerin konacağı klasör> [--ad ad1,ad2]
                                  [--video <testin işlem günlüğü klasörü>]

- Playwright'ın yalnız izinli araçlarını iletir (IZINLI). Sayfada kod çalıştıran, dosya yükleyen, pencereyi kapatan araçlar ve
  browser_take_screenshot Claude'a verilmez.
- Üç araç ekler: gorsel_numarala (snapshot'taki ref'in öğesine kırmızı numara), gorsel_temizle, gorsel_al (istenen adlardan biriyle görüntü).
- Güvenlik: numaralama betiği bu dosyada sabittir; betiğe yalnız doğrulanmış tam sayı (1-99) girer. Claude'un yazdığı hiçbir metin
  sayfada çalışmaz: ref, Playwright'a aracın kendi `ref` parametresiyle (biçim denetiminden sonra) gider.
- --video (yalnız test işi; 27.11.2026 kullanıcı kararı): testin ekran kaydını ve canlı yayınını tarayıcının kendi sayfa betiği yapar
  (tarayici/kayit.cjs); burada her tıklama, yazma, seçim, tuş ve gezinme <rol>.jsonl'a bir satır olarak yazılır: zaman (ms) ve kısa adım
  yazısı (ör. "Tıklandı: Kaydet"; öğenin adını Claude'un araca verdiği açıklama söyler, yazılan değer yazılmaz); o anın adımı videonun
  altına yazılır (atlas_is.video_topla). Yazma bu işte harf harf yapılır (browser_type slowly): videoda alanın tek tek dolduğu görünür.
  Her işlem sürerken kayit-etkin dosyası "b", bitince "s" olur: video yalnız işlem sırasında ve hemen sonrasında akar, Claude'un düşündüğü
  an kesilir (28.11.2026). Kanıt görseli için kırmızı kutu ya da PDF sayfası çizildiği sürece kayit-perde durur: kutu videoya girmez.
Yalnız standart kütüphane."""
import json, os, re, struct, sys, threading, time, urllib.request, zlib

IZINLI = ('browser_navigate', 'browser_navigate_back', 'browser_snapshot', 'browser_click', 'browser_hover', 'browser_type', 'browser_press_key',
          'browser_select_option', 'browser_wait_for', 'browser_tabs', 'browser_handle_dialog', 'browser_console_messages')
KATMAN, OK, GIZLI = '__atlas_katman', 'atlas-ok', 'atlas-gizli'
REF = re.compile(r'^[A-Za-z0-9_-]{1,30}$')
AD = re.compile(r'^[a-z0-9_]{1,40}$')
EN_FAZLA_OGE, BOYUT = 25, 4 * 1024 * 1024
KARE_ARAC = {'browser_click': 'Tıklandı', 'browser_type': 'Yazıldı', 'browser_select_option': 'Seçildi', 'browser_press_key': 'Tuşa basıldı',
             'browser_navigate': 'Sayfa açıldı', 'browser_navigate_back': 'Geri dönüldü', 'browser_handle_dialog': 'Uyarı penceresi yanıtlandı',
             'browser_hover': 'Üzerine gelindi'}
OGE_KODU = re.compile(r"""getBy\w+\([^)]*?name:\s*'((?:[^'\\]|\\.)*)'|getBy(?:Text|Label|Placeholder|Title|AltText)\('((?:[^'\\]|\\.)*)'""")
# the tools during which the video runs (kayit-etkin: "b" before, "s" after; tarayici/kayit.cjs cuts the time between them, 28.11.2026)
ETKIN_ARAC = set(KARE_ARAC) | {'browser_wait_for', 'browser_evaluate', 'browser_drag', 'browser_drop', 'browser_file_upload', 'browser_resize', 'browser_tabs', 'kimlik_gir'}
# a form that asks for a user name and password to save or approve (28.11.2026, user's decision): the test fills them, never Claude itself.
# kimlik_gir puts kimlik-iste into the role's folder; the browser's page script (tarayici/kimlik.cjs) types the launcher's value into the
# focused field and answers in kimlik-sonuc. The tool is there only while the job may write (a yazma-acik-<KEY> file: a test, not a document)
KIMLIK_ALAN = {'kullanici': 'kullanıcı adı', 'sifre': 'şifre'}
KIMLIK_HATA = {'odak': 'Odakta uygun alan yok: önce {ad} alanını browser_click ile tıkla, sonra kimlik_gir çağır. Şifre yalnız şifre alanına yazılır.',
               'tanimsiz': 'Bu rolün {ad} bilgisi tanımlı değil. Beklentiyi neden "kural_geregi" ile yaz: form {ad} istiyor, test kullanıcısının bilgisi yok.',
               'yazilamadi': 'Alan yazılamadı: alanı yeniden tıkla ve bir kez daha dene.'}
IMLEC_ONCE, IMLEC_SURE = ('browser_click', 'browser_type', 'browser_select_option', 'browser_hover'), .6   # the cursor glides there first
# the drawn cursor is sent to the element's middle (tarayici/kayit.cjs __atlasImlecGit; the element is scrolled into sight first) and how
# long its glide takes comes back: the real mouse follows only then (28.11.2026: a menu that opens on hover opened before the cursor arrived,
# because browser_hover moves the real mouse in one step). -1: no drawn cursor to send (a frame of another origin, an older page script).
# TIK: 1 before a click: the ring is drawn when the cursor arrives and the real click follows it (a click that makes the page wait,
# like Kaydet, never painted the ring drawn from its own mouse event)
# An element that is out of sight (below the fold, or cut by the form's own scrolling box) is first scrolled to the middle at a person's pace
# and the cursor goes after the scroll has stopped (28.11.2026, user's wish: "alttakileri seçmek için scroll yapıp sonra seç"); before,
# Playwright's click jumped there in one frame. The browser's own smooth scrolling does not run in the headless browser (it jumps), so the
# scroll is drawn here: where scrollIntoView would bring every scrolling box is measured, the boxes are put back and moved there in
# 0.45-1.2 s (350 ms + 0.6 ms a pixel)
IMLEC_GIT = ("async (element) => { try { const W = element.ownerDocument.defaultView;\n"
             "  const gor = () => { const r = element.getBoundingClientRect(); let L = 0, T = 0, R = W.innerWidth, B = W.innerHeight;\n"
             "    for (let p = element.parentElement; p; p = p.parentElement) { const s = W.getComputedStyle(p); if (s.overflowX === 'visible' && s.overflowY === 'visible') continue;\n"
             "      const q = p.getBoundingClientRect(); L = Math.max(L, q.left); T = Math.max(T, q.top); R = Math.min(R, q.right); B = Math.min(B, q.bottom); }\n"
             "    const x = r.left + r.width / 2, y = r.top + r.height / 2;\n"
             "    return x >= L && x <= R && y >= T + 4 && y <= B - 4 && Math.min(r.bottom, B) - Math.max(r.top, T) >= Math.min(r.height, 24) - 1; };\n"
             "  if (!gor()) { const S = []; for (let p = element.parentElement; p; p = p.parentElement) if (p.scrollHeight > p.clientHeight + 1 || p.scrollWidth > p.clientWidth + 1) S.push(p);\n"
             "    const al = () => S.map((p) => [p.scrollLeft, p.scrollTop]), koy = (a, b, k) => S.forEach((p, i) => { p.scrollLeft = a[i][0] + (b[i][0] - a[i][0]) * k; p.scrollTop = a[i][1] + (b[i][1] - a[i][1]) * k; });\n"
             "    const a = al(); element.scrollIntoView({ block: 'center', inline: 'nearest' }); const b = al();\n"
             "    const d = Math.max(0, ...a.map((q, i) => Math.hypot(b[i][0] - q[0], b[i][1] - q[1])));\n"
             "    if (d > 2) { koy(a, a, 0); const ms = Math.max(450, Math.min(1200, 350 + d * .6)), t0 = W.performance.now();\n"
             "      await new Promise((bitti) => { let son = 0; const bit = () => { if (!son) { son = 1; koy(a, b, 1); bitti(); } };\n"
             "        const adim = (t) => { if (son) return; let k = Math.max(0, Math.min(1, (t - t0) / ms)); if (k >= 1) return bit(); k = k < .5 ? 2 * k * k : 1 - Math.pow(2 - 2 * k, 2) / 2; koy(a, b, k); W.requestAnimationFrame(adim); };\n"
             "        W.requestAnimationFrame(adim); W.setTimeout(bit, ms + 400); });\n"
             "      await new Promise((r) => W.setTimeout(r, 180)); } }\n"
             "  const r = element.getBoundingClientRect(); let x = r.left + r.width / 2, y = r.top + r.height / 2;\n"
             "  for (let w = W; w !== w.top; w = w.parent) { const f = w.frameElement; if (!f) return 'atlas-ms -1'; const q = f.getBoundingClientRect(); x += q.left + f.clientLeft; y += q.top + f.clientTop; }\n"
             "  const g = W.top.__atlasImlecGit; return 'atlas-ms ' + (g ? g(x, y, TIK) : -1); } catch (e) { return 'atlas-ms -1'; } }")
# the drawn cursor stays out of an evidence picture (it is big and haloed for the video and rests on the field just filled)
IMLEC_GIZLE = "() => { const e = document.getElementById('__atlas_imlec'); if (e) e.style.visibility = '%s'; return 'atlas-ok'; }"
ICHECK = ("(element) => { const w = /^(radio|checkbox)$/.test(element.type || '') && element.closest('[class*=iradio],[class*=icheckbox]');\n"
          "  const h = w && w.querySelector('ins.iCheck-helper'); if (!h || element.disabled) return 'atlas-yok'; h.click(); return 'atlas-icheck ' + (element.checked ? 1 : 0); }")
KARE_EN_FAZLA = 2000                                     # a test's action lines per role (a run that loops does not fill the disk)
# a page's iframe in the snapshot with none of its own elements (refs f<n>e<n>): the frame was not ready, or it was loaded again (28.11.2026,
# DEMO-1856 on the server: the form opens in a fancybox iframe, the snapshot showed the frame empty and the test gave up with "arac_hatasi")
IFRAME = re.compile(r'^\s*-\s*iframe\b', re.M)
IFRAME_REF = re.compile(r'\[ref=f\d+e\d+\]')
IFRAME_BEKLE, IFRAME_DENE = 2, 3
SAYFA_DOKUMU = re.compile(r'(?:###\s*(?:Page\s+)?Snapshot|-\s*Page Snapshot:?)[^\n]*\n```(?:yaml)?\n.*?\n```\n?', re.S)


def numara_betigi(no, px=32):
    if type(no) is not int or not 1 <= no <= 99: raise ValueError('numara 1-99 arasında tam sayı olmalı')
    if px not in (26, 32): raise ValueError('yuvarlak 26 ya da 32 px olur')
    # Çerçeve öğenin 6 px dışındadır. Yuvarlağın ortası çerçevenin sol üst köşesinin biraz dışındadır: öğenin köşesine yalnız 7 px girer,
    # böylece düğmenin yazısını ve yanındaki, üstündeki düğmenin yazısını örtmez (42 px'lik yuvarlak öğenin üstüne binip yazıları örtmüştü)
    pay, yazi, dis = 6, round(px * .56), 6 + round(px * .6)
    return ("(element) => {\n  const no = %d;\n  const d = element.ownerDocument, w = d.defaultView, r = element.getBoundingClientRect();\n"
            "  if (!r.width && !r.height) return '%s';\n  let k = d.querySelector('.%s');\n"
            "  if (!k) { k = d.createElement('div'); k.className = '%s';\n"
            "    k.style.cssText = 'position:absolute;left:0;top:0;width:0;height:0;overflow:visible;z-index:2147483647;pointer-events:none;margin:0;padding:0;border:0';\n"
            "    d.documentElement.appendChild(k); }\n"
            "  for (const e of k.querySelectorAll('[data-no=\"' + no + '\"]')) e.remove();\n"
            "  const c = d.createElement('div'); c.setAttribute('data-no', String(no));\n"
            "  c.style.cssText = 'position:absolute;box-sizing:border-box;border:%dpx solid #e11d2e;border-radius:4px;background:transparent;pointer-events:none;margin:0;padding:0;left:' + "
            "Math.max(0, Math.round(r.left + w.scrollX - %d)) + 'px;top:' + Math.max(0, Math.round(r.top + w.scrollY - %d)) + 'px;width:' + Math.round(r.width + %d) + 'px;height:' + Math.round(r.height + %d) + 'px';\n"
            "  k.appendChild(c);\n"
            "  const b = d.createElement('div'); b.setAttribute('data-no', String(no)); b.textContent = String(no);\n"
            "  b.style.cssText = 'position:absolute;box-sizing:border-box;width:%dpx;height:%dpx;border-radius:50%%;background:#e11d2e;color:#fff;"
            "font:700 %dpx/%dpx Arial,sans-serif;text-align:center;box-shadow:0 0 0 2px #fff;pointer-events:none;margin:0;padding:0;left:' + "
            "Math.max(3, Math.round(r.left + w.scrollX - %d)) + 'px;top:' + Math.max(3, Math.round(r.top + w.scrollY - %d)) + 'px';\n"
            "  k.appendChild(b); return '%s';\n}") % (no, GIZLI, KATMAN, KATMAN, 3 if px > 26 else 2, pay, pay, 2 * pay, 2 * pay, px, px, yazi, px, dis, dis, OK)

# kırpma bölgesi (yalnız kılavuz görselleri): verilen öğe ile o belgedeki numara ve çerçevelerin birleşimi, 14 px payla; iç çerçevedeyse (iframe)
# üst pencerenin ölçüsüne çevrilir. Test ve dokümantasyon görseli kırpılmaz (22.11.2026 kullanıcı kararı: UAT hastaları gerçek değil; kırpılan
# görselde sonuç görünmüyordu, DEMO-3160): görsel hep ekranın tamamıdır, ref ve ogeler kırmızı kutuya alınır (OLC, kutu_betigi, satirlar).
KIRP = ("(element) => { const d = element.ownerDocument; let L = 1e9, T = 1e9, R = -1e9, B = -1e9;\n"
        "  const ekle = (r) => { if (!r.width && !r.height) return; L = Math.min(L, r.left); T = Math.min(T, r.top); R = Math.max(R, r.right); B = Math.max(B, r.bottom); };\n"
        "  ekle(element.getBoundingClientRect());\n"
        "  const k = d.querySelector('.%s'); if (k) for (const c of k.children) ekle(c.getBoundingClientRect());\n"
        "  if (R < L) return '%s';\n"
        "  let w = d.defaultView, ox = 0, oy = 0;\n"
        "  while (w.frameElement) { const f = w.frameElement, q = f.getBoundingClientRect(); ox += q.left + f.clientLeft; oy += q.top + f.clientTop; w = w.parent; }\n"
        "  const p = 14, x0 = Math.max(0, Math.floor(L + ox - p)), y0 = Math.max(0, Math.floor(T + oy - p));\n"
        "  const x1 = Math.min(w.innerWidth, Math.ceil(R + ox + p)), y1 = Math.min(w.innerHeight, Math.ceil(B + oy + p));\n"
        "  return '%s ' + [x0, y0, x1 - x0, y1 - y0].join(' '); }") % (KATMAN, GIZLI, OK)
# test ve dokümantasyon görselinde ref verilen öğenin kırmızı kutusu (numarasız; numaranın çerçevesiyle aynı renk, 4 px); görüntüden sonra kaldırılır
# test ve dokümantasyon görselinde gösterilecek öğeler (22.11.2026 kullanıcı kararı): numara konmaz; aynı satırdaki öğeler (dikeyde yarısından
# çoğu örtüşen) tek kırmızı kutuya, ayrı satırdakiler ayrı kutuya alınır. OLC öğenin üst penceredeki yerini verir (iç çerçeve payı eklenir);
# kutu_betigi yalnız doğrulanmış tam sayılarla kutuyu üst belgeye sabit konumda çizer; TEMIZLE kaldırır.
OLC = ("(element) => { const r = element.getBoundingClientRect(); if (!r.width && !r.height) return '%s';\n"
       "  let w = element.ownerDocument.defaultView, ox = 0, oy = 0;\n"
       "  while (w.frameElement) { const f = w.frameElement, q = f.getBoundingClientRect(); ox += q.left + f.clientLeft; oy += q.top + f.clientTop; w = w.parent; }\n"
       "  return '%s ' + [r.left + ox, r.top + oy, r.right + ox, r.bottom + oy].map(Math.round).join(' '); }") % (GIZLI, OK)


def kutu_betigi(L, T, R, B):
    if not all(type(v) is int for v in (L, T, R, B)): raise ValueError('kutu ölçüsü tam sayı olmalı')
    x, y = max(0, L - 8), max(0, T - 8)
    return ("() => { const d = document; let k = d.querySelector('.%s');\n"
            "  if (!k) { k = d.createElement('div'); k.className = '%s';\n"
            "    k.style.cssText = 'position:absolute;left:0;top:0;width:0;height:0;overflow:visible;z-index:2147483647;pointer-events:none;margin:0;padding:0;border:0';\n"
            "    d.documentElement.appendChild(k); }\n"
            "  const c = d.createElement('div'); c.setAttribute('data-no', 'kutu');\n"
            "  c.style.cssText = 'position:fixed;box-sizing:border-box;border:4px solid #e11d2e;border-radius:6px;background:transparent;pointer-events:none;margin:0;padding:0;"
            "z-index:2147483647;left:%dpx;top:%dpx;width:%dpx;height:%dpx';\n"
            "  k.appendChild(c); return '%s'; }") % (KATMAN, KATMAN, x, y, R + 8 - x, B + 8 - y, OK)


def satirlar(kutular):
    """the boxes (L, T, R, B) merged by row: one box per row, a row being boxes whose heights overlap by more than half of the smaller one"""
    out = []
    for L, T, R, B in sorted(kutular, key=lambda k: (k[1] + k[3]) / 2):
        g = out[-1] if out else None
        if g and min(B, g[3]) - max(T, g[1]) > 0.5 * min(B - T, g[3] - g[1]):
            out[-1] = (min(L, g[0]), min(T, g[1]), max(R, g[2]), max(B, g[3]))
        else: out.append((L, T, R, B))
    return out



def png_kirp(veri, x, y, w, h):
    """PNG'nin (8 bit RGB / RGBA, geçmesiz: tarayıcının ekran görüntüsü) x, y, w, h bölgesi; yalnız stdlib. Başka türde PNG'de ValueError"""
    if veri[:8] != b'\x89PNG\r\n\x1a\n': raise ValueError('PNG değil')
    p, idat, ihdr = 8, [], None
    while p + 8 <= len(veri):
        n, tur = struct.unpack('>I4s', veri[p:p + 8]); govde = veri[p + 8:p + 8 + n]; p += 12 + n
        if tur == b'IHDR': ihdr = struct.unpack('>IIBBBBB', govde)
        elif tur == b'IDAT': idat.append(govde)
        elif tur == b'IEND': break
    if not ihdr or ihdr[2] != 8 or ihdr[3] not in (2, 6) or ihdr[6]: raise ValueError('desteklenmeyen PNG')
    W, H, bpp = ihdr[0], ihdr[1], 3 if ihdr[3] == 2 else 4
    x, y = max(0, min(x, W - 1)), max(0, min(y, H - 1)); w, h = max(1, min(w, W - x)), max(1, min(h, H - y))
    ham, adim, once, cik, k = zlib.decompress(b''.join(idat)), W * bpp, bytearray(W * bpp), bytearray(), 0
    for satir in range(y + h):                                  # süzgeç bir önceki satıra bakar: baştan y + h'ye kadar çözülür
        f, s = ham[k], bytearray(ham[k + 1:k + 1 + adim]); k += adim + 1
        if f == 1:
            for i in range(bpp, adim): s[i] = (s[i] + s[i - bpp]) & 255
        elif f == 2: s = bytearray((a + b) & 255 for a, b in zip(s, once))
        elif f == 3:
            for i in range(adim): s[i] = (s[i] + (((s[i - bpp] if i >= bpp else 0) + once[i]) >> 1)) & 255
        elif f == 4:
            for i in range(adim):
                a, b, c = (s[i - bpp], once[i], once[i - bpp]) if i >= bpp else (0, once[i], 0)
                pa, pb, pc = abs(b - c), abs(a - c), abs(a + b - 2 * c)
                s[i] = (s[i] + (a if pa <= pb and pa <= pc else b if pb <= pc else c)) & 255
        elif f: raise ValueError('bilinmeyen süzgeç')
        once = s
        if satir >= y: cik += b'\0' + s[x * bpp:(x + w) * bpp]
    parca = lambda tur, g: struct.pack('>I', len(g)) + tur + g + struct.pack('>I', zlib.crc32(tur + g))
    return b'\x89PNG\r\n\x1a\n' + parca(b'IHDR', struct.pack('>IIBBBBB', w, h, 8, ihdr[3], 0, 0, 0)) + parca(b'IDAT', zlib.compress(bytes(cik), 6)) + parca(b'IEND', b'')

TEMIZLE = ("() => { let n = 0; const t = (d) => { for (const k of d.querySelectorAll('.%s')) { k.remove(); n++; }\n"
           "  for (const f of d.querySelectorAll('iframe,frame')) { try { if (f.contentDocument) t(f.contentDocument); } catch (e) {} } };\n"
           "  t(document); return '%s ' + n; }") % (KATMAN, OK)
# tam boy: sayfanın ya da içindeki en uzun kaydırılan bölümün sığması için gereken pencere yüksekliği (sabit betik; dışarıdan değer almaz)
OLCU = ("() => { let ek = Math.max(0, document.documentElement.scrollHeight - innerHeight), kutu = null;\n"
        "  for (const e of document.querySelectorAll('body, body *')) { const f = e.scrollHeight - e.clientHeight;\n"
        "    if (f > 50 && f > ek && e.clientHeight > 200 && getComputedStyle(e).overflowY !== 'visible') { ek = f; kutu = e; } }\n"
        "  if (kutu) kutu.setAttribute('data-atlas-boy', '1');\n"
        "  return '%s ' + (innerHeight + ek); }") % OK
# pencere uzadığı halde kutu sabit yükseklikte kaldıysa (özel kaydırıcı) kutu ve onu kesen üstleri açılır; eski stil saklanır
GENISLET = ("() => { const e = document.querySelector('[data-atlas-boy]'); if (!e) return '%s 0';\n"
            "  for (let x = e; x && x !== document.documentElement; x = x.parentElement) {\n"
            "    if (x === e || x.scrollHeight > x.clientHeight + 5) { if (!x.hasAttribute('data-atlas-stil')) x.setAttribute('data-atlas-stil', x.getAttribute('style') || '');\n"
            "      for (const [k, v] of [['height', 'auto'], ['max-height', 'none'], ['overflow', 'visible']]) x.style.setProperty(k, v, 'important'); } }\n"
            "  return '%s ' + Math.max(document.documentElement.scrollHeight, document.body.scrollHeight, e.getBoundingClientRect().bottom + scrollY); }") % (OK, OK)
GERI_AL = ("() => { for (const x of document.querySelectorAll('[data-atlas-stil]')) { x.setAttribute('style', x.getAttribute('data-atlas-stil')); x.removeAttribute('data-atlas-stil'); }\n"
           "  for (const x of document.querySelectorAll('[data-atlas-boy]')) x.removeAttribute('data-atlas-boy'); return '%s'; }") % OK
GENISLIK, YUKSEKLIK, EN_UZUN = 1600, 900, 6000
KUTU_EN_BUYUK = 0.2                                            # a box over more of the screen than this points at nothing (24.11.2026)
OGE_TEMIZLE ="(element) => { let n = 0; for (const k of element.ownerDocument.querySelectorAll('.%s')) { k.remove(); n++; } return '%s ' + n; }" % (KATMAN, OK)


PDF_SON = 'pdf-son.pdf'                                       # the browser's guard writes the last printed PDF here (tarayici/engel.cjs pdfYaz)


def ogeleri_dogrula(ogeler):
    if not isinstance(ogeler, list) or not ogeler: raise ValueError('ogeler gerekli: [{ref, no}]')
    if len(ogeler) > EN_FAZLA_OGE: raise ValueError(f'Bir çağrıda en fazla {EN_FAZLA_OGE} öğe numaralanır')
    out, seen = [], set()
    for i, o in enumerate(ogeler):
        if not isinstance(o, dict) or set(o) - {'ref', 'no'}: raise ValueError(f'ogeler[{i}] yalnız ref ve no içerebilir')
        if not isinstance(o.get('ref'), str) or not REF.match(o['ref']): raise ValueError(f"ogeler[{i}].ref snapshot'taki ref olmalı (ör. e12, f1e23)")
        if type(o.get('no')) is not int or not 1 <= o['no'] <= 99: raise ValueError(f'ogeler[{i}].no 1-99 arasında tam sayı olmalı')
        if o['no'] in seen: raise ValueError(f"{o['no']} numarası bir çağrıda iki kez kullanılamaz")
        seen.add(o['no']); out.append((o['ref'], o['no']))
    return out


class Playwright:
    """MCP istemcisi (Streamable HTTP): tek oturum = tek tarayıcı bağlamı"""
    def __init__(self, url):
        self.url, self.sid, self.n, self.kesik = url, None, 0, 0
        self.op = urllib.request.build_opener(urllib.request.ProxyHandler({}))   # yerel adres: vekil kullanılmaz
        self.rpc('initialize', {'protocolVersion': '2025-03-26', 'capabilities': {}, 'clientInfo': {'name': 'atlas-gorsel', 'version': '1'}})
        self.rpc('notifications/initialized', None, notify=True)
        threading.Thread(target=self._nabiz, daemon=True).start()

    def _nabiz(self):
        """Playwright MCP istemciyi birkaç saniyede bir yoklar (ping) ve cevap gelmezse oturumu kapatır. Sunucunun istekleri ayrı bir
        dinleme akışından gelir; her birine boş cevap gönderilir."""
        while True:
            try:
                rq = urllib.request.Request(self.url, headers={'Accept': 'text/event-stream', 'Mcp-Session-Id': self.sid or ''})
                with self.op.open(rq, timeout=3600) as r:
                    for raw in r:
                        line = raw.decode('utf-8', 'replace').strip()
                        if not line.startswith('data:'): continue
                        try: d = json.loads(line[5:])
                        except ValueError: continue
                        if d.get('method') and d.get('id') is not None:
                            b = json.dumps({'jsonrpc': '2.0', 'id': d['id'], 'result': {}}).encode()
                            h = {'Content-Type': 'application/json', 'Accept': 'application/json, text/event-stream', 'Mcp-Session-Id': self.sid or ''}
                            try: self.op.open(urllib.request.Request(self.url, b, h), timeout=30).close()
                            except Exception: pass
            except Exception: pass
            time.sleep(1)

    def rpc(self, method, params, notify=False, timeout=180):
        self.n += 1
        h = {'Content-Type': 'application/json', 'Accept': 'application/json, text/event-stream'}
        if self.sid: h['Mcp-Session-Id'] = self.sid
        body = {'jsonrpc': '2.0', 'method': method}
        if params is not None: body['params'] = params
        if not notify: body['id'] = self.n
        with self.op.open(urllib.request.Request(self.url, json.dumps(body).encode(), h), timeout=timeout) as r:
            self.sid = r.headers.get('Mcp-Session-Id') or self.sid
            raw = r.read().decode('utf-8')
        if notify: return None
        if raw.lstrip().startswith('{'): return json.loads(raw)
        for line in raw.splitlines():
            if line.startswith('data:'):
                d = json.loads(line[5:])
                if d.get('id') == self.n: return d
        raise RuntimeError(f'Playwright MCP cevap vermedi: {method}')

    def call(self, name, args):
        # takılan tarayıcı işi bekletmez (15.11.2026: navigate / snapshot 20 dk takıldı): gezinme 100 sn, diğerleri 60 sn. Bir takılmadan sonra
        # çağrılar 20 sn bekler; iki takılmadan sonra tarayıcı kilitli sayılır ve çağrı beklemeden düşer (Claude kalanları nedeniyle yazıp bitirir)
        if self.kesik >= 2:
            raise RuntimeError('TARAYICI_KESTI: tarayıcı kilitlendi ve yanıt vermiyor; bu işte artık kullanılamaz. Kalan beklentileri neden '
                               '"tarayici_kesti" ile TEST EDİLEMEDİ say, sonuc.json dosyasını tamamla ve bitir.')
        try: r = self.rpc('tools/call', {'name': name, 'arguments': args}, timeout=20 if self.kesik else 100 if name.startswith('browser_navigate') else 60)
        except (TimeoutError, OSError) as e:
            self.kesik += 1
            raise RuntimeError(f'TARAYICI_KESTI: tarayıcı {name} için yanıt vermedi ({type(e).__name__}). Bir kez browser_navigate ile sayfayı yeniden aç; '
                               'yine olmazsa bu adımı neden "tarayici_kesti" ile TEST EDİLEMEDİ say ve devam et.')
        self.kesik = 0
        if r.get('error'): raise RuntimeError(r['error'].get('message', 'hata'))
        res = r.get('result') or {}
        txt = '\n'.join(c.get('text', '') for c in res.get('content', []) if c.get('type') == 'text')
        if res.get('isError'): raise RuntimeError(txt or f'{name} hata verdi')
        return txt


def goruntu_turu(b):
    return 'png' if b[:8] == b'\x89PNG\r\n\x1a\n' else 'jpg' if b[:3] == b'\xff\xd8\xff' else None


class Vekil:
    def __init__(self, pw, dizin, out, adlar, video=None):
        self.pw, self.dizin, self.out, self.adlar, self.numarali = pw, dizin, out, adlar, set()
        self.video, self.rol, self.kare_n = video, re.sub(r'[^a-z0-9_]', '', os.path.basename(os.path.normpath(dizin)).lower())[:20] or 'tarayici', 0
        self.t0 = time.time()                                 # a PDF downloaded before this job is not this job's (pdf_oku)
        for f in ('kayit-etkin', 'kayit-perde'):              # an earlier job's signals
            try: os.remove(os.path.join(dizin, f))
            except OSError: pass
        try: os.remove(os.path.join(dizin, PDF_SON))          # an earlier job's printout
        except OSError: pass
        hepsi = (pw.rpc('tools/list', {}).get('result') or {}).get('tools', [])
        self.ilet = [t for t in hepsi if t.get('name') in IZINLI]
        for t in self.ilet:                                   # dosyaya döküm Claude'a verilmez: MCP'nin klasörü dışına yazamaz ("File access denied")
            (t.get('inputSchema') or {}).get('properties', {}).pop('filename', None)
        # öğenin parametre adı sürüme göre değişir: Playwright MCP 0.0.83 "target", eskileri "ref" (yanlış ad verilince öğe boş gelir ve
        # numaralama / kırpma "ownerDocument" hatasıyla düşer: 15.11.2026 yerel denemede 31 çağrının 31'i)
        ev = next((t for t in hepsi if t.get('name') == 'browser_evaluate'), {})
        self.oge = 'target' if 'target' in ((ev.get('inputSchema') or {}).get('properties') or {}) else 'ref'

    def araclar(self):
        kendi = [
            {'name': 'gorsel_numarala', 'description': (f"browser_snapshot'taki ref'i verilen öğeleri kırmızı çerçeveye alır ve çerçevenin sol üst köşesine kırmızı yuvarlak numara koyar (görüntüye girer; sayfanın düzenini ve tıklamayı etkilemez). Öğe ekranda görünmüyorsa o öğe için hata verir. Bir çağrıda en çok {EN_FAZLA_OGE} öğe; daha fazlası için yeniden çağır, önceki numaralar yerinde kalır." if self.adlar else
                 "Ayrıca çağırma: gorsel_al'a ogeler ver. Verilen öğeler kırmızı kutuya alınır; numara konmaz, aynı satırdaki öğeler tek kutudadır."),
             'inputSchema': {'type': 'object', 'required': ['ogeler'], 'additionalProperties': False, 'properties': {'ogeler': {'type': 'array', 'minItems': 1, 'maxItems': EN_FAZLA_OGE, 'items': {
                 'type': 'object', 'required': ['ref', 'no'], 'additionalProperties': False,
                 'properties': {'ref': {'type': 'string', 'description': "snapshot'taki ref (ör. e12)"}, 'no': {'type': 'integer', 'minimum': 1, 'maximum': 99}}}},
                 'kucuk': {'type': 'boolean', 'description': 'true: 26 px yuvarlak; yalnız gorsel_al ile ref verilerek kırpılan pencere ya da menü görselinde. Verilmezse 32 px (ekranın tamamının görseli).' if self.adlar else 'Verme: test görseli hep ekranın tamamıdır (32 px).'}}}},
            {'name': 'gorsel_temizle', 'description': 'Sayfadaki bütün kırmızı numaraları ve çerçeveleri kaldırır. Her görselden sonra, bir sonrakine geçmeden çağır.',
             'inputSchema': {'type': 'object', 'properties': {}, 'additionalProperties': False}},
            {'name': 'gorsel_boyut', 'description': f"tam=true: pencereyi, aşağı doğru uzun ekranın tamamı tek görüntüye sığacak kadar uzatır (en çok {EN_UZUN} px). Numaralamadan ÖNCE çağır, sonra browser_snapshot al. tam=false: pencereyi {GENISLIK}x{YUKSEKLIK} haline getirir; tam boy görüntüden sonra çağır.",
             'inputSchema': {'type': 'object', 'required': ['tam'], 'additionalProperties': False, 'properties': {'tam': {'type': 'boolean'}}}},
            {'name': 'gorsel_al', 'description': ('Ekranın o an görünen kısmının (ref verilirse yalnız o öğenin) görüntüsünü alır ve kaydeder; dosya yolunu söyler (Read ile açıp kontrol et). ad istenen görsellerden biri olmalıdır; aynı adla yeniden alınırsa öncekinin yerine geçer.' if self.adlar else
                 'Ekranın o an görünen kısmının tamamının görüntüsünü alır ve kaydeder (kırpılmaz); dosya yolunu söyler. Kanıtın görüldüğü yer (satır, alan, mesaj, pencere) ref ya da ogeler ile verilir ve görselde kırmızı kutuya alınır: kutusuz görsel alınmaz. Aynı adla yeniden alınırsa öncekinin yerine geçer.'),
             'inputSchema': {'type': 'object', 'required': ['ad'], 'additionalProperties': False, 'properties': {'ad': (
                 {'type': 'string', 'enum': self.adlar} if self.adlar else {'type': 'string', 'pattern': AD.pattern, 'description': 'dosya adı, uzantısız: küçük harf, rakam, alt çizgi (ör. muayene_ust_serit)'}),
                 'ref': {'type': 'string', 'description': "isteğe bağlı: görsel bu öğeye (bölüm, pencere, açık menü) kırpılır; o an ekrandaki numaralar ve çerçeveleri de görselin içinde kalır (ör. açık menünün ref'i verilince numaralı düğmesi de girer). Öğe ekranda görünür olmalı. Verilmezse görünen ekranın tamamı alınır." if self.adlar else
                         "bakılacak öğe (kanıtın görüldüğü satır, hücre, alan, mesaj); görselde kırmızı kutuya alınır, görsel yine ekranın tamamıdır. Bütün tablo ya da pencere verilmez: değişen satırı ver. Öğe ekranda görünür olmalı. ref ya da ogeler'den biri verilir."},
                 'ogeler': {'type': 'array', 'minItems': 1, 'maxItems': EN_FAZLA_OGE, 'description': "isteğe bağlı, tek çağrıda numarala + görüntü al + temizle: bu öğeler numaralanır (ref ve no), görüntü alınır, numaralar kendiliğinden kaldırılır; gorsel_numarala ve gorsel_temizle çağırmaya gerek kalmaz." if self.adlar else
                            "isteğe bağlı: farkın ya da sonucun görüldüğü öğeler (ref; no önemsiz). Kırmızı kutuya alınır, numara konmaz; aynı satırdaki öğeler (ör. bir süzgeç çubuğu) tek kutudadır. Görüntüden sonra kutular kalkar.",
                            'items': {'type': 'object', 'required': ['ref', 'no'], 'additionalProperties': False,
                                      'properties': {'ref': {'type': 'string'}, 'no': {'type': 'integer', 'minimum': 1, 'maximum': 99}}}}}}}]
        kendi.append({'name': 'pdf_oku', 'description': "İndirilen ya da pdf_al ile kaydedilen PDF'in metnini sayfa sayfa, satır satır verir (başlık, alanlar, tablo satırları; sütunlar iki boşlukla ayrılır). Bir düğme PDF indirince (browser_click sonucu \"Downloaded file …\" der) ya da pdf_al'dan sonra çağır ve içeriği beklentiyle karşılaştır: başlık, alanların değeri, satır sayısı, toplamlar. PDF'i Read ile açma (sunucuda açılmaz). dosya verilmezse bu işte en son indirilen PDF okunur.",
                      'inputSchema': {'type': 'object', 'additionalProperties': False,
                                      'properties': {'dosya': {'type': 'string', 'maxLength': 200, 'description': "isteğe bağlı: indirilen dosyanın adı (ör. Transfer-Hazirlik-Listesi-24-11-2026.pdf) ya da pdf_al'a verilen ad"}}}})
        if not self.adlar:
            kendi.append({'name': 'pdf_gorsel', 'description': "PDF'in bir sayfasının görselini alır (kanıt görseli; sonuc.json'da gorseller'e yazılır). Sayfa PDF'in kendi metni ve çizgileriyle çizilir, tarayıcıda ekranın üstünde gösterilip görüntüsü alınır, sonra kaldırılır. isaret: kanıtın PDF'teki yeri (başlık, değer, kalem kodu); bulunduğu satır kırmızı kutuya alınır, zorunludur. PDF içeriğine bakılan her beklentide pdf_oku'dan sonra çağır.",
                          'inputSchema': {'type': 'object', 'required': ['ad', 'isaret'], 'additionalProperties': False, 'properties': {
                              'ad': {'type': 'string', 'pattern': AD.pattern, 'description': "dosya adı, uzantısız; başına pdf_ yoksa eklenir (ör. pdf_tumunu_yazdir)"},
                              'dosya': {'type': 'string', 'maxLength': 200, 'description': "isteğe bağlı: PDF'in adı (pdf_oku'daki gibi); verilmezse son indirilen"},
                              'sayfa': {'type': 'integer', 'minimum': 1, 'maximum': 50, 'description': 'isteğe bağlı, varsayılan 1'},
                              'isaret': {'type': 'array', 'minItems': 1, 'maxItems': 6, 'items': {'type': 'string', 'minLength': 2, 'maxLength': 80},
                                         'description': "PDF'te kutuya alınacak metinler (ör. [\"Talep No\", \"50000001\"]); her birinin satırı kutulanır"}}}})
        if self.kimlik_acik():
            kendi.append({'name': 'kimlik_gir', 'description': "Form kaydetmek ya da onaylamak için kullanıcı adı ve şifre istiyorsa kullan: önce alanı browser_click ile tıkla, sonra bunu çağır; "
                                                                "test kullanıcısının bilgisi alana yazılır. Değeri sen yazma: browser_type ile kullanıcı adı ya da şifre yazılmaz. "
                                                                "Şifre yazılınca o alan ekran dökümünde görünmez; Kaydet ile devam et.",
                          'inputSchema': {'type': 'object', 'required': ['alan'], 'additionalProperties': False,
                                          'properties': {'alan': {'type': 'string', 'enum': ['kullanici', 'sifre'], 'description': 'kullanici: kullanıcı adı alanı; sifre: şifre alanı'},
                                                         'rol': {'type': 'string', 'pattern': '^[a-z0-9_]{1,30}$',
                                                                 'description': 'kimin bilgisi: verilmezse bu tarayıcının kullanıcısı; form başka birinin onayını istiyorsa onun rolü (ör. hekim onayı: doktor)'}}}})
        kendi.append({'name': 'pdf_al', 'description': "Yazdırma düğmesiyle açılan son PDF'i (onam, rapor, çıktı) işin klasörüne kaydeder; içeriğini pdf_oku ile oku. Önce browser_console_messages'ta \"ATLAS: PDF açıldı\" satırını gör.",
                      'inputSchema': {'type': 'object', 'required': ['ad'], 'additionalProperties': False,
                                      'properties': {'ad': {'type': 'string', 'pattern': AD.pattern, 'description': 'dosya adı, uzantısız (ör. onam_cikti)'}}}})
        return [{'name': t['name'], 'description': t.get('description', ''), 'inputSchema': t.get('inputSchema', {'type': 'object'})} for t in self.ilet] + kendi

    def pdf_bul(self, dosya):
        """this job's PDFs (downloaded into the browser's folder since the job began, or kept by pdf_al), newest first; dosya picks one"""
        kayit = os.path.join(os.path.dirname(os.path.abspath(self.out)), 'pdf')
        aday = []
        for d, eski in ((self.dizin, False), (kayit, True)):
            try: adlar = os.listdir(d)
            except OSError: continue
            for f in adlar:
                y = os.path.join(d, f)
                if f.lower().endswith('.pdf') and f != PDF_SON and os.path.isfile(y) and (eski or os.path.getmtime(y) >= self.t0 - 5): aday.append(y)
        aday.sort(key=os.path.getmtime, reverse=True)
        if not dosya: return aday[0] if aday else None, aday
        ad = os.path.basename(str(dosya).replace('\\', '/')).lower()
        return next((y for y in aday if os.path.basename(y).lower() in (ad, ad + '.pdf')), None), aday

    def cagir(self, name, a):
        video = getattr(self, 'video', None)
        if video and name == 'browser_type' and isinstance(a, dict): a = dict(a, slowly=True)   # the field fills letter by letter in the video
        etkin = video and name in ETKIN_ARAC
        if etkin: self.isaret('kayit-etkin', 'b')
        if etkin and name in IMLEC_ONCE and isinstance(a, dict): self.imlec(a, name == 'browser_click')
        try: r = self._cagir(name, a)
        finally:
            if etkin: self.isaret('kayit-etkin', 's')
        if video and (name in KARE_ARAC or name in ('gorsel_al', 'kimlik_gir')):
            try: self.kare(name, a or {}, r)
            except Exception: pass                            # a line that cannot be written never fails Claude's step
        return r

    def kimlik_acik(self):
        try: return any(n.startswith('yazma-acik-') for n in os.listdir(self.dizin))
        except OSError: return False

    def kimlik(self, a):
        """kimlik_gir: the test user's name or password typed into the focused field by the browser's own script (tarayici/kimlik.cjs);
        this process and Claude never hold the value"""
        a = a if isinstance(a, dict) else {}
        alan, rol = a.get('alan'), a.get('rol') or ''
        if alan not in KIMLIK_ALAN or not isinstance(rol, str) or not re.fullmatch(r'[a-z0-9_]{0,30}', rol): raise RuntimeError("alan 'kullanici' ya da 'sifre' olmalı; rol küçük harfle (ör. doktor).")
        if not self.kimlik_acik(): raise RuntimeError('Bu işte kimlik girilmez.')
        ist, son, kid = os.path.join(self.dizin, 'kimlik-iste'), os.path.join(self.dizin, 'kimlik-sonuc'), str(int(time.time() * 1000))
        for f in (son, ist):
            try: os.remove(f)
            except OSError: pass
        with open(ist + '.tmp', 'w', encoding='utf-8') as h: json.dump({'id': kid, 'alan': alan, 'rol': rol}, h)
        os.replace(ist + '.tmp', ist)
        bit, o = time.time() + 9, None
        while time.time() < bit and o is None:
            time.sleep(.2)
            try: x = json.load(open(son, encoding='utf-8'))
            except (OSError, ValueError): continue
            if isinstance(x, dict) and x.get('id') == kid: o = x
        for f in (son, ist):
            try: os.remove(f)
            except OSError: pass
        ad = KIMLIK_ALAN[alan]
        if o is None: raise RuntimeError(f'Tarayıcı yanıt vermedi: odakta giriş alanı yok. Önce {ad} alanını browser_click ile tıkla, sonra yeniden çağır.')
        if not o.get('ok'): raise RuntimeError(KIMLIK_HATA.get(o.get('hata'), KIMLIK_HATA['yazilamadi']).format(ad=ad))
        return f'{ad.capitalize()} alana yazıldı.' + (' Alan artık ekran dökümünde görünmez; Kaydet ile devam et.' if alan == 'sifre' else '')

    def imlec(self, a, tik=False):
        """the cursor goes to the element first and the click comes after it arrives (28.11.2026: Playwright moves the mouse in one step and
        clicks at once, so in the video the menu opened before the cursor got there). The drawn cursor glides at a person's pace (IMLEC_GIT)
        and the action waits for it; before a click the ring is drawn on arrival and the click comes a moment later. Where the cursor cannot
        be sent, the real mouse hovers first as before"""
        ref = a.get(self.oge) or a.get('ref') or a.get('target')
        if not isinstance(ref, str) or not REF.match(ref): return
        oge = {'element': str(a.get('element') or 'öğe')[:80], self.oge: ref}
        try:
            m = re.search(r'atlas-ms (-?\d+)', self.pw.call('browser_evaluate', dict(oge, function=IMLEC_GIT.replace('TIK', '1' if tik else '0'))) or '')
            if m and int(m.group(1)) >= 0: time.sleep(min(1.5, int(m.group(1)) / 1000 + (.35 if tik else .2))); return
        except Exception: pass
        try: self.pw.call('browser_hover', oge); time.sleep(IMLEC_SURE)
        except Exception: pass                                # the action itself says what is wrong with the element

    def isaret(self, ad, deger=None):
        """the signal file tarayici/kayit.cjs reads in the role's folder: kayit-etkin (the video runs), kayit-perde (a red box or a PDF page is
        drawn on the screen for an evidence picture: no frame is taken; None removes it a moment after the box went). Only in a test with video"""
        if not getattr(self, 'video', None): return
        f = os.path.join(self.dizin, ad)
        try:
            if deger is None:
                if os.path.exists(f): time.sleep(.3); os.remove(f)
            else:
                with open(f, 'w', encoding='utf-8') as h: h.write(deger)
        except OSError: pass

    def kare(self, name, a, sonuc=''):
        """the action's line in <rol>.jsonl (its time and short step), or the evidence picture gorsel_al just kept"""
        if self.kare_n >= KARE_EN_FAZLA: return
        t = int(time.time() * 1000)
        if name == 'gorsel_al':
            ad = a.get('ad') if isinstance(a.get('ad'), str) and AD.match(a['ad']) else ''
            if not ad or not os.path.isfile(os.path.join(self.out, ad + '.png')): return
            satir = {'t': t, 'g': ad + '.png', 'y': 'Kanıt görseli'}
        elif name == 'kimlik_gir': satir = {'t': t, 'y': 'Kimlik girildi: ' + KIMLIK_ALAN.get(a.get('alan'), '')}
        else:
            oge = re.sub(r'\s+', ' ', str(a.get('element') or '')).strip()[:60]
            if not oge:                                       # no description given: the element's name from the code Playwright ran
                m = OGE_KODU.search(str(sonuc or ''))
                oge = re.sub(r'\s+', ' ', (m.group(1) or m.group(2) or '')).strip()[:60] if m else ''
            y = KARE_ARAC[name] + (f': {oge}' if oge and name in ('browser_click', 'browser_type', 'browser_select_option', 'browser_hover') else
                                   f": {str(a.get('key') or '')[:20]}" if name == 'browser_press_key' and a.get('key') else '')
            satir = {'t': t, 'y': y}
        self.kare_n += 1
        os.makedirs(self.video, exist_ok=True)
        with open(os.path.join(self.video, self.rol + '.jsonl'), 'a', encoding='utf-8') as h: h.write(json.dumps(dict(satir, r=self.rol), ensure_ascii=False) + '\n')

    def _cagir(self, name, a):
        if name == 'kimlik_gir': return self.kimlik(a)
        if name == 'pdf_gorsel' and not self.adlar:
            a = a or {}
            ad = a.get('ad')
            if not isinstance(ad, str) or not AD.match(ad): raise RuntimeError('Görsel adı küçük harf, rakam ve alt çizgiden oluşur, uzantısız yazılır.')
            if not ad.startswith('pdf'): ad = ('pdf_' + ad)[:40]
            isaret = [str(x)[:80] for x in (a.get('isaret') or []) if isinstance(x, str) and len(x.strip()) >= 2][:6]
            if not isaret: raise RuntimeError("isaret ver: kanıtın PDF'teki yeri (başlık, değer, kalem kodu); bulunduğu satır kutuya alınır.")
            sayfa = a.get('sayfa', 1)
            if type(sayfa) is not int or not 1 <= sayfa <= 50: raise RuntimeError('sayfa 1 ile 50 arasında bir sayı olmalı')
            y, aday = self.pdf_bul(a.get('dosya'))
            if not y: raise RuntimeError("Bu işte indirilen PDF bulunamadı" + (f"; bu işin PDF'leri: {', '.join(os.path.basename(x) for x in aday)}" if aday else '; önce PDF indir ya da pdf_al ile kaydet.'))
            if os.path.dirname(os.path.abspath(__file__)) not in sys.path: sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
            import pdf_metin
            try: sv, n, bulunan, (pw_, ph_) = pdf_metin.svg(open(y, 'rb').read(), sayfa, isaret)
            except ValueError as e: raise RuntimeError(str(e))
            if not bulunan: raise RuntimeError(f"İşaret metinleri PDF'in {sayfa}. sayfasında yok: {', '.join(isaret)}. pdf_oku çıktısındaki bir metni ver.")
            js = ("() => { const d = document; const k = d.createElement('div'); k.className = '%s';\n"
                  "  k.style.cssText = 'position:fixed;left:0;top:0;width:100vw;height:100vh;z-index:2147483647;background:#525659;margin:0;padding:12px;box-sizing:border-box;display:flex;justify-content:center;align-items:flex-start;pointer-events:none';\n"
                  "  const p = d.createElement('div'); p.style.cssText = 'height:100%%;aspect-ratio:%.3f;max-width:100%%;background:#fff;box-shadow:0 2px 10px rgba(0,0,0,.5)';\n"
                  "  p.innerHTML = %s; k.appendChild(p); d.documentElement.appendChild(k); return '%s'; }") % (KATMAN, pw_ / ph_ if ph_ else 0.707, json.dumps(sv), OK)
            dosya = f'gorsel-{ad}.png'
            kaynak = os.path.join(self.dizin, dosya)
            if os.path.exists(kaynak): os.remove(kaynak)
            self.isaret('kayit-perde', '1')
            try:
                if OK not in (self.pw.call('browser_evaluate', {'function': js}) or ''): raise RuntimeError('PDF sayfası ekranda gösterilemedi')
                self.pw.call('browser_take_screenshot', {'type': 'png', 'filename': dosya})
            finally:
                try: self.pw.call('browser_evaluate', {'function': TEMIZLE})
                except Exception: pass
                self.isaret('kayit-perde')
            if not os.path.isfile(kaynak): raise RuntimeError('Görüntü dosyası bulunamadı')
            veri = open(kaynak, 'rb').read(); os.remove(kaynak)
            if goruntu_turu(veri) != 'png': raise RuntimeError('Görüntü PNG değil')
            os.makedirs(self.out, exist_ok=True)
            hedef = os.path.join(self.out, ad + '.png')
            with open(hedef + '.tmp', 'wb') as f: f.write(veri)
            os.replace(hedef + '.tmp', hedef)
            eksik = [m for m in isaret if m not in bulunan]
            return (f"PDF görseli alındı: {hedef} ({os.path.basename(y)}, {sayfa}/{n}. sayfa; kutulanan: {', '.join(bulunan)}"
                    + (f"; PDF'te bulunmayan: {', '.join(eksik)}" if eksik else '') + f"). Read ile aç ve bak; beklentinin gorseller'ine '{ad}' yaz.")
        if name == 'pdf_oku':
            y, aday = self.pdf_bul((a or {}).get('dosya'))
            if not y:
                raise RuntimeError(("Bu işte indirilen PDF bulunamadı: " + (f"{(a or {}).get('dosya')} yok. Bu işin PDF'leri: {', '.join(os.path.basename(x) for x in aday)}" if aday else
                                    "indirme düğmesine bas, browser_click sonucunda \"Downloaded file\" satırını gör ya da yazdırılan PDF'i pdf_al ile kaydet, sonra yeniden çağır.")))
            if os.path.dirname(os.path.abspath(__file__)) not in sys.path: sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))   # -I leaves it off
            import pdf_metin
            with open(y, 'rb') as f: veri = f.read()
            if not veri.startswith(b'%PDF'): raise RuntimeError(f'{os.path.basename(y)} bir PDF değil (ilk baytlar: {veri[:16]!r}); indirme hata sayfası döndürmüş olabilir.')
            kayit = os.path.join(os.path.dirname(os.path.abspath(self.out)), 'pdf')
            if os.path.dirname(os.path.abspath(y)) != os.path.abspath(kayit):      # the run keeps what was read
                os.makedirs(kayit, exist_ok=True)
                with open(os.path.join(kayit, os.path.basename(y)), 'wb') as f: f.write(veri)
            try: t, n = pdf_metin.metin(veri)
            except Exception as e: raise RuntimeError(f'PDF okunamadı ({type(e).__name__}: {e}); dosya: {os.path.basename(y)}')
            return (f"{os.path.basename(y)} ({len(veri) // 1024} KB, {n} sayfa). Metin konumuna göre satırlara dizildi; hücreye sığmayan metin alt satıra kayabilir.\n"
                    f"{t}\n\nİçeriği beklentiyle karşılaştır ve kanıta PDF'te görüleni yaz (başlık, değerler). Kişi verisi (hasta adı, TC) yazma.")
        if name == 'pdf_al':
            ad = (a or {}).get('ad')
            if not isinstance(ad, str) or not AD.match(ad): raise RuntimeError('PDF adı küçük harf, rakam ve alt çizgiden oluşur, uzantısız yazılır.')
            kaynak = os.path.join(self.dizin, PDF_SON)
            if not os.path.isfile(kaynak): raise RuntimeError("Kaydedilmiş PDF yok. Yazdırma düğmesine bas, browser_console_messages'ta \"ATLAS: PDF açıldı\" satırını gör, sonra yeniden çağır; satırda \"içerik görüntülenemez\" yazıyorsa PDF alınamamıştır.")
            hedef = os.path.join(os.path.dirname(os.path.abspath(self.out)), 'pdf', ad + '.pdf')
            os.makedirs(os.path.dirname(hedef), exist_ok=True)
            os.replace(kaynak, hedef)
            return (f'PDF kaydedildi: {hedef} ({os.path.getsize(hedef) // 1024} KB). pdf_oku ile (dosya: "{ad}") oku ve içeriğini beklentiyle karşılaştır. '
                    "PDF'teki hasta adı, TC gibi kişi verisini hiçbir yere yazma.")
        if name == 'gorsel_numarala' and not self.adlar:
            K = []
            for r, _ in ogeleri_dogrula((a or {}).get('ogeler')):
                m = re.search(OK + r' (-?\d+) (-?\d+) (-?\d+) (-?\d+)', self.pw.call('browser_evaluate', {'function': OLC, 'element': 'kutuya alınacak öğe', self.oge: r}) or '')
                if m: K.append(tuple(map(int, m.groups())))
            if K: self.isaret('kayit-perde', '1')
            for k in satirlar(K): self.pw.call('browser_evaluate', {'function': kutu_betigi(*k)})
            self.kutulu = bool(K)
            return f'{len(satirlar(K))} kırmızı kutu çizildi (numarasız). Sonra gorsel_al, ardından gorsel_temizle.'
        if name == 'gorsel_numarala':
            tamam, olmayan = [], []
            kucuk = (a or {}).get('kucuk', False)
            if type(kucuk) is not bool: raise RuntimeError('kucuk true ya da false olmalı')
            for ref, no in ogeleri_dogrula((a or {}).get('ogeler')):
                try: t = self.pw.call('browser_evaluate', {'function': numara_betigi(no, 26 if kucuk else 32), 'element': 'numaralanacak öğe', self.oge: ref})
                except Exception as e: t = str(e)
                if OK in t: tamam.append(no); self.numarali.add(ref)
                else: olmayan.append(f"{no} ({'öğe ekranda görünmüyor' if GIZLI in t else 'numara konamadı: ' + t.splitlines()[0][:100] if t else 'numara konamadı'})")
            if olmayan: raise RuntimeError(f"Numaralananlar: {', '.join(map(str, tamam)) or 'yok'}. Numaralanamayanlar: {'; '.join(olmayan)}. Ref güncel snapshot'tan olmalı ve öğe görünür olmalı.")
            return f"Numaralandı: {', '.join(map(str, tamam))}."
        if name == 'gorsel_temizle':
            n, self.kutulu = 0, False
            for fn, kw in [(TEMIZLE, {})] + [(OGE_TEMIZLE, {'element': 'numaralanmış öğe', self.oge: r}) for r in sorted(self.numarali)]:
                try: n += int((re.search(OK + r' (\d+)', self.pw.call('browser_evaluate', {'function': fn, **kw})) or [0, 0])[1])
                except Exception: pass                      # sayfa değişmiş, ref eskimiş
            self.numarali.clear(); self.isaret('kayit-perde')
            return f'Numaralar kaldırıldı ({n}).'
        if name == 'gorsel_boyut':
            tam = (a or {}).get('tam')
            if type(tam) is not bool: raise RuntimeError('tam true ya da false olmalı')
            sayi = lambda fn: int((re.search(OK + r' (\d+)', self.pw.call('browser_evaluate', {'function': fn})) or [0, -1])[1])
            try: self.pw.call('browser_evaluate', {'function': GERI_AL})
            except Exception: pass
            self.pw.call('browser_resize', {'width': GENISLIK, 'height': YUKSEKLIK}); self.numarali.clear()
            if not tam: return f'Pencere {GENISLIK}x{YUKSEKLIK}.'
            h = sayi(OLCU)
            if h < 0: raise RuntimeError('Ekranın boyu ölçülemedi')
            h = min(h + 24, EN_UZUN)
            if h <= YUKSEKLIK + 24: return 'Ekran pencereye zaten sığıyor; pencere değişmedi.'
            self.pw.call('browser_resize', {'width': GENISLIK, 'height': h})
            h2 = min(sayi(GENISLET) + 90, EN_UZUN)           # alttaki sabit düğme çubuğu için pay
            if h2 > h: h = h2; self.pw.call('browser_resize', {'width': GENISLIK, 'height': h})
            return f"Pencere {GENISLIK}x{h} yapıldı: ekranın tamamı görünüyor. Şimdi browser_snapshot al, numarala, gorsel_al; sonra gorsel_boyut tam=false."
        if name == 'gorsel_al' and (a or {}).get('ogeler') is not None and self.adlar:   # a guide: number, shoot and clean in one call
            a = dict(a); ogeler = a.pop('ogeler')
            try:
                self.cagir('gorsel_numarala', {'ogeler': ogeler, 'kucuk': bool(a.get('ref')) and bool(self.adlar)})
                return self.cagir('gorsel_al', a) + ' Numaralar kaldırıldı.'
            finally: self.cagir('gorsel_temizle', {})
        if name == 'gorsel_al':
            ad = (a or {}).get('ad')
            if not isinstance(ad, str) or not AD.match(ad): raise RuntimeError('Görsel adı küçük harf, rakam ve alt çizgiden oluşur (en çok 40 karakter), uzantısız yazılır.')
            if self.adlar and ad not in self.adlar: raise RuntimeError('İstenmeyen görsel adı. İstenenler: ' + ', '.join(self.adlar))
            ref = (a or {}).get('ref')
            if ref is not None and (not isinstance(ref, str) or not REF.match(ref)): raise RuntimeError("ref snapshot'taki ref olmalı (ör. e12)")
            dosya = f'gorsel-{ad}.png'
            kaynak = os.path.join(self.dizin, dosya)
            if os.path.exists(kaynak): os.remove(kaynak)
            bolge = None
            kutu = 0
            if ref and self.adlar:                              # a guide: the region is measured before the shot; the shot is the whole window, cut afterwards
                m = re.search(OK + r' (\d+) (\d+) (\d+) (\d+)', self.pw.call('browser_evaluate', {'function': KIRP, 'element': 'görüntüsü alınacak bölüm', self.oge: ref}) or '')
                if not m: raise RuntimeError("ref'i verilen öğe ekranda görünmüyor; güncel snapshot'tan görünür bir öğenin ref'ini ver")
                bolge = tuple(map(int, m.groups()))
            elif not self.adlar:                                # a test / documentation job: never cut, never numbered; one red box per row
                refs = ([ref] if ref else []) + [r for r, _ in ogeleri_dogrula(a['ogeler'])] if a.get('ogeler') is not None else ([ref] if ref else [])
                K, yok = [], []
                for r in dict.fromkeys(refs):
                    try: t = self.pw.call('browser_evaluate', {'function': OLC, 'element': 'kutuya alınacak öğe', self.oge: r}) or ''
                    except Exception as e: t = str(e)
                    m = re.search(OK + r' (-?\d+) (-?\d+) (-?\d+) (-?\d+)', t)
                    if m: K.append(tuple(map(int, m.groups())))
                    else: yok.append(r)
                if not refs and not getattr(self, 'kutulu', False):   # 24.11.2026: 8 of a run's 12 pictures had no box; the place is always shown
                    raise RuntimeError("Kanıtın görüldüğü yer kırmızı kutuya alınmalı: ref (tek öğe) ya da ogeler (birkaç öğe; aynı satırdakiler tek kutu) ver. "
                                       "Değişen satırı, alanı, mesajı ya da pencereyi browser_snapshot'tan bul.")
                if refs and not K: raise RuntimeError("Verilen öğeler ekranda görünmüyor; güncel snapshot'tan görünür öğelerin ref'ini ver")
                buyuk = [k for k in satirlar(K) if (k[2] - k[0]) * (k[3] - k[1]) > KUTU_EN_BUYUK * GENISLIK * YUKSEKLIK]
                if buyuk: raise RuntimeError("Kutu ekranın büyük kısmını sarıyor (bütün tablo ya da pencere). Sonucun görüldüğü satırı, hücreyi, alanı ya da "
                                             "mesajı ver (tablonun kendisini değil, değişen satırın ref'ini); pencerenin açılması gösterilecekse pencerenin başlığını ver.")
                if K: self.isaret('kayit-perde', '1')
                for L, T, R, B in satirlar(K): self.pw.call('browser_evaluate', {'function': kutu_betigi(L, T, R, B)}); kutu += 1
            video = getattr(self, 'video', None)
            try:
                if video: self.pw.call('browser_evaluate', {'function': IMLEC_GIZLE % 'hidden'})
                self.pw.call('browser_take_screenshot', {'type': 'png', 'filename': dosya})
            finally:
                if video:
                    try: self.pw.call('browser_evaluate', {'function': IMLEC_GIZLE % ''})
                    except Exception: pass
                if kutu:
                    try: self.pw.call('browser_evaluate', {'function': TEMIZLE})
                    except Exception: pass
                if not self.adlar and (kutu or not getattr(self, 'kutulu', False)): self.isaret('kayit-perde')
            if not os.path.isfile(kaynak): raise RuntimeError('Görüntü dosyası bulunamadı')
            veri = open(kaynak, 'rb').read(); os.remove(kaynak)
            if goruntu_turu(veri) != 'png': raise RuntimeError('Görüntü PNG değil')
            if bolge and bolge[2] > 20 and bolge[3] > 20: veri = png_kirp(veri, *bolge)
            if len(veri) > BOYUT: raise RuntimeError('Görüntü 4 MB sınırını aşıyor')
            os.makedirs(self.out, exist_ok=True)
            hedef = os.path.join(self.out, ad + '.png')
            with open(hedef + '.tmp', 'wb') as f: f.write(veri)
            os.replace(hedef + '.tmp', hedef)
            if self.adlar: return f'Görüntü alındı: {hedef} ({len(veri) // 1024} KB). Read ile açıp kontrol et: ekran eksiksiz mi, numaralar görünüyor mu, başka hastanın bilgisi var mı.'
            return (f'Görüntü alındı: {hedef} ({len(veri) // 1024} KB), ekranın tamamı' + (f', {kutu} kırmızı kutu (aynı satırdakiler tek kutuda, numarasız)' if kutu else '')
                    + (f"; görünmeyen öğe: {', '.join(yok)}" if kutu and yok else '') + '. Read ile açıp kontrol et: beklentinin sonucu (metin, değer, liste, mesaj) görselde okunuyor mu.')
        if name in {t['name'] for t in self.ilet}:
            a = dict(a or {}); a.pop('filename', None)
            ref = a.get(self.oge)
            if name == 'browser_click' and isinstance(ref, str) and REF.match(ref) and not (a.get('doubleClick') or a.get('button') or a.get('modifiers')):
                try: i = self.pw.call('browser_evaluate', {'function': ICHECK, 'element': str(a.get('element') or 'öğe')[:80], self.oge: ref}) or ''
                except Exception: i = ''
                m = re.search(r'atlas-icheck (\d)', i)
                if m: return (f"Tıklandı: seçenek şimdi {'işaretli' if m.group(1) == '1' else 'işaretsiz'} (radyo düğmesinin üstündeki iCheck öğesine tıklandı).\n"
                              "Sayfa dökümü burada verilmez: öğelerin ref'i için browser_snapshot çağır.")
            t = self.pw.call(name, a)
            if name == 'browser_snapshot' and isinstance(t, str) and IFRAME.search(t) and not IFRAME_REF.search(t):
                for _ in range(IFRAME_DENE):                      # the frame's elements come a moment later: the snapshot is taken again
                    time.sleep(IFRAME_BEKLE)
                    u = self.pw.call(name, a)
                    if isinstance(u, str): t = u
                    if not IFRAME.search(t) or IFRAME_REF.search(t): break
                else:
                    t += ("\n\nSayfadaki iç çerçevenin (iframe) öğeleri dökümde yok. Pencere açılıyor ya da yeniden yükleniyor olabilir: browser_wait_for ile "
                          "2-3 sn bekle ve browser_snapshot'ı yeniden çağır; yine yoksa pencereyi kapatıp formu menüden yeniden aç. İç çerçevenin "
                          "adresini ayrı sekmede açma; öğeler f1e12 gibi ref'lerle gelir.")
            # Playwright her tıklama, yazma ve gezinmeden sonra sayfanın bütün dökümünü de ekler; uzun ekranda bu her adımda on binlerce
            # karakterdir ve Claude'un bağlamını doldurur. Döküm yalnız browser_snapshot'ta verilir.
            if name != 'browser_snapshot' and isinstance(t, str):
                t = SAYFA_DOKUMU.sub("Sayfa dökümü burada verilmez: öğelerin ref'i için browser_snapshot çağır.\n", t)
            return t
        raise RuntimeError(f'Bilinmeyen araç: {str(name)[:40]}')


def main(argv):
    def arg(n, d=None): return argv[argv.index(n) + 1] if n in argv else d
    url, dizin, out = arg('--url'), arg('--dir'), arg('--out')
    adlar = [x for x in (arg('--ad') or '').split(',') if AD.match(x)]
    if not (url and dizin and out): sys.stderr.write(__doc__); return 2          # --ad verilmezse kurala uyan her ad kabul edilir
    v = Vekil(Playwright(url), dizin, out, adlar, arg('--video') if not adlar else None)
    sys.stdin.reconfigure(encoding='utf-8'); sys.stdout.reconfigure(encoding='utf-8')
    for line in sys.stdin:
        try: m = json.loads(line)
        except ValueError: continue
        mid, method = m.get('id'), m.get('method')
        if mid is None: continue                          # bildirim
        try:
            if method == 'initialize':
                res = {'protocolVersion': (m.get('params') or {}).get('protocolVersion', '2025-03-26'), 'capabilities': {'tools': {}}, 'serverInfo': {'name': 'tarayici', 'version': '1'}}
            elif method == 'tools/list': res = {'tools': v.araclar()}
            elif method == 'tools/call':
                p = m.get('params') or {}
                try: res = {'content': [{'type': 'text', 'text': v.cagir(p.get('name'), p.get('arguments'))}]}
                except Exception as e: res = {'content': [{'type': 'text', 'text': str(e)[:2000]}], 'isError': True}
            elif method == 'ping': res = {}
            else:
                sys.stdout.write(json.dumps({'jsonrpc': '2.0', 'id': mid, 'error': {'code': -32601, 'message': 'yöntem yok'}}) + '\n'); sys.stdout.flush(); continue
            sys.stdout.write(json.dumps({'jsonrpc': '2.0', 'id': mid, 'result': res}, ensure_ascii=False) + '\n'); sys.stdout.flush()
        except Exception as e:
            sys.stdout.write(json.dumps({'jsonrpc': '2.0', 'id': mid, 'error': {'code': -32000, 'message': str(e)[:500]}}) + '\n'); sys.stdout.flush()
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
