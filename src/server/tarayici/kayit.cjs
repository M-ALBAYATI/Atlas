// Testin ekran kaydı ve canlı yayını (27.11.2026 kullanıcı kararı: "video olsun", "canlı yayın gibi, donmadan, imleç belli olsun").
// Playwright MCP'nin her sekmede çalıştırdığı ikinci sayfa betiği (--init-page; ilki engel.cjs). Yalnız test işi sürerken çalışır: işi
// yürüten süreç rolün çıktı klasörüne (MCP'nin çalışma klasörü) kayit-acik-<KEY> dosyasını koyar (atlas_is.kayit_ac), Claude'un turu
// bitince kaldırır.
//  - Sekmenin ekranı Chrome'un kendi yayınıyla (CDP Page.startScreencast) alınır: sayfada her değişiklikte bir JPEG kare gelir (sekmenin
//    tamamı 1280x720'ye küçültülür; kırpma, yakınlaştırma, bulanıklaştırma yok). Playwright'ın sürümüne bağlı değildir (sunucudaki imaj
//    eskidir, page.screencast yoktur).
//  - Her kare (en çok saniyede 25) kayit-<KEY>/canli.jpg olarak yazılır: API onu canlı yayın olarak verir (test-canli).
//  - Aynı kareler Playwright'ın getirdiği ffmpeg'e verilir ve kayit-<KEY>/<başlangıç ms>.webm olur (VP8, yoksa VP9; saniyede 25 kare).
//    Video atlamadan, birinin ekranı kullanırken kaydettiği gibi akar (28.11.2026 kullanıcı kararı): Claude'un düşündüğü boş anlar kayıt
//    sırasında kesilir. Video yalnız bir işlem sürerken ve bittikten sonraki KUYRUK süresince ilerler (gorsel_mcp.py işlemden önce
//    kayit-etkin'e "b", sonra "s" yazar); aradaki ekran kayda girmez. Her kesitin gerçek saati ve videodaki yeri kayit.jsonl'a yazılır
//    ({f, s: [baş, son, video ms]}): adımların altyazısı onunla videonun zamanına çevrilir.
//  - Kanıt görseli için sayfaya kırmızı kutu ya da PDF sayfası çizildiği sürece (gorsel_mcp.py kayit-perde dosyasını koyar) kare alınmaz:
//    kutu ne videoya ne canlı yayına girer (28.11.2026 kullanıcı kararı: "kırmızı çizmeye gerek yok"; kutu yalnız kanıt görselindedir).
//  - Sayfaya bir imleç çizilir (başsız tarayıcı imleç göstermez): beyaz kenarlı mor ok, çevresinde soluk hale (28.11.2026); hedefe insan
//    hızında kayarak gider, tıklayınca hafifçe basılır ve tıklanan noktadan mor bir halka yayılır.
//  - Dosya kalkınca ya da sekme kapanınca kayıt durur ve video tamamlanır. kayit.jsonl her kaydın başını (v) ve sonunu (son) yazar.
// CommonJS'tir: init-page ESM olunca MCP sürecinde yüklenmez.
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const { spawn, spawnSync } = require('node:child_process');

const ACIK_SURE = 45 * 60_000;
const CANLI_ARA = 40;                     // canlı kare en sık 40 ms'de bir (saniyede 25)
const FPS = 25;                           // videonun kare hızı
const KUYRUK = 2500;                      // işlem bittikten sonra videonun akmaya devam ettiği süre (sayfanın cevabı, imlecin kayması)
const PERDE_SURE = 60_000, ETKIN_SURE = 120_000;   // kalmış perde / etkin dosyası (işi yürüten süreç düştüyse) bundan sonra sayılmaz
const W = 1280, H = 720;

function perdeVar(kok, simdi = Date.now()) {
  try { return simdi - fs.statSync(path.join(kok, 'kayit-perde')).mtimeMs < PERDE_SURE; } catch { return false; }
}

function etkinMi(kok, simdi = Date.now()) {
  try {
    const f = path.join(kok, 'kayit-etkin'), g = simdi - fs.statSync(f).mtimeMs;
    return g < KUYRUK || (g < ETKIN_SURE && fs.readFileSync(f, 'utf8').trim() === 'b');
  } catch { return false; }
}

function acikAnahtar(klasor, simdi = Date.now()) {
  let en = null;
  try {
    for (const d of fs.readdirSync(klasor)) {
      const m = /^kayit-acik-([A-Z][A-Z0-9]{1,14}-\d{1,7})$/.exec(d);
      if (!m) continue;
      const t = fs.statSync(path.join(klasor, d)).mtimeMs;
      if (simdi - t < ACIK_SURE && (!en || t > en.t)) en = { k: m[1], t };
    }
  } catch { /* klasör yok */ }
  return en && en.k;
}

// Playwright'ın tarayıcılarla birlikte indirdiği ffmpeg (konteynerde /ms-playwright, yerelde kullanıcının ms-playwright klasörü)
function ffmpegYolu() {
  const kokler = [process.env.PLAYWRIGHT_BROWSERS_PATH, process.env.LOCALAPPDATA && path.join(process.env.LOCALAPPDATA, 'ms-playwright'),
    path.join(os.homedir(), '.cache', 'ms-playwright'), path.join(os.homedir(), 'Library', 'Caches', 'ms-playwright')].filter(Boolean);
  for (const k of kokler) {
    let dirs = [];
    try { dirs = fs.readdirSync(k).filter((d) => /^ffmpeg-\d+$/.test(d)).sort().reverse(); } catch { continue; }
    for (const d of dirs) for (const f of ['ffmpeg-linux', 'ffmpeg-win64.exe', 'ffmpeg-mac']) {
      const y = path.join(k, d, f);
      if (fs.existsSync(y)) return y;
    }
  }
  return null;
}

// kodlayıcı: VP8 (sunucudaki ffmpeg) yoksa VP9 (yerelde yeni Playwright'ın ffmpeg'i yalnız VP9 taşır)
function kodlayici(ff) {
  let t = '';
  try { t = String(spawnSync(ff, ['-hide_banner', '-encoders'], { timeout: 10_000 }).stdout || ''); } catch { /* bakılamadı */ }
  if (/^\s*V\S+\s+libvpx\s/m.test(t)) return ['-c:v', 'vp8', '-qmin', '0', '-qmax', '50', '-crf', '8', '-deadline', 'realtime', '-speed', '8', '-b:v', '1M'];
  if (/^\s*V\S+\s+libvpx-vp9\s/m.test(t)) return ['-c:v', 'libvpx-vp9', '-deadline', 'realtime', '-cpu-used', '8', '-row-mt', '1', '-crf', '32', '-b:v', '1M'];
  return null;
}
let KODLAYICI;

// sayfanın imleci (28.11.2026 kullanıcı kararları: mor; "kolay yakalayayım, insan gibi gitsin, tıklayınca efekt olsun"): beyaz kenarlı
// mor ok, çevresinde soluk mor hale; hedefe uzaklığa göre 0,35-1,1 sn'de kayarak gider; tıklanan noktadan mor bir halka yayılır.
// Üst belgede çizilir; aynı kökenli iç çerçeveler (iframe) fare olayını üst belgeye bildirir. window.__atlasImlecGit(x, y) imleci oraya
// kaydırır ve süresini (ms) döndürür: gorsel_mcp.py her tıklama, yazma ve seçimden önce onu çağırır, imleç varınca işlemi yapar
// (gerçek fare tek adımda gider; üzerine gelince açılan menü imleçten önce açılıyordu). Üçüncü değer (tik) doğruysa halka imleç varınca
// çizilir, gerçek tıklama ondan sonra gelir: Kaydet gibi sayfayı bekleten tıklamada halka fare olayından çizilince ekrana hiç çıkmıyordu.
// İmlecin yeri sekmede saklanır (sessionStorage): yeni açılan sayfada imleç kaldığı yerde durur ve ilk hedefe oradan kayar; yeri yoksa
// ekranın ortasından başlar (yeni sayfada ilk işlemde imleç hedefte birden beliriyordu).
const IMLEC = `(() => {
  if (window.__atlasImlec) return; window.__atlasImlec = 1;
  if (window.top !== window) {
    const ust = (v) => { let x = v.clientX, y = v.clientY; try { for (let w = window; w !== w.top; w = w.parent) { const f = w.frameElement; if (!f) return null; const q = f.getBoundingClientRect(); x += q.left + f.clientLeft; y += q.top + f.clientTop; } return [x, y]; } catch (e) { return null; } };
    const ilet = (ad) => (v) => { try { const p = ust(v), g = p && window.top[ad]; if (g) g(p[0], p[1]); } catch (e) {} };
    addEventListener('mousemove', ilet('__atlasImlecGit'), true);
    addEventListener('mousedown', ilet('__atlasImlecBas'), true);
    addEventListener('mouseup', ilet('__atlasImlecBirak'), true);
    return;
  }
  const kur = () => {
    if (!document.body || document.getElementById('__atlas_imlec')) return;
    const e = document.createElement('div'); e.id = '__atlas_imlec';
    e.innerHTML = '<div style="position:absolute;left:-30px;top:-30px;width:60px;height:60px;border-radius:50%;background:rgba(139,92,246,.2);border:1.5px solid rgba(139,92,246,.5)"></div>'
      + '<svg style="position:absolute;left:-3px;top:-3px;filter:drop-shadow(0 2px 3px rgba(0,0,0,.45))" width="36" height="45" viewBox="0 0 26 32"><path d="M2 2 L2 26 L8.5 20 L13 30 L17.5 28 L13 18.5 L22 18.5 Z" fill="#8b5cf6" stroke="#fff" stroke-width="2" stroke-linejoin="round"/></svg>';
    e.style.cssText = 'position:fixed;left:0;top:0;width:0;height:0;z-index:2147483647;pointer-events:none;transform-origin:0 0;transform:translate(' + x + 'px,' + y + 'px);'
      + 'transition:transform .45s cubic-bezier(.45,.05,.3,1);will-change:transform';
    document.body.appendChild(e);
  };
  let x = -1, y = -1, bas = 1, son = 0;
  try { const q = (sessionStorage.getItem('__atlasImlec') || '').split(','); if (q.length === 2 && +q[0] >= 0 && +q[1] >= 0) { x = +q[0]; y = +q[1]; } } catch (e) {}
  if (x < 0 || x > innerWidth || y > innerHeight) { x = Math.round(innerWidth / 2) || 640; y = Math.round(innerHeight / 2) || 360; }
  const sakla = () => { try { sessionStorage.setItem('__atlasImlec', Math.round(x) + ',' + Math.round(y)); } catch (e) {} };
  const ciz = (ms) => { const e = document.getElementById('__atlas_imlec'); if (!e) { kur(); return; } if (ms != null) e.style.transitionDuration = ms + 'ms'; e.style.transform = 'translate(' + x + 'px,' + y + 'px) scale(' + bas + ')'; };
  const git = (nx, ny, tik) => {
    nx = Math.max(0, Math.min(innerWidth - 2, +nx || 0)); ny = Math.max(0, Math.min(innerHeight - 2, +ny || 0));
    const d = Math.hypot(nx - x, ny - y); x = nx; y = ny; sakla();
    const ms = d < 3 ? 0 : d < 40 ? 140 : Math.round(Math.max(350, Math.min(1100, 300 + d * .7)));
    if (ms) ciz(ms);
    if (tik) setTimeout(() => { bas = .82; ciz(80); halka(); setTimeout(() => { bas = 1; ciz(120); }, 170); }, ms + 60);
    return ms;
  };
  const halka = () => {
    const n = Date.now(); if (n - son < 900 || !document.body) return; son = n;
    const h = document.createElement('div');
    h.style.cssText = 'position:fixed;left:' + (x - 14) + 'px;top:' + (y - 14) + 'px;width:28px;height:28px;border-radius:50%;z-index:2147483646;pointer-events:none;'
      + 'border:4px solid #8b5cf6;box-shadow:0 0 0 2px rgba(255,255,255,.85),inset 0 0 0 2px rgba(255,255,255,.85)';
    document.body.appendChild(h);
    try { h.animate([{ transform: 'scale(.5)', opacity: 1 }, { transform: 'scale(3)', opacity: 0 }], { duration: 600, easing: 'cubic-bezier(.2,.6,.3,1)' }).onfinish = () => h.remove(); }
    catch (e) { setTimeout(() => h.remove(), 600); }
    setTimeout(() => h.remove(), 900);
  };
  window.__atlasImlecGit = git;
  window.__atlasImlecBas = (nx, ny) => { if (nx != null) git(nx, ny); bas = .82; ciz(80); halka(); };
  window.__atlasImlecBirak = () => { bas = 1; ciz(120); };
  addEventListener('mousemove', (v) => { git(v.clientX, v.clientY); }, true);
  addEventListener('mousedown', (v) => { window.__atlasImlecBas(v.clientX, v.clientY); }, true);
  addEventListener('mouseup', () => { window.__atlasImlecBirak(); }, true);
  if (document.readyState === 'loading') addEventListener('DOMContentLoaded', kur); else kur();
})();`;

exports.acikAnahtar = acikAnahtar;
exports.ffmpegYolu = ffmpegYolu;
exports.perdeVar = perdeVar;
exports.etkinMi = etkinMi;
exports.default = async ({ page }) => {
  const kok = process.cwd();
  const k = acikAnahtar(kok);
  if (!k) return;
  const dir = path.join(kok, 'kayit-' + k);
  fs.mkdirSync(dir, { recursive: true });
  const t0 = Date.now();
  const ad = `${t0}.webm`;
  const satir = (o) => { try { fs.appendFileSync(path.join(dir, 'kayit.jsonl'), JSON.stringify(o) + '\n'); } catch { /* yazılamadı */ } };
  try { await page.addInitScript(IMLEC); await page.evaluate(IMLEC).catch(() => {}); } catch { /* imleçsiz de kaydeder */ }

  // video: ffmpeg'e saniyede FPS kare; iki kare arası son kareyle doldurulur. Yalnız etkin kesitte ilerler (segBas: kesitin gerçek başı,
  // segV: videodaki yeri, ms); boş anda kare beklenir, son kare tutulur
  const ff = ffmpegYolu();
  if (ff && KODLAYICI === undefined) KODLAYICI = kodlayici(ff);
  let enc = null, sonKare = null, yazilan = 0, aktif = true, segBas = t0, segV = 0;
  if (ff && KODLAYICI) {
    enc = spawn(ff, ['-loglevel', 'error', '-f', 'image2pipe', '-avoid_negative_ts', 'make_zero', '-c:v', 'mjpeg', '-r', String(FPS), '-i', 'pipe:0',
      '-y', '-an', '-r', String(FPS), ...KODLAYICI, '-threads', '2', '-vf', `pad=${W}:${H}:0:0:gray,crop=${W}:${H}:0:0`, path.join(dir, ad)],
      { stdio: ['pipe', 'ignore', 'pipe'] });
    enc.stdin.on('error', () => {});
    let hata = '';
    enc.stderr.on('data', (d) => { hata = (hata + d).slice(-300); });
    enc.on('exit', (c) => { if (c) satir({ t: Date.now(), hata: 'ffmpeg ' + c + ': ' + hata.trim().slice(0, 200) }); });
  } else satir({ t: t0, hata: (ff ? 'ffmpeg VP8 / VP9 kodlayamıyor' : 'ffmpeg bulunamadı') + ': yalnız canlı yayın' });
  const doldur = (simdi) => {                    // videonun zamanı kesitin gerçek süresine yetişene kadar son kare yinelenir
    if (!enc || !sonKare || !aktif) return;
    const hedef = Math.floor((segV + simdi - segBas) * FPS / 1000);
    while (yazilan < hedef) { enc.stdin.write(sonKare); yazilan++; }
  };

  let canliSon = 0, yaziyor = false, bitti = false, cdp = null;
  const bak = (n) => {                          // etkin kesit başlar ya da biter (ilk 3 sn sayfanın açılışıdır)
    const ak = n - t0 < 3000 || etkinMi(kok, n);
    if (ak && !aktif) { aktif = true; segBas = n; segV = Math.round(yazilan * 1000 / FPS); }
    else if (!ak && aktif) { doldur(n); aktif = false; satir({ f: ad, s: [segBas, n, segV] }); }
    else doldur(n);
  };
  const kare = (buf) => {
    const n = Date.now();
    if (perdeVar(kok, n)) return;               // kanıt görselinin kutusu sayfada: bu kare alınmaz
    doldur(n);
    sonKare = buf;
    if (!yaziyor && n - canliSon >= CANLI_ARA) {
      canliSon = n; yaziyor = true;
      const f = path.join(dir, 'canli.jpg');
      fs.promises.writeFile(f + '.tmp', buf).then(() => fs.promises.rename(f + '.tmp', f)).catch(() => {}).finally(() => { yaziyor = false; });
    }
  };
  try {
    cdp = await page.context().newCDPSession(page);
    cdp.on('Page.screencastFrame', (f) => {
      cdp.send('Page.screencastFrameAck', { sessionId: f.sessionId }).catch(() => {});
      if (!bitti) kare(Buffer.from(f.data, 'base64'));
    });
    await cdp.send('Page.startScreencast', { format: 'jpeg', quality: 80, maxWidth: W, maxHeight: H, everyNthFrame: 1 });
  } catch (e) { satir({ t: t0, hata: String(e && e.message || e).slice(0, 200) }); if (enc) enc.stdin.end(); return; }
  satir({ t: t0, v: ad });
  let sayac = 0;
  const zaman = setInterval(() => { if (++sayac % 10 === 0 && acikAnahtar(kok) !== k) dur(); else bak(Date.now()); }, 100);
  const dur = async () => {
    if (bitti) return;
    bitti = true; clearInterval(zaman);
    if (cdp) cdp.send('Page.stopScreencast').catch(() => {});
    const n = Date.now();
    if (aktif) { doldur(n); satir({ f: ad, s: [segBas, n, segV] }); }
    if (enc) {
      await new Promise((ok) => { enc.on('exit', ok); enc.stdin.end(); setTimeout(ok, 30_000); });
    }
    satir({ t: Date.now(), son: ad });
  };
  page.on('close', () => { dur(); });
};
