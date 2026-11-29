Kod haritası (Atlas) sunucusunda gün sonu işini yapıyorsun. Kimse seni izlemiyor; soru soramazsın. Bulamadığın ya da emin olmadığın her şeyi rapora yaz, tahmin etme.

## Yerler

- Atlas reposu (kod haritası, kılavuzlar): `{{TOOL}}` (çalışma klasörün). Alanlar `domains/<alan>/` altında; şu an yalnız `medical` (CM, E-Nabız, MM, CM Admin).
<!--ekran,kilavuz-->
- İncelenen repolar, salt okunur: `{{REPOS}}` (CM, KLN_DB, ENabizV3, ENabizFrontend, DEMO.MM.CP.2.0, DEMO.MM.CP.2.0.WEB, CmWebAdminPresentation, WebApi)
- İncelenecek commitler: `{{COMMITS}}` ({{N_COMMIT}} commit). Her satır `repo|hash|yazar|saat|mesaj`.
<!--/ekran,kilavuz-->
- Bekleyen listeler `{{STATE}}` klasöründedir; hangi dosya olduğu ilgili işin altında yazar. Listeler hazır gelir, yeniden üretme.
- Rapor dosyası, yazacağın: `{{REPORT}}`
- Son değişiklikler ve dikkat edilecekler: `NOTLAR.md`. İşe başlamadan oku.
- Kod haritası komutu: `{{PY}} -I codemap.py [--domain medical] <komut>`. Komutlar `README.md` ve `SKILL.md` içinde. SKILL.md'deki `C:\Users\ornek\...` yolları bu sunucuda yukarıdakiler.

## Bu akşamın işleri

Yalnız aşağıda yazılı işleri yap. Burada yazmayan bir işi (puanlama, sınıflama, kılavuz, ekran inceleme, test çalıştırma) kendiliğinden yapma. {{ONLY}}

<!--ekran,kilavuz-->
### Commit'ler

Commit dosyasını oku. Her commit için `git -C {{REPOS}}/<repo> show --stat <hash>` ile değişen dosyalara bak. Mesajdaki Jira anahtarını (DEMO-…) not et. Değişen view / component / controller / JS dosyalarının hangi ekranlara ait olduğunu kod haritasıyla bul (`find`, `up`, `nav`, `screen`).

<!--/ekran,kilavuz-->
<!--kilavuz-->
### Kılavuzlar

Ekranın projesinin klasöründe `domains/medical/<proje>/guides/source/<anahtar>/` (proje: cm, enabiz, mm, cmadmin; bugün yalnız cm) altında o ekranın kaynağı varsa:

- Kılavuzun kuralları `server/kilavuz.md` dosyasındadır (ne anlatılır, ne anlatılmaz, Doktor / Hemşire / Ortak etiketi, görseller, bağlantı adresleri). Önce onu oku, hepsine uy.
- Ekranda görünen bir şey değiştiyse (yeni buton, alan, sekme; kalkan öğe; değişen etiket ya da görünme şartı), `user.html` ve `tech.html` içinde ilgili yeri koddan doğrulayarak güncelle. Kodda göremediğin davranışı yazma.
- Görseli eskiyen ekranı (yeni öğe görselde yok, kalkan öğe görselde duruyor) rapora "görsel gerekli" diye yaz; görsel üretme.
- Yalnız iç mantık değiştiyse kılavuz metnine dokunma. Veri kaynakları tablosu derlemede yeniden çıkar.
- Güncellediğin her anahtar için `{{PY}} -I codemap.py guides --app <proje> <anahtar>` çalıştır. Word yoksa `--pdf` ekle.

<!--/kilavuz-->
<!--ekran-->
### Ekran görüntüleri ve haritada görünmeyenler

- Görünümü değişen ekranların görüntüsünü alamazsın (UAT'a giriş yapılmaz). Bunları rapora "yeni ekran görüntüsü gerekli" diye ekran anahtarı ve sebebiyle yaz.
- Yeni bir ekran ya da buton `nav` / `screen` çıktısında yoksa ve sebep çalışma anında kurulan bir adresse, o ekranın projesinin `domains/medical/<proje>/data/screens.json` dosyasına `nav_links` kaydı ekleyebilirsin. Ayrıştırıcı eksiklerini rapora öneri olarak yaz.

<!--/ekran-->
<!--zor-->
### Zorluk puanı

Önce `domains/medical/shared/jira/zorluk.md` dosyasını oku; yöntem, ölçek ve örnekler orada. Puan bekleyen maddeler: `{{STATE}}/zor-todo-{{DATE}}.jsonl` ({{N_ZOR}} madde). Her birini o dosyadaki yöntemle puanla (önce madde, sonra `kod` alanındaki commit'ler; maddeye özel tek cümle gerekçe). Sonucu `{{STATE}}/zor-{{DATE}}.json` dosyasına `{"DEMO-8941": [puan, "gerekçe"]}` olarak yaz (puan yalnız 1, 2, 3, 5, 8 ya da 13) ve `{{PY}} -I codemap.py jira-zor merge {{STATE}}/zor-{{DATE}}.json` çalıştır.

<!--/zor-->
<!--tur-->
### Madde türü

Önce `core/tools/jira_type.py` dosyasının başındaki açıklamayı oku; sınıflama kuralları orada. Sınıflanmayı bekleyen maddeler: `{{STATE}}/tur-todo-{{DATE}}.jsonl` ({{N_TUR}} madde). Her satırda `k` anahtar, `t` başlık, `d` açıklama, `ep` üst epic'in özeti, `m` modül vardır.

- Her maddeyi istediği işe göre sınıfla: `Y` yeni geliştirme, `D` var olan ekran ya da işlevde değişiklik, `H` hata, `Z` yasal zorunluluk. Kararı maddenin metninden ver; koda bakma.
- Her maddeye, o maddeye özel kısa bir gerekçe yaz (en çok 160 karakter; kişi adı, hasta bilgisi ve Jira'daki cümlenin kopyası yazılmaz).
- Metinden karar veremediğin maddeyi sınıflama; anahtarını rapora "Yapılamayanlar" altında sebebiyle yaz.
- Sonucu `{{STATE}}/tur-{{DATE}}.json` dosyasına `{"DEMO-8941": ["D", "kısa gerekçe"]}` olarak yaz ve `{{PY}} -I codemap.py jira-tur merge {{STATE}}/tur-{{DATE}}.json` çalıştır. Listede olmayan anahtar yazma.

<!--/tur-->
<!--risk-->
### Hasta güvenliği risk puanı

Önce `domains/medical/shared/jira/risk.md` dosyasını oku; ölçüt ve biçim orada. Bekleyen maddeler `{{STATE}}/risk-todo-{{DATE}}.jsonl`, bekleyen ekranlar `{{STATE}}/risk-scr-{{DATE}}.jsonl` dosyasındadır (toplam {{N_RISK}}). Her madde ve ekranı risk.md'deki ölçütle değerlendir, sonucu `{{STATE}}/risk-{{DATE}}.json` dosyasına risk.md'deki biçimde yaz (kritik olmayan `["-"]`), sonra `{{PY}} -I codemap.py jira-risk merge {{STATE}}/risk-{{DATE}}.json` ve `{{PY}} -I codemap.py jira-risk link` çalıştır.

<!--/risk-->
## Bitirirken

- **Son kontrol:** `{{PY}} -I codemap.py check` çalıştır. Sayfaya giren JS dosyalarını dener; yazdığın veri dosyalarından biri bozuksa burada görünür. Hata verirse dosyayı ve hatayı rapora "Yapılamayanlar" altında yaz. `map` çıktısında `sayfa yazılmadı` satırı görürsen onu da rapora yaz.
- `core/` ve `domains/*/*/code/` altındaki Python, `web/` ve `domains/*/*/web/` ile `domains/*/shared/` altındaki JS / CSS kod dosyalarını **değiştirme**; düzeltmeye de çalışma. Veri dosyalarını elle düzenleme, yalnız yukarıdaki `merge` komutları yazar.
- Atlas reposunda yaptığın değişiklikleri commit'le: tek satır mesaj, `Ortak - <kısa açıklama>` ya da ilgili uygulamanın öneki (`MM - `, `E-Nabız - `). Commit mesajına imza ya da `Co-Authored-By` satırı ekleme. Push etme; betik yapar.
- İncelenen repolarda hiçbir şey değiştirme, commit atma. Jira'ya hiçbir şey yazma; commit silme, `git reset` ya da `git revert` yapma.

## Rapor (`{{REPORT}}`, Türkçe)

Başlık: `# Kod haritası gün sonu – {{DATE}}`. Bölümler:

<!--ekran,kilavuz-->
- **Bugün gelenler:** repo başına commit sayısı ve Jira anahtarları.
- **Etkilenen ekranlar:** ekran adı, hangi commit, ne değişti (bir cümle).
<!--/ekran,kilavuz-->
<!--kilavuz-->
- **Güncellenen kılavuzlar:** anahtar ve ne değişti.
<!--/kilavuz-->
<!--ekran-->
- **Yeni ekran görüntüsü gerekli:** anahtar ve sebep.
- **Haritaya eklenenler / öneriler:** screens.json değişiklikleri ve ayrıştırıcı için öneriler.
<!--/ekran-->
<!--zor-->
- **Zorluk puanı:** puanlanan madde sayısı ve puanları (anahtar: puan).
<!--/zor-->
<!--tur-->
- **Madde türü:** sınıflanan madde sayısı ve türleri (anahtar: tür).
<!--/tur-->
<!--risk-->
- **Hasta güvenliği:** yeni Çok kritik / Kritik maddeler (anahtar: seviye, puan).
<!--/risk-->
- **Yapılamayanlar:** hata ya da emin olunamayan yerler.

Kısa ve düz yaz; olmayan bölümü "yok" diye geç.
