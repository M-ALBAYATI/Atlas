// Kılavuz taraması (Claude'suz): bir ekranı test kullanıcısıyla açar; görünen düğme, simge, sekme ve menüleri adı ve yeriyle toplar, temiz
// görüntüsünü alır, pencere açan düğmelere basıp açılan pencerede aynısını yapar. Muayene formunu öteki servislerle de açıp yalnız o serviste
// çıkanları ayırır. Çıktı: <çıktı klasörü>/tara.json ve görseller; kılavuza `codemap.py guide-tara` çevirir.
// Yalnız bakar: yazma istekleri ve dış adresler kesilir (ortak.mjs oku kipi), Kaydet / Gönder / Sil türü düğmelere basılmaz.
// Görselde kişi bilgisi kalmaz: kayıtlardaki adlar yer tutucuya çevrilir, kimlik alanları bulanıklaşır; gizlenemezse görüntü alınmaz.
import fs from 'node:fs';
import { ac, bitir, cm, hasta, kart } from './ortak.mjs';

const EKRAN = (process.argv.find((a) => a.startsWith('--ekran=')) || '').slice(8) || 'muayene';   // muayene | agenda | arama | kart (Tıbbi Hasta Kartı)
const KART = EKRAN === 'kart';
const YALNIZ = (process.argv.find((a) => a.startsWith('--yalniz=')) || '').slice(9);
if (YALNIZ && !/^[a-z0-9_]{1,40}$/.test(YALNIZ)) { console.log('geçersiz --yalniz'); process.exit(2); }   // isara: yalnız İş Ara adımı (çıktı ayrı klasöre)
const TEK = (process.argv.find((a) => a.startsWith('--servis=')) || '').slice(9);   // muayene: yalnız bu servis koduyla açılan form ve yalnız o serviste çıkan düğmeler (çıktı ayrı klasöre)
if (TEK && !/^[A-Za-z0-9]{1,3}$/.test(TEK)) { console.log('geçersiz servis'); process.exit(2); }
const DUGME = (process.argv.find((a) => a.startsWith('--dugme=')) || '').slice(8);   // deneme: ana formda yalnız adı bu düzenli ifadeye uyan düğmelere basılır
const ROL = ((process.argv.find((a) => a.startsWith('--rol=')) || '').slice(6) || 'DOKTOR').toUpperCase();   // DOKTOR | HEMSIRE (çıktı ayrı klasöre)
const ALT = process.env.ATLAS_TARA || '';   // sunucu işi çıktı klasörünü verir (/cikti altında); elle koşuda ad ekrandan ve rolden türetilir
if (ALT && !/^[a-z0-9_]+(\/[a-z0-9_]+){0,3}$/.test(ALT)) { console.log('geçersiz çıktı klasörü'); process.exit(2); }
const CIKTI = '/cikti/' + (ALT || 'tara' + (EKRAN === 'muayene' ? '' : '-' + EKRAN) + (ROL === 'DOKTOR' ? '' : '-' + ROL.slice(0, 2).toLowerCase()) + (YALNIZ ? '-' + (KART ? YALNIZ : 'ek') : '') + (TEK ? '-s' + TEK.toLowerCase() : '')); fs.mkdirSync(CIKTI, { recursive: true });
let UST = 0;   // ekrana ait olmayan ortak üst menünün yüksekliği: tam ekran görüntüsünden kesilir (tara.json'da ekranın `kes` değeri)
const ustKlip = () => (UST ? { clip: { x: 0, y: UST, width: 1600, height: form.viewportSize().height - UST } } : {});
const SERVIS = { 46: 'Çocuk Hastalıkları', 43: 'Kadın Hastalıkları ve Doğum', 35: 'Üroloji', 18: 'Tıbbi Onkoloji' };
const YASAK = /^kaydet|^gönder|^onayla|^sil$|^yazdır|^planla$|^imzala|e-?imza|^güncelle$|^hesapla$|oluştur$|^aktar|^temizle|sonlandır$|^taburcu et|^ekle$|hasta nakil|^aşılar$|online doktor|mikrofon|^×$|^x$/i;
const SIMGE_YASAK = /times|trash|remove|print|calendar|microphone|save|check|close/;   // yazısız simge: silme, yazdırma, takvim açılmaz
const FORMDA = /^(vazgeç|kapat|tamam|iptal|genişlet|daralt)$/i;   // formun kendisinde basılmaz: Vazgeç formu kapatır
const SN = +(process.argv.find((a) => a.startsWith('--sn=')) || '').slice(5) || 520;
const SON = Date.now() + SN * 1000;
setTimeout(() => { console.log('süre sınırı: betik durduruldu'); process.exit(0); }, (SN + 150) * 1000).unref();
const slug = (s) => String(s).replace(/İ/g, 'i').replace(/I/g, 'ı').toLowerCase().replace(/[çğıöşü]/g, (c) => ({ ç: 'c', ğ: 'g', ı: 'i', ö: 'o', ş: 's', ü: 'u' }[c])).replace(/[^a-z0-9]+/g, '_').replace(/^_|_$/g, '').slice(0, 40);
const bekle = (ms) => new Promise((r) => setTimeout(r, ms));

// sayfada çalışır: kök içindeki tıklanabilir öğeler (form sorularının yanıt düğmeleri hariç)
const TOPLA = (kok) => {
  const root = kok ? document.querySelector(kok) : document.body; if (!root) return [];
  const k = (s, n = 60) => String(s || '').replace(/\s+/g, ' ').trim().slice(0, n);
  const SEL = 'button,a.btn,.btn,input[type=button],input[type=submit],[onclick],[role=button],[role=tab],.nav-tabs a,.nav-pills a,[data-toggle=dropdown],[data-toggle=tab],[data-toggle=modal],a[href^="javascript"],.dropdown-menu a';
  const gor = (e) => { const r = e.getBoundingClientRect(); if (r.width < 6 || r.height < 6) return false; const c = getComputedStyle(e); return c.visibility !== 'hidden' && c.display !== 'none' && +c.opacity > .1 && (e.offsetParent !== null || c.position === 'fixed'); };
  const tek = (s) => { try { return document.querySelectorAll(s).length === 1; } catch { return false; } };
  const yol = (e) => {
    const p = []; let n = e;
    while (n && n !== document.body && p.length < 14) {
      if (n.id && tek('#' + CSS.escape(n.id))) { p.unshift('#' + CSS.escape(n.id)); return p.join('>'); }
      p.unshift(n.tagName.toLowerCase() + ':nth-of-type(' + ([...n.parentElement.children].filter((c) => c.tagName === n.tagName).indexOf(n) + 1) + ')'); n = n.parentElement;
    }
    return 'body>' + p.join('>');
  };
  // onclick taşımayan, kodla bağlanmış simgeler: imleci el olan en üst öğe (liste satırlarında yalnız yazısız simge)
  const imlec = [...root.querySelectorAll('i,span,a,img,div,li,svg')].filter((e) => {
    if (e.matches('select,input,textarea,option,label') || e.matches(SEL) || !gor(e)) return false;
    const r = e.getBoundingClientRect(); if (r.width > 420 || r.height > 70) return false;
    if (getComputedStyle(e).cursor !== 'pointer' || (e.parentElement && getComputedStyle(e.parentElement).cursor === 'pointer')) return false;
    const yazi = k(e.innerText, 80);
    return e.closest('tbody,.list-group,ul.typeahead,select') ? !yazi : yazi.length <= 40;
  });
  let els = [...new Set([...root.querySelectorAll(SEL), ...imlec])].filter(gor);
  els = els.filter((e) => !(e.tagName === 'LABEL' || (e.closest('label') && !e.matches('a.btn[href]')) || e.querySelector('input[type=radio],input[type=checkbox]') || /^(radio|checkbox)$/.test(e.type || '')));
  els = els.filter((e) => !e.closest('[data-atlas-yok]'));   // örnek satır dışındaki liste satırları (Hasta Arama Konsolu)
  const set = new Set(els), alan = (e) => { const r = e.getBoundingClientRect(); return r.width * r.height; };
  els = els.filter((e) => { for (let p = e.parentElement; p && p !== root; p = p.parentElement) if (set.has(p) && alan(p) <= alan(e) * 3) return false; return true; });
  return els.map((e) => {
    const r = e.getBoundingClientRect(), ic = e.matches('i,span') ? e : e.querySelector('i,span[class*="fa-"],span[class*="glyphicon"]');
    const simge = ic ? ((ic.className || '').toString().match(/(?:fa|glyphicon|icon|mdi)-[\w-]+/) || [''])[0] : '';
    const ipucu = k(e.title || e.getAttribute('data-original-title') || e.getAttribute('aria-label'));
    let sabit = ''; for (let p = e; p && p !== document.body; p = p.parentElement) if (getComputedStyle(p).position === 'fixed') { sabit = r.top > innerHeight * .6 ? 'Alt şerit' : 'Üst şerit'; break; }
    let et = e.closest('.form-group,tr'); if (et && et.getBoundingClientRect().height > 220) et = null;
    const gizli = !!e.closest('.atlas-bulanik') || !!e.querySelector('.atlas-bulanik');   // bulanık alanın yazısı ad olarak alınmaz
    return { ad: gizli ? '' : k(e.innerText || e.value) || ipucu, ipucu: gizli ? '' : ipucu, gizli, simge, tik: k(e.getAttribute('onclick') || (/^javascript/.test(e.getAttribute('href') || '') ? e.getAttribute('href') : ''), 90),
      dugme: e.matches('button,.btn,input,[role=button]'), sekme: e.matches('[data-toggle=tab],[role=tab]') || /^#tab_/.test(e.getAttribute('href') || ''), takvim: !!e.closest('.fc-view-container,.fc-view,.fc-body,.fc-event,.timeline'),
      gezinme: e.tagName === 'A' && !!e.getAttribute('href') && !/^(#|javascript)/i.test(e.getAttribute('href')) && !e.getAttribute('onclick') && !e.getAttribute('data-toggle') && !/fancybox|iframe/i.test(e.getAttribute('class') || ''), bolge: sabit || k(et && (et.querySelector('label,.control-label,legend,.panel-title,h4') || {}).innerText, 40), yol: yol(e), k: [Math.round(r.left), Math.round(r.top), Math.round(r.width), Math.round(r.height)] };
  }).filter((o) => o.ad || o.simge || o.gizli);
};
// sayfada çalışır: açık pencere ya da açılır menü var mı. Pencere sınıf adından değil, ekranın ortasını kaplayan yüksek katmanlı
// (fixed / absolute, z-index >= 900) öğeden bulunur; formun kendi sabit bölümleri yükleme sonrası data-atlas-taban ile işaretlenir.
const PENCERE = (isaretle) => {
  const gor = (e, w, h) => { const r = e.getBoundingClientRect(), c = getComputedStyle(e); return r.width > w && r.height > h && c.display !== 'none' && c.visibility !== 'hidden'; };
  document.querySelectorAll('[data-atlas-p]').forEach((e) => e.removeAttribute('data-atlas-p'));
  const kutu = (e) => { const r = e.getBoundingClientRect(); return [Math.max(0, Math.round(r.left)), Math.max(0, Math.round(r.top)), Math.round(Math.min(r.right, innerWidth) - Math.max(0, r.left)), Math.round(Math.min(r.bottom, innerHeight) - Math.max(0, r.top))]; };
  const katman = (p) => { const c = getComputedStyle(p); return (c.position === 'fixed' || c.position === 'absolute') && (+c.zIndex || 0) >= 900 && !p.hasAttribute('data-atlas-taban') && !p.matches('.dropdown-menu,.dropdown2-content,ul.ui-menu') && p.getBoundingClientRect().height > 110; };   // alçak sabit şerit (alt düğme çubuğu) pencere değildir: içinden yukarı açılan menü menü olarak alınır
  let kok = null;
  for (const [x, y] of [[.5, .5], [.5, .3], [.5, .7], [.3, .5], [.7, .5]]) {
    for (let p = document.elementFromPoint(innerWidth * x, innerHeight * y); p && p !== document.body && p !== document.documentElement; p = p.parentElement) if (katman(p)) kok = p;
    if (kok) break;
  }
  if (kok && isaretle) { kok.setAttribute('data-atlas-taban', '1'); return { tur: 'taban', sinif: String(kok.className).slice(0, 60) }; }
  if (kok) {
    const adaylar = [...kok.querySelectorAll('.modal-dialog,.fancybox-skin,.fancybox-content,.modal-content')].filter((e) => gor(e, 150, 80));
    const ic = adaylar[0] || kok; ic.setAttribute('data-atlas-p', '1');
    return { tur: 'pencere', kutu: kutu(ic), sinif: String(kok.className).slice(0, 60), baslik: String((kok.querySelector('.modal-title,.fancybox-title,.ui-dialog-title,.modal-header h4,.modal-header h3,.modal-titlefancy,h4,h3') || {}).innerText || '').replace(/\s+/g, ' ').trim().slice(0, 60), cerceve: !!kok.querySelector('iframe') };
  }
  const d = [...document.querySelectorAll('.dropdown-menu,.popover,ul.ui-menu,.dropdown2-content')].filter((e) => gor(e, 60, 20) && !e.closest('.datepicker,.bootstrap-datetimepicker-widget,.daterangepicker') && !/datepicker|datetimepicker/.test(e.className));
  if (d.length) { const e = d[d.length - 1], ust = e.parentElement; ust.setAttribute('data-atlas-p', '1'); return { tur: 'menu', kutu: kutu(e), baslik: '', ust: kutu(ust) }; }
  return null;
};
// sayfada çalışır: sayfa kendi içinde kayıyorsa (belge değil bir bölüm) tamamını göstermek için gereken ek yükseklik
const EKBOY = () => { let d = Math.max(0, document.documentElement.scrollHeight - innerHeight); for (const e of document.querySelectorAll('*')) { if (e.clientHeight > 200 && e.scrollHeight - e.clientHeight > d && /(auto|scroll)/.test(getComputedStyle(e).overflowY)) d = e.scrollHeight - e.clientHeight; }
  document.querySelectorAll('.mCSB_container').forEach((c) => { const b = c.parentElement; if (b && b.clientHeight > 200) d = Math.max(d, c.offsetHeight - b.clientHeight); c.style.top = '0px'; });
  return d; };

// sayfada çalışır: başka hastanın ya da kişinin bilgisi görsele ve öğe adlarına girmesin. Takvimdeki randevu satırlarının yazısı
// "Hasta Adı Soyadı" olur (saat kalır), ipuçları silinir, açılır kutular ve kimlik alanları bulanıklaşır (gorsel_mcp.py MASKE ile aynı kurallar).
const GIZLE = (p) => {
  const CLS = 'atlas-bulanik'; let n = 0;
  const BAS = /(ad[ıi]?\s*[- ]?\s*soyad|hasta\s*(ad|isim)|^\s*(ad[ıi]?|isim|hasta|patient|name)\s*$|soyad|(^|\s)t\.?\s?c\.?(\s|$)|kimlik|pasaport|do[ğg]um|telefon|\btel\b|gsm|\bcep\b|adres|e-?posta|e-?mail|anne|baba|yak[ıi]n[ıi]|(patient|full|sur|first|last|mother|father)\s*name|birth|phone|address|identity|passport|hekim|doktor)/i;
  const OZN = /(patient.?name|hasta.?ad|name.?surname|ad.?soyad|full.?name|tckn|tc.?no|tc.?kimlik|identity|citizen|passport|birth|dogum|telefon|gsm|address|adres|e.?mail|e.?posta|(?<!che)mother(?!-progress)|father|anne.?ad|baba.?ad)/i;
  const isle = (d) => {
    if (!d || !d.documentElement) return;
    if (!d.getElementById(CLS + '-stil')) { const s = d.createElement('style'); s.id = CLS + '-stil'; s.textContent = '.' + CLS + '{filter:blur(9px)!important}'; (d.head || d.documentElement).appendChild(s); }
    const w = d.defaultView, alan = w.innerWidth * w.innerHeight;
    const bul = (e) => { if (!e || e.nodeType !== 1 || e.classList.contains(CLS)) return; const r = e.getBoundingClientRect(); if (r.width * r.height > alan * 0.3) return; e.classList.add(CLS); n++; };
    for (const z of d.querySelectorAll('.zoomPlus,[data-identifycation],[data-oldmrn]')) for (const a of [...z.attributes]) if (/^data-(?!toggle|placement)/.test(a.name)) z.removeAttribute(a.name);
    for (const tr of d.querySelectorAll('#divAgendaSearchResultList tbody tr,#sample_344 tbody tr')) { if (tr.closest('[data-atlas-yer]')) continue; tr.removeAttribute('title'); tr.removeAttribute('data-original-title'); if (tr.cells.length > 2) { tr.cells[1].textContent = 'Hasta Adı Soyadı'; tr.cells[2].textContent = 'Açıklama'; n++; } }
    for (const ev of d.querySelectorAll('.fc-event,.fc-list-item,.fc-list-event,.timeline-body,[onclick*="RedirectToFormFromAgenda"]')) {
      for (const y of [ev, ...ev.querySelectorAll('[title],[data-original-title],[data-content]')]) { y.removeAttribute('title'); y.removeAttribute('data-original-title'); y.removeAttribute('data-content'); }
      const tw = d.createTreeWalker(ev, 4), L = []; while (tw.nextNode()) L.push(tw.currentNode);
      // test hastasının ve hastasız (kapalı saat) kaydın yazısı kalır, yalnız ad yer tutucu olur; başka hastanın kaydı tümüyle yer tutucudur
      const oc = ev.getAttribute('onclick') || '', tum = ev.textContent || '';
      if (/Kapalı saat\s*:/i.test(tum) || /RedirectToFormFromAgenda\(\s*''/.test(oc)) continue;
      if ((p.hasta && oc.includes("'" + p.hasta + "'")) || (p.ad && tum.includes(p.ad)) || ev.hasAttribute('data-atlas-benim')) {
        ev.setAttribute('data-atlas-benim', '1');
        if (ev.matches('.timeline-body')) { const b = [...ev.querySelectorAll('b,strong')].find((x) => (x.textContent || '').trim()); if (b && !/^\d+$/.test(b.textContent.trim())) b.textContent = 'Hasta Adı Soyadı'; }   // ilk kalın yazı addır; sonraki hasta numarasıdır
        if (p.ad) for (const x of L) if ((x.nodeValue || '').includes(p.ad)) x.nodeValue = x.nodeValue.split(p.ad).join('Hasta Adı Soyadı');
        n++; continue;
      }
      let yazildi = false;
      for (const x of L) {
        const t = x.nodeValue || ''; if (!t.trim() || (x.parentElement && x.parentElement.closest('.fc-time,.fc-list-item-time,.fc-list-event-time'))) continue;
        const saat = (t.match(/^\s*\d{1,2}[:.]\d{2}(\s*-\s*\d{1,2}[:.]\d{2})?/) || [''])[0];
        x.nodeValue = yazildi ? '' : (saat ? saat + ' ' : '') + 'Hasta Adı Soyadı'; yazildi = true; n++;
      }
    }
    for (const e of d.querySelectorAll('.select2-chosen,.select2-selection__rendered,.select2-search-choice,select,.ms-choice,.popover,.fc-more-popover,.username,.user-name,.dropdown-user .dropdown-toggle')) if (!e.closest('[data-atlas-acik]')) bul(e);
    for (const th of d.querySelectorAll('th,[role=columnheader]')) {
      const t = (th.textContent || '').trim(); if (!t || t.length > 40 || !(BAS.test(t) || (p.ek && new RegExp(p.ek, 'i').test(t)))) continue;
      const i = th.cellIndex; if (i == null || i < 0 || th.colSpan > 1) continue;   // birden çok sütunu kaplayan grup başlığı sütun değildir
      const tb = th.closest('table'); if (tb && !tb.hasAttribute('data-atlas-yer')) for (const tr of tb.rows) { const c = tr.cells[i]; if (c && c.tagName === 'TD') bul(c); }
    }
    for (const e of d.querySelectorAll('[id],[name],[class],[data-field]')) {
      if (/^(TH|LABEL|HTML|BODY|FORM)$/.test(e.tagName)) continue;
      const a = [e.id, e.getAttribute('name'), typeof e.className === 'string' ? e.className : '', e.getAttribute('data-field')].join(' ');
      if (a.length > 3 && OZN.test(a)) bul(e);
    }
    const tw = d.createTreeWalker(d.body || d.documentElement, 4), L = []; while (tw.nextNode()) L.push(tw.currentNode);
    for (const x of L) { const p = x.parentElement; if (p && !/^(SCRIPT|STYLE|TH|OPTION|TITLE)$/.test(p.tagName) && /(^|\D)[1-9]\d{10}(\D|$)/.test(x.nodeValue || '')) bul(p); }
    for (const x of L) { const v = x.nodeValue || '', p = x.parentElement; if (p && !/^(SCRIPT|STYLE|OPTION|TITLE)$/.test(p.tagName) && v.length < 70 && /^\s*((Prof|Doç|Doc|Uzm|Op|Yrd)\.\s*)*Dr\.\s+\p{Lu}/u.test(v) && !/Hekim Adı Soyadı/.test(v) && !/^\s*Dr\.\s+Sor\s*$/.test(v)) { x.nodeValue = (v.match(/^\s*/) || [''])[0] + 'Dr. Hekim Adı Soyadı'; n++; } }   // unvanla başlayan hekim adı
    for (const x of L) { const v = x.nodeValue || '', m = v.match(/^(\s*\()([^()]+?)(\s+tarafından\s[^()]*doğrulanmıştır\).*)$/); if (m && !/Hekim Adı Soyadı/.test(m[2])) { x.nodeValue = m[1] + 'Hekim Adı Soyadı' + m[3]; n++; } }   // kural önerisini doğrulayanın adı
    for (const x of L) { const v = x.nodeValue || '', m = v.match(/^(.*Son güncelleyen\s*:\s*)(\D+?)(\s*\d.*)?$/); if (m && !/(Hekim|Hemşire) Adı Soyadı/.test(m[2])) { x.nodeValue = m[1] + 'Hekim Adı Soyadı' + (m[3] || ''); n++; } }   // kaydı son güncelleyenin adı
    for (const f of d.querySelectorAll('iframe,frame')) { try { isle(f.contentDocument); } catch { /* başka kaynak */ } }
  };
  isle(document);
  return n;
};
// sayfada çalışır (Hasta Arama Konsolu): listede kişi bilgisi kalmaz. Her satırda hasta numarası, ad ve yaş, anne adı, hekim ve hemşire yer tutucu
// olur, simgenin ipucundaki ad silinir. Test hastasının satırı başa alınır ve örnek satır olur (yaşı kalır); öteki satırların öğeleri toplanmaz
// (data-atlas-yok). Uzun liste 14 satıra indirilir: durum rengi, VIP, EX, uyarı simgesi taşıyan satırlardan birer örnek kalır. Yinelenebilir.
const ARAMA_GIZLE = (h) => {
  for (const e of document.querySelectorAll('.drpLocation')) e.setAttribute('data-atlas-acik', '1');   // konum kutusu kişi bilgisi değildir
  for (const a of document.querySelectorAll('#NurseNewPopup .lnkNurse')) a.textContent = 'Hemşire Adı Soyadı';
  const tb = document.querySelector('#sample_344'); if (!tb || !tb.tBodies[0]) return 0;
  tb.setAttribute('data-atlas-yer', '1');
  const govde = tb.tBodies[0];
  let tr = [...govde.rows].filter((r) => r.cells.length > 9);
  const benim = tr.find((r) => r.hasAttribute('data-atlas-benim') || (r.innerHTML || '').includes("openMedicalCard('" + h + "')"));
  if (benim) { benim.setAttribute('data-atlas-benim', '1'); if (govde.rows[0] !== benim) govde.insertBefore(benim, govde.rows[0]); }
  if (tr.length > 14) {
    const kalan = new Set(benim ? [benim] : []);
    for (const sec of ['.circle-green', '.circle-yellow', '.circle-red', '.ex', 'img[src*="star"]', 'img[src*="interaction"]', 'img[src*="izos.png"]', 'img[src*="allergy-active"]', 'img[src*="allergy-passive"]', 'img[src*="baby"]', 'img[src*="old_"]']) { const r = tr.find((x) => !kalan.has(x) && x.querySelector(sec)); if (r) kalan.add(r); }
    for (const r of tr) { if (kalan.size >= 14) break; kalan.add(r); }
    for (const r of tr) if (!kalan.has(r)) r.remove();
    tr = tr.filter((r) => kalan.has(r));
  }
  // hücrenin yazısı değişir, içindeki simge ve rozet kalır
  const yaz = (td, metin) => { let ilk = true; for (const x of [...td.childNodes]) { if (x.nodeType !== 3) continue; if (!String(x.nodeValue).trim()) continue; x.nodeValue = ilk ? ' ' + metin + ' ' : ''; ilk = false; } return !ilk; };
  let n = 0;
  for (const r of tr) {
    const c = r.cells, b = r === benim;
    for (const e of c[0].querySelectorAll('[title],[data-original-title],[data-toggle]')) { e.removeAttribute('data-original-title'); e.removeAttribute('title'); }
    yaz(c[4], '0000 0000');
    const ad = String(c[5].textContent || ''), yas = (ad.match(/\(\s*\d+Y[^)]*\)/) || [''])[0];
    yaz(c[5], 'Hasta Adı Soyadı ' + (b && yas ? yas.replace(/\s+/g, ' ') : '( Yaş )'));
    if (String(c[6].textContent || '').trim()) yaz(c[6], 'Anne Adı');
    const hk = String(c[7].textContent || '').replace(/\s+/g, ' ').trim(), i = hk.lastIndexOf('(');
    if ((i >= 0 ? hk.slice(0, i) : hk).trim()) yaz(c[7], 'Hekim Adı Soyadı' + (i > 0 ? ' ' + hk.slice(i).replace(/\s+\)/, ')') : ''));   // hekimi olmayan satırın hücresi olduğu gibi kalır
    if (String(c[8].textContent || '').trim()) yaz(c[8], 'Hemşire Adı Soyadı');
    if (b) { for (const j of [1, 2, 3, 4, 6, 7, 8]) c[j].removeAttribute('onclick'); r.removeAttribute('data-atlas-yok'); } else r.setAttribute('data-atlas-yok', '1');   // örnek satırda Tıbbi Hasta Kartı'nı açan hücre olarak yalnız ad hücresi kalır
    n++;
  }
  return n;
};
// sayfada çalışır (Hasta Arama Konsolu): düğme olmayan ama kılavuzda anlatılan öğeler (kaynak ve süzgeç seçimleri, örnek satırdaki simgeler, başlıklar)
const ARAMA_EK = () => {
  const out = [], k = (s, n = 60) => String(s || '').replace(/\s+/g, ' ').trim().slice(0, n);
  const ekle = (e, ad, tur) => { if (!e || !ad) return; const r = e.getBoundingClientRect(); if (r.width < 4 || r.height < 4) return; out.push({ ad, ipucu: '', simge: '', tik: '', dugme: false, ek: tur, bolge: '', yol: '', k: [Math.round(r.left), Math.round(r.top), Math.round(r.width), Math.round(r.height)] }); };
  for (const i of document.querySelectorAll('input[type=radio][name=searchSource],input[type=radio][name=searchFilter]')) ekle(i.closest('[class*=iradio]') || i.closest('label'), k(i.getAttribute('data-label')), 'secim');
  const b = document.querySelector('#sample_344 tr[data-atlas-benim]');
  if (b) {
    ekle(b.cells[0].querySelector('img'), 'Hasta simgesi', 'simge');
    ekle([...b.querySelectorAll('img')].find((i) => /izos/.test(i.getAttribute('src') || '') && !i.getAttribute('onclick')), 'İzolasyon', 'simge');
    ekle(b.querySelector('.circle-green,.circle-yellow,.circle-red'), 'Durum rengi', 'simge');
    ekle(b.querySelector('img[src*="star"]'), 'VIP', 'simge'); ekle(b.querySelector('.ex'), 'EX', 'simge');
  }
  ekle(document.querySelector('#sample_344 thead tr'), 'Sütun başlıkları', 'baslik');
  ekle(document.querySelector('.color_list ul'), 'Renk açıklamaları', 'aciklama');
  ekle(document.querySelector('#sample_344_info'), 'Kayıt sayısı', 'aciklama');
  return out;
};
// sayfada çalışır (Tıbbi Hasta Kartı): düğme olmayan ama kılavuzda anlatılan öğeler (hasta başlığı, başvuru kartı, seçim düğmeleri, bölüm başlıkları)
const KART_EK = () => {
  const out = [], k = (s, n = 60) => String(s || '').replace(/\s+/g, ' ').trim().slice(0, n);
  const gor = (e) => { const r = e.getBoundingClientRect(); if (r.width < 4 || r.height < 4 || r.bottom < 0 || r.top > innerHeight) return false; const c = getComputedStyle(e); return c.visibility !== 'hidden' && c.display !== 'none'; };
  const ekle = (e, ad, tur) => { if (!e || !ad || !gor(e) || e.closest('[data-atlas-p]')) return; const r = e.getBoundingClientRect(); if (out.some((o) => o.ad === ad && Math.abs(o.k[1] - r.top) < 16 && Math.abs(o.k[0] - r.left) < 16)) return; out.push({ ad, ipucu: '', simge: '', tik: '', dugme: false, ek: tur, bolge: '', yol: '', k: [Math.round(r.left), Math.round(r.top), Math.round(r.width), Math.round(r.height)] }); };
  let bas = document.elementFromPoint(400, 22); while (bas && bas.parentElement && bas.getBoundingClientRect().height < 40) bas = bas.parentElement;
  if (bas && bas !== document.body && bas.getBoundingClientRect().height < 90) ekle(bas, 'Hasta bilgisi', 'baslik');
  ekle(document.querySelector('.card-item.complaints.selected') || document.querySelector('.card-item.complaints'), 'Başvuru', 'kayit');
  for (const i of document.querySelectorAll('input[type=radio]')) { const w = i.closest('[class*=iradio]') || i; const l = i.closest('label') || (i.id && document.querySelector('label[for="' + CSS.escape(i.id) + '"]')); ekle(w.closest('label') || w, k((l && l.innerText) || i.getAttribute('data-label') || i.value, 40), 'secim'); }
  for (const e of document.querySelectorAll('.caption-subject,.portlet-title .caption')) if (!e.closest('.modal')) ekle(e, k(e.innerText, 40), 'baslik');
  return out;
};
// sayfada çalışır (Tıbbi Hasta Kartı): yazının herhangi bir yerinde geçen "Dr. Ad Soyad" yer tutucu olur (renk açıklamasındaki "Dr. Sor" kalır)
const KART_AD = () => {
  let n = 0;
  const isle = (d) => {
    if (!d || !d.body) return;
    const w = d.createTreeWalker(d.body, NodeFilter.SHOW_TEXT); let x;
    const L = []; while ((x = w.nextNode())) L.push(x);
    // "İşlemi Yapan : Ad Soyad" gibi etiketli satırlar: etiketten sonraki ad (aynı ya da sonraki yazı düğümünde) yer tutucu olur
    const ETK = /((?:yapan|veren|uygulayan|kaydeden|ekleyen|giren|isteyen|onaylayan|hazırlayan|güncelleyen|hemşire|hemsire|personel)\s*:\s*)$/i;
    const ADV = /^\s*(\p{Lu}[\p{L}'.-]*(?:\s+\p{Lu}[\p{L}'.-]*){1,3})\s*$/u;
    const yer = (e) => (/uygula|işlem|İşlem|islem|veren|hemşire|hemsire|hazırla/i.test(e) ? 'Hemşire Adı Soyadı' : 'Hekim Adı Soyadı');
    for (let i = 0; i < L.length; i++) {
      const v = L[i].nodeValue || ''; if (!/:/.test(v)) continue;
      const m = v.match(/^(.*?(?:yapan|veren|uygulayan|kaydeden|ekleyen|giren|isteyen|onaylayan|hazırlayan|güncelleyen)\s*:\s*)(\p{Lu}[\p{L}'.-]*(?:\s+\p{Lu}[\p{L}'.-]*){1,3})\s*$/iu);
      if (m && !/Adı Soyadı/.test(m[2])) { L[i].nodeValue = m[1] + yer(m[1]); n++; continue; }
      const e = v.match(ETK); if (!e) continue;
      for (let j = i + 1; j < Math.min(L.length, i + 3); j++) { const t = L[j].nodeValue || ''; if (!t.trim()) continue; if (ADV.test(t) && !/Adı Soyadı/.test(t)) { L[j].nodeValue = t.replace(ADV.exec(t)[1], yer(v)); n++; } break; }
    }
    // telefon numarası (hekim seçiminde adın yanında yazar): yazıda ve giriş alanlarında "Telefon" olur
    const TEL = /(?:\+?90\s?|\b0)?\(?5\d{2}\)?[\s-]?\d{3}[\s-]?\d{2}[\s-]?\d{2}\b/g;
    for (x of L) { const v = x.nodeValue || ''; TEL.lastIndex = 0; if (TEL.test(v)) { x.nodeValue = v.replace(TEL, 'Telefon'); n++; } }
    for (const e of d.querySelectorAll('input[type=text],input:not([type]),textarea')) { TEL.lastIndex = 0; if (TEL.test(e.value || '')) { e.value = e.value.replace(TEL, 'Telefon'); n++; } }
    for (x of L) { const v = x.nodeValue || ''; if (!/Dr\.\s/.test(v)) continue; const y = v.replace(/((?:Prof|Doç|Doc|Uzm|Op|Yrd)\.\s*)*Dr\.\s+(?!Sor\b|Hekim Adı)\p{Lu}[\p{L}'.-]*(?:\s+\p{Lu}[\p{L}'.-]*){0,3}/gu, 'Dr. Hekim Adı Soyadı'); if (y !== v) { x.nodeValue = y; n++; } }
    for (const f of d.querySelectorAll('iframe')) { try { isle(f.contentDocument); } catch { /* başka kaynak */ } }
  };
  isle(document); return n;
};
const KART_SUTUN = 'veri kayna|yapan|veren|hemşire|hemsire|uygulayan|giren|kaydeden|ekleyen|isteyen|onaylayan|personel|kullanıcı|güncelleyen|hazırlayan';
const ADLAR = new Set();   // ekranda görülen hekim adları (başvuru kartından): yalnız yer tutucuyla değiştirmek için tutulur, hiçbir yere yazılmaz
// sayfada çalışır: düğme olmayan ama kılavuzda anlatılan öğeler (onay kutusu, yazı alanı, seçim kutusu; ana ekranda küçük takvim,
// ileri / geri, üst menü). Bunlara basılmaz (ek alanı doludur).
const EKOGE = (kok) => {
  const root = kok ? document.querySelector(kok) : document.body; if (!root) return [];
  const k = (s, n = 60) => String(s || '').replace(/\s+/g, ' ').trim().slice(0, n);
  const gor = (e) => { const r = e.getBoundingClientRect(); if (r.width < 6 || r.height < 6 || r.bottom < 0 || r.right < 0) return false; const c = getComputedStyle(e); return c.visibility !== 'hidden' && c.display !== 'none' && +c.opacity > .1; };
  const out = [];
  const ekle = (e, ad, tur) => { if (!e || !gor(e) || !ad || e.closest('[data-atlas-yok]')) return; if (!kok && e.closest('[data-atlas-p],.modal')) return; const r = e.getBoundingClientRect(); out.push({ ad, ipucu: '', simge: '', tik: '', dugme: false, ek: tur, bolge: '', yol: '', k: [Math.round(r.left), Math.round(r.top), Math.round(r.width), Math.round(r.height)] }); };
  const etiket = (e) => { const g = e.closest('.form-group,tr,.row'); return k(g && g.getBoundingClientRect().height < 160 && (g.querySelector('label,.control-label,th,b') || {}).innerText); };
  for (const i of root.querySelectorAll('input[type=checkbox]')) { const w = i.closest('[class*=icheckbox],label,.checker') || i; ekle(w, k(i.getAttribute('data-label') || (i.labels && i.labels[0] && i.labels[0].innerText) || w.innerText) || etiket(i), 'isaret'); }
  for (const i of root.querySelectorAll('input[type=text],input[type=search],input:not([type]),textarea')) { if (i.closest('.select2-container,.ms-parent,.datepicker')) continue; ekle(i, k(i.placeholder) || etiket(i), 'giris'); }
  for (const s of root.querySelectorAll('select,.select2-container,.ms-parent')) { if (s.tagName === 'SELECT' && !gor(s)) continue; ekle(s, etiket(s) || 'Seçim kutusu', 'secim'); }
  if (!kok) {
    ekle(document.querySelector('.datepicker-inline,.date-picker2 .datepicker,.date-picker2'), 'Küçük takvim', 'takvim');
    for (const e of document.querySelectorAll('[id*=prev i],[class*=prev i],[id*=next i],[class*=next i],[id*=back i],[id*=forward i]')) { const r = e.getBoundingClientRect(); if (r.width <= 70 && r.height <= 60 && !e.closest('.datepicker,.fc-view') && !out.some((o) => Math.abs(o.k[0] - r.left) < 8 && Math.abs(o.k[1] - r.top) < 8)) ekle(e, /prev|back/i.test((e.id || '') + ' ' + e.className) ? 'Önceki' : 'Sonraki', 'gezgin'); }
    ekle(document.querySelector('#closeSidebar'), 'Paneli gizle', 'gezgin');
    ekle(document.querySelector('.fc-event'), 'Kayıt satırı', 'kayit'); ekle(document.querySelector('.timeline-time'), 'Kayıt saati', 'kayit');
    for (const a of document.querySelectorAll('a,button,[onclick],li>i,li>span')) {
      if (a.querySelector('a,button,[onclick]')) continue; const r = a.getBoundingClientRect();
      if (r.top < 0 || r.bottom > 50 || r.width < 14 || r.width > 220 || r.height < 14 || out.some((o) => Math.abs(o.k[0] - r.left) < 12 && Math.abs(o.k[1] - r.top) < 20)) continue;
      const ic = a.matches('i') ? a : a.querySelector('i,[class*="fa-"],[class*="icon-"]'), bulanik = !!a.closest('.atlas-bulanik') || !!a.querySelector('.atlas-bulanik');
      ekle(a, bulanik ? 'Kullanıcı' : k(a.getAttribute('title') || a.getAttribute('data-original-title') || a.innerText, 40) || (ic ? 'Simge (' + (((ic.className || '') + '').match(/(?:fa|icon|glyphicon)-[\w-]+/) || [''])[0] + ')' : ''), 'ustmenu');
    }
  }
  return out;
};
// TOPLA'nın bulduklarına EKOGE'ninkileri ekler (aynı yerde duran ikinci kez yazılmaz)
const topla = async (h, kok) => {
  const og = await h.evaluate(TOPLA, kok).catch((e) => { console.log('  topla hatası: ' + String(e.message).split(String.fromCharCode(10))[0].slice(0, 160)); return []; });
  if (EKRAN === 'muayene') return og;
  const ek = await h.evaluate(EKOGE, kok).catch(() => []);
  if (EKRAN === 'arama' && !kok) ek.push(...(await h.evaluate(ARAMA_EK).catch(() => [])));
  if (KART && !kok) ek.push(...(await h.evaluate(KART_EK).catch(() => [])));
  for (const e of ek) if (!og.some((o) => Math.abs(o.k[0] - e.k[0]) < 10 && Math.abs(o.k[1] - e.k[1]) < 10 && (o.ad || o.gizli)) && !og.some((o) => o === e)) { const ust = og.findIndex((o) => o.gizli && o.k[0] >= e.k[0] - 4 && o.k[1] >= e.k[1] - 4 && o.k[0] + o.k[2] <= e.k[0] + e.k[2] + 4 && o.k[1] + o.k[3] <= e.k[1] + e.k[3] + 4); if (ust >= 0) og.splice(ust, 1); og.push(e); }
  return og;
};
let HASTA_AD = '';   // test hastasının ekrandaki adı: yalnız yer tutucuyla değiştirmek için tutulur, hiçbir yere yazılmaz
let KULLANICI = '';   // giriş yapan kullanıcının ekrandaki adı: yalnız yer tutucuyla değiştirmek için tutulur, hiçbir yere yazılmaz
const YER = 'Hekim Adı Soyadı';
// bir metinde kullanıcının adını (büyük / küçük harf ayırmadan) yer tutucuya çevirir; ad geçmiyorsa null
const adCevir = (s, ad, yer) => { const u = s.replace(/ /g, ' ').toLocaleUpperCase('tr'); let i = u.indexOf(ad); if (i < 0 || u.length !== s.length) return null; let o = '', b = 0; while (i >= 0) { o += s.slice(b, i) + yer; b = i + ad.length; i = u.indexOf(ad, b); } return o + s.slice(b); };
// sayfada ve aynı kaynaktaki çerçevelerinde görünen yazıda, giriş alanlarında ve ipuçlarında kullanıcının adını yer tutucuya çevirir
const AD_SIL = (a) => {
  const cevir = (s, ad, yer) => { const u = s.toLocaleUpperCase('tr'); if (u.length !== s.length) return null; const r = new RegExp(ad.split(/\s+/).map((w) => w.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')).join('[\\s\\u00a0]+'), 'g'); let o = '', b = 0, m, var_ = false; while ((m = r.exec(u))) { var_ = true; o += s.slice(b, m.index) + yer; b = m.index + m[0].length; } return var_ ? o + s.slice(b) : null; };   // ad kelimeleri arasındaki boşluk sayısı ekranda değişebilir
  let n = 0;
  const isle = (d) => {
    if (!d || !d.body) return;
    const w = d.createTreeWalker(d.body, NodeFilter.SHOW_TEXT); let x;
    while ((x = w.nextNode())) { const y = cevir(x.nodeValue || '', a.ad, a.yer); if (y != null) { x.nodeValue = y; n++; } }
    for (const e of d.querySelectorAll('input[type=text],input:not([type]),textarea')) { const y = cevir(e.value || '', a.ad, a.yer); if (y != null) { e.value = y; n++; } }
    for (const e of d.querySelectorAll('[title],[data-original-title]')) for (const k of ['title', 'data-original-title']) { const y = cevir(e.getAttribute(k) || '', a.ad, a.yer); if (y != null) e.setAttribute(k, y); }
    for (const f of d.querySelectorAll('iframe')) { try { isle(f.contentDocument); } catch { /* başka kaynak */ } }
  };
  isle(document); return n;
};
const YER_K = KART && ROL === 'HEMSIRE' ? 'Hemşire Adı Soyadı' : YER;   // kartta hemşire girişinin adı hemşire yer tutucusu olur
const adSil = (h) => (KULLANICI ? h.evaluate(AD_SIL, { ad: KULLANICI, yer: YER_K }).catch(() => 0) : 0);
const adsiz = (s) => (KULLANICI && typeof s === 'string' ? adCevir(s, KULLANICI, YER_K) ?? s : s);
// muayene formu yalnız test hastasını gösterir: orada yalnız kullanıcının adı çevrilir
const gizle = async (h) => {
  if (EKRAN === 'arama' && (await h.evaluate(ARAMA_GIZLE, hasta).catch(() => -1)) < 0) return -1;   // liste gizlenemediyse görüntü alınmaz
  const n = EKRAN === 'muayene' ? 0 : await h.evaluate(GIZLE, { hasta, ad: HASTA_AD, ek: KART ? KART_SUTUN : '' }).catch(() => -1);
  if (n >= 0) {
    await adSil(h);
    if ((EKRAN === 'arama' || KART) && HASTA_AD.length > 4) await h.evaluate(AD_SIL, { ad: HASTA_AD, yer: 'Hasta Adı Soyadı' }).catch(() => 0);   // açılan pencerelerin hasta başlığı
    if (KART) { await h.evaluate(KART_AD).catch(() => 0); for (const ad of ADLAR) await h.evaluate(AD_SIL, { ad, yer: YER }).catch(() => 0); }
  }
  return n;
};

const { browser, context, page } = await ac(ROL, true);
let form, ADRES, TABAN = null;
if (EKRAN !== 'muayene') {
  form = page; ADRES = new URL(KART ? kart : cm + (EKRAN === 'arama' ? '/Core/SearchInPatient' : '/Agenda/Index'));
} else {
  await page.getByText('Poliklinik', { exact: true }).first().click({ timeout: 10_000 });
  await bekle(4000);
  [form] = await Promise.all([context.waitForEvent('page', { timeout: 20_000 }), page.getByText(/^Muayene (?:Ekle|Güncelle)$/).first().click()]);
  await form.waitForLoadState('load', { timeout: 60_000 }).catch(() => {});
  await bekle(4000);
  ADRES = new URL(form.url()); TABAN = ADRES.searchParams.get('serviceId');
}
const sonuc = { tarih: new Date().toISOString(), ekranlar: [], gunluk: [] };
const not = (s) => { sonuc.gunluk.push(s); console.log(s); };
const yaz = () => { sonuc.ekranlar.forEach((e) => { if (UST && e.boyut[0] === 1600 && !['sekme', 'pencere', 'menu'].includes(e.tur)) e.kes = UST; e.ad = adsiz(e.ad); e.ogeler.forEach((o) => { if (EKRAN === 'arama') o.tik = (String(o.tik || '').match(/^[\w.$]+/) || [''])[0]; for (const k of ['ad', 'ipucu', 'tik']) o[k] = adsiz(o[k]); }); }); sonuc.gunluk = sonuc.gunluk.map(adsiz); fs.writeFileSync(`${CIKTI}/tara.json`, JSON.stringify(sonuc)); };
const anahtar = (o) => (o.ad || o.simge) + '|' + (o.tik.match(/^[\w.$]+/) || [''])[0] + (KART && /^#[\w-]+$/.test(o.yol || '') ? o.yol : '');   // kartta aynı adlı başka düğme (Yatış ve Takip Tedavi Planı'nın Liste'si) ayrı sayılır

async function yukle(servis) {
  const u = new URL(ADRES); if (servis) u.searchParams.set('serviceId', servis);
  await form.setViewportSize({ width: 1600, height: 900 });
  await form.goto(u.toString(), { waitUntil: 'load', timeout: 60_000 }).catch(() => {});
  await bekle(3500);
  if (EKRAN !== 'muayene') { await form.waitForLoadState('networkidle', { timeout: 15_000 }).catch(() => {}); await bekle(1500); }
  if (EKRAN === 'arama') await aramaKur();
  if (KART) await kartKur();
  for (let i = 0; i < 4; i++) { const b = await form.evaluate(PENCERE, true).catch(() => null); if (!b || b.tur !== 'taban') break; not('  taban katmanı: ' + b.sinif); }
}
// Hasta Arama Konsolu: listenin kaynağını (1 Tüm, 2 Yatan, 3 Taburcu), süzgecini (1 Tümü, 2 Benim, 3 Servisimin) ve arama metnini kurar, listeyi
// yeniden ister ve gelince kişi bilgisini gizler. Seçimi kaydeden istek kesilir (salt okunur): kullanıcının kayıtlı seçimi değişmez.
let ARAMA = { kaynak: 2, suzgec: 1, metin: '' };
async function listeBekle() {
  await form.waitForFunction(() => !!document.querySelector('#patientListContainer #sample_344'), null, { timeout: 30_000 }).catch(() => {});
  await bekle(1500); await form.waitForLoadState('networkidle', { timeout: 10_000 }).catch(() => {});
  if (HASTA_AD.length < 5) HASTA_AD = await form.evaluate((h) => { const r = [...document.querySelectorAll('#sample_344 tbody tr')].find((x) => (x.innerHTML || '').includes("openMedicalCard('" + h + "')")); const t = r && r.cells[5] ? String(r.cells[5].textContent || '') : ''; return /hasta adı soyadı/i.test(t) ? '' : t.split('(')[0].replace(/\s+/g, ' ').trim().toLocaleUpperCase('tr'); }, hasta).catch(() => '');
  return gizle(form);
}
async function aramaKur(a = ARAMA) {
  ARAMA = a;
  const oldu = await form.evaluate(([k, s, m]) => {
    const $ = window.$; if (!$ || !window.SearchClick || !document.querySelector('#txtSearchPatient')) return false;
    for (const [ad, d] of [['searchSource', k], ['searchFilter', s]]) for (const i of document.querySelectorAll('input[name=' + ad + ']')) { i.checked = i.value === String(d); $(i).iCheck('update'); }
    if (k === 3) { $('.drpLocation').hide(); $('#dateContainer').show(); $('#dateTitle').show(); } else { $('.drpLocation').show(); $('#dateContainer').hide(); $('#dateTitle').hide(); }
    document.querySelector('#txtSearchPatient').value = m;
    const c = document.querySelector('#patientListContainer'); if (c) c.innerHTML = '';
    window.SearchClick(); return true;
  }, [a.kaynak, a.suzgec, a.metin]).catch(() => false);
  if (!oldu) { not('  arama ekranı hazır değil: liste kurulamadı'); return -1; }
  return listeBekle();
}
// Tıbbi Hasta Kartı: açılışta seçili başvuru yüklenince, açık tutulan sekmeye (KSEKME) ve alt görünüme (KALT) yeniden basılır; hasta ve hekim adları okunur
let KSEKME = '', KALT = [], AKTIF = '';
async function kartKur() {
  await form.waitForFunction(() => !!document.querySelector('.card-item.complaints'), null, { timeout: 30_000 }).catch(() => {});
  await bekle(1500);
  if (HASTA_AD.length < 5) HASTA_AD = await form.evaluate(() => { let e = document.elementFromPoint(400, 22); while (e && e.parentElement && e.getBoundingClientRect().height < 40) e = e.parentElement; const m = String((e && e.innerText) || '').match(/^[\s\d]*?\d{4}[\s\d]*?\s(\D+?)\s*\(\s*\d+\s*Y/); return m ? m[1].replace(/\s+/g, ' ').trim().toLocaleUpperCase('tr') : ''; }).catch(() => '');
  for (const ad of await form.evaluate(() => [...document.querySelectorAll('.card-item-doctor')].map((e) => String(e.innerText || '').replace(/\s+/g, ' ').trim().replace(/^((prof|doç|doc|dr|uzm|op|yrd)\.?\s+)+/i, ''))).catch(() => [])) if (ad.length >= 5 && /\s/.test(ad)) ADLAR.add(ad.toLocaleUpperCase('tr'));
  // açılış görüntüsü iki rolde de Yatış sekmesindedir (hemşirenin açılış sekmesi Takip Tedavi Planı'dır): rollerin aynı ekranı aynı kimlikle eşleşir
  const sekme = KSEKME || (await form.evaluate(() => { const a = [...document.querySelectorAll('.nav-tabs a[href^="#tab_"]')].find((e) => String(e.innerText || '').replace(/\s+/g, ' ').trim() === 'Yatış' && e.getBoundingClientRect().width > 4); return a && !a.closest('li.active') ? 'Yatış' : ''; }).catch(() => ''));
  if (sekme) {
    const ok = await form.evaluate((ad) => { const a = [...document.querySelectorAll('.nav-tabs a[href^="#tab_"],[data-toggle=tab]')].find((e) => String(e.innerText || '').replace(/\s+/g, ' ').trim() === ad && e.getBoundingClientRect().width > 4); if (a) a.click(); return !!a; }, sekme).catch(() => false);
    if (!ok) not('  sekme bulunamadı: ' + sekme);
    await bekle(2500); await form.waitForLoadState('networkidle', { timeout: 15_000 }).catch(() => {}); await bekle(800);
    // sekmenin içeriği sonradan yüklenebilir (Yoğun Bakım): açık sekme bölmesinde yazı görünene kadar beklenir
    await form.waitForFunction(() => { const p = [...document.querySelectorAll('.tab-content > .tab-pane.active')].find((e) => e.getBoundingClientRect().height > 50); return !!p && String(p.innerText || '').trim().length > 80; }, null, { timeout: 25_000 }).catch(() => {}); await bekle(1500);
  }
  for (const a of KALT) {
    if (!(await tikla(form, a.yol, a.ad))) not('  alt görünüm açılamadı: ' + (a.ad || a.yol));
    await bekle(2000); await form.waitForLoadState('networkidle', { timeout: 15_000 }).catch(() => {}); await bekle(600);
  }
}
// Tıbbi Hasta Kartı: pencere açmayan, sekmenin içeriğini değiştiren düğmeler (İzlem türleri, liste / tablo görünümü): ekranın o hali görünüm olarak alınır
const KART_ALT = (o) => !!o && (/^(vital bulgular|kangazı izlem|ilaç izlem|laboratuvar izlem|düşme riski|değerlendirme|liste|tablo|grafik|tedavi planı|vital bulgular ve dolaşım|aldığı çıkardığı izlem|nörolojik izlem|cvvhdf izlem)$/.test(String(o.ad || o.ipucu || '').toLocaleLowerCase('tr')) || /ViewBtn|btnlistView|btnchartView|btnGraphView/i.test(o.yol || ''));
// tekrarlayan satır düğmeleri tek öğe olur (adet yazılır)
function grupla(ogeler) {
  const say = new Map(); ogeler.forEach((o) => say.set(anahtar(o), (say.get(anahtar(o)) || 0) + 1));
  const gorulen = new Set();
  return ogeler.filter((o) => { const a = anahtar(o); if (say.get(a) > 2) { if (gorulen.has(a)) return false; gorulen.add(a); o.adet = say.get(a); } return true; });
}
async function tamBoy(dosya) {
  let h = 900;
  for (let i = 0; i < 3; i++) { const ek = await form.evaluate(EKBOY); if (ek < 8) break; h = Math.min(5200, h + ek); await form.setViewportSize({ width: 1600, height: h }); await bekle(900); }
  await form.evaluate(() => { scrollTo(0, 0); window.dispatchEvent(new Event('resize')); document.querySelectorAll('.mCSB_container').forEach((c) => { c.style.top = '0px'; }); }); await bekle(700);
  if (EKRAN === 'muayene') { const d = ORNEKLER.form && Array.isArray(ORNEKLER.form.metin) ? ORNEKLER.form.metin.map(String) : FORM_METIN; const n = await form.evaluate(ORNEK, { kok: 'body', metin: d, saat: [], olay: false }).catch(() => 0); if (n) not(`  formda örnek değer yazılan alan: ${n}`); await bekle(300); }
  const gizlenen = await gizle(form);
  if (gizlenen < 0) { not('  kimlik gizlenemedi: görüntü alınmadı'); return { og: [], boyut: [1600, h] }; }
  const og = grupla(await topla(form, null));
  await form.screenshot({ path: `${CIKTI}/${dosya}`, ...ustKlip() });
  await form.setViewportSize({ width: 1600, height: 900 }); await bekle(500);
  return { og, boyut: [1600, h] };
}
async function kapat() {
  const ic = async () => { for (const f of form.frames()) { if (f === form.mainFrame()) continue; const fe = await f.frameElement().catch(() => null); if (fe && await fe.evaluate((e) => !!e.closest('[data-atlas-p]')).catch(() => false)) return f.locator('button,a.btn,.btn').filter({ hasText: /^\s*(Vazgeç|Kapat)\s*$/ }).first().click({ timeout: 1500 }); } return form.locator('[data-atlas-p]').locator('button,a.btn,.btn').filter({ hasText: /^\s*(Vazgeç|Kapat)\s*$/ }).first().click({ timeout: 1500 }); };
  for (const dene of [() => form.keyboard.press('Escape'), ic, () => form.locator('[data-atlas-p] .close,[data-atlas-p] [data-dismiss=modal],.fancybox-close,.fancybox-item.fancybox-close').first().click({ timeout: 1500 }), () => form.mouse.click(5, 300)]) {
    await dene().catch(() => {}); await bekle(600);
    if (!(await form.evaluate(PENCERE).catch(() => null))) return true;
  }
  return false;
}
const kodu = (servisAd) => (servisAd ? Object.keys(SERVIS).find((s) => SERVIS[s] === servisAd) : null);
// tıklar; üstü örtülü öğede doğrudan click olayına düşer
async function tikla(hedef, yol, ad) {
  const l = hedef.locator(yol).first();
  // yol sayfanın o anki yapısına göredir: yeniden yüklemeden sonra başka bir öğeyi gösterebilir. Adı tutmuyorsa basılmaz
  // (19.11.2026: "Özgeçmiş bilgilerini göster" yerine başka bir öğeye basıldı, bir silme isteği çıktı; engel kesti).
  if (ad) {
    const simdi = await l.evaluate((e) => String(e.innerText || e.value || e.title || e.getAttribute('data-original-title') || e.getAttribute('aria-label') || '').replace(/\s+/g, ' ').trim().slice(0, 60)).catch(() => null);
    if (simdi !== ad) {   // sayfa yeniden kurulunca yol başka öğeyi gösterebilir: aynı adı taşıyan tek görünür düğme varsa ona basılır
      const es = await hedef.locator('button,a,.btn,input[type=button],[onclick],[role=tab],li>span,li>i').filter({ hasText: ad }).all().catch(() => []);
      const uy = []; for (const e of es) if (await e.isVisible().catch(() => false) && (await e.evaluate((x) => String(x.innerText || x.value || '').replace(/\s+/g, ' ').trim().slice(0, 60)).catch(() => '')) === ad) uy.push(e);
      if (uy.length !== 1) { not(`  öğe yerinde değil, basılmadı: ${ad} (bulunan: ${simdi === null ? 'yok' : simdi.slice(0, 30)})`); return false; }
      try { await uy[0].click({ timeout: 3500 }); return true; } catch { try { await uy[0].evaluate((e) => e.click()); return true; } catch { return false; } }
    }
  }
  try { await l.click({ timeout: 3500 }); return true; } catch { /* örtülü ya da görünüm dışı */ }
  try { await l.evaluate((e) => e.click()); return true; } catch { return false; }
}
// açık pencerenin içerik çerçevesi (iframe) varsa onu verir
async function cerceve() {
  for (const f of form.frames()) {
    if (f === form.mainFrame()) continue;
    const fe = await f.frameElement().catch(() => null);
    if (fe && await fe.evaluate((e) => !!e.closest('[data-atlas-p]')).catch(() => false)) { const b = await fe.boundingBox(); if (b && b.width >= 200) return { f, b }; }
  }
  return null;
}
// açılan pencerenin boş giriş alanlarına örnek değer yazar (yalnız ekranda; olay tetiklenmez, hiçbir şey kaydedilmez)
// pencere adına göre (taramadaki pencere kimliğinin başı); çıktı klasöründeki ornek.json bunlara eklenir ya da üstüne yazar. Tanımı olmayan pencerede
// boş metin kutusuna GENEL yazılır
const ORNEKLER = {
  p_yeni_is_ekle: { metin: ['Bölüm toplantısı - B Blok 2. kat toplantı salonu.'], saat: ['14:00', '15:00'] },
  p_tani_ekle: { tikla: ['ICD-10'] },   // ICD-11 seçimi dış adresteki sayfayı ister; tarayıcı dış adresi keser
  p_atlas_ile_ilgili: { metin: ['Hafta görünümünde kaydın üzerine gelince açılan bilgi kutusunda randevu notu da görünürse işimiz kolaylaşır.'] },
};
const GENEL = { metin: ['Örnek açıklama metni.'] };
// muayene formunun boş not kutuları (sırayla: Muayene Notu, Tedavi Notu, Plan Notu; kalanlara sonuncusu). ornek.json "form" tanımı bunların yerine geçer
const FORM_METIN = ['Genel durum iyi, bilinç açık. Solunum sesleri doğal, batın rahat (örnek kayıt).', 'Bol sıvı alımı ve istirahat önerildi. Ağrı olursa parasetamol 500 mg (örnek kayıt).', 'Bir hafta sonra kontrol muayenesi (örnek kayıt).', 'Örnek açıklama metni.'];
try { Object.assign(ORNEKLER, JSON.parse(fs.readFileSync(`${CIKTI}/ornek.json`, 'utf8'))); } catch { /* dosya yok: yalnız yerleşik örnekler */ }
const ORNEK = (a) => {
  const kok = document.querySelector(a.kok) || document.body, gor = (e) => e.offsetWidth > 0 && e.offsetHeight > 0;
  let n = 0;
  [...kok.querySelectorAll('textarea')].filter((e) => gor(e) && !e.value && !e.disabled).forEach((e, i) => { e.value = a.metin[i] || a.metin[a.metin.length - 1]; n++; if (a.olay !== false) for (const o of ['input', 'keyup']) e.dispatchEvent(new Event(o, { bubbles: true })); });   // olay: karakter sayacı güncellensin (ana formda tetiklenmez: formun hesapları bozuluyor, Yakınma Başlangıç Zamanı "NaN" oluyor)
  [...kok.querySelectorAll('input')].filter((e) => gor(e) && /^\d{2}:\d{2}$/.test(e.value)).forEach((e, i) => { if ((a.saat || [])[i]) { e.value = a.saat[i]; n++; } });
  if ((a.giris || []).length) [...kok.querySelectorAll('input')].filter((e) => gor(e) && /^(text|number|tel|)$/.test(e.type || '') && !e.value && !e.disabled && !e.readOnly).forEach((e, i) => { if (a.giris[i]) { e.value = a.giris[i]; n++; } });   // ornek.json "giris": boş giriş kutuları sırayla (yalnız adı verilen pencerede)
  return n;
};
const ornek = async (h, id, kok) => { const o = Object.entries(ORNEKLER).find(([k]) => id.startsWith(k)); const d = o && Array.isArray(o[1].metin) ? o[1] : GENEL; return h.evaluate(ORNEK, { kok, metin: d.metin.map(String), saat: (d.saat || []).map(String), giris: (d.giris || []).map(String) }).catch(() => 0); };
const otur = async (h) => { await h.waitForLoadState('networkidle', { timeout: 7000 }).catch(() => {}); await bekle(900); };
// bir düğmeye basar; açılan pencere, menü ya da sekmeyi toplar ve görüntüsünü alır; menü seçeneklerine ve pencerelerdeki "Yeni …" düğmesine de basar
async function bas(o, servisAd) {
  for (const s of context.pages()) if (s !== page && s !== form) await Promise.race([s.close(), bekle(4000)]).catch(() => {});   // önceki düğmenin geç açılan sekmesi bu düğmeye yazılmasın
  const once = context.pages().length;
  if (!(await tikla(form, o.yol, o.ad))) { not(`  basılamadı: ${o.ad || o.simge}`); return; }
  if (EKRAN === 'muayene' && /özgeçmiş bilgilerini göster/i.test(o.ad)) {   // pencere değil: formun içinde bölüm açar. Açılırken giden bir yazma isteği kesildiği için çıkan uyarı kutusu kapatılır
    await bekle(3500); await otur(form);
    for (let i = 0; i < 3; i++) {
      const var_ = await form.evaluate(() => { const t = [...document.querySelectorAll('button,a,input[type=button]')].find((e) => e.offsetWidth > 0 && (e.textContent || e.value || '').trim() === 'Tamam'); if (t) t.click(); return !!t; }).catch(() => false);
      if (!var_) break; await bekle(800);
    }
    const s = await tamBoy('g_ozgecmis.png'), yeni = s.og.filter((x) => !tabanAnahtar.has(anahtar(x)));
    sonuc.ekranlar.push({ id: 'g_ozgecmis', ad: 'Muayene Formu · Özgeçmiş', acan: o.ad, tur: 'gorunum', dosya: 'g_ozgecmis.png', boyut: s.boyut, ogeler: yeni });
    o.acar = 'g_ozgecmis'; not(`  ${o.ad} → görünüm (${yeni.length} öğe, boy ${s.boyut[1]} px)`);
    await yukle(null); return;
  }
  if (KART && KART_ALT(o)) {   // sekmenin içeriğini değiştiren düğme: o hal görünüm olur, görünümde yeni çıkan düğmelere o hal açıkken basılır
    await bekle(2500); await otur(form);
    const ad = o.ad || o.ipucu || o.simge, gid = ('g_' + slug(KSEKME || AKTIF || 'kart') + '_' + slug(ad)).slice(0, 48), s = await tamBoy(gid + '.png');
    sonuc.ekranlar.push({ id: gid, ad: 'Tıbbi Hasta Kartı · ' + (KSEKME || AKTIF ? (KSEKME || AKTIF) + ' · ' : '') + ad, acan: ad, tur: 'gorunum', dosya: gid + '.png', boyut: s.boyut, ogeler: s.og });
    o.acar = gid; not(`  ${ad} → görünüm (${s.og.length} öğe, boy ${s.boyut[1]} px)`); yaz();
    const yeni = s.og.filter((x) => !GORULEN.has(anahtar(x))); yeni.forEach((x) => GORULEN.add(anahtar(x)));
    KALT.push({ yol: o.yol, ad: o.ad });
    for (const x of yeni) { if (Date.now() > SON || form.isClosed()) break; if (!basilir(x)) continue; await yukle(null); await bas(x, '').catch((e) => not('  hata: ' + String(e.message).slice(0, 80))); yaz(); }
    KALT.pop(); await yukle(null); return;
  }
  await bekle(1500); await otur(form);
  const id = 'p_' + slug(o.ad || o.simge) + (servisAd ? '_' + slug(servisAd).slice(0, 8) : '');
  const ek = await yakala(id, o, servisAd, once, null);
  if (!ek && EKRAN === 'agenda' && /^(ay|gün|liste görünümü|bekleyen|işlemde|tamamlandı)$/i.test(o.ad) && !form.isClosed()) {   // pencere açmayan görünüm düğmesi: ekranın o hali
    await otur(form);
    if ((await gizle(form)) >= 0) {
      const gid = 'g_' + slug(o.ad), og = grupla(await topla(form, null));
      await form.screenshot({ path: `${CIKTI}/${gid}.png`, ...ustKlip() });
      sonuc.ekranlar.push({ id: gid, ad: 'Ajanda · ' + o.ad, acan: o.ad, tur: 'gorunum', dosya: gid + '.png', boyut: [1600, 900], ogeler: og });
      o.acar = gid; not(`  ${o.ad} → görünüm (${og.length} öğe)`);
    }
    await yukle(null); return;
  }
  if (!ek) return;
  o.acar = id;
  if (ek.tur === 'sekme') return;
  const ikinci = ek.tur === 'menu' ? ek.ogeler.filter((x) => x.ad && x.yol && !YASAK.test(x.ad) && x.ad !== o.ad) : ek.ogeler.filter((x) => /^yeni /i.test(x.ad) && x.yol && !YASAK.test(x.ad)).slice(0, 1);
  for (const [i, x] of ikinci.entries()) {
    if (Date.now() > SON || form.isClosed()) break;
    if (i > 0) { await yukle(kodu(servisAd)); if (!(await tikla(form, o.yol))) break; await bekle(1200); await form.evaluate(PENCERE).catch(() => null); }
    const c = ek.tur === 'menu' ? null : await cerceve(), n = context.pages().length;
    if (!(await tikla(c ? c.f : form, x.yol, x.ad))) { not(`    basılamadı: ${x.ad}`); continue; }
    await bekle(1500); await otur(form);
    const alt = await yakala(`${id}_${slug(x.ad).slice(0, 24)}`, x, servisAd, n, ek);
    if (alt) x.acar = alt.id;
  }
  if (ikinci.length || !(await kapat())) await yukle(kodu(servisAd));
}
// şu an açık olanı (yeni sekme, pencere ya da menü) toplar; ust: içinden açıldığı pencere (aynısı duruyorsa yeni bir şey açılmamıştır)
// yükleme katmanı ve köşede açılan bildirim kutusu görüntüde kalmaz: gizlenir, bildirimin yazısı günlüğe düşer (kılavuzda açılış uyarısı olarak yazılır)
const KATMAN = '.blockUI,.blockOverlay,.blockMsg,.sk-loader-overlay';
const SUSTUR = (katman) => {
  const out = [];
  document.querySelectorAll(katman).forEach((e) => { e.style.display = 'none'; });
  const bilinen = '#toast-container>*,.toast,.jGrowl-notification,.gritter-item-wrapper,.noty_bar,.ui-pnotify,.alertify-notifier>*,[data-notify=container],.bootstrap-growl,.notifyjs-wrapper';
  const adaylar = new Set(document.querySelectorAll(bilinen));
  for (const e of document.querySelectorAll('body *')) {   // sınıfı bilinmeyen bildirim: üst köşede, sabit ya da mutlak konumlu, küçük, yüksek katmanlı kutu
    const s = getComputedStyle(e); if (s.position !== 'fixed' && s.position !== 'absolute') continue;
    const r = e.getBoundingClientRect(); if (r.width < 200 || r.width > 560 || r.height < 30 || r.height > 180 || r.top > 110 || r.left < innerWidth * 0.45) continue;
    if ((+s.zIndex || 0) < 1000 || e.closest('.modal-header,.fancybox-skin .modal-header') || e.querySelector('input,select,textarea')) continue;
    adaylar.add(e);
  }
  for (const e of adaylar) { if (!e.getClientRects().length) continue; const y = String(e.innerText || '').replace(/\s+/g, ' ').trim().slice(0, 160); if (y) out.push(y); e.style.visibility = 'hidden'; }
  return out;
};
const sustur = (h) => h.evaluate(SUSTUR, KATMAN).catch(() => []);
// kaydırmalı pencere: içindeki kaydırma kutuları ve çerçeve içerik boyuna uzatılır ki pencerenin alt kısmı (kayıt düğmeleri) görselde kalsın
async function uzat(c) {
  // çerçevenin kendi kaydırması: belge, gövde ve kaydırma eklentileri (mCustomScrollbar, slimScroll). uygula yokken yalnız gizli kalan boyu ölçer.
  // Pencerenin içindeki liste kutularına (tanı listesi, soru listesi) dokunulmaz: onlar ekranda da kaydırmalıdır.
  const KUTU = (uygula) => {
    let ic = 0;   // gövdesi üstten ve alttan sabitlenmiş pencerede belge büyümez: gizli kalan boy kutudan okunur
    for (const b of document.querySelectorAll('.mCustomScrollBox')) {   // mCustomScrollbar: taşma gizli, içerik üstten kaydırılır
      if (b.scrollHeight <= b.clientHeight + 40 || !/modal-body/.test(String(b.parentElement && b.parentElement.className))) continue;
      ic = Math.max(ic, b.scrollHeight - b.clientHeight);
      if (!uygula) continue;
      for (const e of [b.parentElement, b]) for (const [a, d] of [['height', 'auto'], ['max-height', 'none'], ['overflow', 'visible']]) e.style.setProperty(a, d, 'important');
      for (const k of b.children) { if (/mCSB_container/.test(String(k.className))) k.style.top = '0'; if (/mCSB_scrollTools/.test(String(k.className))) k.style.display = 'none'; }
    }
    for (const e of [document.body, ...document.querySelectorAll('.slimScrollDiv > *')]) {
      const s = getComputedStyle(e), u = e.parentElement, slim = e !== document.body;   // slimScroll: taşma gizli, kaydırma çubuğu eklentinin
      if (!((/auto|scroll/.test(s.overflowY) || slim) && e.scrollHeight > e.clientHeight + 40 && e.clientHeight > 150)) continue;
      ic = Math.max(ic, e.scrollHeight - e.clientHeight);
      if (!uygula) continue;
      e.style.height = e.scrollHeight + 'px'; e.style.maxHeight = 'none'; e.style.overflowY = 'visible';
      if (slim) { u.style.height = 'auto'; u.style.overflow = 'visible'; for (const k of u.children) if (/slimScroll(Bar|Rail)/.test(String(k.className))) k.style.display = 'none'; }
    }
    const d = document.scrollingElement || document.documentElement;
    return { ek: Math.round(Math.max(0, d.scrollHeight - innerHeight, ic)), boy: innerHeight };
  };
  const o = await c.f.evaluate(KUTU, false).catch(() => null);
  if (!o || o.ek < 40) return 0;
  if (o.ek > 700) { not(`    pencere uzatılmadı (gizli kalan ${o.ek} px: uzun liste)`); return 0; }
  let art = o.ek + 12;
  // pencere eklentisi ekran boyu değişince kendi boyunu yeniden kurar: çerçeveye kalan fark ondan sonra verilir
  const boyla = async (art) => {
    await form.setViewportSize({ width: 1600, height: 900 + art });
    await bekle(900);
    const ara = await c.f.evaluate(() => innerHeight).catch(() => o.boy), fark = Math.round(o.boy + art - ara);
    if (fark > 20) {
      await form.evaluate((fark) => {
        const p = document.querySelector('[data-atlas-p]'), f = p && p.querySelector('iframe'); if (!f) return;
        for (let e = f; e && e !== document.body; e = e.parentElement) { if (e.dataset.atlasBoy === undefined) e.dataset.atlasBoy = e.style.height + '|' + e.style.maxHeight; e.style.setProperty('height', (e.getBoundingClientRect().height + fark) + 'px', 'important'); e.style.setProperty('max-height', 'none', 'important'); if (e === p) break; }
      }, fark).catch(() => {});
      await bekle(700);
    }
  };
  const kutuBoy = () => form.evaluate(() => { const p = document.querySelector('[data-atlas-p]'); return p ? Math.round(p.getBoundingClientRect().height) : 0; }).catch(() => 0);
  const once = await kutuBoy();
  await boyla(art);
  const boy = await c.f.evaluate(() => innerHeight).catch(() => 0), sonra = await kutuBoy();
  if (boy < o.boy + art * 0.7 || sonra < once + art * 0.7) {   // çerçeve ya da pencere kutusu büyümedi: içerik açılmaz, pencere eski boyuna döner
    await form.evaluate(() => { for (const e of document.querySelectorAll('[data-atlas-boy]')) { const [h, m] = e.dataset.atlasBoy.split('|'); e.style.removeProperty('height'); e.style.removeProperty('max-height'); if (h) e.style.height = h; if (m) e.style.maxHeight = m; delete e.dataset.atlasBoy; } }).catch(() => {});
    await form.setViewportSize({ width: 1600, height: 900 }); await bekle(900);
    not(`    pencere uzatılamadı (çerçeve ${o.boy} → ${boy} px, kutu ${once} → ${sonra} px)`);
    return 0;
  }
  await c.f.evaluate(KUTU, true).catch(() => {});
  await bekle(600);
  // kutular açılınca belge çerçeveden uzun kalıyorsa (alt düğme şeridi aşağıda kalır) çerçeve o kadar daha uzatılır
  const tas = await c.f.evaluate(() => { const d = document.scrollingElement || document.documentElement; return Math.round(d.scrollHeight - innerHeight); }).catch(() => 0);
  if (tas > 20 && tas < 900) { art += tas + 8; await boyla(art); }
  // uzayan pencere ekranın altına taşıyorsa yukarı alınır (görsel ekranın altında kesilmesin)
  await form.evaluate(() => { const p = document.querySelector('[data-atlas-p]'); if (!p) return; const r = p.getBoundingClientRect(), t = Math.min(r.top, r.bottom - innerHeight + 8); if (t > 0) p.style.transform = 'translateY(' + (-Math.ceil(t)) + 'px)'; }).catch(() => {});
  await bekle(300);
  return art;
}
async function yakala(id, o, servisAd, once, ust) {
  const boy = 0;
  for (let i = 0; i < 18 && context.pages().length <= once && !(await form.evaluate(PENCERE).catch(() => null)); i++) await bekle(500);   // yeni sekme geç açılabilir (Randevu Ver 4-8 sn): pencere ya da sekme görünene kadar en çok 9 sn beklenir
  if (context.pages().length > once) {
    const yeni = context.pages()[context.pages().length - 1];
    await yeni.waitForLoadState('load', { timeout: 25_000 }).catch(() => {}); await bekle(2500);
    if (await yeni.evaluate(() => document.contentType === 'application/pdf' || !!document.querySelector('embed[type="application/pdf"]')).catch(() => false)) {   // basılı rapor: içindeki adlar gizlenemez
      await Promise.race([yeni.close(), bekle(4000)]).catch(() => {}); not(`  ${o.ad || o.simge} → yeni sekmede belge (PDF) açtı, görüntü alınmadı`); return null;
    }
    await yeni.waitForLoadState('networkidle', { timeout: 10_000 }).catch(() => {});
    if ((await gizle(yeni)) < 0) { await Promise.race([yeni.close(), bekle(4000)]).catch(() => {}); not(`  ${o.ad || o.simge} → yeni sekmede kimlik gizlenemedi, görüntü alınmadı`); return null; }
    for (const ad of ((Object.entries(ORNEKLER).find(([k]) => id.startsWith(k)) || [0, {}])[1].tikla || []).map(String).filter((x) => x && !YASAK.test(x)).slice(0, 4)) {
      const oldu = await yeni.getByText(ad.split('|')[0], { exact: true }).nth((+ad.split('|')[1] || 1) - 1).click({ timeout: 3000 }).then(() => true).catch(() => false);
      not(`    ön tıklama ${oldu ? 'yapıldı' : 'yapılamadı'}: ${ad}`); if (oldu) { await bekle(1500); await yeni.waitForLoadState('networkidle', { timeout: 10_000 }).catch(() => {}); }
    }
    if ((await gizle(yeni)) < 0) { await Promise.race([yeni.close(), bekle(4000)]).catch(() => {}); not(`  ${o.ad || o.simge} → yeni sekmede kimlik gizlenemedi, görüntü alınmadı`); return null; }
    const og = grupla(await yeni.evaluate(TOPLA, null).catch(() => []));
    const baslik = await yeni.evaluate(() => String((document.querySelector('.modal-titlefancy,.page-title,h1,h2,h3,h4') || {}).innerText || document.title).replace(/\s+/g, ' ').trim().slice(0, 60)).catch(() => '');
    await sustur(yeni);
    await Promise.race([yeni.screenshot({ path: `${CIKTI}/${id}.png` }), bekle(8000)]).catch(() => {});
    if (/is blocked|engellendi|ERR_|can.t be reached|ulaşılamıyor/i.test(baslik)) { await Promise.race([yeni.close(), bekle(4000)]).catch(() => {}); not(`  ${o.ad || o.simge} → yeni sekmede engellenen dış sayfa, görüntü alınmadı`); return null; }
    const ek = { id, ad: baslik || o.ad, acan: o.ad || o.simge, tur: 'sekme', dosya: id + '.png', boyut: [1600, 900], ogeler: og, ...(servisAd ? { servis: [servisAd] } : {}) };
    sonuc.ekranlar.push(ek); not(`  ${ust ? '  ' : ''}${o.ad || o.simge} → yeni sekme "${baslik}" (${og.length} öğe)`);
    await Promise.race([yeni.close(), bekle(4000)]).catch(() => {});
    return ek;
  }
  if ((await gizle(form)) < 0) { not(`  ${o.ad || o.simge} → kimlik gizlenemedi, görüntü alınmadı`); await yukle(kodu(servisAd)); return null; }
  let p = await form.evaluate(PENCERE).catch(() => null);
  if (!p || (ust && p.tur === 'pencere' && p.baslik === ust.pb && String(p.kutu) === String(ust.pk))) { not(`  ${ust ? '  ' : ''}${o.ad || o.simge} → pencere açmadı`); return null; }
  // görüntüden önce basılacak seçenekler (ornek.json "tikla"): boş açılan listeyi dolduran grup, engellenen dış sayfanın yerine geçen sekme. Kayıt düğmesine basılmaz
  const onTik = p.tur === 'pencere' ? ((Object.entries(ORNEKLER).find(([k]) => id.startsWith(k)) || [0, {}])[1].tikla || []).map(String).filter((x) => x && !YASAK.test(x)).slice(0, 4) : [];
  if (onTik.length) {
    const c0 = p.cerceve ? await cerceve() : null, h = c0 ? c0.f : form;
    if (c0) { await c0.f.waitForLoadState('load', { timeout: 15_000 }).catch(() => {}); await otur(c0.f); }
    for (const ad of onTik) {
      const oldu = await (c0 ? h.locator('body') : h.locator('[data-atlas-p]')).getByText(ad.split('|')[0], { exact: true }).nth((+ad.split('|')[1] || 1) - 1).click({ timeout: 3000 }).then(() => true).catch(() => false);
      not(`    ön tıklama ${oldu ? 'yapıldı' : 'yapılamadı'}: ${ad}`); if (oldu) { await bekle(1500); await otur(h); }
    }
    await gizle(form); p = (await form.evaluate(PENCERE).catch(() => null)) || p;
  }
  let og = [], kutu = p.kutu, baslik = p.baslik;
  if (p.tur === 'menu') { const u = p.ust, x0 = Math.min(u[0], kutu[0]), y0 = Math.min(u[1], kutu[1]); kutu = [x0, y0, Math.max(u[0] + u[2], kutu[0] + kutu[2]) - x0, Math.max(u[1] + u[3], kutu[1] + kutu[3]) - y0]; }
  let c = p.cerceve ? await cerceve() : null, art = 0;
  if (c) {
    await c.f.waitForLoadState('load', { timeout: 15_000 }).catch(() => {}); await otur(c.f); await gizle(form);
    art = await uzat(c);
    if (art) { p = (await form.evaluate(PENCERE).catch(() => null)) || p; kutu = p.kutu; c = (await cerceve()) || c; not(`    pencere ${art} px uzatıldı`); }
    og = (await c.f.evaluate(TOPLA, null).catch(() => [])).map((x) => ({ ...x, k: [x.k[0] + Math.round(c.b.x), x.k[1] + Math.round(c.b.y), x.k[2], x.k[3]] }));
    baslik = (await c.f.evaluate(() => String((document.querySelector('.modal-titlefancy,.modal-title,.page-title,h1,h2,h3,h4') || {}).innerText || document.title).replace(/\s+/g, ' ').trim().slice(0, 60)).catch(() => '')) || baslik;
  } else og = await topla(form, '[data-atlas-p]');
  if (/server error|runtime error|http error|not found|sayfa bulunamad|is blocked|engellendi/i.test(baslik)) { not(`  ${ust ? '  ' : ''}${o.ad || o.simge} → hata sayfası açtı, alınmadı`); return null; }
  // tek düğmesi "Tamam" olan kutu pencere değil uygulamanın uyarısıdır: sayfa sayılmaz, düğmesine basılmaz, form yeniden yüklenir
  if (p.tur === 'pencere' && og.length === 1 && /^tamam$/i.test(og[0].ad)) { not(`  ${o.ad || o.simge} → uyarı kutusu açtı, form yeniden yüklendi`); await yukle(kodu(servisAd)); return null; }
  const pay = 8, klip = { x: Math.max(0, kutu[0] - pay), y: Math.max(0, kutu[1]), width: Math.min(1600, kutu[2] + 2 * pay), height: Math.min(900 + art, kutu[3] + pay) };   // üstte pay yok: pencerenin üstünde arkadaki ekran görünmesin
  klip.width = Math.min(klip.width, 1600 - klip.x); klip.height = Math.min(klip.height, 900 + art - klip.y);
  og = grupla(og).map((x) => ({ ...x, k: [x.k[0] - klip.x, x.k[1] - klip.y, x.k[2], x.k[3]] })).filter((x) => x.k[0] >= -4 && x.k[1] >= -4 && x.k[0] < klip.width && x.k[1] < klip.height);
  if (p.tur === 'pencere') { const n = await ornek(c ? c.f : form, id, c ? 'body' : '[data-atlas-p]'); if (n) not(`    örnek değer yazılan alan: ${n}`); }
  // yükleme katmanı: bitmesi beklenir; bitmeyen (ör. e-imza okuyucu bekleyen pencere) görüntüde kalmasın diye gizlenir
  await (c ? c.f : form).waitForFunction((s) => ![...document.querySelectorAll(s)].some((e) => e.getClientRects().length), KATMAN, { timeout: 6000 }).catch(() => {});
  for (const h of c ? [form, c.f] : [form]) for (const b of await sustur(h)) not(`    açılışta bildirim: ${b}`);
  await gizle(form);   // pencerenin sonradan dolan yazısı (ör. "Son güncelleyen") görüntüden hemen önce bir kez daha gizlenir
  await form.screenshot({ path: `${CIKTI}/${id}.png`, clip: klip }).catch((e) => not('  görüntü alınamadı: ' + String(e.message).slice(0, 60)));
  if (art) { await form.setViewportSize({ width: 1600, height: 900 }); await bekle(300); }
  const ek = { id, ad: baslik || o.ad, acan: o.ad || o.simge, tur: p.tur, dosya: id + '.png', boyut: [Math.round(klip.width), Math.round(klip.height)], ogeler: og, pb: p.baslik, pk: p.kutu, ...(ust ? { ust: ust.id } : {}), ...(servisAd ? { servis: [servisAd] } : {}) };
  sonuc.ekranlar.push(ek); not(`  ${ust ? '  ' : ''}${o.ad || o.simge} → ${p.tur} "${baslik}" (${og.length} öğe)`);
  return ek;
}

await yukle(null);
{ // kullanıcının adı: Ajanda'daki takvim sahibi kutusunun seçili değeri (muayenede Ajanda ayrı sekmede açılıp kapatılır)
  const oku = (h) => h.evaluate(() => { const s = document.querySelector('#SlcSharedUser'); const o = s && s.selectedOptions[0]; return o ? (o.textContent || '') : ''; }).catch(() => '');
  let ham = '';
  if (EKRAN === 'agenda') ham = await oku(form);
  else { const g = await context.newPage(); await g.goto(cm + '/Agenda/Index', { waitUntil: 'load', timeout: 40_000 }).catch(() => {}); await bekle(2500); ham = await oku(g); await Promise.race([g.close(), bekle(4000)]).catch(() => {}); }
  ham = ham.replace(/\([^)]*\)/g, ' ').replace(/\s+/g, ' ').trim().replace(/^((prof|doç|doc|dr|uzm|op|yrd|hem|ebe)\.?\s+)+/i, '');
  KULLANICI = ham.length >= 5 && /\s/.test(ham) ? ham.toLocaleUpperCase('tr') : '';
  not('kullanıcının adı ' + (KULLANICI ? 'bulundu: görsellerde yer tutucu yazılır' : 'bulunamadı: görsellerde kullanıcı adı kalabilir'));
}
if (EKRAN === 'agenda') HASTA_AD = await form.evaluate((h) => { const r = [...document.querySelectorAll('.timeline-body')].find((e) => (e.getAttribute('onclick') || '').includes("'" + h + "'")); const b = r && r.querySelector('b'); return b ? (b.textContent || '').replace(/\s+/g, ' ').trim() : ''; }, hasta).catch(() => '');
if (EKRAN !== 'muayene' && !KART) {   // ortak üst menü (Tıbbi Hasta Kartı'nın üstündeki koyu şerit hasta başlığıdır, ekranın parçasıdır): ekranın en üstündeki, gövdenin doğrudan çocuğu olan şerit
  UST = await form.evaluate(() => { let e = document.elementFromPoint(800, 6); while (e && e.parentElement && e.parentElement !== document.body) e = e.parentElement; const b = e ? e.getBoundingClientRect() : null; return b && b.top <= 1 && b.width > 1200 && b.bottom > 20 && b.bottom < 120 ? Math.ceil(b.bottom) : 0; }).catch(() => 0);
  not('ortak üst menü: ' + (UST ? UST + ' px kesilir' : 'bulunamadı'));
}
if (EKRAN === 'agenda') not('test hastasının adı ' + (HASTA_AD.length > 3 ? 'bulundu' : 'bulunamadı: takvim kayıtları tümüyle yer tutucu olur'));
if (KART) AKTIF = await form.evaluate(() => String((document.querySelector('.nav-tabs li.active > a[href^="#tab_"]') || {}).innerText || '').replace(/\s+/g, ' ').trim()).catch(() => '');
const ana = await tamBoy('form.png');
not(`form: ${ana.og.length} öğe, boy ${ana.boyut[1]} px`);
sonuc.ekranlar.push({ id: 'form', ad: { agenda: 'Ajanda', arama: 'Hasta Arama Konsolu', kart: 'Tıbbi Hasta Kartı' + (AKTIF ? ' · ' + AKTIF : '') }[EKRAN] || 'Muayene Formu', tur: 'ekran', dosya: 'form.png', boyut: ana.boyut, ogeler: ana.og });
yaz();
const tabanAnahtar = new Set(ana.og.map(anahtar));
// basılacak öğe mi: kayıt / silme / dış sistem düğmeleri, başka sayfaya giden bağlantı, takvimdeki hasta satırı, ek öğeler basılmaz
let UNLEM = false; const UZUN = new Set();   // Tıbbi Hasta Kartı'ndaki Takip Değerleri kutularından yalnız ilkine basılır
const basilir = (o) => {
  if (YASAK.test(o.ad) || YASAK.test(o.ipucu) || FORMDA.test(o.ad) || (!o.ad && SIMGE_YASAK.test(o.simge)) || (o.adet && o.adet > 6)) return false;
  if (DUGME && !new RegExp(DUGME, 'i').test(o.ad || o.simge)) return false;
  if (o.ek || (o.gezinme && EKRAN !== 'muayene') || o.takvim || o.gizli || /RedirectToFormFromAgenda/.test(o.tik)) return false;
  if (/hasta adı soyadı|çıkış|log ?out|oturum|şifre|kurum|dil|language/i.test(o.ad + ' ' + o.ipucu) && !(KART && /^çıkış \/ transfer$/i.test(o.ad))) return false;
  if (KART && o.sekme) return false;   // sekme görünüm olarak alınır
  if (KART && /^!!/.test(o.ad)) { if (UNLEM) return false; UNLEM = true; }
  if (KART && !o.dugme && String(o.ad || '').length >= 50) { if (UZUN.has(o.ad.slice(0, 12))) return false; UZUN.add(o.ad.slice(0, 12)); }   // kayıt satırının yazısı (tıklanınca kaydı açar): aynı türden yalnız ilkine basılır
  return true;
};
const GORULEN = new Set(tabanAnahtar);
for (const o of (YALNIZ && YALNIZ !== 'ana') || TEK ? [] : ana.og) {
  if (Date.now() > SON) { not('süre doldu: kalan düğmelere basılmadı'); break; }
  if (form.isClosed()) { not('form kapandı: tarama durdu'); break; }
  if (!basilir(o)) continue;
  if (new URL(form.url()).pathname.toLowerCase() !== ADRES.pathname.toLowerCase()) { not('  sayfa değişmiş, yeniden açıldı'); await yukle(null); }
  if (EKRAN === 'arama') await yukle(null);
  await bas(o, '').catch((e) => not('  hata: ' + String(e.message).split(String.fromCharCode(10))[0].slice(0, 80)));
  yaz();
}
// Tıbbi Hasta Kartı: her sekme bir görünümdür (açılışta seçili olan ana görsel). Sekmede yeni çıkan düğmelere o sekme açıkken basılır
if (KART && !TEK && YALNIZ !== 'ana' && Date.now() < SON && !form.isClosed()) {
  for (const s of ana.og.filter((o) => o.sekme && o.ad)) {
    if (Date.now() > SON || form.isClosed()) break;
    if (s.ad === AKTIF || (YALNIZ && slug(s.ad) !== YALNIZ)) continue;
    KSEKME = s.ad; KALT = []; await yukle(null);
    const gid = 'g_' + slug(s.ad), v = await tamBoy(gid + '.png');
    sonuc.ekranlar.push({ id: gid, ad: 'Tıbbi Hasta Kartı · ' + s.ad, acan: s.ad, tur: 'gorunum', dosya: gid + '.png', boyut: v.boyut, ogeler: v.og });
    s.acar = gid; not(`sekme ${s.ad}: ${v.og.length} öğe, boy ${v.boyut[1]} px`); yaz();
    const yeni = v.og.filter((x) => !GORULEN.has(anahtar(x))); yeni.forEach((x) => GORULEN.add(anahtar(x)));
    for (const o of yeni) {
      if (Date.now() > SON || form.isClosed()) break;
      if (!basilir(o)) continue;
      await bas(o, '').catch((e) => not('  hata: ' + String(e.message).split(String.fromCharCode(10))[0].slice(0, 80)));
      yaz();
    }
    if (ROL === 'HEMSIRE' && s.ad === 'Takip Tedavi Planı' && Date.now() < SON && !form.isClosed()) {   // bekleyen dozun uygulama penceresi (kayıt yapılmaz)
      await yukle(null);
      const yol = '.tableagenda tbody tr a[data-execution-status="Available"]';
      if (await form.locator(yol).count().catch(() => 0)) await bas({ ad: '', simge: 'Bekleyen doz', ipucu: '', tik: '', yol }, '').catch((e) => not('  hata: ' + String(e.message).slice(0, 80)));
      else not('  bekleyen doz yok'); yaz();
    }
  }
  KSEKME = ''; KALT = [];
}
// Ajanda: "Liste Görünümü" işareti kaldırılınca gelen takvim (seçimi kaydeden istek kesilir; yeniden açılışta liste geri gelir)
if (EKRAN === 'agenda' && (!YALNIZ || YALNIZ === 'gorunum') && Date.now() < SON && !form.isClosed()) {
  await yukle(null);
  const kalkti = await form.evaluate(() => { const i = document.querySelector('#rdm'); if (!i) return false; const w = i.closest('[class*=icheckbox]') || i.parentElement; (w.querySelector('ins') || w).click(); return true; }).catch(() => false);
  for (const [gid, ad, dugme] of kalkti ? [['g_takvim', 'Ajanda · Takvim görünümü (Gün)', null], ['g_takvim_hafta', 'Ajanda · Takvim görünümü (Hafta)', 'Hafta'], ['g_takvim_ay', 'Ajanda · Takvim görünümü (Ay)', 'Ay']] : []) {
    if (dugme) await form.locator('button,a.btn,.btn').filter({ hasText: new RegExp('^\\s*' + dugme + '\\s*$') }).first().click({ timeout: 3000 }).catch(() => {});
    await bekle(1500); await otur(form);
    // takvim o anki saate kayar ve pencere boyu kadar görünür: sabah 08:00'e alınır, takvimin tamamı görünecek kadar yer açılır
    const sabah = () => form.evaluate(() => { const s = document.querySelector('.fc-time-grid-container') || [...document.querySelectorAll('.fc-scroller')].find((e) => e.scrollHeight > e.clientHeight + 50); const sl = s && s.querySelector('.fc-slats,table'); if (s && sl) s.scrollTop = Math.round(sl.offsetHeight * 8 / 24); scrollTo(0, 0); return s ? s.scrollTop : -1; }).catch(() => -2);
    await form.setViewportSize({ width: 1600, height: 1500 }); await form.evaluate(() => window.dispatchEvent(new Event('resize'))); await bekle(1200); await sabah();
    const alt = await form.evaluate(() => { const c = document.querySelector('#calendar'); return c ? Math.round(c.getBoundingClientRect().bottom + scrollY) : 0; }).catch(() => 0);
    const yuk = Math.max(900, Math.min(2400, alt + 24));
    await form.setViewportSize({ width: 1600, height: yuk }); await bekle(900); const kay = await sabah(); await bekle(400); not(`  ${gid}: 08:00 için kaydırma ${kay}`);
    if ((await gizle(form)) < 0) { await form.setViewportSize({ width: 1600, height: 900 }); continue; }
    const og = grupla(await topla(form, null));
    await form.screenshot({ path: `${CIKTI}/${gid}.png`, ...ustKlip() });
    await form.setViewportSize({ width: 1600, height: 900 }); await form.evaluate(() => window.dispatchEvent(new Event('resize'))); await bekle(600);
    sonuc.ekranlar.push({ id: gid, ad, acan: 'Liste Görünümü', tur: 'gorunum', dosya: gid + '.png', boyut: [1600, yuk], ogeler: og });
    not(`  ${ad} (${og.length} öğe)`); yaz();
  }
}
if (EKRAN === 'agenda' && Date.now() < SON && !form.isClosed()) {
  await yukle(null);
  let satir = 0, yuklu = true;
  for (const metin of [hasta, 'a']) {                   // önce test hastasının numarası; sonuç yoksa tek harf
    await form.fill('#txtSearchPatient', metin).catch(() => {});
    await form.evaluate(() => document.querySelector('#lnkSearchAgenda').click()).catch(() => {});
    await bekle(2500); await otur(form);
    yuklu = await form.waitForFunction(() => ![...document.querySelectorAll('.blockUI,.blockOverlay,.blockMsg,.loading-message,.page-loading')].some((e) => e.getClientRects().length && getComputedStyle(e).display !== 'none'), null, { timeout: 25_000 }).then(() => true).catch(() => false);
    satir = await form.evaluate(() => [...document.querySelectorAll('#divAgendaSearchResultList tbody tr')].filter((r) => r.cells.length > 2 && !r.querySelector('.dataTables_empty')).length).catch(() => 0);
    if (satir) break;
  }
  await form.evaluate(() => { const i = document.querySelector('#txtSearchPatient'); if (i) i.value = 'Hasta adı ya da numarası'; }).catch(() => {});
  if ((await gizle(form)) >= 0) {
    // sonuç listesi sayfanın altında açılır ve arkasında yükleme katmanı kalır: yalnız liste kutusu görüntülenir
    await form.setViewportSize({ width: 1600, height: 1150 }); await bekle(900); await gizle(form);
    const kb = await form.locator('#divAgendaSearchResultList').boundingBox().catch(() => null);
    const klip = kb ? { x: Math.max(0, Math.round(kb.x) - 4), y: Math.max(0, Math.round(kb.y) - 20), width: Math.min(1600, Math.round(kb.width) + 30), height: Math.min(1150 - Math.max(0, Math.round(kb.y) - 20), Math.round(kb.height) + 28) } : { x: 0, y: 0, width: 1600, height: 1150 };
    const og = grupla(await topla(form, null)).map((x) => ({ ...x, k: [x.k[0] - klip.x, x.k[1] - klip.y, x.k[2], x.k[3]] })).filter((x) => x.k[0] >= -4 && x.k[1] >= -4 && x.k[0] < klip.width && x.k[1] < klip.height);
    await form.screenshot({ path: `${CIKTI}/g_is_ara.png`, clip: klip });
    await form.setViewportSize({ width: 1600, height: 900 });
    sonuc.ekranlar.push({ id: 'g_is_ara', ad: 'Ajanda · İş Ara sonucu', acan: 'Takvimde Ara', tur: 'gorunum', dosya: 'g_is_ara.png', boyut: [klip.width, klip.height], ogeler: og });
    not(`  İş Ara sonucu: ${satir} satır (${og.length} öğe)`); yaz();
  }
}
// Hasta Arama Konsolu: listenin öteki halleri (Tüm Hastalar'da arama sonucu, Taburcu Hastalar). Taburcu listesi boşsa dolu bir güne kadar geri gidilir
if (EKRAN === 'arama' && !DUGME && Date.now() < SON && !form.isClosed()) {
  const satir = () => form.evaluate(() => [...document.querySelectorAll('#sample_344 tbody tr')].filter((r) => r.cells.length > 9).length).catch(() => 0);
  const gor = async (gid, ad, acan) => {
    const s = await tamBoy(gid + '.png');
    sonuc.ekranlar.push({ id: gid, ad: 'Hasta Arama Konsolu · ' + ad, acan, tur: 'gorunum', dosya: gid + '.png', boyut: s.boyut, ogeler: s.og });
    not(`  ${ad}: ${await satir()} satır (${s.og.length} öğe)`); yaz();
  };
  if (!YALNIZ || YALNIZ === 'tum') {
    await yukle(null);
    if ((await aramaKur({ kaynak: 1, suzgec: 1, metin: hasta })) >= 0) { await form.evaluate(() => { const i = document.querySelector('#txtSearchPatient'); if (i) i.value = 'Hasta adı ya da numarası'; }).catch(() => {}); await gor('g_tum', 'Tüm Hastalar (arama sonucu)', 'Tüm Hastalar'); }
  }
  if ((!YALNIZ || YALNIZ === 'taburcu') && Date.now() < SON) {
    await yukle(null);
    if ((await aramaKur({ kaynak: 3, suzgec: 1, metin: '' })) >= 0) {
      let geri = 0;
      for (; geri < 30 && !(await satir()) && Date.now() < SON; geri++) {
        await form.evaluate(() => { const c = document.querySelector('#patientListContainer'); if (c) c.innerHTML = ''; document.querySelector('#dateContainer a[data-direction=P]').click(); }).catch(() => {});
        await bekle(1200); if ((await listeBekle()) < 0) break;
      }
      not(`  taburcu listesi için ${geri} gün geri gidildi`);
      await gor('g_taburcu', 'Taburcu Hastalar', 'Taburcu Hastalar');
    }
  }
  ARAMA = { kaynak: 2, suzgec: 1, metin: '' };
  for (const [gid, ad, sz] of [['g_benim', 'Yatan Hastalar, Benim', 2], ['g_servisimin', 'Yatan Hastalar, Servisimin', 3]]) {
    if ((YALNIZ && YALNIZ !== gid.slice(2)) || Date.now() > SON || form.isClosed()) continue;
    await yukle(null);
    if (!(await form.evaluate((x) => !!document.querySelector('#searchFilter_' + x), sz).catch(() => false))) continue;   // Servisimin yalnız hekimde çıkar
    if ((await aramaKur({ kaynak: 2, suzgec: sz, metin: '' })) >= 0) await gor(gid, ad, sz === 2 ? 'Benim' : 'Servisimin');
    ARAMA = { kaynak: 2, suzgec: 1, metin: '' };
  }
}
for (const [kod, ad] of Object.entries(EKRAN === 'muayene' ? SERVIS : {})) {
  if (Date.now() > SON || kod === TABAN || form.isClosed() || (TEK && kod !== TEK)) continue;
  await yukle(kod);
  const s = await tamBoy(`form_${kod}.png`), yeni = s.og.filter((o) => !tabanAnahtar.has(anahtar(o)));
  not(`servis ${ad}: ${s.og.length} öğe, yalnız bu serviste ${yeni.length}: ${yeni.map((o) => o.ad || o.simge).join(' | ')}`);
  if (!yeni.length) { fs.rmSync(`${CIKTI}/form_${kod}.png`, { force: true }); continue; }
  yeni.forEach((o) => { o.servis = [ad]; });
  sonuc.ekranlar.push({ id: 'form_' + kod, ad: 'Muayene Formu · ' + ad, tur: 'ekran', dosya: `form_${kod}.png`, boyut: s.boyut, servis: [ad], ogeler: yeni });
  for (const o of yeni) { if (Date.now() > SON || form.isClosed()) break; if (!YASAK.test(o.ad) && !FORMDA.test(o.ad)) await bas(o, ad).catch((e) => not('  hata: ' + String(e.message).split('\n')[0].slice(0, 80))); }
  yaz();
}
yaz();
console.log(`bitti: ${sonuc.ekranlar.length} ekran, ${sonuc.ekranlar.reduce((n, e) => n + e.ogeler.length, 0)} öğe`);
await bitir(browser);
