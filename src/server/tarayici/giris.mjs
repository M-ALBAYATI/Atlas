// Atlas tarayıcı konteyneri: test kullanıcısıyla Core'a giriş. Çerezler (Playwright storage state) bir dosyaya yazılır;
// Playwright MCP o dosyayla açılır, Claude şifreyi hiç görmez.
//  - Core önce yalnız UserId taşıyan bir ön token verir; birden çok kurumu olan kullanıcıya kurum seçim ekranı çıkar.
//    Kurum seçilince token FacilityId / OrganizationId taşır. Ön token oturum sayılmaz.
//  - `node giris.mjs --dene`: giriş yapmadan Core giriş sayfasını açar (tarayıcı, ağ ve alanlar yerinde mi), /cikti/giris-sayfasi.png yazar.
import fs from 'node:fs';
import { createRequire } from 'node:module';

const require = createRequire(process.env.ATLAS_APP || '/app/');      // playwright imajda /app/node_modules altındadır (yerelde ATLAS_APP)

export function jwtYuku(deger) {
  try {
    const yuk = decodeURIComponent(String(deger)).split('.')[1];
    return JSON.parse(Buffer.from(yuk.replace(/-/g, '+').replace(/_/g, '/'), 'base64').toString('utf8'));
  } catch { return null; }
}
const onToken = (p) => Boolean(p && p.UserId !== undefined && p.FacilityId === undefined && p.OrganizationId === undefined);

async function kurumSec(page, kurum) {
  const parca = String(kurum).split('>').map((s) => s.trim()).filter(Boolean);
  const ad = parca.at(-1);
  if (parca.length > 1) {
    await page.getByText(parca[0], { exact: false }).first().click({ timeout: 15_000 });
    await page.waitForTimeout(800);
  }
  const eslesen = page.getByText(ad, { exact: false });
  if (!(await eslesen.count())) throw new Error(`kurum seçim ekranında "${ad}" bulunamadı`);
  await eslesen.last().click({ timeout: 15_000 });     // sağdaki (kurumlar) sütunu
  await page.waitForTimeout(500);
  await page.locator('button.proceed-btn').or(page.getByRole('button', { name: /^\s*İLER[İI]/ })).first().click({ timeout: 15_000 });
}

const tarayici = () => require('playwright').chromium.launch({ channel: process.env.ATLAS_KANAL || 'chromium', headless: true, args: ['--no-sandbox'] });

// → { bitis: tokenın bittiği an (ms) }; hata mesajında kullanıcı adı ve şifre yer almaz
export async function giris({ core, kullanici, sifre, kurum, dosya, sure = 90_000 }) {
  if (!kullanici || !sifre) throw new Error('kullanıcı adı ya da şifre tanımlı değil');
  const browser = await tarayici();
  try {
    const context = await browser.newContext({ ignoreHTTPSErrors: true });
    const page = await context.newPage();
    await page.goto(`${core}/#/login`, { waitUntil: 'networkidle', timeout: 90_000 });
    await page.locator('input[formcontrolname="userName"]').fill(kullanici, { timeout: 30_000 });
    await page.locator('input[formcontrolname="password"]').fill(sifre);
    await page.getByRole('button', { name: 'Giriş Yap' }).click();
    const token = async () => jwtYuku((await context.cookies()).find((c) => c.name === 'access_token' && c.value)?.value);
    const secim = page.locator('button.proceed-btn').or(page.getByText('Bağlı Kurum Seçiniz', { exact: false }));
    const bitis = Date.now() + sure;
    let secildi = false;
    let p;
    for (;;) {
      p = await token();
      if (p && !onToken(p)) break;
      if (p && !secildi && await secim.first().isVisible().catch(() => false)) {
        await page.waitForTimeout(2000);               // Core kurumu çoğu kullanıcıda kendisi seçer
        p = await token();
        if (p && !onToken(p)) break;
        if (!kurum) throw new Error('kurum seçimi isteniyor: ATLAS_KURUM tanımlı değil');
        await kurumSec(page, kurum).catch(() => {});
        secildi = true;
      }
      if (Date.now() > bitis) {
        if (p) throw new Error(secildi ? 'kurum seçildi ama oturum tamamlanmadı' : 'oturum kurumsuz kaldı');
        const uyari = await page.locator('.toast-message, .alert, .error, mat-error').first().textContent({ timeout: 1000 }).catch(() => '');
        throw new Error(`${Math.round(sure / 1000)} saniyede oturum açılmadı${uyari ? ` (${uyari.trim().slice(0, 120)})` : ''}`);
      }
      await page.waitForTimeout(1000);
    }
    await page.waitForTimeout(3000);                   // kurum sonrası ek çerezler otursun
    await context.storageState({ path: dosya });
    fs.chmodSync(dosya, 0o600);
    return { bitis: p.exp ? p.exp * 1000 : 0 };
  } finally { await browser.close(); }
}

async function dene(core) {
  const browser = await tarayici();
  try {
    const page = await (await browser.newContext({ ignoreHTTPSErrors: true, viewport: { width: 1600, height: 900 } })).newPage();
    const r = await page.goto(`${core}/#/login`, { waitUntil: 'networkidle', timeout: 90_000 });
    const alan = async (s) => page.locator(s).first().isVisible().catch(() => false);
    const sonuc = { http: r?.status(), baslik: await page.title(), kullaniciAlani: await alan('input[formcontrolname="userName"]'),
      sifreAlani: await alan('input[formcontrolname="password"]'), girisDugmesi: await page.getByRole('button', { name: 'Giriş Yap' }).isVisible().catch(() => false) };
    await page.screenshot({ path: '/cikti/giris-sayfasi.png' }).catch((e) => { sonuc.goruntu = e.message.slice(0, 80); });
    console.log(JSON.stringify(sonuc));
  } finally { await browser.close(); }
}

if (process.argv[2] === '--dene') {
  const core = String(process.env.ATLAS_CORE || '').replace(/\/+$/, '');
  if (!core) { console.error('ATLAS_CORE tanımlı değil'); process.exit(2); }
  dene(core).catch((e) => { console.error('deneme olmadı: ' + String(e.message).split('\n')[0].slice(0, 200)); process.exit(1); });
}
