# Jira madde zorluk puanı ve performans sırası

Jira sekmesinde her maddenin yanında ◆ rozeti var: maddenin **zorluk puanı (1, 2, 3, 5, 8, 13)**, gerekçesi rozetin tooltip'inde. Ekip sekmesi
"Sıra: performans" ile açılır ve yazılımcıları bu puanlara göre sıralar. Puanları Claude verir; araç yalnız girdiyi hazırlar ve sonucu saklar.

## Dosyalar

- `core/tools/jira_difficulty.py`: araç (`codemap.py jira-zor`).
- `domains/medical/shared/jira/data/jira_difficulty.js`: puanlar, `JIRA_ZOR = {"DEMO-8941": [puan, "gerekçe", "hash"]}`. Haritaya `web/shell.html` ile girer.
- `domains/medical/shared/jira/jira.js`: rozet (`jrZb`), madde listesinde "Sıra: zorluk", Ekip'te "Sıra: performans" (`jtSc`, `JT_RANK`, `JT_ZHOW`).

## Komutlar

```
python -I codemap.py jira-zor todo "Aralık 2026" bekleyen.jsonl   # puan bekleyen maddeler ("" = bütün kapsamlar; Declined hariç)
python -I codemap.py jira-zor merge puanlar.json                  # {"DEMO-8941": [3, "gerekçe"], ...} -> jira_difficulty.js
python -I codemap.py map                                          # haritayı yeniden üret
```

`todo` yalnız hiç puanı olmayan maddeleri ya da başlığı, açıklaması veya commit listesi puanlandığından beri değişen maddeleri verir
(hash = başlık + açıklama + commit hash'leri). Bir kez puanlanan madde, değişmedikçe yeniden puanlanmaz.
Her satır: `k` anahtar, `a` proje, `m` modül, `t` başlık, `d` açıklama, `c` yorumlar, `n` harita notu, `kod` commit özeti.
`kod`: maddenin 8 repodaki commit'leri (`git log --all --no-merges --grep=DEMO-…`; CM, DB = KLN_DB, MM, MMWEB, EN = ENabizV3,
ENFE = ENabizFrontend, AD = CmWebAdminPresentation, ADAPI = WebApi): repo başına commit sayısı, değişen dosyalar (+eklenen/-silinen satır,
büyükten küçüğe), commit başlıkları. Aynı commit başka dala cherry-pick edildiyse bir kez sayılır.

## Nasıl puanlanır

Her madde için iki adım:

1. **Madde:** başlık, açıklama, yorumlar, harita notu okunur; ne istendiği çıkarılır ve akılda tutulur.
2. **Kod:** maddenin commit'lerinden işin gerçekte ne olduğu anlaşılır: hangi katmanlar (ekran cshtml/js, controller, servis, DAL, DB paketi),
   hangi projeler, yeni ekran mı küçük değişiklik mi. Madde metni eksik ya da belirsiz yazılmış olabilir; kodun son hali işin tamamını gösterir.
   Revize, düzeltme ve ek geliştirme commit'leri de maddenin işidir; yalnız revert edilen iş
   sayılmaz.

Puan **işin zorluğunu** ölçer: kaç ekran, servis, dış sistem, iş kuralı. Satır sayısı ve kodun karmaşıklığı puan değildir; kod yalnız işi anlamak
için okunur. Commit'i olmayan madde yalnız madde metninden puanlanır.

Yazılım ekiplerindeki göreli puanlama (story point) gibi her madde üç yönden tartılır ve aşağıdaki kalibrasyon maddeleriyle karşılaştırılır:
**kapsam** (kaç ekran, katman, proje), **iş kuralı ve entegrasyon** (hesaplar, yetki/şart dalları, dış sistem: E-Nabız, MM, servisler),
**belirsizlik ve risk** (eksik tarif, çok yeri etkileyen değişiklik, canlı veriye dokunan iş).

Ölçek story point gibi Fibonacci: yalnız **1, 2, 3, 5, 8, 13** verilir. İş büyüdükçe aralık açılır, çünkü büyük işte 7 mi 8 mi diye
kesin söylenemez, yalnız "8 mi 13 mü" denir. Arada kalan madde için şu soru sorulur: kalibrasyon maddelerinden hangisine daha yakın?

| Puan | Ne zaman |
|---|---|
| 1 | Metin, etiket, mesaj düzeltmesi |
| 2 | Tek alan, parametre, yetki, tek veri düzeltmesi |
| 3 | Tek ekranda değişiklik: gösterim, davranış, birkaç alan ya da küçük bir iş kuralı; ekran + DB |
| 5 | Yeni alan, form, rapor ya da pencere; ekran + servis + DB birlikte; birden çok ekranda yeni işlev |
| 8 | Birden çok ekran ya da modül, ya da bir dış sistem (E-Nabız, ERP, MIRTH, SGK, Medula); karmaşık kurallar |
| 13 | Yeni modül ya da süreç; birden çok sistemi kapsayan iş, mimari değişiklik, büyük veri taşıma |

8.11.2026'da eski 1-10 puanları çevrildi: 1→1, 2→2, 3-4→3, 5-6→5, 7-8→8, 9-10→13 (hash korundu, yeniden puanlanmadı).

Kalibrasyon örnekleri:

| Madde | Puan | Neden |
|---|---|---|
| DEMO-2605 Ajanda patoloji "Kritik" | 3 | Ajanda paketi, controller ve js'te küçük değişiklik; tek listede mevcut kayıttan etiket |
| DEMO-2059 Olay Sorgulama (OHAL) | 3 | Madde belirsiz; kod mevcut E-Nabız 261 paketine iki alan eklemiş |
| DEMO-5436 Finans hizmet parametreleri | 3 | Madde taşıma istiyor, kodda tek ekrana bölüm eklenmiş |
| DEMO-9550 Muhtelif işlemler geçmişi | 5 | Yeni pencere: MM API'de servis ve sorgu, web'de controller ve ekran |
| DEMO-3876 Persentil ekranı | 5 | Başlık yaş aralığı değişikliği, kodda ekran baştan yazılmış: 5 grafik, LMS referansı, SDS |
| DEMO-6438 OHAL ikonu revizesi | 8 | Başlık "revize", kodda olay/afet popup'ı, E-Nabız gönderimi, DB paketi; revizelerle hemşire paneli ve ajanda |

Gerekçe maddeye özel tek Türkçe cümle (~120 karakter): istenen gerçek iş ve neden bu puan. Puana göre kalıp metin ya da anahtar kelimeyle
puan veren script kullanılmaz; her madde okunur. Çok madde varsa 50'lik gruplar halinde çalışılır.

## Performans sırası (Ekip sekmesi)

Yalnız yazılımcılar (Developer). Analist, Tester, müdür ve direktör sıralanmaz.
Performans = kişinin tamamlanan (Test, UAT, PRELIVE, Done) maddelerinin zorluk toplamı × unvan katsayısı; büyük olan üstte, eşitse kıdemli unvan önce. Devam eden ve Declined maddeler sayılmaz.
Daha önce Test'e gitmiş, sonra geri dönmüş madde (Fail Test, In Progress ...) yapılmış sayılır: `jira.py` changelog'dan bulur ve maddeye `wt:1` yazar
(`python -I codemap.py jira --was-test "Aralık 2026"`; yeni çekilen maddelerde otomatik).
Bekleyen maddeler de puanlanır (madde içeriğinden, varsa o ana kadarki koddan); kartta `→` hepsi yapılırsa gelecek performansı gösterir.

| Unvan | Katsayı |
|---|---|
| Analist Yazılımcı | 1,3 |
| Yazılım Uzmanı | 1,2 |
| Yazılım Uzman Yardımcısı | 1,0 |
| Stajyer | 0,9 |

Unvanlar `jira.js` içindeki `JT_TITLES`'tan gelir. Kartta rozet performansı gösterir; tooltip'te ortalama zorluk, tamamlanan madde sayısı ve
hesap (ör. `177 × 1,3 (Analist Yazılımcı) = 230`) yazar.
