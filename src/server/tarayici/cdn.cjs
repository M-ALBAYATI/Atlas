// Atlas test tarayıcısının açık CDN izni (28.11.2026). CM'in bazı ekranları (hemşirenin girişimsel formları, yoğun bakım skorları; 28 view)
// stilini, betiğini ve yazı tipini açık CDN'den alır (ör. Bootstrap 5: cdn.jsdelivr.net). Tarayıcı yalnız Core ve CM adreslerine gittiği
// için bunlar kesiliyor, ekran analistin tarayıcısındakinden farklı çiziliyordu: DEMO-7419'da formun "Teslim" bölümü tek satıra sıkıştı ve
// test bunu hata diye yazdı. CDN listesi başlatıcıda izinli adreslere eklenir (baslat.mjs); bu betik o adreslere yalnız sayfanın kendi
// istediği stil, betik, yazı tipi ve resmin GET ile alınmasını geçirir: CDN adresi sayfa olarak açılmaz, oraya veri gönderilmez.
// Liste CM kaynağındaki adreslerdir (Views altında "https://" ile aranır); yeni bir CDN görülürse buraya eklenir.
const CDN = ['https://cdn.jsdelivr.net', 'https://cdnjs.cloudflare.com', 'https://fonts.googleapis.com', 'https://fonts.gstatic.com', 'https://ajax.googleapis.com',
  'https://cdn.datatables.net', 'https://kit.fontawesome.com', 'https://ka-f.fontawesome.com', 'https://code.iconify.design'];
const TUR = ['stylesheet', 'script', 'font', 'image'];

const cdnMi = (u) => { try { return CDN.includes(new URL(String(u)).origin); } catch { return false; } };
const gecer = (yontem, tur) => yontem === 'GET' && TUR.includes(tur);

exports.CDN = CDN;
exports.cdnMi = cdnMi;
exports.gecer = gecer;
exports.default = async ({ page }) => {
  await page.route((u) => cdnMi(u), (route) => {
    const q = route.request();
    return gecer(q.method(), q.resourceType()) ? route.fallback() : route.abort('blockedbyclient');
  });
};
