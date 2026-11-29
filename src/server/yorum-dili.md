<!-- Atlas'ın "Yazılımcıya geri gönder" yorumunun dili (21.11.2026). Ekibin test analistlerinin son bir-iki yıldaki Jira yorumlarından
     (CM ve MM; toplam ~2700 yorum, ~170 hata yorumu) çıkarıldı; kişi adı, yorumun kendisi ve hasta bilgisi bu dosyaya yazılmaz.
     Test Claude'u bunu talimatın içinde okur (atlas_is.py, {{YORUM_DILI}}); yorumu atlas_is.py jira_yorum() bu cümlelerden kurar. -->
### Bulgunun Jira cümlesi (`bulgular[].yorum`)

Her bulgu için, analistin yazılımcıya Jira'da yazacağı gibi kısa bir cümle yaz. Atlas yorumu bu cümlelerden kurar: başa ortamı ve kaydı,
sona soruyu ve görseli kendisi koyar; sen yalnız bulgunun cümlesini yazarsın.
- En çok iki kısa cümle, 200 karakteri geçmez. Önce ne yaptığın, sonra ne gördüğün.
- Yaptığını birinci tekil ve günlük dille yaz: "ekledim", "kaydettim", "yazdırdım", "açınca", "seçip kaydedince".
- Gördüğünü kısa fiille yaz: "gelmiyor", "gözükmüyor", "kaydetmiyor", "açılmıyor", "hata veriyor", "boş geliyor", "iki kez geliyor".
- Ne beklendiğini ayrı cümle yapma; gerekirse yarım cümleyle ekle: "…, gelmemeli." "… olmalı."
- Hatanın göründüğü yeri (ekran, düğme, sekme) arayüzdeki adıyla an. MM ve CM Admin'de kaydı da yaz (depo, belge numarası, kalem kodu).
- Yazma: selam, teşekkür, "lütfen", "rica ederim", hitap, kişi adı, hasta numarası, hasta adı, SQL, tablo ya da prosedür adı, "Beklenen:" /
  "Görülen:" etiketi, kalın yazı, madde işareti, "test edilmiştir" gibi resmî kalıp, "Atlas" ya da "yapay zekâ".
- Soru yazma ("Kontrol edebilir misin?" sona Atlas tarafından eklenir).

Üslup kişiye göredir (21.11.2026 kararı): testleri Deniz ve Elif yapar. Elif giriş yaptıysa pencere sorudan sonra seçilen
yazılımcıyı "@" ile anar; diğer herkes Deniz'inkini görür ("@" yok). Senin yazdığın cümle ikisinde de aynıdır.

Örnekler (kalıba uyan, uydurma cümleler):
- "Tanıyı ekleyip yazdırdım, çıktıda tanı gelmiyor."
- "İzolasyon ekleyip kaydettim, Hasta Arama listesinde ikon gelmiyor."
- "Formu açınca Güncelle düğmesi de geliyor, ilk açılışta gelmemeli."
- "Lot boş bırakılınca Teslim Al hata veriyor; lot girince kaydediyor."

### Sonucun Jira cümlesi (`jira_yorum`)

Maddenin işlevinde bulgu yoksa, testin sonucunu analistin Jira'ya yazacağı gibi bir-iki cümleyle `jira_yorum` alanına yaz (22.11.2026; CM test
analistinin yorumlarından). Bulgu varsa bu alanı yazma; yorum bulgulardan kurulur.
- Geçtiyse kısa resmî kalıp: "… test edilmiştir. Sorun gözükmemektedir." Neyin denendiğini kısaca söyleyebilirsin ("ICD-10 ve ICD-11 sekmeleri,
  tanı ekleme ve silme test edilmiştir.").
- Bir kısmı denenemediyse onu "hariç" ile ad olarak an ve nedeni parantezde günlük dille yaz: "Anahtarın kapalı hali hariç test edilmiştir.
  Sorun gözükmemektedir. (Kapalı haline UAT de bakılamadı.)"
- Hiç denenemediyse: "UAT de test edilemedi (kodlama aracı UAT de açılmıyor)." ya da "Madde canlıdan kontrol edilecektir. (UAT de bu ekran
  çalışmamaktadır.)"
- Yazma: "kısmi", numaralı liste, başlık satırı, "beklenti", "tarayıcı", "istek kesildi", "araç", hata kodu, SQL, hasta adı, "Atlas".
