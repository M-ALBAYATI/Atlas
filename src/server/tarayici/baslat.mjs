// Atlas tarayıcı konteynerinin başlatıcısı. Her rol (ATLAS_ROLLER; ör. doktor,hemsire) için test kullanıcısıyla giriş
// yapar ve o oturumla bir Playwright MCP açar (rol sırasına göre 8931, 8932 …). Şifreler yalnız bu süreçte durur:
// Playwright MCP'nin ortamına ve dosyalara geçmez. Durum /cikti/durum.json'a yazılır (sır içermez).
// Tek istisna (28.11.2026 kullanıcı kararı): test, onay için kullanıcı adı ve şifre isteyen formu doldurur. MCP sürecindeki sayfa betiği
// (kimlik.cjs) değeri süreçler arası kanaldan ister, alana yazar ve tutmaz; istek yalnız test işi yazarken gelir.
//   ATLAS_CORE, ATLAS_CM      ortamın Core ve CM adresleri (tarayıcı yalnız bunlara gider)
//   ATLAS_KURUM               kurum seçim ekranında tıklanacak ad (ör. "Mimoza")
//   ATLAS_ROLLER              roller, virgülle; her rol için ATLAS_KULLANICI_<ROL> ve ATLAS_SIFRE_<ROL>
//   ATLAS_HASTA               kılavuzun yazıldığı test hastasının numarası (birden çoksa virgülle); başka hastanın sayfası açılmaz
//   Konteyner dışında (Windows'ta yerel deneme; codemap_server.py başlatır): ATLAS_APP (Playwright MCP'nin kurulu olduğu klasör),
//   ATLAS_MCP_CLI (Playwright MCP'nin cli.js'i), ATLAS_CIKTI (çıktı), ATLAS_OTURUM (çerez dosyaları), ATLAS_HOST (127.0.0.1),
//   ATLAS_KANAL (chrome: kurulu Chrome)
// 8930 portunda kılavuz PDF servisi de çalışır (pdf.mjs); giriş yapılamasa da o ayakta kalır.
// Sunucuda iş başına yalnız gereken rol açılır (kullanıcı kararı, 16.11.2026): her rol ve PDF servisi kendi konteynerindedir
// (atlas-tarayici@<rol>, atlas-tarayici@pdf). Bunun için: ATLAS_PORT (ilk rolün MCP portu; yoksa 8931), ATLAS_PDF_PORT (0: PDF servisi yok),
// ATLAS_DURUM (durum dosyasının adı; yoksa durum.json). Yalnız rolü olan başlatıcı, rolün girişi olmazsa durumu yazıp çıkar.
import fs from 'node:fs';
import path from 'node:path';
import { spawn } from 'node:child_process';
import { fileURLToPath } from 'node:url';
import { giris } from './giris.mjs';
import { pdfSunucusu } from './pdf.mjs';
import cdn from './cdn.cjs';

const E = process.env;
const temiz = (u) => String(u || '').trim().replace(/\/+$/, '');
const core = temiz(E.ATLAS_CORE);
const cm = temiz(E.ATLAS_CM);
const girissiz = E.ATLAS_GIRISSIZ === '1';
const roller = girissiz ? ['deneme'] : String(E.ATLAS_ROLLER || '').split(',').map((s) => s.trim().toLowerCase()).filter((s) => /^[a-z0-9_]{1,30}$/.test(s));
const CIKTI = E.ATLAS_CIKTI || '/cikti';
const OTURUM = E.ATLAS_OTURUM || '/tmp/oturum';
const APP = E.ATLAS_APP || '/app/';
const ENGEL = fileURLToPath(new URL('./engel.cjs', import.meta.url));
const KAYIT = fileURLToPath(new URL('./kayit.cjs', import.meta.url));   // testin ekran kaydı ve canlı yayını (27.11.2026)
const KIMLIK = fileURLToPath(new URL('./kimlik.cjs', import.meta.url)); // onay isteyen formda kullanıcı adı ve şifre (28.11.2026)
const CDN = fileURLToPath(new URL('./cdn.cjs', import.meta.url));       // ekranın stilini aldığı açık CDN'ler: yalnız stil, betik, yazı tipi (28.11.2026)
const DURUM = /^[a-z0-9_.-]+\.json$/.test(E.ATLAS_DURUM || '') ? E.ATLAS_DURUM : 'durum.json';
const PORT0 = Number(E.ATLAS_PORT) || 8931;
const PDF = E.ATLAS_PDF_PORT === undefined || E.ATLAS_PDF_PORT === '' ? 8930 : Number(E.ATLAS_PDF_PORT) || 0;
const yaz = (d) => { try { fs.writeFileSync(path.join(CIKTI, DURUM), JSON.stringify(d, null, 1)); } catch { /* çıktı klasörü yazılamıyor */ } };
const log = (m) => console.log(`${new Date().toISOString()} ${m}`);

if (!core || !cm) { log('ATLAS_CORE ve ATLAS_CM gerekli'); process.exit(2); }
const hasta = String(E.ATLAS_HASTA || '').split(',').map((s) => s.trim()).filter((s) => /^\d+$/.test(s));
try { fs.rmSync(path.join(CIKTI, DURUM), { force: true }); } catch { /* yok */ }
if (PDF) pdfSunucusu(PDF, log, E.ATLAS_HOST || '0.0.0.0');
fs.mkdirSync(OTURUM, { recursive: true, mode: 0o700 });
const origin = (u) => new URL(u).origin;
// ATLAS_IZINLI_EK: ekranın kendi içinde açtığı başka adresler (virgülle; ör. ICD-11 kodlama aracı, UAT'ta KLINIK.T_APP_CONFIG Icd11_Base_Url;
// 21.11.2026). Onlara da yalnız engel.cjs'in kuralıyla gidilir: dış gönderim ve test hastası dışı yazma kesilir
const ek = String(E.ATLAS_IZINLI_EK || '').split(',').map((s) => s.trim()).filter((s) => /^https:\/\/[a-z0-9.-]+(:\d+)?\/?$/i.test(s)).map(origin);
// açık CDN'ler (cdn.cjs): CM'in bazı ekranları Bootstrap'i ve yazı tipini oradan alır; kesilince ekran bozuk çiziliyordu (28.11.2026)
const izinli = [...new Set([origin(core), origin(cm), ...ek, ...cdn.CDN])].join(';');
const vekil = /^https?:\/\/[a-z0-9.-]+:\d+\/?$/i.test(E.ATLAS_VEKIL || '') ? ['--proxy-server', E.ATLAS_VEKIL, '--proxy-bypass', [core, cm, ...ek].map((u) => new URL(u).hostname).join(',')] : [];
// Playwright MCP'nin ortamı: yalnız gerekenler; kullanıcı adları ve şifreler geçmez
// salt okunur roller: kaydı bütün ortamı etkileyen uygulamada (CM Admin: tanım tabloları bütün UAT'yi etkiler) okuma adıyla başlamayan
// her yazma isteği kesilir ve test hastası izni de kapalıdır. ATLAS_ENGEL_YAZMA_<ROL> ile değiştirilebilir
const SALT_OKUNUR = { admin: '^(?!(get|search|preview|list|find|filter|check|count|export|load|read|query))' };
const cocukOrtami = (rol) => ({ PATH: E.PATH, HOME: E.HOME, SystemRoot: E.SystemRoot, windir: E.windir, SystemDrive: E.SystemDrive,
  ProgramFiles: E.ProgramFiles, 'ProgramFiles(x86)': E['ProgramFiles(x86)'], ProgramW6432: E.ProgramW6432, LOCALAPPDATA: E.LOCALAPPDATA, APPDATA: E.APPDATA,
  USERPROFILE: E.USERPROFILE, TEMP: E.TEMP, TMP: E.TMP, LANG: E.LANG || 'C.UTF-8', TZ: E.TZ || 'Europe/Istanbul',
  PLAYWRIGHT_BROWSERS_PATH: E.PLAYWRIGHT_BROWSERS_PATH, ATLAS_ENGEL: E.ATLAS_ENGEL || '', ATLAS_ENGEL_YAZMA: E[`ATLAS_ENGEL_YAZMA_${rol.toUpperCase()}`] || SALT_OKUNUR[rol] || E.ATLAS_ENGEL_YAZMA || '',
  ATLAS_ENGEL_GUNLUK: path.join(CIKTI, rol, 'engellenen.log'), ATLAS_HASTA: hasta.join(','), ATLAS_KAYDET: SALT_OKUNUR[rol] ? '0' : E.ATLAS_KAYDET || '' });

// roller aynı anda giriş yapar (sırayla 5 rol ~50 sn sürüyordu); durum.json hemen yazılır (PDF portu, her rol "bekliyor") ve her rol
// hazır olunca yeniden: iş yalnız kendi rolünü bekler (atlas_is.wait_roles). "bitti": bütün rollerin girişi bitti
const durum = { baslangic: new Date().toISOString(), core, cm, hasta, pdf: PDF || null, bitti: false,
  roller: Object.fromEntries(roller.map((r, i) => [r, { hazir: false, bekliyor: true, port: PORT0 + i }])) };
const cocuklar = [];
// şifresi ayrıca verilmemiş rol (ör. depo) ortak şifreyle girer: ATLAS_SIFRE, yoksa şifresi tanımlı ilk rolünki (konteyner yalnız bir rol
// açsa da ayar dosyasındaki bütün şifreler ortamdadır)
const ortakSifre = E.ATLAS_SIFRE || [...roller.map((r) => `ATLAS_SIFRE_${r.toUpperCase()}`), ...Object.keys(E).filter((k) => k.startsWith('ATLAS_SIFRE_')).sort()]
  .map((k) => E[k]).find(Boolean);
// kimlik.cjs'in istediği rolün kullanıcı adı ya da şifresi (rol verilmezse tarayıcının kendi rolü); şifresi ayrıca verilmemiş rol girişteki
// kuralla alır (aynı kullanıcıyla tanımlı rolün şifresi, yoksa ortak şifre)
const kimlik = (rol, istenen) => {
  const R = String(istenen || rol).toUpperCase();
  const ku = /^[A-Z0-9_]{1,30}$/.test(R) ? E[`ATLAS_KULLANICI_${R}`] : '';
  if (!ku) return {};
  const ayni = Object.keys(E).filter((k) => /^ATLAS_KULLANICI_/.test(k) && k !== `ATLAS_KULLANICI_${R}` && E[k] === ku).map((k) => E[k.replace('KULLANICI', 'SIFRE')]).find(Boolean);
  return { kullanici: ku, sifre: E[`ATLAS_SIFRE_${R}`] || ayni || ortakSifre || '' };
};
yaz(durum);
await Promise.all(roller.map(async (rol, i) => {
  const p = PORT0 + i;
  const R = rol.toUpperCase();
  const dosya = path.join(OTURUM, `${rol}.json`);
  try {
    // ATLAS_GIRISSIZ=1: giriş yapılmaz (kurulum denemesi: yalnız giriş sayfası görülür)
    // şifresi verilmemiş rol, aynı kullanıcıyla tanımlı başka rolün şifresini alır (yetkili = CM Admin'in kullanıcısı; 21.11.2026)
    const ayni = Object.keys(E).filter((k) => /^ATLAS_KULLANICI_/.test(k) && k !== `ATLAS_KULLANICI_${R}` && E[k] && E[k] === E[`ATLAS_KULLANICI_${R}`])
      .map((k) => E[k.replace('KULLANICI', 'SIFRE')]).find(Boolean);
    const { bitis } = girissiz ? { bitis: 0 } : await giris({ core, kullanici: E[`ATLAS_KULLANICI_${R}`], sifre: E[`ATLAS_SIFRE_${R}`] || ayni || ortakSifre, kurum: E[`ATLAS_KURUM_${R}`] || E.ATLAS_KURUM, dosya });
    fs.mkdirSync(path.join(CIKTI, rol), { recursive: true });
    // çalışma klasörü çıktı klasörüdür: adıyla alınan görüntü de oraya düşer (imajın geri kalanı salt okunur)
    const c = spawn(process.execPath, [E.ATLAS_MCP_CLI || path.join(APP, 'cli.js'), '--port', String(p), '--host', E.ATLAS_HOST || '0.0.0.0', '--allowed-hosts', '*', '--headless', '--browser', E.ATLAS_KANAL || 'chromium', '--no-sandbox',
      '--isolated', ...(girissiz ? [] : ['--storage-state', dosya]), '--allowed-origins', izinli, '--ignore-https-errors', '--image-responses', 'omit',
      '--output-dir', path.join(CIKTI, rol), '--viewport-size', '1600x900', '--timeout-action', '15000', '--timeout-navigation', '90000',
      ...vekil, '--init-page', ENGEL, KAYIT, KIMLIK, CDN], { env: cocukOrtami(rol), cwd: path.join(CIKTI, rol), stdio: ['inherit', 'inherit', 'inherit', 'ipc'] });
    c.on('message', (m) => {                                 // kimlik.cjs: yalnız istenen alan gider (kullanıcı adı ya da şifre)
      if (!m || typeof m.atlasKimlik !== 'string' || !/^(kullanici|sifre)$/.test(m.alan)) return;
      const k = kimlik(rol, m.rol);
      try { c.send({ atlasKimlik: m.atlasKimlik, [m.alan]: k[m.alan] || '' }); } catch { /* MCP kapandı */ }
      log(`${rol}: ${m.alan === 'sifre' ? 'şifre' : 'kullanıcı adı'} istendi (${String(m.rol || rol).slice(0, 30)})${k[m.alan] ? '' : ': tanımlı değil'}`);
    });
    c.on('exit', (k) => { log(`${rol}: Playwright MCP kapandı (${k})`); process.exit(1); });   // biri düşerse konteyner yeniden başlar
    cocuklar.push(c);
    // kullanıcı adı ve kurum raporun üst kutusu içindir (sır değil; şifre yazılmaz)
    durum.roller[rol] = { hazir: true, port: p, oturumBitis: bitis ? new Date(bitis).toISOString() : null,
      kullanici: String(E[`ATLAS_KULLANICI_${R}`] || '').toUpperCase().slice(0, 30), kurum: String(E[`ATLAS_KURUM_${R}`] || E.ATLAS_KURUM || '').split('>').pop().trim().slice(0, 60) };
    log(`${rol}: giriş yapıldı, Playwright MCP ${p} portunda`);
  } catch (e) {
    durum.roller[rol] = { hazir: false, port: p, hata: String(e.message).split('\n')[0].slice(0, 200) };
    log(`${rol}: giriş olmadı: ${durum.roller[rol].hata}`);
  }
  yaz(durum);
}));
durum.bitti = true;
yaz(durum);
if (!cocuklar.length && roller.length) log(PDF ? 'hiçbir rolde giriş yok: yalnız PDF servisi çalışıyor' : 'hiçbir rolde giriş yok: başlatıcı kapanıyor');
if (!cocuklar.length && !PDF) process.exit(0);
for (const s of ['SIGTERM', 'SIGINT']) process.on(s, () => { for (const c of cocuklar) c.kill('SIGTERM'); process.exit(0); });
