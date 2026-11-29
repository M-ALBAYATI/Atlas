// Ekip verisi (elle düzenlenir): test ekibi, ekip dışı kişiler, unvanlar ve performans katsayıları. Örnek (sahte) kişiler.
const JT_TEST=['Ayşe Kaya','Burak Demir','Selin Aydın'],JT_OUT=['Okan Tekin'];
const JT_TEST_PROJE={cm:['Ayşe Kaya','Burak Demir','Selin Aydın'],en:['Ayşe Kaya','Selin Aydın'],ad:['Burak Demir'],mm:['Selin Aydın']};
const JT_ATLAS_TEST=['Deniz Arslan','Elif Koç'];
const JT_ATLAS_TAM=['Can Yıldırım'];
const JT_TITLES={'ayşe kaya':'Uygulama Destek Sorumlusu','burak demir':'Uygulama Destek Sorumlusu','selin aydın':'Uygulama Destek Uzmanı',
  'emre şahin':'Yazılım Müdürü','merve çelik':'Analist Yazılımcı','kerem doğan':'Yazılım Uzmanı','can yıldırım':'Yazılım Uzman Yardımcısı',
  'deniz arslan':'İş Analisti','elif koç':'İş Analisti','okan tekin':'Proje Yönetim Sorumlusu','pelin kurt':'Bilgi Sistemleri Direktör Yardımcısı'};
const JT_RANK=[[/direktör/i,1.5],[/müdür/i,1.4],[/analist yazılımcı|iş analisti/,1.3],[/uzmanı$/i,1.2],[/sorumlusu/i,1.1],[/uzman yardımcısı/i,1],[/stajyer/i,.9]];
