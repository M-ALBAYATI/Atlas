<p align="center"><img src="docs/atlas-logo.svg" width="96" alt="Atlas logosu"><br><img src="docs/atlas-wordmark.svg" width="420" alt="Atlas Medical"></p>

# Atlas — hastane yazılımı için kod haritası, Jira paneli ve yapay zekâ ile test otomasyonu

**Fikir, tasarım, logo ve geliştirme:** Mübarek ALBAYATI. Atlas'ın fikri, tasarımı, logosu ve bütün geliştirmesi ona aittir.

© 2026 Mübarek ALBAYATI. Tüm hakları saklıdır.

**Kısaca:** dört uygulamanın kod haritası (ekrandan tabloya), Jira paneli (kapsam, ekip, test kartı), yapay zekâ ile otomatik madde testi
(adımlar, video, PDF) ve her gün kaynaklardan kendiliğinden yeniden üretilen tek bir sayfa.

Atlas, büyük bir hastane bilgi sisteminin (klinik yönetim, e-Nabız entegrasyonu, depo / malzeme yönetimi ve yönetim paneli) kodunu,
veritabanını ve Jira sürecini tek bir sayfada gösteren bir çalışma aracıdır. Bu depo onun **vitrin sürümüdür**: sayfa olduğu gibi
çalışır, ama içindeki **bütün veri sahtedir** (kurgusal "Atlas" hastanesi).

> Bu kopyadaki ekran, tablo, prosedür, kişi, şube ve madde adları (`DEMO-1234`) uydurmadır; Jira metinleri, test sonuçları ve
> sayılar örnek amaçlıdır. Gerçek kurum, kişi, hasta ya da sunucu bilgisi yoktur. Sunucuya bağlı düğmeler (Testi başlat, Bildir,
> Jira'ya ekle, Claude'a sor) bu sürümde çalışmaz.

![Jira genel bakış](docs/ekran/jira-genel.jpg)

## Neler var

**Kod haritası (dört proje: Clinical Management, E-Nabız, Material Management, CM Admin)**
- Arayüz haritası: hekim, hemşire, depo ve yönetici kullanıcısının ana menüden hangi ekrana, hangi düğmeyle ulaştığı; servis ve görünme şartlarıyla.
- Ekran ⇄ Tablo: bir ekrandan (view / JS) MVC aksiyonuna, Web API'ye, iş katmanına, DAL'a, prosedüre ve tabloya kadar uçtan uca akış.
- Ekran soruları: muayene, hemşire değerlendirme ve izlem formlarının soruları, seçenekleri ve görünme kuralları.
- Entity / Tablo, Kolon anlamları: her tablonun kolonları, tipleri ve anlamları; tablo durumu (son kayıt tarihi, büyüklük).
- Süreçler: poliklinik muayenesi, ilaç order, yatış, taburcu, depo transferi, sevkiyat, e-Nabız gönderimi gibi işleyişlerin adım adım anlatımı.
- Loglar, Switch'ler, Geçişler (şube bazında devreye alma), Risk ısı haritası, Dış bağlantılar, Zamanlanmış işler.

**Jira paneli**
- Genel Bakış: kapsam raporu, takvim, aşama × proje tablosu, iş birimleri, madde türü, öncelik, publish günleri.
- Ekip: analist, yazılımcı ve test ekibinin madde sayısı, zorluk puanı, iş yükü.
- Pano: açık maddeler aşama sütunlarında, bekleme süresiyle.
- Maddeler: her maddenin test kartı (test edilecek ekranlar, birlikte test edilmesi gerekenler, etkilenebilecek ekranlar, veritabanı değişikliği, kod ve commit'ler).
- Hasta güvenliği: maddelerin hasta güvenliği risk puanı.

**Yapay zekâ ile madde testi**
- Testler > Maddeler / Akış / Sonuçlar: Claude'un tarayıcıyı kendisi sürerek bir Jira maddesini test hastasında test etmesi; test planı,
  adımlar, beklentiler, bulunan hatalar, test videosu ve PDF raporu. (Vitrinde biten testlerin örnek sonuçları gösterilir.)

**Yapay zekâ ile dokümantasyon**
- Madde dokümantasyonu: istenen iş, yapılan iş görselleriyle, değişikliğin yeri, veritabanı değişikliği, varsa test; PDF olarak Jira'ya eklenir.
- Ekran kılavuzları: ekran betikle taranır, ajan metni yazar, ikinci ajan görselleri denetler; Doktor / Hemşire / Ortak etiketli PDF ve
  numaralı çerçeveli, rol / servis / yaş süzgeçli etkileşimli kılavuz sayfası.

**Genel istatistik**
- Gün × saat yoğunluğu, aylık muayene / yatış / ameliyat / reçete / laboratuvar hacmi, entegrasyon gönderim durumu (örnek sayılar).

**Diğer**
- Ctrl K ile her şeyde arama, PNG / PDF dışa aktarma, kapsam ve yönetim raporu penceresi, koyu / açık tema.

## Ekran görüntüleri

| | |
|---|---|
| ![Ekip](docs/ekran/jira-ekip.jpg) | ![Test akışı](docs/ekran/jira-test-akis.jpg) |
| ![Arayüz haritası](docs/ekran/cm-arayuz.jpg) | ![Ekran ⇄ Tablo](docs/ekran/cm-ekran-tablo.jpg) |
| ![Madde kartı](docs/ekran/jira-madde.jpg) | ![Genel](docs/ekran/genel.jpg) |

## Nasıl açılır

Sayfa tamamen statiktir, sunucu gerekmez.

- **GitHub Pages:** depo ayarlarında Pages'i `main` dalının kök klasörüne açın; adres `https://<kullanıcı>.github.io/<depo>/`.
- **Yerelde:** klasörde basit bir sunucu açıp tarayıcıda `http://127.0.0.1:8000/` adresine gidin:

```
python -m http.server 8000
```

Açılış sayfası (`index.html`) projeyi kısaca tanıtır: ne işe yaradığı, neler içerdiği, nasıl çalıştığı. Oradaki **Atlas'ı aç** düğmesi
asıl sayfaya (`CodeMap.html`) gider. Veri dosyaları (`atlas-*.js`) sekme ilk açıldığında yüklenir.

## Kullanılan araçlar ve MCP'ler

- **Tarayıcı MCP'si** (Atlas'ın kendi Python stdio sunucusu; Docker'daki Playwright MCP'nin vekili): `tarayici`, `gorsel_al`,
  `gorsel_numarala`, `gorsel_boyut`, `gorsel_temizle`, `kimlik_gir` (şifreyi Claude görmeden doldurur), `pdf_al`, `pdf_oku`, `pdf_gorsel`.
  Rol başına ayrı konteyner, işe göre kesilen kayıt / gönderme istekleri, video kaydı.
- **Veritabanı MCP'si** (Atlas'ın kendi sunucusu, iş başına jetonla, salt okunur): `sorgu`, `nesne_ara`, `tablo_yapisi`, `kaynak`,
  `veri_yaz` (yalnız test ortamına işaretli test verisi).
- **Claude Code**: sunucuda başsız (`claude -p`, `--output-format stream-json`, `--mcp-config`), işe göre model / efor, isteyenin kendi
  hesabıyla (`setup-token`).
- **Geliştirirken**: Claude Code masaüstü (konu başına oturum, beceriler), Atlassian (Jira) MCP, Chrome DevTools MCP, veritabanı ve repo MCP'si.
- **Servisler**: Jira REST API, Azure DevOps REST API, Git, SMTP.
- **Altyapı**: Linux, nginx, systemd zamanlayıcıları, Docker (Playwright + Chromium), Playwright video / MJPEG canlı yayın / GIF / PDF, Node.js.

## Teknik

- Tek sayfa, saf HTML / CSS / JavaScript; harici kütüphane yok.
- Asıl sürümde harita, Python 3.12 (yalnız standart kütüphane) ile kaynak kod ve veritabanı nesnelerinden üretilir; Jira verisi Jira REST API'den çekilir;
  testler bir sunucuda Claude Code ve Playwright tarayıcısıyla koşturulur. Bu depo üretilmiş sayfayı (sahte veriyle) ve kaynak kodun
  temizlenmiş kopyasını (`src/`) içerir.

## Kaynak kod

`src/` Atlas'ın kaynak kodudur; kök klasördeki sayfa bu koddan üretilir.

| Klasör | İçerik |
|---|---|
| `codemap.py`, `core/` | Python 3.12 (yalnız standart kütüphane) üretici: C#, Razor / JS, Angular ve PL/SQL ayrıştırıcıları, SQLite kod grafı, ekran ⇄ tablo akışı, arayüz haritası, sayfa ve veri dosyalarının üretimi, Jira / publish / genel istatistik araçları |
| `domains/medical/` | Dört projeye (Clinical Management, E-Nabız, Material Management, CM Admin) özel ayrıştırma ve sekmeler; Jira paneli ve Genel sekmesinin kodu |
| `web/` | Ön yüz: sayfa iskeleti (`shell.html`), ortak JavaScript ve CSS, etkileşimli kılavuz sayfası |
| `server/` | Sunucu: zamanlanmış işler ve yayın, API, yapay zekâ test / dokümantasyon koşturucusu, tarayıcı ve veritabanı MCP sunucuları, Docker'daki Playwright tarayıcısı, nginx örneği, Claude talimatları |
| `tests/` | Kural testleri, yerleşim testi, çıktı karşılaştırma |

Komutlar `python -I src/codemap.py --help` ile listelenir. Gerçek kaynaklar (kod repoları, veritabanı, Jira, sunucu) bu depoda yoktur:
kod onlar olmadan graf üretmez; kök klasördeki sayfa sahte örnek veriyle çalışır. Kopya kurum verisi içermez: veri ve üretilmiş veri
dosyaları, ekran görüntüleri, notlar ve iç belgeler alınmamış; sunucu, adres, şema, veritabanı nesnesi, kişi ve madde adları sahte
karşılıklarıyla değiştirilmiştir (ekip ve publish listeleri örnek kişilerdir). Anahtar ve şifre değeri yoktur, yalnız adları geçer.

Kaynak kodun sahibi ve geliştiricisi: Mübarek ALBAYATI.
