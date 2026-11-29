// Test hastasını örnek veriyle doldurma betiklerinin ortak kısmı: doktor girişi, tek hasta kilidi, dış sistem engeli, alan envanteri.
import { createRequire } from 'node:module';
import { giris } from '/atlas/giris.mjs';

const require = createRequire('/app/');
const { karar, baskaHasta } = require('/atlas/engel.cjs');
const E = process.env;
const temiz = (u) => String(u || '').trim().replace(/\/+$/, '');
export const cm = temiz(E.ATLAS_CM);
export const hasta = String(E.ATLAS_HASTA || '').split(',')[0].trim();
export const kart = `${cm}/ehr/medicalcard?patientId=${hasta}`;
export const kesilen = [];
const DIS = /medula|e-?nabiz|enabiz|e-?imza|eimza|esign|imzala|e-?recete|erecete|recetem|sms|e-?posta|sendmail|mail/i;

export async function ac(rol = 'DOKTOR', oku = false) {   // oku: yalnız bakar; yazma istekleri ve dış adresler kesilir, onay soruları reddedilir
  if (!/^\d+$/.test(hasta)) throw new Error('ATLAS_HASTA tanımlı değil');
  const dosya = '/tmp/oturum.json';
  await giris({ core: temiz(E.ATLAS_CORE), kullanici: E[`ATLAS_KULLANICI_${rol}`], sifre: E[`ATLAS_SIFRE_${rol}`], kurum: E.ATLAS_KURUM, dosya });
  const browser = await require('playwright').chromium.launch({ channel: 'chromium', headless: true, args: ['--no-sandbox'] });
  const context = await browser.newContext({ storageState: dosya, ignoreHTTPSErrors: true, viewport: { width: 1600, height: 900 }, locale: 'tr-TR', timezoneId: 'Europe/Istanbul' });
  await context.route('**/*', (r) => {
    const q = r.request();
    let u;
    try { u = new URL(q.url()); } catch { return r.fallback(); }
    const baska = baskaHasta(q.url(), [hasta]);   // başka hastanın numarası sorguda ya da yolda (engel.cjs)
    if (oku) {
      const izinli = [cm, temiz(E.ATLAS_CORE)].map((x) => { try { return new URL(x).host; } catch { return ''; } });
      if (/^https?:$/.test(u.protocol) && !izinli.includes(u.host)) { kesilen.push(`dis-adres ${u.host}`); return r.abort('blockedbyclient'); }
      const neden = karar(q.method(), q.url(), q.postData() || '', [hasta], { kaydet: false });
      if (neden) { kesilen.push(`${neden} ${q.method()} ${u.pathname}`); return r.abort('blockedbyclient'); }
    }
    if (baska || (q.method() !== 'GET' && DIS.test(u.pathname + u.search))) { kesilen.push(`${baska ? 'baska-hasta' : 'dis'} ${q.method()} ${u.pathname}`); return r.abort('blockedbyclient'); }
    return r.fallback();
  });
  const dinle = (p) => p.on('dialog', (d) => { console.log('diyalog:', d.type(), d.message().replace(/\s+/g, ' ').slice(0, 160)); (oku && /^(confirm|prompt)$/.test(d.type()) ? d.dismiss() : d.accept()).catch(() => {}); });
  context.on('page', dinle);
  const page = await context.newPage();
  for (let i = 0; i < 2; i++) {                       // Core girişinden sonraki ilk açılış hata sayfası verebiliyor
    await page.goto(kart, { waitUntil: 'networkidle', timeout: 90_000 }).catch(() => {});
    if (await page.getByText('BAŞVURULAR').count()) break;
  }
  return { browser, context, page };
}

// görünen alan ve düğmelerin kısa listesi: tür ; name ; id ; yazı/değer ; etiket ; seçenekler
export const envanter = (page, kok = 'body') => page.evaluate((kok) => {
  const k = (s, n) => String(s || '').replace(/\s+/g, ' ').trim().slice(0, n);
  const gorunur = (e) => e.offsetParent !== null || e.getClientRects().length;
  return [...document.querySelector(kok).querySelectorAll('input,textarea,select,button,a.btn,[role=button]')].filter((e) => e.type !== 'hidden' && gorunur(e)).map((e) => {
    const et = (e.labels && e.labels[0] && e.labels[0].innerText) || (e.closest('.form-group,td,.row,li')?.querySelector('label,b,strong,.control-label,h4,h5')?.innerText) || '';
    const sec = e.tagName === 'SELECT' ? [...e.options].slice(0, 6).map((o) => k(o.text, 18)).join('|') : '';
    return [e.tagName.toLowerCase() + (e.type && e.tagName === 'INPUT' ? ':' + e.type : ''), e.name || '', e.id || '', k(e.tagName === 'TEXTAREA' ? e.value : (e.innerText || e.value || e.placeholder), 36), k(et, 36), sec].join(' ; ');
  });
}, kok);

export async function bitir(browser) {
  if (kesilen.length) console.log('kesilen istekler:', [...new Set(kesilen)].slice(0, 12).join(' | '));
  await browser.close();
}
