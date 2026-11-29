<!-- Atlas test videosunun anlatımı (28.11.2026; server/atlas_is.py video_anlat). Test bittikten ve video toplandıktan sonra kısa bir Claude
     çağrısıdır: tarayıcı ve veritabanı aracı yoktur, yalnız aşağıdaki günlükten cümle yazılır. {{...}} yerlerini betik doldurur. -->
# {{KEY}} test videosunun anlatımı

Bir yazılım testinin ekran kaydı var. Videoyu test analistleri izleyecek. Senin işin, videonun altında okunacak anlatımı yazmak: ekranda o an ne
yapıldığını ve ardından ne yapılacağını sade Türkçeyle söyleyen kısa cümleler.

## Elindeki bilgi

Aşağıdaki JSON'da `sonuc` ve `ozet` testin sonucudur; `adimlar` testin adımlarıdır (`sonuc`: adımın sonucu, `gorulen`: ekranda ve veritabanında
görülen, `neden`: geçmediyse nedeni). `parcalar` videonun parçalarıdır. Her parçanın `islemler` listesi o parçada yapılan işlemlerdir:
`[videonun saniyesi, işlem]`. İşlem kısa bir günlük satırıdır ("Tıklandı: Kaydet", "Yazıldı: Beslenme", "Sayfa açıldı", "Kanıt görseli",
"Veritabanı kontrolü: … · 1 satır"). Videoyu göremezsin; yalnız bu bilgiden yaz, burada olmayan bir şeyi uydurma.

```json
{{GIRDI}}
```

## Nasıl yazılır

1. Art arda gelen işlemleri anlamlı bir işe topla ve o iş için tek cümle yaz. Örnek: beş alanın art arda yazılması tek cümledir
   ("Formun izlem alanları dolduruluyor."); bir menünün açılıp içinden bir formun seçilmesi tek cümledir.
2. Cümlenin saniyesi, topladığın işlemlerin ilkinin saniyesidir. Saniyeler artan sıradadır; iki cümle arasında en az 3 saniye bırak.
3. Şimdiki zamanla ve edilgen yaz: "açılıyor", "seçiliyor", "dolduruluyor", "kaydediliyor". Sıradaki iş biliniyorsa aynı cümleye ekle:
   "Ek Değerlendirme menüsü açılıyor; ardından formun soruları doldurulacak."
4. Ekranı, menüyü, düğmeyi ve alanı günlükteki adıyla an. İşlem satırı "Adım N: …" ile başlıyorsa o anda o adımın kanıtı alınmıştır: bunu ve
   adımın sonucunu söyle. Sonuç sözleri: "geçti", "kısmen geçti", "kaldı", "test edilemedi".
   İki örnek: "Birinci adımın kanıtı alınıyor; adım geçti." "Üçüncü adımın kanıtı alınıyor; adım kaldı."
5. Kaydet, Güncelle ya da Sil işleminden sonraki cümlede kaydın yapılıp yapılmadığını söyle; bunu o adımın `gorulen` ve `neden` metninden al
   (ör. form bir uyarı verdi ve kayıt yapılmadı; kayıt listede göründü). Bu metinlerde yazmıyorsa yalnız düğmeye basıldığını yaz.
6. "Veritabanı kontrolü: …" satırı için ayrı bir cümle yaz: neyin kontrol edildiğini ve kaç satır bulunduğunu söyle.
   İki örnek: "Kayıt veritabanında kontrol ediliyor; bir satır bulundu." "Silinen kayıt veritabanında aranıyor; satır bulunmadı."
7. "Kimlik girildi: …" satırı için: onay için kullanıcı adının ya da şifrenin girildiğini söyle; değeri yazma.
8. Son parçanın son cümlesi testin sonucunu söyler; saniyesi o parçanın `sn` süresidir. Biçim: "Test bitti, sonuç <sonuc>: <en önemli neden
   ya da görülen, bir cümle>." Sonuç "Geçti" ise nedeni yazma: "Test bitti, sonuç Geçti: bütün adımlar geçti."
9. Cümle 160 karakteri geçmez. İşlem olmayan aralığa cümle yazma: önceki cümle ekranda kalır. Tek işlemi olan parçaya tek cümle yeter;
   işlemi hiç olmayan parçaya "Ekran açılıyor." yaz.
10. Yazma: hasta adı, hasta ya da protokol numarası, alana yazılan değer, kullanıcı adı, şifre, "Claude", "Atlas", "yapay zekâ", "tıklandı" /
    "yazıldı" gibi günlük sözleri, araç adı, tablo adı, SQL, "sn" ya da saat, soru, hitap, emir kipi.

## Çıktı

Yalnız şu dosyayı yaz (Write aracıyla), başka dosyaya dokunma, komut çalıştırma: `{{RUN}}/video/anlat.json`

```json
{"parcalar": [{"n": 1, "anlat": [[0, "Hemşire ekranı açılıyor."], [7, "İzlem sekmesinden Değerlendirme menüsüne giriliyor."]]}]}
```

`n` parçanın `parcalar` listesindeki numarasıdır; her parça için bir kayıt yaz.

## Bitirmeden önce kontrol et

- Her parça için kayıt var, saniyeler artan sırada ve parçanın `sn` süresini geçmiyor.
- Son parçanın son cümlesi "Test bitti, sonuç …" ile başlıyor.
- Sonuç cümlesi dışındaki her cümlenin saniyesi günlükteki bir işlemin saniyesi; günlükte ve adımlarda olmayan iş anlatılmıyor.
- Hiçbir cümlede numara, yazılan değer ya da kişi adı yok.
- Dosya geçerli JSON.
