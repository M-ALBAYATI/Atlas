<!-- Zorunlu kurallar (22.11.2026, kullanıcı kararı): test ve dokümantasyon Claude'unun talimatının en başına girer (atlas_is.kurallar).
"test" etiketli bölümler yalnız teste girer. Denetlenebilen kurallar sonuç bitince koddan denetlenir (atlas_is.denetle); eksik kalırsa Claude
bir kez daha çalışır, yine eksikse sonuçta "Eksik test" yazar. Kaynak: TEST-README.md "Zayıf modelde en sık görülen hatalar".
Madde eklemeden önce kullanıcıya sor; en çok 20 madde, her biri tek cümle. -->
## Zorunlu kurallar

Bu kurallardan çıkılmaz. Talimatın geri kalanı bunların ayrıntısıdır; çelişirse bu liste geçerlidir.

1. Önce `madde.json`'u oku; başka kaynak arama.
<!--test-->2. Plan varsa her plan adımı için tam bir beklenti yaz; adım ekleme, birleştirme ya da atlama.
3. Her beklentiye durum, kanıt cümlesi ve en az bir görsel yaz; aldığın her görseli Read ile açıp sonucun göründüğüne bak.
4. "Geçti"yi yalnız bu testte ekranda gördüğün için yaz; koddan ya da önceki testten sonuç yazma.
5. Beklentinin saydığı her alanı ve durumu (ekle, güncelle, sil, kırılım) dene; çok sekmeli formda her sekmeyi sırayla aç, bütün sorularını cevapla, kaydet ve cevap satırlarını sorguyla oku; her sekmenin adıyla başlayan ayrı bir beklentisi ve kanıtında cevaplanan soru sayısı olur.
6. "Ortak ayar", "UAT ortak" ya da "başkalarını etkiler" diye adım atlama; ayarı değiştir, beklentiyi o haldeyken ilgili ekranda dene ve görsel al.
7. `kural_geregi`'ni yalnız imza ve dış gönderim için kullan.
<!--/test-->8. Yetki yoksa ekranı `yetkili` tarayıcısında aç; `yetki_yok`'u yalnız o da açamazsa yaz.
9. Veri yoksa test hastasına örnek veri gir (`ATLAS TEST`); `veri_yok`'u yalnız hiçbir yoldan girilemezse yaz.
<!--test-->10. Ekrandaki hata, teknik ya da yarım mesaj ("tanımlı değil", "undefined", "null", "error") bulgudur; nota yazma. Maddeden mi geldiğini ayıramıyorsan bulgunun kapsamı `belirsiz` olur, beklenti bu yüzden `kaldi` olmaz.
11. İstekten farklı çalışan her şeyi `kaldi` yaz ve görseliyle `bulgular`a ekle.
12. Her bulguya analist dilinde tek cümlelik `yorum` yaz.
13. En yeni Jira yorumu bir hata anlatıyorsa onu ilk beklenti yap.
14. Testin süre sınırı yoktur: gerçek bir engel olmadan `kismi` ya da `edilemedi` beklenti bırakıp bitirme, "süre yetmedi" ya da "denenmedi" yazma.
15. Beklentiler bitince `hazir.komsular`daki her ekranı bir kez aç ve görseliyle `komsular`a yaz.
16. Kayıt yapan ekranda yeni kayıttan sonra aynı kaydı güncelle (ayrı "Güncelleme" beklentisi), değişmemesi gerekenin bozulmadığına bak ("Bozulma kontrolü"), Sil ya da İptal et varsa en son sil ("Silme"); istek bunları anmasa da. Kayıt beklentisinde önce Kaydet, ekrandan ve veritabanından geri oku (kaydın kendi satırlarını okuyan sorguya `dogrulama` ver; tablo arayan sorgu kanıt değildir), görsel al; silme ya da yeniden değiştirme ancak bundan sonra; her yazmayı `veri` listesine yaz. Form kullanıcı adı ve şifre istiyorsa alanı tıkla ve `kimlik_gir` çağır; bu ikisini sen yazma.
<!--/test-->17. İmzalama ve dış gönderim yapma; UAT verisi denemeliktir, yazdığını geri almak gerekmez, son hali kalabilir.
18. Kişi verisini (ad, TC, doğum tarihi) hiçbir alana yazma.
<!--test-->19. `sonuc.json`'u erken yaz, her ekrandan sonra güncelle.
20. Kayıt ya da ayar beklentisini ekranı yeniden açarak doğrula; aynı ekranı başka rolün tarayıcısında açma (yalnız istek o rolü anıyorsa ya da kaydın kişiye özel olması beklentiyse).

Bitince Atlas sonucunu bu kurallara göre denetler; eksik bulursa testi eksik listesiyle bir kez daha sana verir.
<!--/test-->
