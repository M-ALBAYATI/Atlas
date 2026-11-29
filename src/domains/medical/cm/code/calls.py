"""CM's calls to outside APIs, one by one (map: CM "Dış bağlantılar" -> card -> "Servis çağrıları"). Read by bridge.py.

Read from the code by hand (2026-11-07): the action, the class that builds the request and the DB package the address, the body values
and the credentials come from. Each call becomes r[9] of a row, in MM's format (domains/medical/mm/code/bridge.py) plus a few fields:
  n  what the call does            v  verb (GET / POST / DELETE; '' = a page opened in the browser, no cURL)
  u  host + base path              p  path after it (query string with {{variables}} for the values)
  hs where the host comes from (fixed address, web.config key, KLINIK.FACILITY_PARAM, KLINIK.T_APP_CONFIG, a DB package)
  H  headers [[name, value]]; secrets as Postman variables ({{ussSifre}}), never their values
  t  token / identity: what goes and where it is read from (endpoint, DB table / package, config key); never the value
  tk short token label on the call's line   b  body: one field per line, "field: where its value comes from"
  j  sample body (JSON, XML or form text) for cURL / Postman   ct  its Content-Type
Location: f = file under the repo (CM/… or KLN_DB/…), a = regex for the call's line in it; the row's screens come from the method around that line.
A value the code does not show is written "koddan çıkarılamadı"; nothing here is guessed.
"""

CX = 'koddan çıkarılamadı'
# ---- shared parts ---------------------------------------------------------------------------------------------------------------
USS_H = [['Accept', 'application/json'], ['KullaniciAdi', '{{ussKullaniciAdi}}'], ['Sifre', '{{ussSifre}}'], ['UygulamaKodu', '{{uygulamaKodu}}']]
APPCODE = 'UygulamaKodu: kodda sabit Bakanlık uygulama kodu (her çağrıda aynı; değer yazılmadı)'
SRC_DPT = ('KLINIK.PKG_EHR_BASE_ISTEM.GETIR_HEKIM_HASTA_TC (GetDoctorAndPatientTc) → '
           'SO_SUBE_USERNAME_SIFRE.USS_KULLANICI_ADI / USS_SIFRE, FACILITY_ID = oturumdaki şube')
SRC_UP = ('KLINIK.PKG_EHR_MEDULA_FTR.GETIR_USERNAME_SIFRE (GetUsernameAndPass) → '
          'kisi329@example.com / USS_SIFRE, FACILITY_ID = oturumdaki şube')
SRC_CKYS = ('KLINIK.PKG_EHR_MEDULA_SERVIS.GETIR_MEDULA_YARDIMCI_SERVICES (GetDoctorMedulaInfo) → '
            'kisi329@example.com / USS_SIFRE (CKYSUSERNAME / CKYSPASSWORD)\n'
            "Dikkat: prosedürde FACILITY_ID = '48' sabit yazılı; oturumdaki şube kullanılmıyor")


def uss(src):
    return ('Gönderim: KullaniciAdi, Sifre ve UygulamaKodu başlıkları (Bearer token yok)\n'
            f'KullaniciAdi / Sifre: {src}\n{APPCODE}')


HASTA_TC = 'PATIENT_GENEL.TCKIMLIK_NO (GETIR_HEKIM_HASTA_TC, hasta no ile)'
HEKIM_TC = 'PERSONNEL.TCKIMLIK_NO (GETIR_HEKIM_HASTA_TC, oturumdaki personel)'
USS_HOST = 'https://ussservis.saglik.gov.tr/api/'
HS_FIX = 'sabit adres (kodda)'
HS_USS = 'web.config UssServiceSaglikGovTrUrl'
NOAUTH = 'Kimlik gönderilmiyor (token, kullanıcı ya da anahtar başlığı yok).'

WSSE = ('<soapenv:Envelope xmlns:soapenv="http://schemas.xmlsoap.org/soap/envelope/" xmlns:ser="{ns}">\n'
        '  <soapenv:Header>\n'
        '    <wsse:Security xmlns:wsse="http://docs.oasis-open.org/wss/2004/01/oasis-200401-wss-wssecurity-secext-1.0.xsd">\n'
        '      <wsse:UsernameToken>\n'
        '        <wsse:Username>{{{{{u}}}}}</wsse:Username>\n'
        '        <wsse:Password Type="http://docs.oasis-open.org/wss/2004/01/oasis-200401-wss-username-token-profile-1.0#PasswordText">{{{{{p}}}}}</wsse:Password>\n'
        '      </wsse:UsernameToken>\n'
        '    </wsse:Security>\n'
        '  </soapenv:Header>\n'
        '  <soapenv:Body>\n'
        '    <ser:{op}>\n'
        '      <arg0>\n{body}\n      </arg0>\n'
        '    </ser:{op}>\n'
        '  </soapenv:Body>\n'
        '</soapenv:Envelope>')


def soap(ns, op, fields, u='medulaKullanici', p='medulaSifre'):
    return WSSE.format(ns=ns, op=op, u=u, p=p, body='\n'.join(f'        <{f}>{v}</{f}>' for f, v in fields))


SOAP_H = lambda op: [['Content-Type', 'text/xml; charset=utf-8'], ['SOAPAction', f'"{op}"']]
NS_ECZ, NS_OPT, NS_SO, NS_GSS = ('http://servisler.ws.eczane.gss.sgk.gov.tr', 'http://servisler.ws.optik.gss.sgk.gov.tr',
                                 'http://servisler.ws.so.gss.sgk.gov.tr', 'http://servisler.ws.gss.sgk.gov.tr')
MEDULA_USER = ('Gönderim: SOAP WS-Security UsernameToken (şifre düz metin, PasswordText)\n'
               'Kullanıcı / şifre: kullanıcının kendi Medula hesabı, KLINIK_ADM.PKG_ADM_BASE_KULLANICI.GETIR_MEDULA_KULLANICI → '
               'MEDULA_INTEGRATION.SW_1 / SW_2 (CER_HIZMETKODU = oturumdaki personel); ekran bunu yükleyip istekle geri gönderir (MedulaUser / MedulaPass)')
MEDULA_DOC = ('Gönderim: SOAP WS-Security UserName (WCF, Message güvenliği)\n'
              'Kullanıcı / şifre: KLINIK.PKG_EHR_MEDULA_SERVIS.GETIR_MEDULA_YARDIMCI_SERVICES (GetDoctorMedulaInfo) → '
              'MEDULA_INTEGRATION.SW_1 / SW_2 (onaylayan hekimin hizmet kodu)')
OGN_FORM = ('client_id=ogn.sbys.api&grant_type=client_sbys&UserName={{ckysKullanici}}&Password={{ckysSifre}}'
            '&ApplicationCode={{uygulamaKodu}}&DoctorIdentityNumber={{hekimTc}}&PatientIdentityNumber={{hastaTc}}')
OGN_TOKEN = ('Önce https://ogn.saglik.gov.tr/connect/token (OGN) çağrılır, dönen access_token kullanılır\n'
             'Gönderim: Authorization: Bearer <access_token>\n'
             f'Token isteğindeki kullanıcı / şifre: {SRC_CKYS}\n{APPCODE.replace("UygulamaKodu", "ApplicationCode")}')

CALLS = [
    # ===== E-Nabız API (CM -> ornek.com): HTTP rows of ENabizService, matched by method (r[9] added in bridge._http)
    dict(m='EndMaternity', n='Gebelik sonlandırmayı E-Nabız üzerinden bakanlığa gönder', v='POST', u='https://ornek.com/api',
         p='/PregnancyResult/{{hastaKayitId}}/AtlasDirectSend', hs='web.config ENabizApiService (+ "api")', H=[], tk='yok', t=NOAUTH,
         b='Gövde yok (istekteki parametreler silinip boş POST gider).\nAdresteki hastaKayitId: ENabiz DAL Prepare101 → GetPatientRegistryId '
           '(E-Nabız hasta kayıt no; hasta no + geliş no ile, ENABIZ.E_NABIZ_PATIENT_RECORD_101)'),
    dict(m='SendMessageToENabiz', n="E-Nabız'a hasta mesajı gönder", v='POST', u='https://ornek.com/api', p='/Message/Add',
         hs='web.config ENabizApiService (+ "api")', H=[['Content-type', 'application/json']], tk='SecretKey',
         t='Başlıkta kimlik yok; body\'deki SecretKey alanı gider\nSecretKey: kodda sabit (EnabizMessageModel.SecretKey, ENabizDataModel.cs; değer yazılmadı)',
         b='{\n  MessageDetail: ekrandan (mesaj metni),\n  MessageDate: ekrandan,\n  MessageType: ekrandan,\n  PatientId: ekrandan (hasta no),\n'
           '  VisitNo: ekrandan (geliş no, gelişler EhrController GetGelisler ile yüklenir),\n  FacilityCode: VisitNo\'nun ilk 2 hanesi (şube),\n'
           '  SecretKey: kodda sabit\n}',
         j='{\n  "MessageDetail": "",\n  "MessageDate": "",\n  "MessageType": 0,\n  "PatientId": "",\n  "VisitNo": "",\n  "FacilityCode": "",\n  "SecretKey": "{{enabizMesajAnahtari}}"\n}'),
    dict(m='SendIncidentDisaster', n='Olay / afet bilgisini E-Nabız üzerinden bakanlığa gönder (paket 261)', v='POST', u='https://ornek.com/api',
         p='/IncidentDisaster/{{patientRegistryId}}/Send261', hs='web.config ENabizApiService (+ "api")', H=[], tk='yok', t=NOAUTH,
         b='Gövde yok.\nAdresteki patientRegistryId: SaveDisasterRecord (EhrAPI) sonucunun ResultText\'i (E-Nabız hasta kayıt no)'),
    dict(m='DeleteIncidentDisaster', n="Olay / afet bildirimini E-Nabız'dan sil", v='DELETE', u='https://ornek.com/api',
         p='/IncidentDisaster/{{patientRegistryId}}/DeleteFromENabiz', hs='web.config ENabizApiService (+ "api")', H=[], tk='yok', t=NOAUTH,
         b='Gövde yok.\nAdresteki patientRegistryId: ekrandan (DisasterRecordQueryModel.PatientRegistryId); yalnız StatusId = 2 (gönderilmiş) kayıtta çağrılır'),
    # HSYS: the screen asks E-Nabız for a HSYS token, then opens HSYS in a new window
    dict(key='HTTP GET /api/auth/hsystoken', disp='GET /api/Auth/HsysToken', f='CM/AtlasPlus.Web/Views/Core/ERaporMenu.cshtml', a=r'api/Auth/HsysToken',
         n='HSYS aşı ekranı için token al (E-Nabız aracılığıyla)', v='GET', u='https://ornek.com/api',
         p='/Auth/HsysToken?facilityCode={{subeKodu}}&personnelCode={{personelKodu}}', hs='sabit adres (Razor sayfasında, tarayıcı çağırır)', H=[], tk='HSYS',
         t='CM\'den E-Nabız\'a kimlik gitmez (uç AllowAnonymous)\nE-Nabız tarafı: https://hsysservices.saglik.gov.tr/api/covid19asi/GetHbysAsieToken\'a '
           'POST; applicationcode başlığı E-Nabız kodunda sabit; KurumKodu / ESaglikPassword ENABIZ.SS_SO_SUBE_USERNAME_PASS (şube), DoktorTckn / Ad / Soyad personel tablosundan '
           '(ElectronicReportApplicationService.GetHsysVaccineUrl)\nSonra tarayıcı https://hsys.saglik.gov.tr/account/HsysAuthHbysAsie?token=<token> açar',
         b='Gövde yok.\nAdresteki facilityCode: oturumdaki şube kodu; personnelCode: oturumdaki personel kodu (SessionHelper)',
         sc=['e-Rapor menüsü', 'Hızlı erişim menüsü']),

    # ===== USS (ussservis.saglik.gov.tr)
    dict(s='USS (Ulusal Sağlık Sistemi)', pv='Sağlık Bakanlığı', f='CM/AtlasPlus.Web/Controllers/EhrController.cs', a=r'EnabizDoktorErisim/GetToken\?HastaTc=" \+ patientTc \+ "&HekimTc=" \+ doctorTc \+ "&SYSTakipNo',
         n="Hekimin hastanın e-Nabız kaydını açması için erişim token'ı", v='GET', u=USS_HOST,
         p='EnabizDoktorErisim/GetToken?HastaTc={{hastaTc}}&HekimTc={{hekimTc}}&SYSTakipNo={{sysTakipNo}}&HastaneRefNo={{hastaneRefNo}}', hs=HS_FIX, H=USS_H, tk='KullaniciAdi/Sifre',
         t=uss(SRC_DPT), b=f'Gövde yok; değerler adreste:\n  HastaTc: {HASTA_TC}\n  HekimTc: {HEKIM_TC}\n'
                           '  SYSTakipNo: kisi337@example.com (hastanın son gelişi)\n  HastaneRefNo: PATIENT_MOVEMENT hasta no - geliş no (son geliş)'),
    dict(s='USS (Ulusal Sağlık Sistemi)', pv='Sağlık Bakanlığı', f='CM/AtlasPlus.Web/Controllers/MaternityController.cs', a=r'EnabizDoktorErisim/GetToken\?HastaTc=" \+ patientTc \+ "&HekimTc=" \+ doctorTc\)',
         n="Riskli gebelik ekranından e-Nabız erişim token'ı", v='GET', u=USS_HOST, p='EnabizDoktorErisim/GetToken?HastaTc={{hastaTc}}&HekimTc={{hekimTc}}', hs=HS_FIX, H=USS_H,
         tk='KullaniciAdi/Sifre', t=uss(SRC_DPT), b=f'Gövde yok; değerler adreste:\n  HastaTc: {HASTA_TC}\n  HekimTc: {HEKIM_TC}'),
    dict(s='USS (Ulusal Sağlık Sistemi)', pv='Sağlık Bakanlığı', f='CM/AtlasPlus.Web/Controllers/MaternityController.cs', a=r'gebelik/GetKisiyeAitGebelikBildirimListesi\?tcKimlikNo=" \+ patientTc',
         n='Hastanın gebelik bildirimleri (riskli gebelik)', v='GET', u=USS_HOST, p='gebelik/GetKisiyeAitGebelikBildirimListesi?tcKimlikNo={{hastaTc}}', hs=HS_FIX, H=USS_H,
         tk='KullaniciAdi/Sifre', t=uss(SRC_DPT), b=f'Gövde yok; tcKimlikNo: {HASTA_TC}'),
    dict(s='USS (Ulusal Sağlık Sistemi)', pv='Sağlık Bakanlığı', f='CM/AtlasPlus.Web/Controllers/MaternityController.cs', a=r'gebelik/GetKisiyeAitGebelikSonucListesi',
         n='Hastanın gebelik sonuçları', v='GET', u=USS_HOST, p='gebelik/GetKisiyeAitGebelikSonucListesi?tcKimlikNo={{hastaTc}}', hs=HS_FIX, H=USS_H, tk='KullaniciAdi/Sifre',
         t=uss(SRC_UP), b='Gövde yok; tcKimlikNo: hastanın TC\'si (NurseAPI GetPatientInfo → PatientTc)'),
    dict(s='USS (Ulusal Sağlık Sistemi)', pv='Sağlık Bakanlığı', f='CM/AtlasPlus.Web/Controllers/EhrController.cs', a=r'asi/GetKisiyeAitAsiListesi',
         n='Hastanın aşı geçmişi (aşı takvimi)', v='GET', u=USS_HOST, p='asi/GetKisiyeAitAsiListesi?tcKimlikNo={{hastaTc}}', hs=HS_FIX, H=USS_H, tk='KullaniciAdi/Sifre',
         t=uss(SRC_UP), b='Gövde yok; tcKimlikNo: hastanın TC\'si (EhrAPI GetUserIdentityNumber, hasta no ile)'),
    dict(s='USS (Ulusal Sağlık Sistemi)', pv='Sağlık Bakanlığı', f='CM/AtlasPlus.Web/Controllers/EhrController.cs', a=r'TetkikSonuc/TetkikMukerrerSorgulama',
         n='Mükerrer tetkik sorgusu (istem öncesi SGK kontrolü)', v='POST', u=USS_HOST, p='TetkikSonuc/TetkikMukerrerSorgulama', hs=HS_FIX,
         H=USS_H[1:] + [['Content-Type', 'application/json;odata=verbose']], ct='application/json;odata=verbose', tk='KullaniciAdi/Sifre',
         t=uss(SRC_DPT) + '\nProxy: web.config NetworkProxy',
         b=f'{{\n  KlinikKodu: hekimin branşı (EhrAPI GetUSSInfoDetail → HekimBrans),\n  HastaKimlikBilgisi: {HASTA_TC},\n  HekimKimlikBilgisi: {HEKIM_TC},\n'
           '  SutKodu: ekrandan (istenen tetkikin SUT kodu, tek elemanlı liste)\n}',
         j='{\n  "KlinikKodu": "",\n  "HastaKimlikBilgisi": "{{hastaTc}}",\n  "HekimKimlikBilgisi": "{{hekimTc}}",\n  "SutKodu": [""]\n}'),
    dict(s='USS (Ulusal Sağlık Sistemi)', pv='Sağlık Bakanlığı', f='CM/AtlasPlus.Web/Controllers/EhrController.cs', a=r'AkilciTestIstem/GetAkilciIstemTahlilList',
         n='Akılcı test istemi: tahlil uygunluk listesi', v='GET', u=USS_HOST,
         p='AkilciTestIstem/GetAkilciIstemTahlilList?HastaTcKimlikNo={{hastaTc}}&HekimTcKimlikNo={{hekimTc}}&klinikKodu={{klinikKodu}}&SutKodu={{sutKodu}}', hs=HS_USS, H=USS_H,
         tk='KullaniciAdi/Sifre', t=uss(SRC_DPT),
         b=f'Gövde yok; değerler adreste:\n  HastaTcKimlikNo: {HASTA_TC}\n  HekimTcKimlikNo: {HEKIM_TC}\n'
           '  klinikKodu: EhrAPI GetUSSInfoDetail → SaglikNetServisKod\n  SutKodu: ekrandan (her SUT kodu ayrı SutKodu= olarak eklenir)'),
    dict(s='USS (Ulusal Sağlık Sistemi)', pv='Sağlık Bakanlığı', f='CM/AtlasPlus.Web/Controllers/EhrController.cs', a=r'"AkilciTestIstem/AddAkilciIstemIslemSonuc"',
         n='Akılcı test istemi: gerekçe / işlem sonucu bildir', v='POST', u=USS_HOST, p='AkilciTestIstem/AddAkilciIstemIslemSonuc', hs=HS_USS, H=USS_H, tk='KullaniciAdi/Sifre',
         t=uss(SRC_DPT),
         b=f'{{\n  HastaTcKimlikNo: {HASTA_TC},\n  HekimTcKimlikNo: {HEKIM_TC},\n  Gerekce: ekrandan (seçilen gerekçe),\n  SutKodu: ekrandan (SUT kodları listesi),\n'
           '  KlinikKodu: EhrAPI GetUSSInfoDetail → SaglikNetServisKod\n}',
         j='{\n  "HastaTcKimlikNo": "{{hastaTc}}",\n  "HekimTcKimlikNo": "{{hekimTc}}",\n  "Gerekce": 0,\n  "SutKodu": [""],\n  "KlinikKodu": ""\n}'),
    dict(s='USS (Ulusal Sağlık Sistemi)', pv='Sağlık Bakanlığı', f='CM/AtlasPlus.Web/Controllers/EhrController.cs', a=r'"AkilciTestIstem/AddAkilciIstemIslemKlinikSonuc ?"',
         n='Akılcı test istemi: klinik gerekçe sonucu bildir', v='POST', u=USS_HOST, p='AkilciTestIstem/AddAkilciIstemIslemKlinikSonuc', hs=HS_USS, H=USS_H, tk='KullaniciAdi/Sifre',
         t=uss(SRC_DPT) + '\nDikkat: kodda adresin sonunda bir boşluk var ("AddAkilciIstemIslemKlinikSonuc ")',
         b=f'{{\n  HastaTcKimlikNo: {HASTA_TC},\n  HekimTcKimlikNo: {HEKIM_TC},\n  Gerekce: ekrandan,\n  SutKodu: ekrandan (SUT kodları listesi),\n'
           '  KlinikKodu: EhrAPI GetUSSInfoDetail → SaglikNetServisKod\n}',
         j='{\n  "HastaTcKimlikNo": "{{hastaTc}}",\n  "HekimTcKimlikNo": "{{hekimTc}}",\n  "Gerekce": 0,\n  "SutKodu": [""],\n  "KlinikKodu": ""\n}'),
    dict(s='USS (Ulusal Sağlık Sistemi)', pv='Sağlık Bakanlığı', f='CM/AtlasPlus.Web/Controllers/EhrController.cs', a=r'RenkliRecete/GetReceteBilgileri\?sysTakipNo',
         n="Reçetem'de yazılan renkli reçeteyi al (Reçeteleri getir)", v='GET', u=USS_HOST, p='RenkliRecete/GetReceteBilgileri?sysTakipNo={{sysTakipNo}}&hizmetSunucu={{hizmetSunucu}}',
         hs=HS_USS, H=USS_H, tk='KullaniciAdi/Sifre', t=uss(SRC_UP),
         b='Gövde yok; değerler adreste:\n  sysTakipNo / hizmetSunucu: CM EF API GET api/Recetem/GetUssData (hasta no, geliş no, şube; gelişin e-Nabız takip no\'su)'),
    dict(s='USS (Ulusal Sağlık Sistemi)', pv='Sağlık Bakanlığı', f='CM/AtlasPlus.EF.Api.Project/WebApi/BackgroundServices/RecetemPollingWorker.cs', a=r'/RenkliRecete/GetReceteBilgileri',
         n='Reçetem yoklama işi: renkli reçeteyi al (arka plan)', v='GET', u='https://ussservis.saglik.gov.tr/api', p='/RenkliRecete/GetReceteBilgileri?sysTakipNo={{sysTakipNo}}&hizmetSunucu={{hizmetSunucu}}',
         hs='EF API appsettings UssServiceUrl', H=USS_H, tk='KullaniciAdi/Sifre',
         t=uss('Reçetem oturumundaki MedulaKullanici / MedulaSifre; oturumu ekran (EhrController.StartRecetemSession) açarken '
               + SRC_UP + ' ile doldurur ve EF API api/Recetem/StartSession\'a gönderir') + ' (RecetemPollingWorker.UygulamaKodu)',
         b='Gövde yok; sysTakipNo / hizmetSunucu: Reçetem oturumundan (StartSession body\'si; yoksa iş takip no\'yu kendisi arar, FindSysTakipNoAsync)', sc=['job: Reçetem yoklama']),
    dict(s='USS (Ulusal Sağlık Sistemi)', pv='Sağlık Bakanlığı', f='CM/AtlasPlus.Web/Common/UssSerivcesHelper.cs', a=r'"KullaniciAdi", doctorInfo\.CKYSUsername',
         n='Hastanın kan yönetim adresi (HKYS)', v='GET', u=USS_HOST, p='HKYS/GetHastaKanYonetimAdres?TcKimlikNo={{hastaTc}}', hs=HS_USS + ' (UssServicesHelper)', H=USS_H,
         tk='KullaniciAdi/Sifre', t=uss(SRC_CKYS) + '\nProxy: web.config NetworkProxy. OGN token (GetToken) bu akışta çağrılmıyor (satır yorumda)',
         b='Gövde yok; TcKimlikNo: GlobalAPI GetPatientNationalNumber (hasta no ile hastanın TC\'si)'),
    dict(s='USS (Ulusal Sağlık Sistemi)', pv='Sağlık Bakanlığı', f='CM/AtlasPlus.Web/Controllers/CoreController.cs', a=r'Asos/HbysHastaBilgisiSorgulama',
         n='ASOS: ambulans hasta bilgisi sorgusu', v='POST', u=USS_HOST, p='Asos/HbysHastaBilgisiSorgulama', hs=HS_FIX, H=USS_H, tk='KullaniciAdi/Sifre',
         t='Gönderim: KullaniciAdi, Sifre ve UygulamaKodu başlıkları\nKullaniciAdi / Sifre: ekrandan (action parametreleri userName / password, Core/_AsosStatusInquiryPatientList.cshtml '
           f'gönderir); ekranın bu değeri nereden aldığı {CX}\n{APPCODE}',
         b='{\n  HekimKimlikNo: ekrandan,\n  HastaneKodu: ekrandan,\n  AmbulansHastaNo: ekrandan,\n  HastaneReferansNumarasi: ekrandan (hasta no)\n}',
         j="{'HekimKimlikNo':'','HastaneKodu':'','AmbulansHastaNo':'','HastaneReferansNumarasi':''}"),
    dict(s='USS (Ulusal Sağlık Sistemi)', pv='Sağlık Bakanlığı', f='CM/AtlasPlus.Web/Controllers/CoreController.cs', a=r'Asos/HbysDoktorOnayVerme',
         n='ASOS: hekim onayı ver', v='POST', u=USS_HOST, p='Asos/HbysDoktorOnayVerme/', hs=HS_FIX, H=USS_H, tk='KullaniciAdi/Sifre',
         t=f'Gönderim: KullaniciAdi, Sifre ve UygulamaKodu başlıkları\nKullaniciAdi / Sifre: ekrandan (action parametreleri userName / password); kaynağı {CX}\n{APPCODE}',
         b='{\n  HekimKimlikNo: ekrandan,\n  HastaneKodu: ekrandan,\n  AmbulansHastaNo: ekrandan,\n  HastaneReferansNumarasi: ekrandan (hasta no)\n}',
         j="{'HekimKimlikNo':'','HastaneKodu':'','AmbulansHastaNo':'','HastaneReferansNumarasi':''}"),

    # ===== OGN token + Teletıp
    dict(s='Bakanlık kimlik servisi (OGN token)', pv='Sağlık Bakanlığı', f='CM/AtlasPlus.Web/Controllers/CoreController.cs', a=r'"\{0\}/connect/token", "https://ogn\.saglik\.gov\.tr"',
         n="Teletıp için Bakanlık OGN token'ı al", v='POST', u='https://ogn.saglik.gov.tr', p='/connect/token', hs=HS_FIX,
         H=[['Content-Type', 'application/x-www-form-urlencoded']], ct='application/x-www-form-urlencoded', tk='OAuth connect/token',
         t='Token alma ucu: bu çağrı access_token üretir (OAuth, grant_type=client_sbys)\n'
           f'UserName / Password: {SRC_CKYS}\nApplicationCode: kodda sabit (değer yazılmadı)\nProxy: web.config NetworkProxy',
         b='form (x-www-form-urlencoded):\n  client_id: sabit "ogn.sbys.api",\n  grant_type: sabit "client_sbys",\n  UserName / Password: CKYS hesabı (yukarıda),\n'
           '  ApplicationCode: kodda sabit,\n  DoctorIdentityNumber: GETIR_MEDULA_YARDIMCI_SERVICES TCKIMLIKNO (MEDULA_INTEGRATION.SW_1),\n  PatientIdentityNumber: ekrandan (PatientCitizenId)',
         j=OGN_FORM),
    dict(s='Bakanlık kimlik servisi (OGN token)', pv='Sağlık Bakanlığı', f='CM/AtlasPlus.Web/Common/UssSerivcesHelper.cs', a=r'client_id=ogn\.sbys\.api',
         n="OGN token (UssServicesHelper.GetToken, çağıran yok)", v='POST', u='https://ogn.saglik.gov.tr/', p='connect/token', hs='web.config OgnTokenService',
         H=[['Content-Type', 'application/x-www-form-urlencoded']], ct='application/x-www-form-urlencoded', tk='OAuth connect/token',
         t=f'Token alma ucu. UserName / Password: {SRC_CKYS}\nDikkat: GetToken\'ı çağıran kod yok (HKYS akışında satır yorumda)',
         b='form: TeletipRequest ile aynı alanlar (client_id, grant_type, UserName, Password, ApplicationCode, DoctorIdentityNumber, PatientIdentityNumber)', j=OGN_FORM),
    dict(s='Teletıp', pv='Sağlık Bakanlığı', f='CM/AtlasPlus.Web/Controllers/CoreController.cs', a=r'\$"GetPreviousStudies\?parameter=\{parameter\}"',
         n='Hastanın başka kurumda çekilmiş aynı tetkiki var mı (radyoloji istemi)', v='GET', u='https://app.teletip.saglik.gov.tr/integrationapi/',
         p='GetPreviousStudies?parameter={"MedulaInstitutionId":{{tesisKodu}},"PatientCitizenId":"{{hastaTc}}","DoctorCitizenId":"{{hekimTc}}","SutCode":"{{sutKodu}}"}',
         hs='KLINIK_ADM.VALUE_TANIM_DETAIL, FK_DEGER_TANIM = 3108 (PKG_EHR_BASE_ISTEM.GETIR_TELETIP)', H=[['Authorization', 'Bearer {{ognToken}}']], tk='Bearer (OGN)',
         t=OGN_TOKEN + '\nProxy: web.config NetworkProxy; her adım CreateTeletipLog ile loglanır',
         b='Gövde yok; parameter adreste JSON (IntegrationClass):\n  MedulaInstitutionId: GETIR_HEKIM_HASTA_TC UserName (şubenin USS kullanıcı adı = tesis kodu),\n'
           '  PatientCitizenId: ekrandan (hasta TC),\n  DoctorCitizenId: ekrandan (hekim TC),\n  SutCode: ekrandan (istenen tetkik)'),
    dict(s='Teletıp', pv='Sağlık Bakanlığı', f='CM/AtlasPlus.Web/Controllers/CoreController.cs', a=r'client\.PostAsync\("integrationapi/postOTAC"',
         n='Önceki tetkik için OTAC (görüntü erişim) kaydı', v='POST', u='https://app.teletip.saglik.gov.tr/', p='integrationapi/postOTAC', hs=HS_FIX,
         H=[['Authorization', 'Bearer {{ognToken}}'], ['Accept', 'application/json']], tk='Bearer (OGN)', t=OGN_TOKEN,
         b='{\n  AccessionNumber: GetPreviousStudies cevabındaki her kaydın AccessionNumber\'ı\n}', j='{\n  "AccessionNumber": ""\n}'),
    dict(s='Teletıp', pv='Sağlık Bakanlığı', f='CM/AtlasPlus.Web/Controllers/CoreController.cs', a=r'\$"GetPreviousStudiesSearchDetail\?parameter=\{parameter\}"',
         n='Önceki tetkiklerin ayrıntısı (arka planda)', v='GET', u='https://app.teletip.saglik.gov.tr/integrationapi/',
         p='GetPreviousStudiesSearchDetail?parameter={"MedulaInstitutionId":{{tesisKodu}},"PatientCitizenId":"{{hastaTc}}","DoctorCitizenId":"{{hekimTc}}","SutCode":"{{sutKodu}}"}',
         hs='KLINIK_ADM.VALUE_TANIM_DETAIL, FK_DEGER_TANIM = 3108 (GETIR_TELETIP)', H=[['Authorization', 'Bearer {{ognToken}}']], tk='Bearer (OGN)', t=OGN_TOKEN,
         b='Gövde yok; parameter: TeletipRequest ile aynı alanlar'),
    dict(s='Teletıp', pv='Sağlık Bakanlığı', f='CM/AtlasPlus.Web/Controllers/CoreController.cs', a=r'"\{0\}/connect/token", "https://sec\.teletip\.saglik\.gov\.tr"',
         n="Teletıp rapor görüntüleme token'ı (kurum hesabı)", v='POST', u='https://sec.teletip.saglik.gov.tr', p='/connect/token', hs=HS_FIX,
         H=[['Content-Type', 'application/x-www-form-urlencoded']], ct='application/x-www-form-urlencoded', tk='OAuth connect/token',
         t='Token alma ucu (OAuth, grant_type=password)\nusername / password / client_id / client_secret: kodda sabit kurum hesabı '
           '(CoreController.TeletipRequestDetail ve TeletipReport; değerler yazılmadı)\nProxy: web.config NetworkProxy',
         b='form: grant_type=password, username, password, scope (openid profile custom.profile AuthorizationWebApi Common.WebApi GYM.Authentication.WebApiCore), client_id, client_secret',
         j='grant_type=password&username={{teletipKullanici}}&password={{teletipSifre}}&scope=openid profile custom.profile AuthorizationWebApi Common.WebApi GYM.Authentication.WebApiCore&client_id={{teletipClientId}}&client_secret={{teletipClientSecret}}'),
    dict(s='Teletıp', pv='Sağlık Bakanlığı', f='CM/AtlasPlus.Web/Controllers/CoreController.cs', a=r'\$"GetReport\?parameter=\{parameterReport\}"',
         n='Önceki tetkikin raporunu al', v='GET', u='https://api.teletip.saglik.gov.tr/Common.WebApi/api/Integration/', p='GetReport?parameter={"OrderId":{{orderId}}}',
         hs=HS_FIX, H=[['Authorization', 'Bearer {{teletipToken}}']], tk='Bearer (Teletıp)',
         t='Önce https://sec.teletip.saglik.gov.tr/connect/token (kurum hesabı, kodda sabit) çağrılır\nGönderim: Authorization: Bearer <access_token>',
         b='Gövde yok; parameter: { OrderId: ekrandan (returnJson içindeki her kaydın OrderId\'si) }'),
    dict(s='Teletıp', pv='Sağlık Bakanlığı', f='CM/AtlasPlus.Web/Controllers/CoreController.cs', a=r'\$"GetPreviousStudiesSearchDetail\?parameter=\{parameterResult\}"',
         n='Önceki tetkik sonuç ayrıntısı (rapor ekranı)', v='GET', u='https://api.teletip.saglik.gov.tr/Common.WebApi/api/Integration/',
         p='GetPreviousStudiesSearchDetail?parameter={"MedulaInstitutionId":{{tesisKodu}},"PatientCitizenId":"{{hastaTc}}","SutCodeList":["{{sutKodu}}"]}',
         hs=HS_FIX, H=[['Authorization', 'Bearer {{teletipToken}}']], tk='Bearer (Teletıp)', t='sec.teletip connect/token (kurum hesabı, kodda sabit) → Bearer',
         b='Gövde yok; parameter: { MedulaInstitutionId: ekrandan (skrs), PatientCitizenId: ekrandan, SutCodeList: ekrandan (tek SUT kodu) }'),

    # ===== e-Rapor
    dict(s='e-Rapor', pv='Sağlık Bakanlığı', f='KLN_DB/KLN_DB/KLINIK/PAKET_BODY/KLINIK.PKG_BASE_EHR.PKB', a=r"URL := 'https://erapor\.saglik\.gov\.tr/authapi/connect/token\?'",
         n="e-Rapor girişi için token al (DB, UTL_HTTP)", v='POST', u='https://erapor.saglik.gov.tr/authapi/connect/token',
         p='?username={{ckysKullanici}}&password={{ckysSifre}}&grant_type=&applicationCode={{uygulamaKodu}}&identityNumber={{hekimTc}}&role={{rolKodu}}',
         hs='sabit adres (PL/SQL, KLINIK.PKG_BASE_EHR.GETIR_RAPOR_TOKEN; ekrandan GETIR_RAPOR_TOKEN_WEB çağrılır)', H=[['Content-Type', 'application/json']], ct='application/json',
         tk='OAuth connect/token',
         t='Token alma ucu (UTL_HTTP; aynı metin hem adreste hem gövdede gider). Token cevaptan get_message_part ile kesilir\n'
           "username / password: kisi329@example.com / USS_SIFRE (P_SUBEKODU = oturumdaki şube)\n"
           'identityNumber: PERSONNEL.TCKIMLIK_NO (oturumdaki personel)\nrole: P_ROLE (SECRRTARIAT / HEADDOCTOR / DOCTOR / HBYS) → kodda sabit rol GUID\'i\n'
           'applicationCode: kodda sabit\nOracle wallet: file:/home/oradhg/wallet_erapor (wallet şifresi pakette; yazılmadı)\n'
           'Sonra: P_PAGE\'ya göre https://erapor.saglik.gov.tr/<DogumWeb | DisabledWeb | CouncilWeb …>?Authorization=<token> linki döner, ekran yeni pencerede açar',
         b='Adresteki ve gövdedeki metin aynı (form biçimi):\n  username / password: şubenin USS hesabı,\n  grant_type: boş,\n  applicationCode: kodda sabit,\n'
           '  identityNumber: hekimin TC\'si,\n  role: rol GUID\'i (P_ROLE\'den)',
         j='username={{ckysKullanici}}&password={{ckysSifre}}&grant_type=&applicationCode={{uygulamaKodu}}&identityNumber={{hekimTc}}&role={{rolKodu}}'),
    dict(s='e-Rapor', pv='Sağlık Bakanlığı', f='CM/AtlasPlus.Web/Controllers/EhrController.cs', a=r'"\{0\}/authapi/connect/token", "https://erapor\.saglik\.gov\.tr"',
         n="Doğum raporu için e-Rapor token'ı (C#)", v='POST', u='https://erapor.saglik.gov.tr', p='/authapi/connect/token', hs=HS_FIX,
         H=[['Content-Type', 'application/x-www-form-urlencoded']], ct='application/x-www-form-urlencoded', tk='OAuth connect/token',
         t=f'Token alma ucu\nusername / password: {SRC_DPT}\nidentityNumber: hekimin TC\'si (GETIR_HEKIM_HASTA_TC DoctorTc)\nrole: kodda sabit (DOCTOR rol GUID\'i); applicationCode: kodda sabit\n'
           'Sonra: https://erapor.saglik.gov.tr/DogumWeb/Dogum/Create?Authorization=<access_token>&createdHbysUserName=atlasplus linki',
         b='form: username, password (URL encode), grant_type, applicationCode, identityNumber, role',
         j='username={{ussKullaniciAdi}}&password={{ussSifre}}&grant_type=password&applicationCode={{uygulamaKodu}}&identityNumber={{hekimTc}}&role={{rolKodu}}'),

    # ===== Reçetem
    dict(s='Reçetem', pv='Sağlık Bakanlığı', f='KLN_DB/KLN_DB/KLINIK/PAKET_BODY/KLINIK.PKG_EHR_BASE_RECETE.PKB', a=r"'http://cmintegration\.ornek\.com:1337/home/encryptprescription3\?jsonstr='",
         n="Reçetem giriş linki için reçete bilgisini şifrelet (DB → DHG şifreleme servisi)", v='GET', u='https://ornek.com:1337/home/',
         p='encryptprescription3?jsonstr={{receteJson}}', hs='sabit adres (PL/SQL, PKG_EHR_BASE_RECETE.GETIR_RECETE_TOKEN); başhekim / eczane girişinde encryptprescriptionlogin',
         H=[], tk='şifreli JSON',
         t='Bu istekte başlık yok; kimlik JSON\'un içinde gider ve DHG\'nin şifreleme servisi (cmintegration) bunu şifreler\n'
           'kullaniciKodu / parola: KLINIK.PKG_EHR_BASE_RECETE.GETIR_RECETE_URL\'de kodda sabit (değer yazılmadı)\n'
           "doktorMedulaPassword: MEDULA_INTEGRATION.SW_2 (TIP_SWC = 'D', yazan hekim)\ntesisKodu: KLINIK.FACILITY_PARAM, PARAMKODU = 'ENABIZCKYS' (şube)\n"
           'Sonra: hekimde servis doğrudan giriş linkini döner; başhekim / eczanede https://recetem.enabiz.gov.tr/Auth/HospitalExternalApiLogin?<şifreli> açılır',
         b='jsonstr (URL encode edilmiş JSON):\n{\n  doktorTc: ekrandan (hekim TC),\n  parola / kullaniciKodu: kodda sabit,\n  doktorMedulaPassword: MEDULA_INTEGRATION.SW_2,\n'
           "  receteAltTuru: 1, hasta ENABIZ.V_BEDS'da yatıyorsa 2,\n  takipNo: V_GSS_ACCEPT_SHIPMENT kabul takip no,\n"
           '  hastaTc / hastaAdi / hastaSoyadi / hastaDogumTarihi / hastaCinsiyeti / hastaGsm: PATIENT_GENEL,\n  yuPass: yabancı hastanın YUPASS no\'su (10 hane),\n'
           '  protokolNo: hasta no,\n  provizyonTip: GSS kabul,\n  sysTakipNo: kisi337@example.com,\n'
           '  doktorBransKodu: SERVISLER (Medula branş kodu),\n  doktorSertifikaKodu: sabit "0",\n  hastaneReferansNumarasi: PATIENT_MOVEMENT hasta no-geliş no (yoksa GUID),\n'
           '  taniListesi: [{ taniKodu: PATIENT_DIAGNOSIS }],\n  ilacListesi: [{ gtin, urunAdi, ilacHariciUrunMu, periyod, periyodBirimi, kutu, kullanimSekli, aciklama }]\n}\n'
           'Başhekim / eczane: { parola, kullaniciKodu, kullaniciTipi, tesisKodu, tcKimlikNo }'),
    dict(s='Reçetem', pv='Sağlık Bakanlığı', f='KLN_DB/KLN_DB/KLINIK/PAKET_BODY/KLINIK.PKG_EHR_BASE_RECETE.PKB', a=r"'https://recetem\.enabiz\.gov\.tr/Auth/HospitalExternalApiLogin\?'",
         n="Reçetem'i giriş yapmış olarak aç (yeni pencere)", v='', u='https://recetem.enabiz.gov.tr/Auth/HospitalExternalApiLogin', p='?<şifreli token>',
         hs='sabit adres (PL/SQL, GETIR_RECETE_URL)', H=[], tk='şifreli JSON', t='Adresin sonundaki şifreli metin (cmintegration encryptprescription* cevabı)',
         b='Gövde yok; tarayıcı linki açar.'),
    dict(s='CM EF API (Reçetem, iç servis)', pv='DHG içi servis', f='CM/AtlasPlus.Web/Controllers/EhrController.cs', a=r'RecetemEfSend\(System\.Net\.Http\.HttpMethod\.Post, "api/Recetem/StartSession"',
         n='Reçetem oturumu aç (yoklama işi başlasın)', v='POST', u='http://localhost:50988/', p='api/Recetem/StartSession', hs='web.config EfWebApiBaseUri',
         H=[['Content-Type', 'application/json']], tk='yok', t=NOAUTH + ' Body\'de şubenin USS hesabı gider (medulaKullanici / medulaSifre, ' + SRC_UP + ').',
         b='{\n  hastaNo: ekrandan,\n  gelisNo: ekrandan (geliş no, "-" öncesi),\n  episodeId: ekrandan,\n  planType: ekrandan (1 ya da 2),\n'
           '  sysTakipNo / hizmetSunucu / subeAdi: EF API api/Recetem/GetUssData,\n  facilityCode: oturumdaki şube,\n  medicalBranch: ekrandan,\n'
           '  medulaKullanici / medulaSifre: GetUsernameAndPass (şubenin USS hesabı),\n  standardParametersJson: oturum bilgisi\n}',
         j='{\n  "hastaNo": "",\n  "gelisNo": "",\n  "episodeId": "",\n  "planType": 1,\n  "sysTakipNo": "",\n  "hizmetSunucu": "",\n  "facilityCode": "",\n  "subeAdi": "",\n'
           '  "medicalBranch": "",\n  "medulaKullanici": "{{ussKullaniciAdi}}",\n  "medulaSifre": "{{ussSifre}}",\n  "standardParametersJson": ""\n}'),
    dict(s='CM EF API (Reçetem, iç servis)', pv='DHG içi servis', f='CM/AtlasPlus.Web/Controllers/EhrController.cs', a=r'\$"api/Recetem/GetUssData\?patientId=',
         n='Gelişin e-Nabız takip no / hizmet sunucusu', v='GET', u='http://localhost:50988/', p='api/Recetem/GetUssData?patientId={{hastaNo}}&visitNo={{gelisNo}}&facilityCode={{subeKodu}}',
         hs='web.config EfWebApiBaseUri', H=[], tk='yok', t=NOAUTH, b='Gövde yok; patientId / visitNo ekrandan, facilityCode oturumdaki şube'),

    # ===== Medula SOAP (SGK)
    dict(s='Medula e-Reçete (web)', pv='SGK', f='CM/AtlasPlus.Web.Medula/Operations/EreceteOperations.cs', a=r'var responce = _service\.imzaliEreceteGiris\(request\);\s*if \(responce\.sonucKodu != "0000"\) return responce;',
         n="İmzalı e-reçeteyi SGK'ya gönder", v='POST', u='https://medeczane.sgk.gov.tr/medula/eczane/saglikTesisiReceteIslemleriWS', p='',
         hs='web.config MEDULA_PROD_URL (test: MEDULA_TETKIK_URL)', H=SOAP_H('imzaliEreceteGiris'), ct='text/xml; charset=utf-8', tk='WS-Security', t=MEDULA_USER,
         b='SOAP imzaliEreceteGiris, arg0:\n  doktorTcKimlikNo: ekrandan (hekim TC),\n  tesisKodu: ekrandan (şubenin SGK tesis kodu),\n  surumNumarasi: sabit 1,\n'
           '  imzaliErecete: e-imzalı reçete (ekranda e-imza aracıyla imzalanan XML, byte[])',
         j=soap(NS_ECZ, 'imzaliEreceteGiris', [('doktorTcKimlikNo', ''), ('tesisKodu', ''), ('surumNumarasi', '1'), ('imzaliErecete', '(base64 imzalı e-reçete)')])),
    dict(s='Medula e-Reçete (web)', pv='SGK', f='CM/AtlasPlus.Web.Medula/Operations/EreceteOperations.cs', a=r'public imzaliEreceteSilCevapDVO DeleteEprescriptionForWeb',
         n="e-Reçeteyi SGK'dan sil (imzalı)", v='POST', u='https://medeczane.sgk.gov.tr/medula/eczane/saglikTesisiReceteIslemleriWS', p='',
         hs='web.config MEDULA_PROD_URL', H=SOAP_H('imzaliEreceteSil'), ct='text/xml; charset=utf-8', tk='WS-Security', t=MEDULA_USER,
         b='SOAP imzaliEreceteSil, arg0:\n  doktorTcKimlikNo: ekrandan,\n  tesisKodu: ekrandan,\n  imzaliEreceteSil: e-imzalı silme isteği (byte[])',
         j=soap(NS_ECZ, 'imzaliEreceteSil', [('doktorTcKimlikNo', ''), ('tesisKodu', ''), ('imzaliEreceteSil', '(base64 imzalı silme isteği)')])),
    dict(s='Medula Optik', pv='SGK', f='CM/AtlasPlus.Web.Medula/Operations/EreceteOperations.cs', a=r'_optikservice\.imzaliEreceteGiris\(request\)',
         n="İmzalı gözlük reçetesini SGK'ya gönder", v='POST', u='https://optik.sgk.gov.tr/medula/optik/OptikSaglikTesisiReceteIslemleriWS', p='',
         hs='web.config MEDULA_OPTIK_PROD_URL (test: MEDULA_OPTIK_TETKIK_URL)', H=SOAP_H('imzaliEreceteGiris'), ct='text/xml; charset=utf-8', tk='WS-Security', t=MEDULA_USER,
         b='SOAP imzaliEreceteGiris (optik), arg0:\n  doktorTcKimlikNo: ekrandan,\n  tesisKodu: ekrandan,\n  imzaliErecete: e-imzalı gözlük reçetesi (byte[])',
         j=soap(NS_OPT, 'imzaliEreceteGiris', [('doktorTcKimlikNo', ''), ('tesisKodu', ''), ('imzaliErecete', '(base64)')])),
    dict(s='Medula (diğer / test)', pv='SGK', f='CM/AtlasPlus.Web/Controllers/EhrController.cs', a=r'proxy\.imzaliERaporGiris\(',
         n="Tıbbi malzeme e-raporunu SGK'ya kaydet (MedikalMerkez)", v='POST', u='https://gss.sgk.gov.tr/medula/medikalmerkez/MedikalMerkezERaporIslemleriService', p='',
         hs=HS_FIX, H=SOAP_H('imzaliERaporGiris'), ct='text/xml; charset=utf-8', tk='WS-Security', t=MEDULA_DOC,
         b=f'SOAP imzaliERaporGiris: e-imzalı rapor (ekranda imzalanır) ve tesis / hekim bilgisi; alanların tamamı {CX} (WCF istemci sınıfı, Service References/TibbiMalzemeERaporIslemleri)',
         j=soap(NS_SO, 'imzaliERaporGiris', [('(alanlar)', CX)], 'medulaHekimKullanici', 'medulaHekimSifre')),
    dict(s='Medula (diğer / test)', pv='SGK', f='CM/AtlasPlus.Web/Controllers/EhrController.cs', a=r'proxy\.bashekimERaporOnayVeIptal\(',
         n='Tıbbi malzeme e-raporunu başhekim olarak onayla / iptal et', v='POST', u='https://gss.sgk.gov.tr/medula/medikalmerkez/MedikalMerkezERaporIslemleriService', p='',
         hs=HS_FIX, H=SOAP_H('bashekimERaporOnayVeIptal'), ct='text/xml; charset=utf-8', tk='WS-Security', t=MEDULA_DOC,
         b=f'SOAP bashekimERaporOnayVeIptal: rapor takip no ve onay / iptal bilgisi; alanlar {CX}',
         j=soap(NS_SO, 'bashekimERaporOnayVeIptal', [('(alanlar)', CX)], 'medulaHekimKullanici', 'medulaHekimSifre')),
    dict(s='Medula (diğer / test)', pv='SGK', f='CM/AtlasPlus.Web/Controllers/EhrController.cs', a=r'prx\.imzaliEReceteGiris\(',
         n="Tıbbi malzeme e-reçetesini SGK'ya gönder (MedikalMerkez)", v='POST', u='https://gss.sgk.gov.tr/medula/medikalmerkez/MedikalMerkezEReceteIslemleriService', p='',
         hs=HS_FIX, H=SOAP_H('imzaliEReceteGiris'), ct='text/xml; charset=utf-8', tk='WS-Security', t=MEDULA_DOC,
         b=f'SOAP imzaliEReceteGiris: e-imzalı tıbbi malzeme reçetesi; alanlar {CX}',
         j=soap(NS_SO, 'imzaliEReceteGiris', [('(alanlar)', CX)], 'medulaHekimKullanici', 'medulaHekimSifre')),
    dict(s='Medula Hastane (provizyon, fatura, rapor)', pv='SGK', f='CM/AtlasPlus.Web/Controllers/CoreController.cs', a=r'"https://medula\.sgk\.gov\.tr/medula/hastane/hastaKabulIslemleriWS"',
         n='Kemik iliği bağışı: hasta kabul sorgusu', v='POST', u='https://medula.sgk.gov.tr/medula/hastane/hastaKabulIslemleriWS', p='', hs=HS_FIX,
         H=SOAP_H('kemikIligiKabul'), ct='text/xml; charset=utf-8', tk='WS-Security',
         t='Gönderim: SOAP WS-Security UserName (WCF)\nKullanıcı / şifre: KLINIK.PKG_EHR_MEDULA_FTR.GETIR_SUBE_MEDULA_BILGI → FACILITIES.GSS_USER / GSS_PASSWORD (oturumdaki şube)',
         b='SOAP kemikIligiKabulDVO:\n  hastaTcNo: hastanın TC\'si (hasta ve tesis bilgisi sorgusu),\n  saglikTesisKodu: FACILITIES.GSS_USER (tesis kodu)',
         j=soap(NS_GSS, 'kemikIligiKabul', [('hastaTcNo', '{{hastaTc}}'), ('saglikTesisKodu', '')], 'gssKullanici', 'gssSifre')),

    # ===== Vademecum
    dict(s='Vademecum ilaç bilgisi', pv='Diğer firma', f='CM/AtlasPlus.Web/Common/VademecumHelper.cs', a=r'client\.GetAsync\("auth-token"',
         n="Vademecum token'ı al", v='GET', u='https://ilac-rehberi.ornek.com/v1/', p='auth-token', hs='web.config VademecumApiUrl',
         H=[['Authorization', 'Basic {{vademecumKullaniciSifreBase64}}'], ['ApplicationId', '{{vademecumAppId}}']], tk='Basic',
         t='Token alma ucu\nAuthorization: Basic base64(kullanıcı adı:şifre); ApplicationId başlığı\nKaynak: CM EF API api/VademecumToken/GetTokenAuthInfo, olmazsa '
           'KLINIK.PKG_EHR_BASE_SIPARIS.GETIR_TOKEN_AUTH_BILGI → SNAP.TOKEN_AUTH_BILGI@HISDB (USERNAME / PASSWORD / AUTHKEY, AUTHNAME ile)\n'
           'Alınan token SNAP.TOKEN_BILGI@HISDB\'de tutulur (GETIR_TOKEN_BILGI) ve süresi dolana kadar yeniden kullanılır',
         b='Gövde yok.'),
    dict(s='Vademecum ilaç bilgisi', pv='Diğer firma', f='CM/AtlasPlus.Web/Common/VademecumHelper.cs', a=r'var response = client\.PostAsync\(requestUri, content\)',
         n='Reçetedeki ilaçların etkileşim / klinik kontrolü', v='POST', u='https://ilac-rehberi.ornek.com/v1/', p='prescription-clinic-control?_format=json',
         hs='web.config VademecumApiUrl', H=[['Authorization', 'Basic {{vademecumTokenBase64}}'], ['Content-Type', 'application/x-www-form-urlencoded']],
         ct='application/x-www-form-urlencoded', tk='Basic (token)',
         t="Authorization: Basic base64(<token>:) — token auth-token'dan (yukarıda)",
         b='form (InteractionRequestModel):\n  ProductIdList: ekrandan (reçetedeki ilaçların Vademecum ürün no\'ları),\n  PatientCharacteristics: hastanın yaş / cinsiyet / gebelik vb.,\n'
           f'  SymptomIdList, tanı / lab / beslenme listeleri: ekrandan; alanların tam form karşılığı {CX}'),
    dict(s='Vademecum ilaç bilgisi', pv='Diğer firma', f='CM/AtlasPlus.Web/Common/VademecumHelper.cs', a=r'"product-card/\{0\}\?_format=\{1\}"',
         n='İlaç bilgi kartı', v='GET', u='https://ilac-rehberi.ornek.com/v1/', p='product-card/{{urunNo}}?_format=html', hs='web.config VademecumApiUrl',
         H=[['Authorization', 'Basic {{vademecumTokenBase64}}']], tk='Basic (token)', t="Authorization: Basic base64(<token>:) — token tarayıcı çerezi vademecumtoken ya da auth-token'dan",
         b='Gövde yok; ProductId: ekrandan (seçilen ilaç)'),

    # ===== e-imza
    dict(s='Onaylarım yerel imza', pv='e-İmza firması', f='CM/AtlasPlus.Web/Controllers/EhrController.cs', a=r'/CoreApiPades/SignStepOneUploadFile',
         n='Seneka (Onaylarım) PAdES: imzalanacak PDF\'i yükle', v='POST', u='https://ornek.com', p='/CoreApiPades/SignStepOneUploadFile', hs='web.config SenekaESignApi',
         H=[['X-API-KEY', '{{senekaApiKey}}'], ['operationid', '{{operationId}}']], ct='multipart/form-data', tk='X-API-KEY',
         t='X-API-KEY başlığı: web.config SenekaESignApiKey (V2 uçlarında SenekaESignApiKey2; sürüm SenekaESignApiVersion)\noperationid: CM\'nin açtığı imza işleminin no\'su (cmSenekaSignOperation)',
         b='multipart: file = rapor PDF\'i (application/pdf)'),
    dict(s='Onaylarım yerel imza', pv='e-İmza firması', f='CM/AtlasPlus.Web/Controllers/EhrController.cs', a=r'/CoreApiPades/SignStepOnePadesCore"',
         n='Seneka PAdES: imza adım 1 (sertifika ile hazırlık)', v='POST', u='https://ornek.com', p='/CoreApiPades/SignStepOnePadesCore', hs='web.config SenekaESignApi',
         H=[['X-API-KEY', '{{senekaApiKey}}'], ['operationid', '{{operationId}}'], ['Content-Type', 'application/json']], tk='X-API-KEY', t='X-API-KEY: web.config SenekaESignApiKey',
         b='{\n  CerBytes: ekrandan (hekimin bilgisayarındaki imza aracından gelen sertifika),\n  FileData: boş,\n  OperationId / RequestId: CM\'nin açtığı imza işlemi,\n  DisplayLanguage: sabit "en"\n}',
         j='{\n  "CerBytes": "",\n  "FileData": "",\n  "OperationId": "{{operationId}}",\n  "RequestId": "",\n  "DisplayLanguage": "en"\n}'),
    dict(s='Onaylarım yerel imza', pv='e-İmza firması', f='CM/AtlasPlus.Web/Controllers/ReportController.cs', a=r'/CoreApiPades/signStepThreePadesCore',
         n='Seneka PAdES: imza adım 3 (imzayı PDF\'e göm)', v='POST', u='https://ornek.com', p='/CoreApiPades/signStepThreePadesCore', hs='web.config SenekaESignApi',
         H=[['X-API-KEY', '{{senekaApiKey}}'], ['Content-Type', 'application/json']], tk='X-API-KEY', t='X-API-KEY: web.config SenekaESignApiKey',
         b=f'İmza aracının döndürdüğü imza değeri ve işlem no; alanlar {CX}. XAdES için CoreApiXades/SignStepOneXadesCore ve signStepThreeXadesCore, imzalı dosya CoreApiDownload/downloadSignedFileCore; V2 uçları /V2/CoreApiFile/UploadFile, /V2/CoreApiPades/…'),
    dict(s='CloudPeer HSM e-imza', pv='e-İmza firması', f='CM/AtlasPlus.Web/Controllers/EhrController.cs', a=r'CloudPeerESignApi\}/sign-file/xades',
         n='CloudPeer (sunucuda HSM) XAdES imza', v='POST', u='https://ornek.com/cmcloudpeer/v2', p='/sign-file/xades', hs='web.config CloudPeerESignApi',
         H=[['Content-Type', 'application/json']], tk='PIN (body)', t='Başlıkta kimlik yok; hekimin TC\'si (Identifier) ve ekranda girdiği PIN (Password) body\'de gider',
         b='{\n  FileContent: ekrandan (imzalanacak XML),\n  Identifier: ekrandan transactionId, boşsa oturumdaki hekimin TCKN\'si,\n  Password: ekrandan (hekimin PIN\'i),\n  FileName: ekrandan\n}',
         j='{\n  "FileContent": "",\n  "Identifier": "{{hekimTc}}",\n  "Password": "{{pin}}",\n  "FileName": ""\n}'),
    dict(s='CloudPeer HSM e-imza', pv='e-İmza firması', f='CM/AtlasPlus.Web/Controllers/ReportController.cs', a=r'CloudPeerESignApi\}/sign-file/pades',
         n='CloudPeer PAdES imza (rapor PDF)', v='POST', u='https://ornek.com/cmcloudpeer/v2', p='/sign-file/pades', hs='web.config CloudPeerESignApi',
         H=[['Content-Type', 'application/json']], tk='PIN (body)', t='Başlıkta kimlik yok; Identifier (TCKN) ve PIN body\'de',
         b='{\n  FileContent: rapor PDF\'i (base64),\n  Identifier: hekimin TCKN\'si,\n  Password: ekrandan (PIN),\n  FileName: rapor adı\n}',
         j='{\n  "FileContent": "",\n  "Identifier": "{{hekimTc}}",\n  "Password": "{{pin}}",\n  "FileName": ""\n}'),
    dict(s='CloudPeer HSM e-imza', pv='e-İmza firması', f='CM/AtlasPlus.Web/Controllers/ReportController.cs', a=r'CloudPeerESignApi\}/token-status',
         n='CloudPeer: hekimin HSM sertifika durumu', v='POST', u='https://ornek.com/cmcloudpeer/v2', p='/token-status', hs='web.config CloudPeerESignApi',
         H=[['Content-Type', 'application/json']], tk='yok', t=NOAUTH, b=f'CloudPeerTokenStatus isteği (hekim kimliği); alanlar {CX}'),
    dict(s='Biznet mSign e-imza', pv='e-İmza firması', f='CM/AtlasPlus.Web/Global.asax.cs', a=r'SignArtApi\.SignArtApi\.Login',
         n='SignArt (Biznet) oturumu aç', v='', u='https://ornek.com/SignArt', p='', hs='web.config EGUVEN_URL (demo: EGUVEN_URL_DEMO)', H=[], tk='kullanıcı/şifre',
         t='SignArtClientAPI kütüphanesi (DLL) giriş yapar; kullanıcı / şifre web.config SignArtUser / SignArtPassword, şifreli saklanır, CryptorEngineHelper.Decrypt ile açılır\n'
           f'İsteğin biçimi (adres yolu, başlıklar) DLL içinde, {CX}',
         b=f'{CX} (kütüphane çağrısı)'),

    # ===== OBS
    dict(s='OBS (Ölüm Bildirim Sistemi)', pv='Sağlık Bakanlığı', f='CM/AtlasPlus.Web/Controllers/EhrController.cs', a=r'"\{0\}/AuthApi/connect/token", baseUrl\);\s*webClient\.Proxy',
         n="OBS token'ı al (ölüm bildirimi)", v='POST', u='https://obs.saglik.gov.tr', p='/AuthApi/connect/token', hs='sabit adres (EhrController.PostExFormOBS)',
         H=[['Content-Type', 'application/x-www-form-urlencoded']], ct='application/x-www-form-urlencoded', tk='OAuth connect/token',
         t=f'Token alma ucu (grant_type=password)\nusername / password: {SRC_CKYS}\nApplicationCode: kodda sabit; Rol: "Kurum" ya da "Hekim"; hash: boş\nProxy: web.config NetworkProxy',
         b='form:\n  username / password: CKYS hesabı,\n  grant_type: sabit "password",\n  Rol: Kurum / Hekim,\n  ApplicationCode: kodda sabit,\n  IdentyNumber: GETIR_MEDULA_YARDIMCI_SERVICES TCKIMLIKNO,\n  hash: boş',
         j='username={{ckysKullanici}}&password={{ckysSifre}}&grant_type=password&Rol=Kurum&ApplicationCode={{uygulamaKodu}}&IdentyNumber={{hekimTc}}&hash='),
    dict(s='OBS (Ölüm Bildirim Sistemi)', pv='Sağlık Bakanlığı', f='CM/AtlasPlus.Web/Controllers/EhrController.cs', a=r'"API/OBS/HbysServis/GetOlumBildirim\?SaglikKurulusuReferansNo="',
         n='Hastanın ölüm bildirimi var mı', v='GET', u='https://obsservices.saglik.gov.tr/', p='API/OBS/HbysServis/GetOlumBildirim?SaglikKurulusuReferansNo={{hastaNo}}', hs=HS_FIX,
         H=[['UserName', '{{ckysKullanici}}'], ['Password', '{{ckysSifre}}'], ['ApplicationCode', '{{uygulamaKodu}}'], ['Hash', '']], tk='UserName/Password',
         t=f'Gönderim: UserName, Password, ApplicationCode, Hash başlıkları\nUserName / Password: {SRC_CKYS}\nApplicationCode: kodda sabit',
         b='Gövde yok; SaglikKurulusuReferansNo: hasta no (form patientId)'),
    dict(s='OBS (Ölüm Bildirim Sistemi)', pv='Sağlık Bakanlığı', f='CM/AtlasPlus.Web/Controllers/EhrController.cs', a=r'"\{0\}/ObsWeb/OlumBildirimEkleWeb\?Authorization=',
         n='OBS ölüm bildirimi ekranını aç (yeni pencere)', v='', u='https://obs.saglik.gov.tr', p='/ObsWeb/OlumBildirimEkleWeb?Authorization={{obsToken}}&Param={json}',
         hs=HS_FIX, H=[], tk='token (adreste)', t='Adreste Authorization=<OBS access_token>; bildirim varsa OlumBildirimGoruntuleWeb açılır',
         b='Param (JSON, ObsInput):\n  TcKimlikNo: formdaki 201474_TC sorusu,\n  OlumZamani: formdaki 8558_TC sorusu,\n  SaglikKurulusuReferansNo: hasta no'),

    # ===== ICD-11 / yapay zekâ servisleri
    dict(s='ICD-11 kodlama (Bakanlık)', pv='Sağlık Bakanlığı', f='CM/AtlasPlus.Layer.Utility/ExternalServices/Icd11/Icd11Service.cs', a=r'"api/v1/icd11/sessions"',
         n='ICD-11 kodlama oturumu aç', v='POST', u='https://testapi-icd11.saglik.gov.tr/', p='api/v1/icd11/sessions', hs='KLINIK.T_APP_CONFIG, KEY = Icd11_Base_Url (UAT değeri)',
         H=[['Content-Type', 'application/json']], tk='yok',
         t='Başlıkta kimlik yok. Cevaptaki SessionToken / SessionUrl ekranda açılır\nDikkat: yalnız kodda sabit pilot personel listesindekiler kullanabilir (Icd11Authorization)',
         b='{\n  firmaKodu: KLINIK.T_APP_CONFIG Icd11_Firma_Kodu,\n  firmaAdi: KLINIK.T_APP_CONFIG Icd11_Firma_Adi,\n  tesisKodu: oturumdaki şube kodu,\n  tesisAdi: şube adı\n}',
         j='{\n  "firmaKodu": "",\n  "firmaAdi": "",\n  "tesisKodu": "",\n  "tesisAdi": ""\n}'),
    dict(s='MDAdvisor (yapay zekâ öneri)', pv='DHG içi servis', f='CM/AtlasPlus.Layer.Utility/ExternalServices/MDAdvisor/MdAdvisorService.cs', a=r'"fizik_muayene_notu"',
         n='Tanı önerisi', v='GET', u='http://192.0.2.10:8030/', p='predict?example_title={{sikayet}}&example_text={{hikaye}}&fizik_muayene_notu={{fizikMuayene}}',
         hs='web.config MDAdvisorDiagnosisBaseUrl', H=[], tk='yok', t=NOAUTH + ' Yalnız MDAdvisorDiagnosisServiceList\'teki servislerde açılır.',
         b='Gövde yok; adreste: example_title / example_text / fizik_muayene_notu: ekrandan (muayene metinleri)'),
    dict(s='MDAdvisor (yapay zekâ öneri)', pv='DHG içi servis', f='CM/AtlasPlus.Layer.Utility/ExternalServices/MDAdvisor/MdAdvisorService.cs', a=r'"example_gozlem"',
         n='Tetkik önerisi', v='GET', u='http://192.0.2.10:8060/', p='predict?example_title={{sikayet}}&example_text={{hikaye}}&example_gozlem={{gozlem}}',
         hs='web.config MDAdvisorInspectionBaseUrl', H=[], tk='yok', t=NOAUTH, b='Gövde yok; adreste: example_title / example_text / example_gozlem: ekrandan'),
    dict(s='Medikte (sesle yazma)', pv='DHG içi servis', f='CM/AtlasPlus.Web/Controllers/SpeechToTextController.cs', a=r'"MEDIKTE-API-KEY"',
         n='Ses kaydını metne çevir', v='POST', u='https://ornek.com/stt', p='', hs='web.config MedikteApiUrl',
         H=[['MEDIKTE-API-KEY', '{{medikteApiKey}}'], ['Accept', 'application/json'], ['Content-Type', 'application/json']], tk='API anahtarı',
         t='MEDIKTE-API-KEY başlığı: web.config MedikteApiKey', b='{\n  File: ekrandan (ses kaydı, base64; önce SaveSoundLog ile loglanır)\n}',
         j='{\n  "File": "(base64 ses)"\n}'),
    dict(s='Medikte (sesle yazma)', pv='DHG içi servis', f='CM/AtlasPlus.Web/Controllers/CoreController.cs', a=r'"MedikteApiUrlForCheck"',
         n='Medikte servisi ayakta mı', v='GET', u='https://ornek.com/healthcheck', p='', hs='web.config MedikteApiUrlForCheck', H=[], tk='yok', t=NOAUTH, b='Gövde yok.'),
    dict(s='SepsisAI', pv='DHG içi servis', f='CM/AtlasPlus.Web/Controllers/CriticalCareController.cs', a=r'SepsisAiAssistUrl \+ "/predict',
         n='Sepsis risk tahmini (yoğun bakım)', v='GET', u='http://192.0.2.10:8080', p='/predict?hastano={{hastaNo}}', hs='web.config SepsisAiAssistUrl', H=[], tk='yok', t=NOAUTH,
         b='Gövde yok; hastano: ekrandan (hasta no)'),
    dict(s='Medical Copilot', pv='DHG içi servis', f='CM/AtlasPlus.Web/Controllers/MedicalCopilotController.cs', a=r'MedicalCopilotUrl \+ "/transcribe"',
         n='Ses kaydını metne çevir', v='POST', u='http://192.0.2.10:8000/api/v1', p='/transcribe', hs='web.config MedicalCopilotUrl', H=[], ct='multipart/form-data', tk='yok', t=NOAUTH,
         b='multipart: file = ekrandan (ses, audio/webm)'),
    dict(s='Medical Copilot', pv='DHG içi servis', f='CM/AtlasPlus.Web/Controllers/MedicalCopilotController.cs', a=r'MedicalCopilotUrl \+ "/chat"',
         n='Sohbet: sayfa alanlarını doldurma önerisi', v='POST', u='http://192.0.2.10:8000/api/v1', p='/chat', hs='web.config MedicalCopilotUrl', H=[['Content-Type', 'application/json']],
         tk='yok', t=NOAUTH, b='{\n  message: ekrandan (hekimin mesajı),\n  page_schema: ekrandan (sayfanın alan şeması),\n  history: ekrandan (önceki mesajlar)\n}',
         j='{\n  "message": "",\n  "page_schema": {},\n  "history": []\n}'),
    dict(s='Medical Copilot', pv='DHG içi servis', f='CM/AtlasPlus.Web/Controllers/MedicalCopilotController.cs', a=r'MedicalCopilotUrl \+ "/intake"',
         n='Metinden form alanlarını çıkar', v='POST', u='http://192.0.2.10:8000/api/v1', p='/intake', hs='web.config MedicalCopilotUrl', H=[['Content-Type', 'application/json']],
         tk='yok', t=NOAUTH, b='{\n  transcript: ekrandan (transcribe çıktısı),\n  page_schema: ekrandan\n}', j='{\n  "transcript": "",\n  "page_schema": {}\n}'),
]

# CM ExternalAPI (calls coming in): how each controller checks the caller
EXT_AUTH = {
    'AoAPI': ('Basic', 'Authorization: Basic base64(kullanıcı:şifre); kullanıcı / şifre AuthenticationAttributeAO\'da kodda sabit (değer yazılmadı)'),
    'HsmAPI': ('Basic', 'Authorization: Basic; kullanıcı / şifre AuthenticationAttributeHsm\'de kodda sabit'),
    'MdOnlineAPI': ('Basic', 'Authorization: Basic; kullanıcı / şifre AuthenticationAttributeMdOnline\'da kodda sabit'),
    'WhatsappAPI': ('Basic', 'Authorization: Basic; kullanıcı / şifre AuthenticationAttributeWhatsapp\'ta kodda sabit'),
    'ExternalAPI': ('yok', 'Denetim yok: controller\'da kimlik filtresi tanımlı değil'),
    'MobileHealthAPI': ('yok', 'Denetim yok: controller\'da kimlik filtresi tanımlı değil'),
}
