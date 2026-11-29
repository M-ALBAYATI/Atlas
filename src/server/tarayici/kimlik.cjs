// Onay için kullanıcı adı ve şifre isteyen form (28.11.2026 kullanıcı kararı: test bu alanları doldurur, bilgi başlatıcının ortamından gelir).
// Playwright MCP'nin her sekmede çalıştırdığı üçüncü sayfa betiği (--init-page; engel.cjs ve kayit.cjs'ten sonra). Claude şifreyi ne yazar ne
// görür: alanı tıklar ve kimlik_gir aracını çağırır (gorsel_mcp.py); araç rolün çıktı klasörüne kimlik-iste dosyasını koyar
// ({id, alan: kullanici | sifre, rol}). Bu betik:
//  - yalnız test işi yazarken çalışır: klasörde taze bir yazma-acik-<KEY> dosyası yoksa isteğe bakmaz (dokümantasyon ve kılavuz işinde yoktur);
//  - odaktaki öğe bu sekmede bir giriş alanıysa isteği alır; şifre yalnız type=password alanına yazılır (görünür bir alana asla);
//  - değeri başlatıcıdan ister (baslat.mjs; süreçler arası kanal). Şifre başlatıcının ortamında durur: bu sürecin ortamına, dosyaya ve günlüğe
//    geçmez, yalnız yazılırken bellekten geçer;
//  - klavyeyle, bir kişinin yazdığı hızda yazar (videoda görünür; şifre alanı nokta gösterir);
//  - şifre yazılınca alanı ekran dökümünden gizler (aria-hidden): Playwright'ın dökümü giriş alanının değerini açık yazar, Claude onu okurdu;
//  - sonucu kimlik-sonuc dosyasına yazar ({id, ok} ya da {id, hata: odak | tanimsiz | yazilamadi}); değer hiçbir dosyaya yazılmaz.
// CommonJS'tir: init-page ESM olunca MCP sürecinde yüklenmez.
const fs = require('node:fs');
const path = require('node:path');

const ISTEK_SURE = 8000, YAZMA_SURE = 45 * 60_000;
const BEKLEYEN = new Map();
let SIRA = 0;
if (process.send) process.on('message', (m) => {
  const f = m && typeof m.atlasKimlik === 'string' && BEKLEYEN.get(m.atlasKimlik);
  if (f) { BEKLEYEN.delete(m.atlasKimlik); f(m); }
});

// başlatıcıdan rolün kullanıcı adı ya da şifresi; kanal yoksa (eski başlatıcı) ya da yanıt gelmezse null
function iste(alan, rol) {
  return new Promise((ok) => {
    if (!process.send) return ok(null);
    const id = `${process.pid}-${++SIRA}`;
    BEKLEYEN.set(id, ok);
    try { process.send({ atlasKimlik: id, alan, rol }); } catch { BEKLEYEN.delete(id); return ok(null); }
    setTimeout(() => { if (BEKLEYEN.delete(id)) ok(null); }, 3000);
  });
}

function yazmaAcik(kok, simdi = Date.now()) {
  try {
    return fs.readdirSync(kok).some((d) => /^yazma-acik-[A-Z][A-Z0-9]{1,14}-\d{1,7}$/.test(d) && simdi - fs.statSync(path.join(kok, d)).mtimeMs < YAZMA_SURE);
  } catch { return false; }
}

// odaktaki öğe (aynı kökenli iç çerçevelerin içine inilir): giriş alanı mı, türü ne
const ODAK = `(() => { let e = document.activeElement; try { while (e && e.tagName === 'IFRAME' && e.contentDocument) e = e.contentDocument.activeElement; } catch (x) {}
  return e && e.tagName === 'INPUT' && !e.disabled && !e.readOnly ? { var: true, tur: String(e.type || 'text').toLowerCase() } : { var: false }; })()`;
const GIZLE = `(() => { let e = document.activeElement; try { while (e && e.tagName === 'IFRAME' && e.contentDocument) e = e.contentDocument.activeElement; } catch (x) {}
  if (e && e.tagName === 'INPUT' && e.type === 'password') e.setAttribute('aria-hidden', 'true'); })()`;

exports.yazmaAcik = yazmaAcik;
exports.default = async ({ page }) => {
  const kok = process.cwd();
  const istek = path.join(kok, 'kimlik-iste');
  let mesgul = false;
  const sonuc = (o) => { try { fs.writeFileSync(path.join(kok, 'kimlik-sonuc'), JSON.stringify(o)); } catch { /* yazılamadı */ } };
  const bak = async () => {
    let o;
    try { if (Date.now() - fs.statSync(istek).mtimeMs > ISTEK_SURE) return; o = JSON.parse(fs.readFileSync(istek, 'utf8')); } catch { return; }
    if (!o || typeof o.id !== 'string' || !/^(kullanici|sifre)$/.test(o.alan) || !/^[a-z0-9_]{0,30}$/.test(String(o.rol || ''))) return;
    if (!yazmaAcik(kok)) return;
    const odak = await page.evaluate(ODAK).catch(() => null);
    if (!odak || !odak.var) return;                          // odak bu sekmede bir giriş alanında değil: istek başka sekmenindir
    try { fs.renameSync(istek, istek + '-' + process.pid); fs.rmSync(istek + '-' + process.pid, { force: true }); } catch { return; }   // başka sekme aldı
    if (o.alan === 'sifre' ? odak.tur !== 'password' : !/^(text|search|email|tel|)$/.test(odak.tur)) return sonuc({ id: o.id, hata: 'odak' });
    const k = await iste(o.alan, String(o.rol || ''));
    const deger = k && String((o.alan === 'sifre' ? k.sifre : k.kullanici) || '');
    if (!deger) return sonuc({ id: o.id, hata: 'tanimsiz' });
    try {
      await page.keyboard.type(deger, { delay: 70 });
      if (o.alan === 'sifre') await page.evaluate(GIZLE).catch(() => {});
      sonuc({ id: o.id, ok: true });
    } catch { sonuc({ id: o.id, hata: 'yazilamadi' }); }
  };
  const z = setInterval(() => {
    if (page.isClosed()) { clearInterval(z); return; }
    if (mesgul) return;
    mesgul = true;
    bak().catch(() => {}).finally(() => { mesgul = false; });
  }, 250);
  if (z.unref) z.unref();
  page.on('close', () => clearInterval(z));
};
