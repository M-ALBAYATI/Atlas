# Ekran kılavuzu kuralları

Bir ekranın kılavuzunu yazan ya da güncelleyen herkes (sunucudaki Claude ve yerel oturumlar) bu kurallara uyar.

## Dosyalar

- Kaynak: `domains/medical/<proje>/guides/source/<anahtar>/` → `user.html` (kullanıcı kılavuzu), `tech.html` (geliştirici dokümanı), `meta.json`, görseller.
  İkisi de gövde parçasıdır: `<html>`, `<head>`, `<style>` yazılmaz. Stil `guides/source/_style/` altındadır, değiştirilmez.
- PDF ve Word bu kaynaktan üretilir (`codemap.py guides`); PDF ya da Word dosyası elle düzenlenmez.
- Bütün ekranlar tek kitapta birleşir (kullanıcı kitabı ve geliştirici kitabı). Bölüm numarasını, "Görsel" numarasının bölüm kısmını ve içindekileri
  derleyici verir: başlığa bölüm numarası elle yazılmaz. Ekranın kendi içindeki `<h2>` başlıkları `1.`, `2.` … diye, `<h3>` başlıkları `1.1` diye numaralanır.

## Kullanıcı kılavuzu (`user.html`)

Anlatılır:
- Ekranın nasıl açıldığı (hangi ekrandan, hangi düğmeyle).
- Ekranın bölümleri, düğmeleri, sekmeleri, simgeleri, menüleri: her biri için arayüzdeki adı ve ne yaptığı, tek cümle.
- Ekranda tür, durum ya da renk varsa (kayıt türleri, durum renkleri, satır işaretleri) her birinin anlamı.
- Bu ekrandan açılan ekranlar ve pencereler: görseli olan her biri kendi `<h2>` başlığında; hangi düğmeyle açıldığı, ne işe yaradığı, içindeki düğmeler.
  Görseli olmayan, kısa anlatılan ekranlar ayrı başlık olmaz: "Bu ekrandan açılan diğer ekranlar" başlığı altında tek tabloda toplanır
  (`table.scr`; sütunlar: ekran, ne işe yarar / hangi şartta çıkar; satırın `id`'si varsa satırda kalır).
  Kendi kılavuzu olan ekran yalnız adıyla anılır ("ayrıntısı kendi bölümünde"): bu kılavuzda üst ekran (ör. Tıbbi Kart) anlatılmaz, görseli ve anlatımı konmaz;
  açılış tek satırdır ve belge doğrudan ekranın kendisiyle başlar.

Anlatılmaz:
- Formun içindeki sorular, soru metinleri, cevap seçenekleri ve alan alan doldurma tarifi. Form bölümü tek cümleyle geçer
  ("Özgeçmiş bölümü hastanın alerji, kronik hastalık ve ameliyat bilgilerini tutar").
- Kod adı, prosedür, tablo, yetki kodu: bunlar geliştirici dokümanındadır.

## Geliştirici dokümanı (`tech.html`)

- Açılış zinciri (hangi view, hangi JS işlevi, hangi adres).
- Her düğme ve bölüm için: görünme şartı (yetki, profil, servis, parametre), çağırdığı aksiyon, aksiyonun çağırdığı prosedür.
- Ekranın kaydettiği verinin tutulduğu yer (tablo, form ve soru numaraları burada yazılabilir).
- Bu ekrandan açılan ekranlar: açan işlev, adres ve şart.
- "Veri kaynakları" tablosu elle yazılmaz: `meta.json` içindeki `data` listesinden üretilir. Bu ekrandan açılan her ekranın aksiyonu
  `data` listesine `{"section": "<arayüzdeki ad>", "action": "<Controller/Action>"}` olarak eklenir.

## Kim görüyor

Kimde çıktığı başlıkta ya da metinde etiketle yazılmaz; numaranın yanındaki simgeyle gösterilir. Numaralı yuvarlak her zaman kırmızıdır (rolle renk değişmez).
Listede numara hücresinin hemen yanında bir simge hücresi durur (`<td class="rl"></td>`); simgeyi satırın sınıfı verir:

- yalnız doktorda: doktor simgesi (`<tr class="dr">`)
- yalnız hemşirede: hemşire simgesi (`<tr class="hm">`)
- ikisinde de: iki simge yan yana (`<tr class="ort">`)
- rolü bilinmeyen öğe: simge konmaz; uydurulmaz, rapora yazılır.

Rol koddaki görünme şartından bulunur (yetki, profil tipi, `codemap.py nav --cond`, ekran ön ayarları Doktor / Hemşire); tahmin edilmez.
Bir bölümdeki öğeler aksi yazılmadıkça bölümün rolünü taşır. Belgenin başında, açılış satırından sonra, simgelerin açıklaması durur:
`<p class="roller">Numaranın yanındaki simge kimde çıktığını gösterir: <span class="ic dr"></span> yalnız doktorda · <span class="ic hm"></span> yalnız hemşirede · <span class="ic dr"></span><span class="ic hm"></span> ikisinde de görünür.</p>`
`table.scr` (diğer ekranlar tablosu) satırı da rolünü sınıfla taşır; simge ekran adının önünde çıkar.
Geliştirici dokümanında simge yoktur: bütün öğeler tek rolde ise belgenin başındaki `p.roller` cümlesi bunu söyler, değilse tabloya "Kimde" sütunu eklenir.

## Görseller

Kılavuz görselsiz yazılmaz. Anlatılan her ekranın, sekmenin ve bu ekrandan açılan her pencerenin kendi görseli vardır.

- Görsel ekranın kendisinden alınır: ekran test kullanıcısıyla, tek bir test hastası üzerinde açılır. Başka hasta açılmaz, hasta aranmaz.
- Yalnız ekranın düğmeleri, simgeleri, sekmeleri, çubukları, menüleri ve pencere başlıkları numaralanır. Form alanları ve soruları (Yakınma, Öykü, Muayene Notu, Tedavi Notu,
  Düşme riski, Ağrı, Plan Tarihi, İstek Sebebi, Evet / Hayır soruları gibi) görselde numaralanmaz, listeye ve metne yazılmaz; yalnız yanındaki düğmeler (liste, saat, mikrofon, Genişlet) anlatılır.
  Numaralı yuvarlak bir alanın yazısını örtmez; örttüyse o alan numaralanmayacağı için yuvarlak çizilmez.
- Anlatılan öğeler görselde numarayla işaretlenir; görselin altındaki liste (`table.leg`) o numaralarla eşleşir. Numaralı yuvarlak kırmızı,
  beyaz çerçeveli ve kalın beyaz rakamlıdır; rol yuvarlakta değil listedeki simgede gösterilir (Kim görüyor bölümü). Yuvarlak sayfada yaklaşık 4 mm görünür: 1600 px genişliğindeki görselde 32 px,
  kırpılıp büyük gösterilen görselde 26 px. Eski kırmızı 24 px yuvarlaklar çok küçüktü ve kullanılmaz.
  Numaralanan öğe kırmızı çerçeveye alınır (tıbbi kart kılavuzundaki gibi; 14.11.2026): çerçeve öğeyi tam sarar, birlikte anlatılan grup tek çerçevededir.
  Daha büyük yuvarlak (42 px denendi) düğmelerin yazısını örter; öğeyi çerçeve gösterdiği için yuvarlağın büyük olması gerekmez.
  Yuvarlak çerçevenin sol üst köşesine konur, öğenin yazısını örtmez (örtüyorsa solundaki boşluğa alınır).
  Görseldeki numara listede, listedeki numara görselde vardır. Aynı ekranın bölümleri (üst şerit, metin kutuları, istem düğmeleri, alt şerit) ayrı görsellere bölünmez: ekranın tamamı tek tam boy görselde numaralanır, numara sayısı sınırlı değildir;
  liste bölümlere göre gruplanır (`<tr class="grp"><td colspan="3">Bölüm adı</td></tr>`) ve numaralar baştan sona sıralıdır. Aynı düğme ekranda tekrarlanıyorsa (ör. her metin kutusunda liste, saat, mikrofon, Genişlet) yalnız ilki numaralanır, listede "diğer kutularda da bulunur" denir.
  Ayrı görsel yalnız bu ekrandan açılan pencere (ayrı ekran) için alınır.
- Görsel anlatılan bölgeye kırpılır: boş alan ve anlatılmayan kısım atılır. Sayfa 180 mm (680 px) genişliğindedir; 680 px'ten geniş görsel küçülür ve yazı okunmaz.
  Bu yüzden öğeler görselin sol bölümünde toplanıyorsa görsel yatayda da kırpılır; ekranın tamamı yatay gerekiyorsa görsel bölünmez: bir ekran, bir görsel, tek liste.
  Kırpılmış görselin yanındaki sınıflar: `.fig.flow` (aynı sayfada başka görselle birlikte durabilir), `.fig.tall` (uzun kırpma, sayfa yüksekliğine yakın).
- Aşağı doğru uzun ekranın önce tam boy görseli alınır (ekranın tamamı tek görüntüde; bölümler numaralanır), sonra her bölümün yakın görseli
  (öğeler numaralanır). Tam boy görselin dosya adı `_tam_boy` ile biter (`muayene_tam_boy.png`): stil yalnız bu adla biten görsele sayfa boyunu verir.
  Tam boy görsel sayfaya sığacak kadar küçülür: öğe adları yakın görsellerden okunur.
- Görsel dolu alınır: boş liste, boş form görseli olmaz. Hastada veri yoksa alanlara örnek değer yazılır ve kaydedilmeden görüntü alınır.
  Örnek değer gerçek kişi adı, TC numarası, telefon ya da adres içermez ("Örnek şikâyet metni", "Deneme notu" gibi).
- Yalnız test hastasında kaydedilir (Kaydet'te çıkan uyarı, onay ve hata pencereleri de görselle anlatılır; 15.11.2026). Hiçbir şey silinmez,
  iptal edilmez, onaylanmaz, imzalanmaz, dışarı gönderilmez; başka hastaya hiçbir şey yazılmaz.
- Doktorda ve hemşirede farklı görünen ekran her iki rolde ayrı görsellenir; aynı görünen ekran bir kez.
- Her görsel alındıktan sonra açılıp bakılır (Read): ekran eksiksiz mi, numaralar doğru öğede mi, test hastasından başka birinin bilgisi görünüyor mu.
  Başka hastanın ya da gerçek bir kişinin bilgisi görünen görsel kılavuza konmaz; yeniden alınır ya da rapora yazılır.
- Dosya adı küçük harf, rakam ve alt çizgidir, ekranı ve bölümü söyler (`muayene_ust_serit.png`, `tani_ekle.png`). Olmayan görsele `<img>` yazılmaz.
- Eski görsel (önceki kılavuzdan kalan) yalnız ekranın bugünkü haliyle aynıysa kalır; değilse yenisi alınır ve eskisine `<img>` yazılmaz.
- Açılamayan ekranın görseli alınamaz: o ekran metne numarasız yazılır ve rapora "görsel alınamadı" diye, nedeniyle yazılır.

## Her kılavuzda geçerli (19.11.2026)

Bu maddeler kılavuzu kim, hangi yolla yazarsa yazsın geçerlidir (elle, sunucudaki Claude, taramadan):

- **Ekran dolu görünür.** Boş liste, boş tablo, boş pencere görseli kılavuza girmez. Ekranın her hali gösterilir: her kayıt türü, her durum ve renk,
  iptal edilmiş / kabul edilmiş / bekleyen kayıt, yalnız belli şartta çıkan düğme. Gereken örnek veri test hastasına basılır (yerel oturum, UAT'ta, işaretli
  satırlar); sunucudaki Claude veri yazmaz, eksik hali ve gereken veriyi listeler. "Görselde görülmedi" diye bir hal kılavuzdan çıkarılmaz.
- **Açılan pencereler de dolu görünür.** Pencerenin giriş alanları görselden önce örnek değerle doldurulur (yalnız ekranda; kaydedilmez).
  Örnek değer gerçek kişi adı, TC numarası, telefon ya da adres içermez.
- **Ortak üst menü kılavuza girmez.** Ekrana ait olmayan üst menü (ana menü, bildirimler, kullanıcı simgesi) görselde yer almaz, öğe listesine yazılmaz.
- **Kişi bilgisi görünmez.** Kayıtlarda ad yerine "Hasta Adı Soyadı" yazar; kullanıcı, hekim ve hemşire adları, kimlik alanları bulanıktır.
  Test hastasının numarası görünebilir. Görseli alan da, yazan da, yayınlayan da her görsele kendisi bakar.
- **Bir ekran, bir büyük görsel.** Ekran bölgelere ayrılıp ayrı görseller yapılmaz; yalnız ayrı olması gereken (açılan pencere, açık menü, ekranın
  başka görünümü) ayrı görseldir.
- **Rol girişle doğrulanır.** "Bu ekran / düğme hemşirede yok" demeden önce ekran hemşire girişiyle açılır. Yalnız veri olduğunda görünen öğe
  (liste satırı, satırdaki Sil) o rolün test verisi boş diye role bağlanmaz.
- **En güçlü modelle yazılır.** Sunucudaki kılavuz işi `GuideModel` opus, `GuideEffort` xhigh ile çalışır.

## Taramadan yazılan kılavuz

Etkileşimli kılavuz sayfasının (`/atlas/<proje>/kilavuz/`) kaynağı `kilavuz.json`'dur. Taramadan yazılan kılavuzda bu dosyayı komut üretir:

- `meta.json` içinde `"tara": {"ekran": "<betiğin tanıdığı ekran: muayene, agenda, arama>", "roller": ["doktor", "hemsire"], "sn": 1500}` varsa kılavuz işi
  (`codemap-guide@<anahtar>`) taramadan çalışır: **tarama** (Claude'suz; `server/tarayici/tara.mjs` her girişle ekranı açar, temiz görselleri ve öğelerin
  adını / yerini `tara/<giriş>/` altına bırakır), **yazım** (Claude koddan `metin.json`'u yazar), **denetim** (Claude her görsele bakar, metni düzeltir).
  Yalnız bir aşama: `codemap-guide@<anahtar>.tarama` (ya da `.yazim`, `.denetim`).
- `--ekran=kart` (27.11.2026): Tıbbi Hasta Kartı (`Ehr/MedicalCard`, test hastasının başvurusu). Açılış sekmesi `form`dur (doktorda Yatış, hemşirede
  Takip Tedavi Planı); her sekme ayrı görünüm olur (`g_<sekme>`, sekme öğesi `acar` ile ona bağlanır), sekme içindeki alt görünümler (Vital Bulgular,
  Kangazı / İlaç / Laboratuvar İzlem, Değerlendirme, Liste / Tablo / Grafik) `g_<sekme>_<alt>` olur. Kayıt satırının yazısı (tıklanınca kaydı açar)
  türünden yalnız ilkine basılır; Takip Değerleri'nden yalnız ilk `!!` kutusu açılır; yeni sekmede engellenen dış sayfa (PACS) görüntülenmez.
  Kartta hasta adı "Hasta Adı Soyadı", hekim ve hemşire adları "Hekim Adı Soyadı" yazılır, kişi sütunları (yapan, hemşire, kaydeden …) bulanıklaştırılır.
  UAT yavaş olduğundan tek koşu uzun sürer: `--yalniz=ana` yalnız açılış sekmesini ve düğmelerini, `--yalniz=<sekme kısa adı>` (ör. `takip_tedavi_plani`,
  `izlem`) yalnız o sekmeyi tarar ve `tara-kart[-he]-<sekme>` klasörüne yazar; koşular aynı anda çalışabilir. Birleştirme: `.claude/devir/birlestir_kart.py
  <tara/<giriş>> <ana koşu> <sekme koşuları…>`. Servis sekmeleri (Yoğun Bakım, Kemoterapi, Gebelik Planı, Diş) yalnız o servisin başvurusunda ya da
  planında çıkar.
- `codemap.py guide-tara [--app cm] <anahtar> [--liste]` tarama ile `metin.json`'u `kilavuz.json`'a çevirir; `--liste` `tara/ogeler.md`'yi (her öğe ve
  eşleştiği ad) yeniler. Metni olmayan öğe kılavuza girmez ve "eşleşmeyen" diye sayılır.
- Numaralar ve çerçeveler görsele basılmaz: görsel temizdir, çerçeveyi sayfa öğenin taramadaki yerinden çizer.
- Kimde çıktığını çevirici bulur: iki girişin taramasında da görülen öğe Ortak, yalnız birinde görülen o rolündür.

`metin.json` (hepsi isteğe bağlı; anahtarlar taramadaki kimlik ve adlardır, `tara/ogeler.md`'den alınır):

```json
{
  "giris": "Ekran nereden, hangi düğmeyle açılır (HTML; <b> kullanılabilir).",
  "gorunum": [["form", "Liste görünümü"], ["g_takvim", "Takvim görünümü"]],
  "grup": {"form": ["Sol panel", "Üst çubuk", "Kayıtlar"]},
  "oge": {
    "form": {
      "paylaş": {"ad": "Paylaş", "metin": "Takvim Paylaş penceresini açar.", "ac": "p_paylas", "grup": "Sol panel"},
      "tik:RedirectToForm": {"ad": "Kayıt", "metin": "…", "veri": true},
      "simge:fa-refresh": {"ad": "Yenile", "metin": "…"},
      "soru düğmesi": {"atla": true}
    },
    "p_paylas": {"sil": {"metin": "Paylaşımı kaldırır.", "veri": true}},
    "*": {"kapat (×)": {"metin": "Pencereyi kapatır."}}
  },
  "sayfa": {"p_paylas": {"ad": "Takvim Paylaş", "giris": "Paylaş düğmesiyle açılır; …", "sart": {"servis": ["Üroloji"]}}},
  "elle": {"p_yeni_is_ekle": [{"ad": "Başlangıç saati", "metin": "İşin başlangıç saati.", "k": [278, 78, 144, 34]}]},
  "birkez": ["Kayıt", "Saat"],
  "tekrar": {"g_takvim": ["Gün"]},
  "bolum": [{"t": "bas", "ad": "Renkler"}, {"t": "tablo", "bas": ["Renk", "Anlamı"], "sat": [["Sarı", "İşlemde."]]}, {"t": "p", "h": "…"}]
}
```

- `oge.<ekran kimliği>`: o ekranın öğeleri; anahtar öğenin taramadaki adıdır (küçük harf; sondaki sayı atılır, "Hepsi 12" → `hepsi`; adın başı da
  eşleşir). `tik:<önek>` tıklama metninin başıyla, `simge:<sınıf>` yazısız simgeyle, `gizli` bulanıklaştırılmış kutuyla eşleşir. `form` ekranın
  kendisidir ve görünümleri için de geçerlidir; `*` her ekranda geçerlidir. Bir servis için yeniden taranan pencere (`p_x_<servis>`) `p_x`'in metnini kullanır.
- Öğe alanları: `ad` (listede görünen ad; yazılmazsa taramadaki ad), `metin` (ne yaptığı, tek cümle), `ac` (açtığı pencerenin kimliği; tarama düğmeye
  basıp pencereyi açtıysa kendiliğinden bağlanır), `grup` (listede bölüm başlığı), `rol` (`dr` / `hm` / `ort`; yalnız kod taramadan farklı gösteriyorsa),
  `veri` (yalnız veri olduğunda görünen öğe: role bağlanmaz), `sart` (`{"servis": [..], "yas": "<18" | ">=18", "yetki": "ad"}`), `atla` (kılavuza girmez).
- `gorunum`: ana sayfada gösterilecek tarama ekranları ve başlıkları, sırayla; yazılmazsa ekranın kendisi (ve servis taramaları) gösterilir. İlk görsel
  bütün öğeleri listeler; sonraki görünümler yalnız ilkinde olmayan öğeleri (`tekrar` ile adı verilenler yinelenir).
- `sayfa.<pencere kimliği>`: pencerenin adı, açılış cümlesi, şartı; `"atla": true` pencereyi kılavuza almaz. `bolum`: görsellerden sonra gelen bilgi
  bölümleri. `elle`: betiğin toplamadığı, yeri elle verilen öğe (`k`: görseldeki `[x, y, genişlik, yükseklik]`). `birkez`: her görselde yalnız ilki numaralanan adlar.
- `ornek.json` (aynı klasörde): `{"<pencere kimliği>": {"metin": ["metin kutularına sırayla yazılacak değerler"], "saat": ["14:00", "15:00"]}}`;
  bir sonraki taramada pencere görüntüsünden önce yazılır. Tanımı olmayan pencerede boş metin kutusuna "Örnek açıklama metni." yazılır.
  `"tikla": ["Hepsi"]`: görüntüden önce pencerede adı tam bu olan seçeneğe sırayla basılır (en çok dört; boş açılan listeyi dolduran grup,
  engellenen dış sayfanın yerine geçen seçenek). Kayıt düğmesinin adı yazılsa da basılmaz. Bir pencerenin tanımı `metin` ile `tikla`yı birlikte taşır.
  Muayene formunun boş not kutularına da örnek metin yazılır (yalnız ekranda); `"form": {"metin": [..]}` tanımı yerleşik metinlerin yerine geçer.
  `"giris": ["130", "190"]`: adı verilen pencerenin boş giriş kutularına sırayla yazılır (hesaplama pencereleri); tanımsız pencerede giriş kutusuna dokunulmaz.
- Muayene formu yalnız o gün kaydedilmiş muayeneyle dolu açılır; kaydedilmemiş formda "Yakınma Başlangıç Zamanı" NaN görünür. Taramadan önce
  muayene test hastasında örnek değerlerle kaydedilir. Tetkik, girişim, reçete ve malzeme reçetesi listeleri muayene gününün kayıtlarını gösterir.
- Kaydırmalı pencere alt düğme şeridiyle birlikte tam boy alınır: çerçevenin kendi kaydırması (belge, mCustomScrollbar, slimScroll) içerik boyuna
  açılır, pencere o kadar uzatılır ve ekranın altına taşıyorsa yukarı alınır. Gizli kalan boy 700 px'i aşıyorsa (uzun liste) ya da pencere
  uzamıyorsa görsel ekran boyunda kalır. Pencerenin içindeki liste kutuları (tanı listesi, soru listesi) açılmaz.
- Formun içinde açılan bölüm (Muayene'de Özgeçmiş) ayrı bir görünüm olarak alınır (`g_ozgecmis`, tür `gorunum`); ana sayfada görünmesi için
  `metin.json`'da `gorunum` listesine yazılır. Yeni sekmede açılan basılı rapor (PDF) alınmaz: içindeki adlar gizlenemez.
- Deneme: `--dugme=<düzenli ifade>` ana formda yalnız adı uyan düğmelere basar (servis taramaları yine yapılır).
- Liste ekranı (Hasta Arama Konsolu, `arama`): liste başka hastaları gösterir. Betik her satırda hasta numarasını, adı ve yaşı, anne adını, hekimi ve
  hemşireyi yer tutucu yapar; test hastasının satırını başa alır ve yalnız o satırın simge ve menülerine basar (öteki satırların öğeleri toplanmaz);
  listeyi 14 satıra indirir (durum rengi, yıldız, uyarı simgesi taşıyan satırlardan birer örnek kalır). Liste gizlenemezse görüntü alınmaz.
  Kaynak / süzgeç seçimini betik kurar (seçimi kaydeden istek kesilir); öteki haller görünüm olarak alınır (`g_tum`, `g_taburcu`).
  Listede görünmesi gereken haller (kural uyarısı, izolasyon, hemşire ataması) test hastasına basılır; VIP ve EX yalnız tarama süresince açılır.
- Unvanla başlayan hekim adı (`Dr. Ad Soyad`) ve "Son güncelleyen" adı her ekranda yer tutucu olur. Yeni sekmede açılan ekranda da `ornek.json`
  `tikla` geçerlidir.
- Yalnız belli yaşta ya da ayarda çıkan öğe (ör. Persantil Bilgileri: 18 yaş altı, formda Boy sorusu açık) için o hal test hastasında geçici
  kurulur ve betik `--servis=<kod>` ile yalnız o servisin formunu ve düğmelerini tarar; çıkan ekranlar ana taramanın `tara.json`'una eklenir.
- Betik görselde giriş yapan kullanıcının adını "Hekim Adı Soyadı" yapar, yükleme katmanını bekler (bitmeyeni gizler), hata sayfası açan düğmenin
  penceresini almaz ve günlüğe yazar.

## Bağlantı adresleri

- Belgenin ana başlığı (`<h1>`) ekranın anahtarını taşır: `<h1 id="<anahtar>">`.
- Bu ekrandan açılan her ekranın başlığı da kendi anahtarını taşır: `<h2 id="<controller>_<view>">` (küçük harf, haritadaki ekran anahtarı; ör. `ehr_adddiagnosis`).
  Harita o bölüme doğrudan bu adresle gider; anahtar uydurulmaz, haritadaki ekran adından alınır.

## Biçim

- Kullanılan sınıflar: `p.sub2` (açılış satırı), `section.fig` (`.flow`, `.tall`, `.long`) + `img.shot` + `table.leg` (satırda `dr` / `hm` / `ort`; simge hücresi `td.rl`) (görsel ve numaralı listesi),
  `p.roller` + `span.ic` (simge açıklaması), `table.scr` (diğer ekranlar tablosu), `.box` (bilgi), `.warn` (uyarı),
  `table` (iki sütunlu açıklama), `code` (yalnız geliştirici dokümanında). Yeni sınıf, satır içi stil ve renk yazılmaz.
- Metin [web/yazim-kurali.md](../web/yazim-kurali.md)'ye uyar: kısa, sade, edilgen; talimat, iç not, kaynak ve tartışma yazılmaz.
- Arayüzdeki adlar ekranda yazdığı gibi yazılır (çevrilmez, kısaltılmaz).

## Doğruluk

- Her cümle koddan doğrulanır (view, JS, controller, prosedür). Kodda görülmeyen davranış yazılmaz.
- Kılavuzda şifre, token, bağlantı bilgisi, gerçek kişi ya da hasta bilgisi bulunmaz.
