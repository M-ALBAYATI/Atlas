// Playwright MCP'nin her sekmede çalıştırdığı sayfa betiği (--init-page). Kılavuz görseli alınırken hiçbir şey dışarı gönderilmez
// ve yalnız test hastasına kaydedilir; bu betik onun güvenlik ağıdır (asıl kural Claude'un talimatındadır):
//  - dış sisteme giden istekler (e-imza, Medula, e-Nabız, e-Reçete, SMS, e-posta) GET dışındaysa her zaman kesilir,
//  - adı kaydetme / silme / onaylama / gönderme / ekleme / değiştirme / atama ile başlayan aksiyonlar (Save…, Delete…, Approve…, Send…,
//    Add…, Set…, Edit…, Assign… vb.; YAZMA ve YAZMA_SOZ) yalnız adresinde ya da
//    gövdesinde test hastasının numarası geçiyor ve başka hasta numarası geçmiyorsa geçer (Kaydet'te çıkan uyarı ve onaylar görsele
//    girsin diye; 15.11.2026 kullanıcı kararı); hasta numarası taşımayan ya da başka hastaya ait yazma kesilir. Test ve dokümantasyon
//    işinde başka hasta serbesttir (22.11.2026; hastaSerbest).
//    ATLAS_KAYDET=0 bu izni kapatır, bütün yazmalar yeniden kesilir.
// Ekranı açıp bakmak (GET ve okuma aksiyonları) serbesttir.
// Kesilen ve geçen yazma istekleri ATLAS_ENGEL_GUNLUK dosyasına yazılır. CommonJS'tir: init-page ESM olunca MCP sürecinde yüklenmez.
const fs = require('node:fs');
const path = require('node:path');

const DIS = 'medula|e-?nabiz|enabiz|e-?imza|eimza|esign|imzala|e-?recete|erecete|recetem|sms|e-?posta|sendmail|mail';
const YAZMA = '^(save|insert|update|delete|remove|approve|reject|cancel|send|create|confirm|sign|post|kaydet|sil|onayla|gonder|iptal)';
// Yazma fiilleri, sözcük olarak. Varsayılan kuralda aksiyon adının ilk sözcüğüne (AddDiagnosis, SetPlanHour, EditConsultation, AssignNurse:
// YAZMA'nın önekleri bunları kaçırıyordu; 20.11.2026) bakılır; tam adıyla OKUMA_AD'da duranlar hariç. Ad büyük harften ve ayraçtan
// sözcüklere bölünür: Address, Settings, Startup, Editor yazma sayılmaz.
const YAZMA_SOZ = /^(save|end|terminate|finalize|insert|update|delete|remove|approve|reject|cancel|send|create|confirm|sign|post|add|set|change|complete|finish|start|stop|apply|assign|move|copy|upload|import|lock|unlock|mark|toggle|edit|modify|write|put|patch|accept|discharge|admit|register|execute|submit|store|merge|restore|undo|reset|clear|kaydet|sil|onayla|gonder|iptal|ekle|guncelle|duzenle|kaldir|bitir|tamamla|baslat|durdur|ata|aktar)$/i;
const sozler = (ad) => ad.replace(/([a-z0-9])([A-Z])/g, '$1 $2').split(/[^A-Za-z0-9]+/).filter(Boolean);

const yol = (u) => { try { return decodeURIComponent(u.pathname + u.search); } catch { return u.pathname + u.search; } };

function disMi(yontem, adres, dis = DIS) {
  if (String(yontem).toUpperCase() === 'GET') return false;
  try { return new RegExp(dis, 'i').test(yol(new URL(adres))); } catch { return false; }
}

function yazmaMi(yontem, adres, yazma = YAZMA) {
  if (String(yontem).toUpperCase() === 'GET') return false;
  let u;
  try { u = new URL(adres); } catch { return false; }
  const son = u.pathname.split('/').filter(Boolean).pop() || '';
  if (new RegExp(yazma, 'i').test(son)) return true;
  // Fiil sözcüklerine yalnız varsayılan kuralda bakılır: ATLAS_ENGEL_YAZMA ile verilen kural olduğu gibi uygulanır (23.11.2026).
  return yazma === YAZMA && YAZMA_SOZ.test(sozler(son)[0] || '') && !OKUMA_AD.test(son);
}
// İlk sözcüğü yazma fiili olduğu halde kaynağında okuma olduğu doğrulanmış aksiyonlar, tam adıyla (23.11.2026). Kural genel yazılmaz
// ("son sözcüğü Search" gibi): SetDefaultSearch, AddFavoriteSearch gibi kaydeden adları da geçirirdi. Yeni ad yalnız kaynağı okunup eklenir.
//  - completeRecipeSearch (EhrController, EhrAPIController CompleteRecipeSearch): Önceki Reçeteler'in arama kutusu, prosedürü
//    GETIR_PRE_RECIPE_ARA.
const OKUMA_AD = /^completeRecipeSearch$/i;

function engelliMi(yontem, adres, dis = DIS, yazma = YAZMA) {
  return disMi(yontem, adres, dis) || yazmaMi(yontem, adres, yazma);
}

// Yazma isteği test hastasına mı: adreste ya da gövdede (form ya da JSON) en az bir hasta numarası var ve hepsi izinli.
const GOVDE_HASTA = /(?:patientId|hastaNo|patientNo|PatientNumber|P_HASTA_ID|HASTA_ID)["']?\s*[=:]\s*["']?(\d+)/gi;
function testHastasinaMi(adres, govde, izinli) {
  if (!izinli.length) return false;
  const nolar = hastaNolari(adres, govde);
  return nolar.length > 0 && nolar.every((n) => izinli.includes(n));
}
function hastaNolari(adres, govde) {
  let metin = String(govde || '');
  try { metin = yol(new URL(adres)) + '\n' + metin; } catch { /* adres çözülemedi */ }
  try { metin = metin + '\n' + decodeURIComponent(String(govde || '').replace(/\+/g, ' ')); } catch { /* gövde çözülemedi */ }
  return [...metin.matchAll(GOVDE_HASTA)].map((m) => m[1]);
}

// Kılavuz tek bir test hastası üzerinden yazılır (ATLAS_HASTA: hasta numaraları, virgülle). Adresinde başka bir hasta numarası
// taşıyan istek, yöntemi ne olursa olsun kesilir: başka hastanın sayfası açılmaz. Numara sorgu dizgesinde (HASTA_ID, P_HASTA_ID dahil)
// ya da yolda aranır. Yolda taşıyanlar E-Nabız'dadır (20.11.2026): /pages/patient/<no>, /pages/vaccine/<no>,
// /auto-login/vaccine-calendar/<no>, /auto-login/pages/patient-transfer/<no>, api/Vaccine/PatientCalendar/<no>.
const HASTA = /(?:patientId|hastaNo|patientNo|PatientNumber|HASTA_ID)=(\d+)/gi;
const YOL_HASTA = /\/(?:patient|patient-transfer|vaccine|vaccine-calendar|PatientCalendar)\/(\d+)(?=\/|$)/gi;
function baskaHasta(adres, izinli) {
  if (!izinli.length) return false;
  let u;
  try { u = new URL(adres); } catch { return false; }
  return [...u.search.matchAll(HASTA), ...u.pathname.matchAll(YOL_HASTA)].some((m) => !izinli.includes(m[1]));
}

// Test ve dokümantasyon işinde hasta serbesttir (22.11.2026 kullanıcı kararı: UAT hastaları gerçek değil). İş süresince rolün çıktı
// klasöründe `hasta-serbest-<MADDE>` dosyası durur (atlas_is.py yazar, iş bitince siler; 45 dakikadan eskisi sayılmaz): dosya varken başka
// hastanın sayfası açılır ve hasta numarası taşıyan yazma hangi hastaya olursa olsun geçer ('kaydet-hasta'). Dış sistem kesintisi ve hasta
// numarası taşımayan yazmanın kesilmesi sürer. Kılavuz işleri dosyayı yazmaz: onlarda tek test hastası kuralı eskisi gibidir.
// (16.11.2026'daki salt okunur hasta modu, `hasta_sec` ve `okuma-hasta-<MADDE>` dosyası 22.11.2026'da kaldırıldı.)
let serbestOnbellek = { an: 0, klasor: '', var: false };
function hastaSerbest(klasor, simdi = Date.now()) {
  if (!klasor) return false;
  if (serbestOnbellek.klasor === klasor && simdi - serbestOnbellek.an < 500) return serbestOnbellek.var;
  let v = false;
  try { v = fs.readdirSync(klasor).some((d) => /^hasta-serbest-/.test(d) && simdi - fs.statSync(path.join(klasor, d)).mtimeMs < 45 * 60_000); }
  catch { /* klasör yok */ }
  serbestOnbellek = { an: simdi, klasor, var: v };
  return v;
}

// Bir isteğin kararı: '' geçer, 'kaydet-test-hastasi' ve 'kaydet-hasta' geçer ve günlüğe yazılır, diğerleri kesilir.
// serbest: test ya da dokümantasyon işi sürüyor (hastaSerbest): başka hasta kesilmez.
function karar(yontem, adres, govde, hastalar, { dis = DIS, yazma = YAZMA, kaydet = true } = {}, serbest = false) {
  if (!serbest && baskaHasta(adres, hastalar)) return 'baska-hasta';
  if (disMi(yontem, adres, dis)) return 'dis-sistem';
  if (!yazmaMi(yontem, adres, yazma)) return '';
  if (serbest) return kaydet && hastaNolari(adres, govde).length ? (testHastasinaMi(adres, govde, hastalar) ? 'kaydet-test-hastasi' : 'kaydet-hasta') : 'yazma';
  if (hastalar.length && hastaNolari(adres, govde).some((n) => !hastalar.includes(n))) return 'baska-hasta-yazma';
  return kaydet && testHastasinaMi(adres, govde, hastalar) ? 'kaydet-test-hastasi' : 'yazma';
}

// CM testinde yetkili tarayıcısı da bu dosyayı alır (22.11.2026 kullanıcı kararı: Özellik Aç / Kapat gibi ayar beklentisi "ortak ayar" diye
// atlanmaz; test ayarı geçici değiştirir ve geri alır); hasta numarası taşımayan yazma geçer.
// MM ve CM Admin testinde yazma açıktır (16.11.2026 kullanıcı kararı: UAT'ta Kaydet / Ekle / Güncelle / Sil denenir). Test işi süresince
// rolün çıktı klasöründe `yazma-acik-<MADDE>` dosyası durur (atlas_is.py yazar ve iş bitince siler); dosya varken o rolün 'yazma' kararı
// geçer ('yazma-test-isi', günlüğe yazılır). Dış sistem kesintisi sürer. 45 dakikadan eski dosya sayılmaz (yarıda kalan iş).
// Dokümantasyon işi dosyayı yazmaz.
function testYazmaAcik(klasor, simdi = Date.now()) {
  if (!klasor) return false;
  try {
    return fs.readdirSync(klasor).some((d) => /^yazma-acik-/.test(d) && simdi - fs.statSync(path.join(klasor, d)).mtimeMs < 45 * 60_000);
  } catch { return false; }
}

exports.engelliMi = engelliMi;
exports.testYazmaAcik = testYazmaAcik;
exports.baskaHasta = baskaHasta;
exports.testHastasinaMi = testHastasinaMi;
exports.karar = karar;
exports.hastaSerbest = hastaSerbest;
// PDF açan sekme (onam, rapor yazdırma): test tarayıcısı Chrome'un PDF görüntüleyicisini açamaz (uzantı adresi izinli değil) ve sekme bütün
// tarayıcıyı dakikalarca kilitliyordu (15.11.2026, DEMO-8247). Sekme PDF gelince kapatılır; açan sayfanın konsoluna adresi yazılır
// (Claude browser_console_messages ile görür: "PDF açıldı"). Bağlam başına bir kez kurulur; açılan her sayfaya uygulanır.
// PDF'in kendisi rolün çıktı klasörüne `pdf-son.pdf` olarak yazılır (en çok 15 MB): Claude onu vekilin `pdf_al` aracıyla alır ve Read ile okur
// (çıktının içeriği de test edilir; 16.11.2026). Pencere içinde (iframe) açılan PDF de yazılır; onun sekmesi kapatılmaz.
function pdfYaz(res, gunluk) {
  if (!gunluk) return Promise.resolve(false);
  return res.body().then((b) => {
    if (b.length > 15 * 1024 * 1024 || b.subarray(0, 5).toString('latin1') !== '%PDF-') return false;
    fs.writeFileSync(path.join(path.dirname(gunluk), 'pdf-son.pdf'), b);
    return true;
  }).catch(() => false);
}

// Sekmenin kendisi PDF ise sekme kapatılır: PDF yazılınca hemen, yazılamazsa 3 saniye sonra; açan sayfanın (yoksa bağlamdaki başka bir sayfanın)
// konsoluna sonucu yazılır. Sekmenin PDF olduğu iki yoldan anlaşılır: yanıt ana çerçevededir, ya da (Chrome'un PDF görüntüleyicisi yanıtı kendi
// alt çerçevesinde verir) sekmenin belgesi PDF'tir / gövdesi tek bir PDF <embed>'idir. Sayfanın içine gömülü PDF'te sekme kapatılmaz.
const PDF_SEKMESI = () => document.contentType === 'application/pdf' || (!!document.body && document.body.children.length === 1 &&
  document.body.firstElementChild.tagName === 'EMBED' && /pdf/i.test(document.body.firstElementChild.type || ''));

function pdfKapat(p, gunluk) {
  let bitti = false, sayac = null;
  const soyle = (o, ok, adres, sekme) => o && o.evaluate(([u, s, k]) => console.info('ATLAS: PDF açıldı' + (s ? ' ve sekmesi kapatıldı' : '') +
    (k ? ' (içeriği pdf_al aracıyla alınıp Read ile okunur): ' : ' (içerik görüntülenemez): ') + u), [adres, sekme, ok]);
  const bitir = (ok, adres) => {
    if (bitti) return;
    bitti = true; clearTimeout(sayac);
    Promise.resolve(p.opener ? p.opener() : null).then((o) => soyle(o || p.context().pages().find((x) => x !== p), ok, adres, true))
      .catch(() => {}).then(() => p.close().catch(() => {}));
  };
  p.on('response', async (res) => {
    try {
      if (!/application\/pdf/i.test(res.headers()['content-type'] || '')) return;
      const ana = p.mainFrame(), uzanti = /^chrome-extension:/.test(res.url());
      const yazildi = pdfYaz(res, gunluk);
      const sekme = res.frame() === ana || (uzanti && await ana.evaluate(PDF_SEKMESI).catch(() => false));
      const adres = (uzanti ? ana.url() : res.url()).split('?')[0];
      if (gunluk && (sekme || !uzanti)) { try { fs.appendFileSync(gunluk, `${new Date().toISOString()} pdf-acildi GET ${adres}\n`); } catch { /* günlük yazılamadı */ } }
      if (sekme && !sayac) sayac = setTimeout(() => bitir(false, adres), 3000);
      const ok = await yazildi;
      if (ok && sekme) bitir(true, adres); else if (ok) soyle(p, true, adres, false).catch(() => {});
    } catch { /* yanıt okunamadı */ }
  });
}

exports.pdfKapat = pdfKapat;
exports.default = async ({ page }) => {
  const ctx = page.context();
  if (!ctx.__atlasPdf) { ctx.__atlasPdf = true; ctx.on('page', (p) => pdfKapat(p, process.env.ATLAS_ENGEL_GUNLUK)); }
  pdfKapat(page, process.env.ATLAS_ENGEL_GUNLUK);
  const ayar = { dis: process.env.ATLAS_ENGEL || DIS, yazma: process.env.ATLAS_ENGEL_YAZMA || YAZMA, kaydet: process.env.ATLAS_KAYDET !== '0' };
  const gunluk = process.env.ATLAS_ENGEL_GUNLUK;
  const hastalar = String(process.env.ATLAS_HASTA || '').split(',').map((s) => s.trim()).filter((s) => /^\d+$/.test(s));
  await page.route('**/*', async (route) => {
    const r = route.request();
    let govde = '';
    try { govde = r.postData() || ''; } catch { /* gövde okunamadı */ }
    let neden = karar(r.method(), r.url(), govde, hastalar, ayar, !!gunluk && hastaSerbest(path.dirname(gunluk)));
    if (!neden) return route.fallback();
    if (neden === 'yazma' && gunluk && testYazmaAcik(path.dirname(gunluk))) neden = 'yazma-test-isi';
    if (gunluk) { try { fs.appendFileSync(gunluk, `${new Date().toISOString()} ${neden} ${r.method()} ${r.url().split('?')[0]}\n`); } catch { /* günlük yazılamadı */ } }
    return neden === 'kaydet-test-hastasi' || neden === 'kaydet-hasta' || neden === 'yazma-test-isi' ? route.fallback() : route.abort('blockedbyclient');
  });
};
