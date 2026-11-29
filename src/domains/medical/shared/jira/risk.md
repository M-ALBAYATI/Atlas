# Hasta güvenliği: çok kritik ve kritik maddeler

Jira sekmesinde "Hasta güvenliği" görünümü ve madde kartlarındaki ✚ rozeti: hatası hastanın hayatını ya da sağlığını doğrudan etkileyen
maddeler ve CM ekranları. Ölçüt hatanın hastaya etkisi; kodun zorluğu değil. İki seviye, gerisi listede yok:

- **Çok kritik:** hatası kendiliğinden ve kesin olarak hastaya ulaşan az sayıda iş: mükerrer ya da kaybolan ilaç order'ı, kemoterapinin
  kendiliğinden kopyalanması, periyodik dozun yanlış günde verilmesi. Emin olunmayan her şey Kritik'e girer.
- **Kritik:** zarar olası ama arada bir kontrol adımı var (eczane, etkileşim ekranı, kan bankası, istasyon) ya da etkisi kesin değil.

Her satırın 10 üzerinden bir risk puanı var (Çok kritik 8-9, Kritik 5-7); 10 verilmez, liste puana göre sıralanır.

Bilgiyi yalnız gösteren ya da renklendiren, yalnız etiket, çıktı, charge ya da onay akışını değiştiren işler listeye girmez.

## Dosyalar

- `core/tools/jira_risk.py`: araç (`codemap.py jira-risk`); madde girdisini `jira_difficulty.py`'nin okuyucularından alır.
- `domains/medical/shared/jira/data/jira_risk.js`: `JRISK` (madde), `SRISK` (ekran view'ı): `["H" | "K", gerekçe, [kontroller], hash, puan 1-10]`,
  değilse `["-", "", [], hash]` (yalnız yeniden puanlanmasın diye); `SRISK_L`: ekran -> maddeler (maddenin CM commit'leri ekranın kendi
  dosyalarına dokunuyorsa; 3'ten çok ekranın ortak dosyaları sayılmaz).
- `domains/medical/shared/jira/jira_risk_tab.js`: görünüm (yalnız Çok kritik ve Kritik) ve rozet (`jrRb`, `jira.js` kartı çağırır).

## Komutlar

```
python -I codemap.py jira-risk todo "Aralık 2026" bekleyen.jsonl      # puansız ya da başlığı, açıklaması, commit'leri değişen maddeler ("" = bütün kapsamlar)
python -I codemap.py jira-risk scr-todo "Aralık 2026" ekranlar.jsonl  # kapsamın maddelerinin dokunduğu, puansız ya da tablo / prosedürü değişen ekranlar
python -I codemap.py jira-risk merge puanlar.json                     # {"DEMO-8941": ["H", "gerekçe", ["kontrol", ...], 8], "DEMO-2426": ["-"], "Views/x.cshtml": [...]}
python -I codemap.py jira-risk link                                   # ekran -> madde bağlarını yeniden kur
python -I codemap.py map
```

Çok kritik ve Kritik için gerekçe tek cümle ve maddeye özel, 2-4 somut test kontrolü; hasta adı, MRN, protokol no yazılmaz. Diğerlerine gerekçe yazılmaz.
Puanlanan madde, hash'i değişmedikçe yeniden puanlanmaz. Puanlanan kapsam: Aralık 2026 (8.11.2026).
