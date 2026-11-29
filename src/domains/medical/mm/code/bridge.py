"""MM side of the "Dış bağlantılar" tab (codemap.py export_map -> data['BR']['mm']): rows(db, ctx) -> list of rows.

Row: [key, section, name, 'file:line', mode, chips[], db, provider | readable path, host]
  HTTP  'HTTP POST /externalapi/setoverrideorder'          C  CM endpoints MM calls (CM ExternalAPI, cmv2 Drugs); r[7] = path with value names
  TABLE 'TABLE STK_DEPO.T_STOK_KART' / 'TABLE DEPOPLUS.AP_ENT_CHARGE'   W/R/S  MM tables / DepoPlus objects CM or E-Nabız code reaches (key spelled
        as the other side writes it); MM's own writers / readers, or S "MM veritabanı" when no MM code touches it
  PROC  'PROC DEPOPLUS.PKG_DEPOPLUS_ENT.EKLE_AP_ENT_CHARGE_FOR_QR'      C/S  the same for MM / DepoPlus procedures (bodies are not in the repos)
  SVC   'SVC ÜTS (Ürün Takip Sistemi)'                     C  services outside DHG (r[7] provider, r[8] host; rows read from the configuration
        table carry r[9] = {k: configuration key, u: its UAT address, v: verb, p: added to the address, t: where the token comes from, b: body})
  JOB   'JOB Günlük transfer kabulü'                       C  scheduled work (Scheduler cron, Hangfire, workers, UAT DB jobs): r[7] how often,
        r[8] what it reaches, r[9] what it does, r[10] 'çalışıyor' | 'kapalı'
chips: where the code point is reached from (MM screens, else web / API actions, else scheduler jobs), at most 5.
Service addresses live in STK_MAGAZA.T_CONFIGURATION, not in the code: CFG below is a UAT snapshot of their host and path (read once by
hand, read-only; no values other than host / path were taken). Read only: the graph db and the source files; no network, nothing written."""
import json, os, re
from collections import defaultdict, deque

MM_REPOS = ('DEMO.MM.CP.2.0', 'DEMO.MM.CP.2.0.WEB')
SKIP = re.compile(r'(?i)[\\/](bin|obj|packages|node_modules|\.git|\.vs|\.claude|MigrationBackup|asd|Demo\.MM\.Wpf[^\\/]*|[^\\/]*Tests?)[\\/]')
ALIAS = {'WAREHOUSE': 'STK_DEPO', 'ITEM': 'STK_KALEM', 'PURCHASE': 'STK_SATINALMA', 'VENDOR': 'STK_TEDARIK', 'DEPOPLUS': 'STK_MAGAZA'}

# outside DHG: (provider, service); names shared with domains/medical/cm/code/bridge.py / domains/medical/enabiz/code/bridge.py EXTSVC meet on one row
UTS = ('Sağlık Bakanlığı', 'ÜTS (Ürün Takip Sistemi)')
WAYBILL = ('Diğer firma', 'ornek e-İrsaliye')
ILAC = ('Diğer firma', 'ornek İlaç / Tıbbi Cihaz')
FUSION = ('Oracle (ERP)', 'Oracle Fusion ERP (REST)')
OIC = ('Oracle (ERP)', 'Oracle Integration Cloud (OIC)')
HOSTS = [('saglik.gov.tr', UTS), ('ornek.com', WAYBILL), ('integration.', OIC), ('oraclecloud.com', FUSION)]
# STK_MAGAZA.T_CONFIGURATION (UAT): key -> ('svc', (provider, service), host) | ('cm', verb, path on the CM application)
CFG = {'UtsServiceUrl': ('svc', UTS, 'utsuygulama.saglik.gov.tr'),
       'ErpTokenWaybillLoginUrl': ('svc', WAYBILL, 'ornek.com'), 'ErpGetViewWaybill': ('svc', WAYBILL, 'ornek.com'),
       'ErpWaybillStatusPDFCheck': ('svc', WAYBILL, 'ornek.com'), 'eWaybillsUrl': ('svc', WAYBILL, 'ornek.com'),
       'ornekIlacTibbiUrl': ('svc', ILAC, 'ornek.com'),
       'ErpGetOnhandBalancesStart': ('svc', FUSION, 'fsn-test.fa.ornek.oraclecloud.com'), 'ErpPOFormPDF': ('svc', FUSION, 'fsn-test.fa.ornek.oraclecloud.com'),
       'ErpProductPurchaseRequestDetailCancel': ('svc', FUSION, 'fsn-test.fa.ornek.oraclecloud.com'), 'ErpSupplyRequestUrl': ('svc', FUSION, 'fsn-test.fa.ornek.oraclecloud.com'),
       'ErpUpdateStatuPurchaseRequest': ('svc', FUSION, 'fsn-test.fa.ornek.oraclecloud.com'),
       'ErpGoodsReceiveCorrectionUrl': ('svc', OIC, 'oic-test.integration.ornek.oraclecloud.com'),
       'ErpMaterialMovement': ('svc', OIC, 'oic-test.integration.ornek.oraclecloud.com'),
       'ErpProductSupplyRequestDetailCancel': ('svc', OIC, 'oic-test.integration.ornek.oraclecloud.com'),
       'ErpPurchaseRequestUrl': ('svc', OIC, 'oic-test.integration.ornek.oraclecloud.com'),
       'ErpSupplierReturnUrl': ('svc', OIC, 'oic-test.integration.ornek.oraclecloud.com'),
       'ErpTransferOrderShipmentUrl': ('svc', OIC, 'oic-test.integration.ornek.oraclecloud.com'),
       'ErpUpdateStatuUrl': ('svc', OIC, 'oic-test.integration.ornek.oraclecloud.com'),
       'RCV_020_(OIC)_Url': ('svc', OIC, 'oic-test.integration.ornek.oraclecloud.com'),
       # CM: ExternalAPI application (/Cm/WebApi/ExternalAPI, route {controller}/{action}) and the cmv2 pharmacy API (/cmv2-api)
       'CmOverrideOrder': ('cm', 'POST', '/ExternalAPI/SetOverrideOrder'),
       'CmGetMedicineInfoUrl': ('cm', 'POST', '/ExternalAPI/GetMedicineInfo'),      # no value in UAT: the ExternalAPI action of the same name
       'CmCreateDrugUrl': ('cm', 'POST', '/api/pharmacy/Drugs/CreateDrug'), 'CmUpdateDrugUrl': ('cm', 'PUT', '/api/pharmacy/Drugs/UpdateDrugLabel'),
       'CmDeleteDrugUrl': ('cm', 'PUT', '/api/pharmacy/Drugs/ActivateDrug'), 'CmCheckDrugTagUrl': ('cm', 'GET', '/api/pharmacy/Drugs/{serviceCode}/CheckDrugTag'),
       'CmGetDrugUnitListServiceUrl': ('cm', 'GET', '/api/pharmacy/Drugs')}
CMBASE = 'CmServiceUrl'          # + "ExternalAPI/X" in the code, or XOperations.X() routes on the web side (CmOperations)
CFG_RE = re.compile(r'ConfigurationDictionary\s*\[\s*"([\w()]+)"\s*\]|GetConfiguration(?:Value)?\(\s*"([\w()]+)"')
# STK_MAGAZA.T_CONFIGURATION VALUE of the service keys (UAT snapshot, only http addresses read; no user names / passwords)
_OIC = 'https://oic-test.integration.ornek.oraclecloud.com/ic/api/integration/v2/flows/rest/project/'
_FSN = 'https://fsn-test.fa.ornek.oraclecloud.com/fscmRestApi/resources/11.13.18.05/'
_PC = 'https://ornek.com/api/atlas/v1/'
CFG_URL = {'UtsServiceUrl': 'https://utsuygulama.saglik.gov.tr',
           'ErpTokenWaybillLoginUrl': _PC + 'oauth/login', 'ErpGetViewWaybill': _PC + 'ers/waybill/thirdParty/viewWaybill',
           'ErpWaybillStatusPDFCheck': _PC + 'ers/waybill/thirdParty/getStatus', 'eWaybillsUrl': _PC + 'ers/waybill/thirdParty/eWaybills',
           'ornekIlacTibbiUrl': _PC + 'ilactibbicihaz',
           'ErpGetOnhandBalancesStart': _FSN + 'inventoryOnhandBalances?q=', 'ErpPOFormPDF': _FSN + 'purchaseOrders/',
           'ErpProductPurchaseRequestDetailCancel': _FSN + 'purchaseRequisitions/', 'ErpSupplyRequestUrl': _FSN + 'supplyRequests',
           'ErpUpdateStatuPurchaseRequest': _FSN + 'purchaseRequisitions/',
           'ErpGoodsReceiveCorrectionUrl': _OIC + 'RCV/ENT_RCV_021/1.0/TeslimalmaDuzeltme', 'ErpMaterialMovement': _OIC + 'INV/ENT_INV_090/1.0/MalzemeHareket',
           'ErpProductSupplyRequestDetailCancel': _OIC + 'INV/ENT_INV_075/1.0/TransferEmriGuncelle',
           'ErpPurchaseRequestUrl': _OIC + 'PO/ENT_PO_050/1.0/SiparisTalebiOlustur', 'ErpSupplierReturnUrl': _OIC + 'RCV/ENT_RCV_022/1.0/TeslimalmaIade',
           'ErpTransferOrderShipmentUrl': _OIC + 'INV/ENT_INV_076/1.0/TransferEmriSevkiyat', 'ErpUpdateStatuUrl': _OIC + 'INV/ENT_INV_060/1.0/TransferEmri',
           'RCV_020_(OIC)_Url': _OIC + 'RCV/ENT_RCV_020/1.0/TeslimAlma'}
# how each service method calls: method -> (verb, added to the address, token, body); body ('dto', class, camelCase) is read from the class
_MIRTH = ("Kaynak: MIRTH.ERP_TOKEN tablosu, TOKEN_TYPE = '{}'\nGönderim: Authorization: Bearer <token>\nKod: ErpServices.GetToken\n"
          "Not: MM token'ı kendisi almaz; tabloyu MM dışındaki bir süreç doldurur")
TOK_OIC, TOK_FSN = _MIRTH.format('OIC'), _MIRTH.format('FSN')
TOK_IRS = ("1. MIRTH.ERP_TOKEN'da TOKEN_TYPE = 'IRSALIYE' satırı aranır\n"
           "2. Yoksa ornek'a giriş: ErpTokenWaybillLoginUrl'e POST { username, password } (ErpTokenWaybillUserName / ErpTokenWaybillPassword ayarları)\n"
           "Gönderim: Authorization: Bearer <access_token> (bellekte tutulur)\nKod: ErpServices.GetTokenForWaybillLogin")
TOK_UTS = ("Kaynak: STK_DEPO.V_SUBE_PARAMETRE, PARAMETERS_CODE = 'UTS_TOKEN' (şubenin aktif satırı)\n"
           "Gönderim: utsToken başlığı\nKod: ChargeData.GetUtsTokenByFacility")
NOBODY = 'Gövde yok; ölçütler adreste.'
# the business step of each call, in Turkish (OIC flow names in the addresses: TransferEmriSevkiyat, TeslimAlma, TeslimalmaIade ...)
NAMES = {'GetAcceptedProductOnUtsServices': 'ÜTS: bekleyen alma bildirimlerini sorgulama', 'UsedNotificationOperation': 'ÜTS: kullanım (sarf) bildirimi',
         'CancelUsedNotificationOperation': 'ÜTS: kullanım bildirimi iptali', 'NoticeToReceiveOperation': 'ÜTS: alma bildirimi',
         'SendSupplierReturnsToornek': 'Tedarikçiye iade bildirimi (ilaç / tıbbi cihaz)', 'GetTokenForWaybillLogin': 'e-İrsaliye girişi (token alma)',
         'SendPurchaseRequest': 'Sipariş (satın alma) talebi oluşturma', 'SendSupplyRequest': 'Tedarik (transfer) talebi oluşturma',
         'ProductSupplyRequestDetailCancel': 'Transfer emri satırı iptali', 'ProductPurchaseRequestDetailCancel': 'Satın alma talebi satırı iptali',
         'GetViewWaybill': 'e-İrsaliye görüntüleme (PDF)', 'ErpShipmentIntegration': 'e-İrsaliye oluşturma (sevkiyat / iade irsaliyesi)',
         'SendShipmentRequest': 'Transfer emri sevkiyatı', 'SendSupplierReturn': 'Teslim alma iadesi (tedarikçiye iade)',
         'SendSupplierCorrection': 'Teslim alma düzeltmesi', 'WaybillStatusPDFCheck': 'e-İrsaliye durum sorgulama', 'ErpTakeDeliveryIntegration': 'Teslim alma',
         'GetInventoryOnhandBalances': 'ERP eldeki stok sorgulama', 'ErpUpdateStatu': 'Transfer emri durum sorgulama',
         'ErpUpdateStatuPurchaseRequest': 'Satın alma talebi satır durumu sorgulama', 'GetPOFormPdf': 'Satın alma siparişi formu (PDF)',
         'SendMaterialMovement': 'Muhtelif işlem (malzeme hareketini ERP\'ye bildirme)'}
CALLS = {
    'GetAcceptedProductOnUtsServices': ('POST', '/UTS/uh/rest/bildirim/alma/bekleyenler/sorgula/offset', TOK_UTS,
                                        '{ ADT: sonuç satır sayısı (500), OFF: sonraki sayfanın başı (ikinci istekten itibaren) }'),
    'UsedNotificationOperation': ('POST', '/UTS/uh/rest/bildirim/kullanim/ekle', TOK_UTS,
                                  '{ UNO: ürün no, SNO: seri no (seri varsa), LNO + ADT: lot no ve adet (lot varsa), YDM: yenidoğan mı, GIT: kullanım tarihi, '
                                  'TUR: kimlik türü, HAA / HAS: hasta adı / soyadı, DNO: belge no, TKN | YKN | PAN: kimlik türüne göre TC / yabancı kimlik / pasaport no }'),
    'CancelUsedNotificationOperation': ('POST', '/UTS/uh/rest/bildirim/kullanim/iptal', TOK_UTS, '{ BID: iptal edilecek kullanım bildiriminin no\'su }'),
    'NoticeToReceiveOperation': ('POST', '/UTS/uh/rest/bildirim/alma/ekle', TOK_UTS, '{ VBI: firmanın verme bildirimi no, ADT: adet }'),
    'SendSupplierReturnsToornek': ('POST', '', "Kaynak: MIRTH.ERP_TOKEN, TOKEN_TYPE = 'EFATURA' (yoksa iş hata verir)\nGönderim: Authorization: Bearer <token>\n"
                                           "Kod: UTSData.GetornekTokenFromDb\nDikkat: hata metni 'IRSALIYE' der, sorgu 'EFATURA' arar",
                                           ('dto', 'ornekIlacTibbiRequest', True)),
    'GetTokenForWaybillLogin': ('POST', '', 'Token alma ucu: bu çağrının kendisi token üretir.',
                                '{ username, password } (ErpTokenWaybillUserName / ErpTokenWaybillPassword ayarları); yanıttaki access_token sonraki çağrılarda kullanılır.'),
    'SendPurchaseRequest': ('POST', '', TOK_OIC, ('dto', 'PurchaseRequestRequestModel', False)),
    'SendSupplyRequest': ('POST', '', TOK_FSN, ('dto', 'SupplyRequestRequestModel', False)),
    'ProductSupplyRequestDetailCancel': ('POST', '', TOK_OIC, '{ SupplyOrderReferenceNumber, SupplyOrderReferenceLineNumber, Action: "CANCEL", '
                                         'AdditionalControl: ErpAdditionalControlProductSupplyRequestDetailCancel ayarı }'),
    'ProductPurchaseRequestDetailCancel': ('POST', '{RequisitionLineId}/child/lines/{LineStatus}/action/cancel', TOK_FSN,
                                           '{ cancelReason: "Kullanıcı tarafından iptal edildi" } (Content-Type: application/vnd.oracle.adf.action+json)'),
    'GetViewWaybill': ('GET', '', TOK_IRS, '{ uniqueId: işlem no, despatchNumber: "" } (GET isteğinin gövdesinde); yanıt irsaliye PDF\'i.'),
    'ErpShipmentIntegration': ('PUT', '', TOK_IRS, ('dto', 'WaybillCreateModel', False)),
    'SendShipmentRequest': ('POST', '', TOK_OIC, '{ SupplyOrderReferenceNumber: talep no, SupplyOrderReferenceLineNumber: satır no\'ları, '
                            'AdditionalControl: ErpShipmentAdditionalControl ayarı "1" ise true }'),
    'SendSupplierReturn': ('POST', '', TOK_OIC, ('dto', 'SupplierReturnOrCorrectionModel', False)),
    'SendSupplierCorrection': ('POST', '', TOK_OIC, ('dto', 'SupplierReturnOrCorrectionModel', False)),
    'WaybillStatusPDFCheck': ('POST', '', TOK_IRS, '{ uniqueId: işlem no, despatchNumber: "" }'),
    'ErpTakeDeliveryIntegration': ('POST', '', TOK_OIC, ('dto', 'TakeDeliveryCreateModel', False)),
    'GetInventoryOnhandBalances': ('GET', 'ItemNumber={itemNumber};OrganizationCode={organizationCode};SummaryLevel=Subinventory&fields=ItemNumber,PrimaryQuantity',
                                   TOK_FSN, NOBODY + ' Adresin sonu ErpGetOnhandBalancesEnd ayarından gelir.'),
    'ErpUpdateStatu': ('GET', '?pOrgCode={OrgCode}&pStartDate={dd-MM-yyyy}&pEndDate={dd-MM-yyyy}&pSupplyOrderRef={talep no}&pSupplyOrderLineRef={satır no}&pLimit=100&pOffset=0',
                       TOK_OIC, NOBODY),
    'ErpUpdateStatuPurchaseRequest': ('GET', '{ErpTransferOrderHeaderId}/child/lines/{ErpTransferOrderLineId}?expand=DFF&onlyData=true&fields=LineStatus', TOK_FSN, NOBODY),
    'GetPOFormPdf': ('POST', '{PoHeaderId}/action/viewPDF', TOK_FSN, 'Gövde yok (Content-Type: application/vnd.oracle.adf.action+json); yanıt sipariş formu PDF\'i.'),
    'SendMaterialMovement': ('POST', '', TOK_OIC, ('dto', 'CreateMaterialMovementModel', False)),
}
MMREF = re.compile(r'(?i)(?<![\w.])(STK_DEPO|STK_KALEM|STK_MAGAZA|STK_SATINALMA|STK_TEDARIK|DEPOPLUS)\s*\.\s*([A-Z_][A-Z0-9_$#]*)(?:\s*\.\s*([A-Z_][A-Z0-9_$#]*))?|(?<![\w.])(PCK_DEPOPLUS_\w+)\s*\.\s*(\w+)')


def dto_tree(classes, cls, camel, depth=0):
    """fields of a request class as they go out: (json name, C# name, type, class, sub fields, is list); [JsonProperty] names kept, [JsonIgnore] left out."""
    body, out, alias = classes.get(cls), [], None
    if body is None or depth > 3: return out
    for s in (x.strip() for x in body.split('\n')):
        if s.startswith('//'): continue
        m = re.match(r'\[JsonProperty\(\s*(?:PropertyName\s*=\s*)?"([^"]+)"', s)
        if m: alias = m.group(1); continue
        if s.startswith('[JsonIgnore'): alias = '-'; continue
        m = re.match(r'public\s+([\w<>?,.\s]+?)\s+(\w+)\s*\{\s*get', s)
        if not m: continue
        t, n = m.group(1).replace('?', '').strip(), m.group(2)
        name, alias = alias or (n[0].lower() + n[1:] if camel else n), None
        if name == '-': continue
        inner = re.sub(r'^(?:List|IList|IEnumerable|ICollection)<(.+)>$', r'\1', t)
        sub = dto_tree(classes, inner, camel, depth + 1) if inner in classes and inner != cls else None
        out.append((name, n, inner, cls, sub, inner != t))
    return out


ASSIGN = re.compile(r'^\s*(?:[\w.]+\.)?(\w+)\s*=\s*(?![=>])(.+?)[,;]?\s*(?://.*)?$', re.M)


def method_at(text, pos):
    hs = [h.start() for h in re.finditer(r'\n\s*(?:public|private|protected|internal)\s[^\n;=]*\(', text[:pos])]
    st = hs[-1] if hs else max(0, pos - 4000)
    i, d = text.index('{', st), 0
    for j in range(i, len(text)):
        d += {'{': 1, '}': -1}.get(text[j], 0)
        if not d: break
    return text[st:j]


def elem(t):
    return re.sub(r'^(?:List|IList|IEnumerable|ICollection|IQueryable)<(.+)>$|^(.+)\[\]$', lambda m: m.group(1) or m.group(2), (t or '').strip())


class Src:
    """where a request field's value comes from: table.column (EF mapping), ERP facility parameter, the screen (request Dto), a constant or the send time."""
    def __init__(self, texts, js=(), web=()):
        self.texts, self.js, self.web, self.props, self.maps, self.rets, self.memo = texts, js, web, defaultdict(dict), {}, defaultdict(list), {}
        for t in texts:
            for m in re.finditer(r'\bclass\s+(\w+)[^{;]*\{', t):
                d, i = 1, m.end()
                while d and i < len(t): d += {'{': 1, '}': -1}.get(t[i], 0); i += 1
                for p in re.finditer(r'public\s+([\w<>?,.\[\]]+(?:\s*<[^>]*>)?)\s+(\w+)\s*\{\s*get', t[m.end():i]):
                    self.props[m.group(1)].setdefault(p.group(2), p.group(1).replace('?', '').replace(' ', ''))
            m = re.search(r'IEntityTypeConfiguration<(\w+)>', t)
            tab = m and re.search(r'ToTable\(\s*"(\w+)"', t)
            if tab: self.maps[m.group(1)] = (tab.group(1), dict(re.findall(r'Property\(\s*\w+\s*=>\s*\w+\.(\w+)\s*\)\s*\.HasColumnName\(\s*"(\w+)"', t)))
            for m in re.finditer(r'^\s*(?:public|private|protected|internal)[\w\s]*?\s(?:Task<(.+?)>|([\w<>\[\],]+))\s+(\w+)\s*\(', t, re.M):
                self.rets[m.group(3)].append((m.group(1) or m.group(2)).replace(' ', ''))

    def ret(self, name):
        ts = self.rets.get(name, [])
        return next((t for t in ts if re.sub(r'<.*', '', elem(t)) in self.maps), ts[0] if ts else '')

    def scope(self, region):
        """variable -> type, variable -> first value, parameters of the method."""
        vt, dc, hdr = {}, {}, region[:region.index('{')]
        args, d, cur = [], 0, ''
        for ch in hdr[hdr.index('(') + 1:hdr.rindex(')')] if '(' in hdr else '':
            d += {'<': 1, '>': -1}.get(ch, 0)
            if ch == ',' and not d: args.append(cur); cur = ''
            else: cur += ch
        args.append(cur)
        for a in args:
            w = a.split('=')[0].split()
            if len(w) >= 2: vt[w[-1]] = w[-2].replace('?', '')
        params = set(vt)
        for m in re.finditer(r'(?<![\w.])(var|[A-Z][\w<>.\[\]?]*|string|long\??|int\??|decimal\??|bool\??)\s+(\w+)\s*=\s*(?![=>])([^;]+);', region):
            if m.group(1) != 'var': vt.setdefault(m.group(2), m.group(1).rstrip('?'))
            dc.setdefault(m.group(2), m.group(3).strip())
        for m in re.finditer(r'(?<![\w.])(\w+)\s*=\s*(?![=>])([^;]+);', region):
            v = m.group(2).strip()
            if m.group(1) in dc and re.fullmatch(r'null|""|0', dc[m.group(1)]) and not re.fullmatch(r'null|""|0', v): dc[m.group(1)] = v
        for m in re.finditer(r'foreach\s*\(\s*\w+\s+(\w+)\s+in\s+([\w.]+)', region):
            vt.setdefault(m.group(1), elem(self.typeof(m.group(2), vt, dc)))
            dc.setdefault(m.group(1), m.group(2) + '.First()')
        for m in re.finditer(r'([\w.]+)\s*\.\s*ForEach\(\s*(\w+)\s*=>', region):
            vt.setdefault(m.group(2), elem(self.typeof(m.group(1), vt, dc)))
        return vt, dc, params

    def typeof(self, e, vt, dc, depth=0):
        e = re.sub(r'^await\s+', '', (e or '').strip())
        m = re.match(r'new\s+([\w.]+)', e)
        if m: return m.group(1).split('.')[-1]
        m = re.match(r'(.+?)\.(?:FirstOrDefault|First|SingleOrDefault|LastOrDefault)\(\)$', e)
        if m: return elem(self.typeof(m.group(1), vt, dc, depth + 1))
        m = re.match(r'(?:[\w.]*\.)?(\w+)\s*\(', e)
        if m: return self.ret(m.group(1))
        parts = e.split('.')
        if not re.fullmatch(r'\w+', parts[0]): return ''
        t = vt.get(parts[0]) or (self.typeof(dc[parts[0]], vt, dc, depth + 1) if parts[0] in dc and depth < 3 else '')
        for p in parts[1:]: t = self.props.get(re.sub(r'<.*', '', elem(t)), {}).get(p, '')
        return t

    def owner(self, chain, vt, dc):
        parts = chain.split('.')
        if len(parts) < 2: return None, None
        return re.sub(r'<.*', '', elem(self.typeof('.'.join(parts[:-1]), vt, dc))), parts[-1]

    def root(self, v, dc, params, depth=0):
        """the method parameter a variable is read from (firstDetail = requestDto.Lines.FirstOrDefault() -> requestDto)."""
        if v in params: return v
        if v in dc and depth < 4:
            m = re.match(r'(?:await\s+)?([a-zA-Z_]\w*)\??\.', dc[v])
            if m: return self.root(m.group(1), dc, params, depth + 1)
        return None

    def candidates(self, vt, dc):
        out = set()
        for t in list(vt.values()) + [self.typeof(v, vt, dc) for v in dc]:
            t = re.sub(r'<.*', '', elem(t))
            out.add(t)
            out.update(re.sub(r'<.*', '', elem(x)) for x in self.props.get(t, {}).values())
        return [t for t in out if t in self.maps]

    def say(self, e, vt, dc, params, depth=0, origin=True):
        e = re.sub(r'^await\s+', '', e.strip().rstrip(','))
        e = re.sub(r'^\((?:decimal|int|long|double|string|bool)\??\)\s*', '', e)
        e = re.sub(r'^(?:Convert\.To\w+|SafeParse\w+|Math\.Round|decimal\.Parse|long\.Parse|int\.Parse)\((.+?)(?:,[^()]*)?\)$', r'\1', e)
        e = re.sub(r'(?:\.ToString\([^()]*\)|\.Value|\?\?\s*[^?:]+)$', '', e).strip()
        if re.fullmatch(r'"[^"]*"|-?\d+(\.\d+)?|true|false', e): return 'sabit ' + e
        m = re.search(r'Get\w*ParameterValue\w*\(\s*"(\w+)"', e)
        if m: return 'ERP şube parametresi ' + m.group(1)
        if re.search(r'\b(?:DateTime|DateTimeOffset)\.Now\b|^now\b', e): return 'gönderim anı'
        if re.fullmatch(r'\w+', e) and e in dc and depth < 3 and e not in params: return self.say(dc[e], vt, dc, params, depth + 1, origin)
        m = re.search(r'(?<![\w."])([a-zA-Z_]\w*(?:\??\.\w+)+)\b(\s*\()?', e)
        ch = m and re.sub(r'\.(?:Length|Count|HasValue|Key)$', '', m.group(1).replace('?.', '.').rsplit('.', 1)[0] if m.group(2) else m.group(1).replace('?.', '.'))
        if ch and '.' not in ch and ch in dc and depth < 3 and ch not in params: return self.say(dc[ch], vt, dc, params, depth + 1, origin)
        if ch and '.' in ch:
            t, p = self.owner(ch, vt, dc)
            root = ch.split('.')[0]
            if t not in self.maps:
                c = [x for x in self.candidates(vt, dc) if p in self.maps[x][1]]
                if len(c) == 1: t = c[0]
            if t in self.maps and p in self.maps[t][1]:
                col = f'{self.maps[t][0]}.{self.maps[t][1][p]}'
                o = [x for x in (self.origin(t, p) if origin else '').split(' ya da ') if x and not x.startswith(col)] + ([DB_COLS[col]] if origin and col in DB_COLS else [])
                return col + (f' ← {" ya da ".join(o)}' if o else '')
            r = self.root(root, dc, params)
            if r and re.search(r'Dto|Request', vt.get(r, '')): return 'ekrandan (' + p + ')'
        m = re.search(r'_dbContext\.(\w+)\b.*?(?:Select\(\s*\w+\s*=>\s*\w+\.(\w+)|\)\s*\??\.(\w+))', e)
        if m:
            ent = next((re.sub(r'^DbSet<(.+)>$', r'\1', ty) for ps in self.props.values() for n, ty in ps.items() if n == m.group(1) and ty.startswith('DbSet<')), '')
            col = m.group(2) or m.group(3)
            if ent in self.maps and col in self.maps[ent][1]: return f'{self.maps[ent][0]}.{self.maps[ent][1][col]}'
        m = re.search(r'_\w+\.(\w+)\(', e)
        if m: return f'DB / kod: {m.group(1)}()'
        return 'kod: ' + (e if len(e) <= 60 else e[:57] + '…')

    def screen(self, meth, prop):
        """what the MM web screen posting to <meth> sends as <prop>: None when no screen posts there, '' when the screen leaves it out."""
        found = None
        for js in self.js:
            for u in re.finditer(r'''['"/]''' + meth + r'''['"?]''', js):
                fs = [f.start() for f in re.finditer(r'(?m)^[ \t]{0,4}(?:async\s+)?function\s+\w+\s*\(|^[ \t]{0,4}(?:var|let|const)\s+\w+\s*=\s*(?:async\s+)?function', js[:u.start()])]
                reg = js[fs[-1] if fs else max(0, u.start() - 6000):u.start()]
                found = ''
                a = re.search(r'\b\w+\.' + prop + r'\s*=\s*([^;\n]+?)\s*;', reg, re.I) or re.search(r'(?<![\w.])' + prop + r'\s*:\s*([^,\n}]+)', reg, re.I)
                if a: return self.js_say(re.sub(r'\s*//.*$', '', a.group(1)).strip(), reg, js, prop=prop)
        return found

    def js_say(self, e, reg, js, depth=0, prop=''):
        e = re.sub(r'\s*\?\?\s*null$', '', e)
        if re.fullmatch(r'null|undefined|""|\'\'', e): return 'ekran boş gönderir'
        if re.fullmatch(r'''"[^"]*"|'[^']*'|-?\d+(\.\d+)?|true|false''', e): return 'ekranda sabit ' + e.replace("'", '"')
        if re.search(r'\.val\(\)|\.is\(|\.prop\(\s*[\'"]checked|getDate|\.value\b', e):
            sel = re.search(r'''\$\(\s*['"]#([\w-]+)''', e)
            s2 = sel and re.search(r'''#''' + sel.group(1) + r'''['"]\s*\)\s*\.select2\((?:(?!\.select2\().){0,1500}?url\s*:\s*['"]([^'"?]+)''', js, re.S)
            if s2:
                act = s2.group(1).rstrip('/').split('/')[-1]
                col = self.served(act, prop) if prop else ''
                return f'kullanıcı listeden seçer (liste DB → {col})' if col else f'kullanıcı listeden seçer ({act})'
            return 'kullanıcı ekranda girer / seçer'
        m = re.search(r'''\.(?:data|attr)\(\s*['"](?:data-)?([\w-]+)['"]''', e)
        if m:
            a = re.search(r'data-' + m.group(1) + r'''\s*=\s*["']['"]?\s*\+\s*([\w.$\[\]]+)''', js, re.I)
            if a and depth < 4: return self.js_say(a.group(1), js[:a.start()], js, depth + 1, prop)
            return 'kullanıcı ekranda girer' if re.search(r'quantity|miktar|note|not$|aciklama|explanation', m.group(1), re.I) else 'ekranda satır verisi (' + m.group(1) + ')'
        m = re.fullmatch(r'[a-zA-Z_]\w*', e)
        if m and depth < 4:
            d = [x for x in re.finditer(r'\b' + e + r'\s*=\s*(?![=>])([^;\n]+);', js) if not re.fullmatch(r"\s*(?:''|\"\"|null|0)\s*", x.group(1))]
            if d:
                vals = list(dict.fromkeys(self.js_say(x.group(1).strip(), js[:x.start()], js, depth + 1, prop) for x in d))
                seen, uniq = set(), []
                for v in vals:
                    if v.lower() not in seen: seen.add(v.lower()); uniq.append(v)
                return ' ya da '.join(uniq[:3])
        m = re.fullmatch(r'(\w+)(?:\.\w+|\[\w+\])*\.(\w+)', e)
        if m:
            u = list(re.finditer(r'''url\s*:\s*['"]([^'"?]+)''', reg))
            if u:
                act = u[-1].group(1).rstrip('/').split('/')[-1]
                col = self.served(act, m.group(2))
                return f'DB → ekran: {col}' if col else f'ekrana {act} servisinden ({m.group(2)})'
        if re.search(r'\bindex\b|\bel\b', e): return 'ekranda satır sırası'
        return 'ekranda: ' + (e if len(e) <= 40 else e[:37] + '…')

    def served(self, act, prop):
        """table.column behind <prop> of what the web action <act> returns: web controller -> API path -> API controller -> AppService -> entity."""
        key = ('srv', act, prop)
        if key in self.memo: return self.memo[key]
        self.memo[key] = ''
        api = act
        for t in self.web:
            m = next((x for x in re.finditer(r'\s' + act + r'\s*\(', t) if re.match(r'[^;{=]*\)\s*\{', t[x.end():])), None)
            if not m: continue
            o = re.search(r'\b\w+\.(\w+)\(\)', method_at(t, m.end()).split('PostMethod', 1)[-1].split('GetMethod', 1)[-1])
            if o:
                p = next((re.search(r'\b' + o.group(1) + r'\(\)\s*=>\s*"([^"]+)"', w) for w in self.web if re.search(r'\b' + o.group(1) + r'\(\)\s*=>', w)), None)
                if p: api = p.group(1).rstrip('/').split('/')[-1]
            break
        app = api
        for t in self.texts:
            m = re.search(r'IActionResult>?\s+' + api + r'\s*\(', t)
            if m:
                c = re.search(r'_\w+\.(\w+)\(', method_at(t, m.end()).split('{', 1)[-1])
                if c: app = c.group(1)
                break
        for t in self.texts:
            m = next((x for x in re.finditer(r'(?:public|private)\s+(?:async\s+)?[\w<>\[\],\s]+?\s' + app + r'\s*\(', t) if re.match(r'[^;{]*\)\s*\{', t[x.end():])), None)
            if not m or re.search(r'class\s+\w*Controller\b', t): continue
            reg = method_at(t, m.end())
            vt, dc, params = self.scope(reg)
            a = re.search(r'(?<![\w.])' + prop + r'\s*=\s*(?![=>])([^,;\n]+)', reg)
            s = self.say(a.group(1), vt, dc, params, origin=False) if a else ''
            if not s.startswith(('T_', 'V_')):
                r = re.sub(r'<.*', '', elem(self.ret(app)))
                s = f'{self.maps[r][0]}.{self.maps[r][1][prop]}' if r in self.maps and prop in self.maps[r][1] else ''
            if not s:
                c = re.search(r'_\w+\.(\w+)\(', reg[reg.index('{'):])
                s = self.sql_col(c.group(1), prop) if c else ''
            self.memo[key] = s
            break
        return self.memo[key]

    def body_of_method(self, name, kind, want=''):
        out = [method_at(t, x.end()) for t in self.texts for x in re.finditer(r'\s' + name + r'\s*\(', t)
               if re.match(r'[^;{]*\)\s*\{', t[x.end():]) and re.search(kind, t[max(0, x.start() - 200):x.start()])]
        return next((r for r in out if re.search(want, r)), out[0] if out else '') if want else (out[0] if out else '')

    def sql_col(self, data, prop):
        """column behind <prop> of a Dapper query run by the data method <data> (KALEM_KOD for ItemCode, or ... AS KALEM_KOD)."""
        reg = self.body_of_method(data, r'(?:public|private)', r'Queries\.|QueryAsync|_dbContext')
        q = re.search(r'(\w*Queries)\.(\w+)\(', reg)
        sql = self.body_of_method(q.group(2), r'string') if q else reg
        if not sql: return ''
        sn = re.sub(r'(?<=[a-z0-9])(?=[A-Z])', '_', prop).upper()
        a = re.search(r'([\w.]+)\s+(?:AS\s+)?"?' + sn + r'"?\s*[,\s"]', sql, re.I)
        e = a.group(1) if a and '.' in a.group(1) else None
        if not e:
            a = re.search(r'\b(\w+)\.' + sn + r'\b', sql)
            e = a and a.group(0)
        if not e: return ''
        al, col = e.rsplit('.', 1)
        tb = re.search(r'(?:\w+\.)?((?:T|V)_\w+)\s+' + re.escape(al) + r'\b', sql)
        return f'{tb.group(1)}.{col.upper()}' if tb else ''

    def ui(self, s, reg):
        """'ekrandan (P)' from a request Dto -> what the screen really sends as P."""
        m = re.match(r'ekrandan \((\w+)\)', s or '')
        if not m: return s
        h = re.search(r'(\w+)\s*\(', reg[:reg.index('{')] if '{' in reg else reg)
        r = self.screen(h.group(1), m.group(1)) if h else None
        return 'API isteğinden (' + m.group(1) + ')' if r is None else r

    def origin(self, t, p):
        """how T.P gets its value before it is saved: facility parameter, the screen, another column."""
        if (t, p) in self.memo: return self.memo[(t, p)]
        self.memo[(t, p)] = ''
        out = []
        for text in self.texts:
            for m in re.finditer(r'\b(\w+)\.' + p + r'\s*=\s*(?![=>])([^;]+);', text):
                if 'Mapping' in text[:300]: break
                reg = method_at(text, m.start())
                vt, dc, params = self.scope(reg)
                if re.sub(r'<.*', '', elem(vt.get(m.group(1), ''))) != t: continue
                out.append(self.ui(self.say(m.group(2), vt, dc, params, origin=False), reg))
            for m in re.finditer(r'\bnew\s+' + t + r'\s*(?:\(\s*\))?\s*\{', text):
                d, i = 1, m.end()
                while d and i < len(text): d += {'{': 1, '}': -1}.get(text[i], 0); i += 1
                a = re.search(r'(?<![\w.])' + p + r'\s*=\s*(?![=>])([^,\n]+)', text[m.end():i])
                if not a: continue
                reg = method_at(text, m.start())
                vt, dc, params = self.scope(reg)
                s = self.say(a.group(1), vt, dc, params, origin=False)
                sm = re.fullmatch(r'\w+\.(\w+)(?:\s*\?\?.*)?', a.group(1).strip().rstrip(','))
                if not s.startswith('ekrandan') and sm and 'Dto' in text[max(0, m.start() - 400):m.start()]: s = 'ekrandan (' + sm.group(1) + ')'
                out.append(self.ui(s, reg))
        flat, seen = [], set()
        for x in (y for o in out if o for y in o.split(' ya da ')):
            if x.lower() not in seen and not x.startswith("ekranda: '"): seen.add(x.lower()); flat.append(x)
        keep = [x for x in flat if x.startswith(('ekran', 'kullanıcı', 'DB →', 'API', 'ERP şube', 'sabit', 'gönderim', 'DB /', 'T_', 'V_'))] or [x for x in flat if x.startswith('kod:')][:1]
        self.memo[(t, p)] = ' ya da '.join(keep[:4])
        return self.memo[(t, p)]


def builder(code, cls, res):
    """(class, C# name) -> (value expression, where it comes from), read from the method that fills the request class."""
    for text in code:
        m = re.search(r'\bnew\s+' + cls + r'\b', text)
        if not m: continue
        region = method_at(text, m.start())
        vt, dc, params = res.scope(region)
        src = {}
        for c in {cls} | set(re.findall(r'\bnew\s+(\w+)\s*(?:\(\s*\))?\s*\{', region)):
            at = region.find('new ' + c) if c != cls else 0
            for a in ASSIGN.finditer(region, max(at, 0)):
                e = a.group(2).strip()
                if e.startswith('new ') or a.group(1) in ('var', 'if') or '//' in region[region.rfind('\n', 0, a.start() + 1):a.start(1)]: continue
                if (c, a.group(1)) not in src: src[(c, a.group(1))] = (e, res.ui(res.say(e, vt, dc, params), region) or 'ekran göndermiyor')
        return src
    return {}


# UAT snapshot: PL/SQL that inserts the rows the services send (TUM_KAYNAK, INSERT INTO ...), and the columns the konsinye job fills from patient charges
_KON = 'konsinye paketi: '
DB_WRITERS = {
    'T_SATINALMA_ISTEM': "MIRTH.PKG_ERP.BATCH_KONSINYE_CLAIM (hasta charge'larından konsinye talep), STK_DEPO.PKG_MIN_MAX.PROCESS_B1_ANA / _SURGERY / _PHARMACY (min-max B1 talebi)",
    'T_SUPPLY_ISTEM': 'MIRTH.PKG_ERP.BATCH_MIN_MAX_MAIN / _AML / _ECZ, EKLE_MRK_SUPPLY_ISTEM; STK_DEPO.PKG_MIN_MAX.PROCESS_A_ANA / _SURGERY / _PHARMACY (min-max talebi)',
    'T_MAL_ALIM_ERP': "MIRTH.PKG_ERP.BATCH_KAYDET_T_MAL_ALIM (ERP'den gelen teslim alma satırları)",
    'T_STOK_ISLEM': 'STK_DEPO.SET_STOK_ISLEM, STK_DEPO.KABUL_STOK_NAKIL'}
DB_WRITERS.update({k + '_DETAIL': DB_WRITERS[k] for k in ('T_SATINALMA_ISTEM', 'T_SUPPLY_ISTEM')})
DB_COLS = {
    'T_SATINALMA_ISTEM.HASTA_ID': _KON + 'hasta no (T_HASTA_CHARGE.MRN)',
    'T_SATINALMA_ISTEM.PROCESS_TIP': _KON + 'sabit "Konsinye"', 'T_SATINALMA_ISTEM.KALEM_CLASS': _KON + 'sabit "MK"',
    'T_SATINALMA_ISTEM.SHIP_TO_KONUM': _KON + 'boş',
    'T_SATINALMA_ISTEM_DETAY.CHARGE_SATIR_NO': _KON + 'T_HASTA_CHARGE.MRN-VISIT_NO-CHARGE_ID',
    'T_SATINALMA_ISTEM_DETAY.CHARGE_TARIH': _KON + 'T_HASTA_CHARGE.CHARGE_TARIH',
    'T_SATINALMA_ISTEM_DETAY.TIBBI_SERVIS_ID': _KON + "'0' || T_HASTA_CHARGE.TIBBI_SERVIS_ID",
    'T_SATINALMA_ISTEM_DETAY.KALEM_KOD': _KON + 'T_HASTA_CHARGE.SERVIS_KOD',
    'T_SATINALMA_ISTEM_DETAY.MIKTAR': _KON + 'T_HASTA_CHARGE.PIECE',
    'T_SATINALMA_ISTEM_DETAY.SOZLESME_SATIR_ID': _KON + 'T_TEDARIKCILER_KALEM_FIYAT_ERP.AGREEMENTLINE_ID',
    'T_SATINALMA_ISTEM_DETAY.UOM_ADI': _KON + 'sabit "AD"', 'T_SATINALMA_ISTEM_DETAY.DESTINATION_TIP_KOD': _KON + 'sabit "EXPENSE"',
    'T_SATINALMA_ISTEM_DETAY.REQUESTED_TESLIM_TARIH': _KON + 'SYSDATE + 2'}


SAMPLE = {'string': '', 'bool': False, 'DateTime': '2026-01-01T00:00:00', 'Guid': '{9F89C84A-0000-4000-8000-A6075C1588E3}'}


def body_of(tree, src):
    """the body as text (field: where its value comes from) and a sample JSON for Postman."""
    def txt(fs, d):
        rows = []
        for name, n, t, c, sub, lst in fs:
            if sub is not None:
                o, cl = ('[{', '}]') if lst else ('{', '}')
                rows.append('  ' * d + f'{name}: {o}\n' + ',\n'.join(txt(sub, d + 1)) + '\n' + '  ' * d + cl)
            else: rows.append('  ' * d + name + (': ' + re.sub(r'ekrandan \((\w+)\)', lambda m: 'ekrandan' if m.group(1).lower() == n.lower() else m.group(0), src[(c, n)][1]) if (c, n) in src else ''))
        return rows
    def val(t, c, n):
        e = src.get((c, n), ('', ''))[0]
        if re.fullmatch(r'"[^"]*"|-?\d+(\.\d+)?|true|false', e): return json.loads(e)
        return SAMPLE.get(t, 0 if t in ('int', 'long', 'decimal', 'double', 'short') else '')
    def js(fs):
        return {name: ([js(sub)] if lst else js(sub)) if sub is not None else ([] if lst else val(t, c, n)) for name, n, t, c, sub, lst in fs}
    body = '{\n' + ',\n'.join(txt(tree, 1)) + '\n}'
    tabs = list(dict.fromkeys(re.findall(r'\b(T_[A-Z0-9_]+)\.', body)))
    notes = [f'  {t} ← {DB_WRITERS[t]}' for t in tabs if t in DB_WRITERS and not (t.endswith('_DETAIL') and t[:-7] in tabs)]
    if notes: body += "\n\nBu tablolara DB'de yazan paketler (ekran dışında da kayıt açılır):\n" + '\n'.join(notes)
    return body, json.dumps(js(tree), ensure_ascii=False, indent=2)


def text_json(b):
    """sample JSON from a body written as text ({ KEY: meaning, A / B: … })."""
    if not b.startswith('{'): return ''
    keys = [k.strip() for line in b.split('\n')[1:] for k in re.split(r'\s*[+/|]\s*', (re.match(r'\s{2}([^:{}\n]+?)(?::|,|$)', line) or [None, ''])[1]) if k.strip()]
    return json.dumps({k: '' for k in keys if re.fullmatch(r'\w+', k)}, ensure_ascii=False, indent=2)


def pretty(s):
    """body text laid out one field per line with nested lists and objects indented; a note after the closing brace goes on its own line."""
    out, d, par, q, i = [], 0, 0, False, 0
    nl = lambda: out.append('\n' + '  ' * d)
    while i < len(s):
        c, two = s[i], s[i:i + 2]
        if c == '"': q = not q
        if q or c == '"': out.append(c)
        elif two == '[{': out.append('[{'); d += 1; nl(); i += 1
        elif two == '}]': d -= 1; nl(); out.append('}]'); i += 1
        elif c == '(': par += 1; out.append(c)
        elif c == ')': par -= 1; out.append(c)
        elif c == '{': out.append('{'); d += 1; nl()
        elif c == '}': d -= 1; nl(); out.append('}')
        elif c == ',' and d and not par: out.append(','); nl()
        elif c == ' ' and out and out[-1].startswith('\n'): pass
        elif not d and c in ' ;' and out and out[-1] in ('}', '}]'): out.append('\n')
        else: out.append(c)
        i += 1
    return re.sub(r'[ \t]+\n', '\n', ''.join(out)).strip()


def http_key(verb, path):
    segs = [s for s in path.strip('/').split('/') if s]
    return f'HTTP {verb} /' + '/'.join('{}' if '{' in s else s.lower() for s in segs), f'{verb} /' + '/'.join(s if '{' in s else s.lower() for s in segs)


def rows(db, ctx):
    base = ctx['meta'](db, 'base')
    files = {i: (os.path.basename(r), p) for i, r, p in db.execute('SELECT id, repo, path FROM files')}
    if not any(r in MM_REPOS for r, _ in files.values()): return []
    kind = {i: (k, n, f or '', l or 0) for i, k, n, f, l in db.execute('SELECT id, kind, name, file, line FROM nodes')}
    up = defaultdict(list)
    for s, d, t in db.execute('SELECT src, dst, type FROM edges'):
        if s != d: up[d].append((s, t))
    meth = defaultdict(list)                  # file -> [(line, node)] for the method around a hit
    for i, (k, n, f, l) in kind.items():
        if f.startswith(MM_REPOS) and k in ('web', 'api', 'util', 'dal', 'cs'): meth[f].append((l, i))
    for v in meth.values(): v.sort()
    short = lambda n: re.sub(r'^[\w.]+:', '', n)
    memo = {}
    def chips(i):
        """where a code point is reached from: MM screens (views), else web / API actions, else scheduler jobs; at most 5."""
        if i is None: return []
        if i in memo: return memo[i]
        seen, q, views, web, api, jobs = {i}, deque([i]), set(), set(), set(), set()
        while q and len(seen) < 800:
            x = q.popleft()
            k, n, f, _ = kind[x]
            if k == 'view': views.add(re.sub(r'^(?:DepoPlus\.Web/)?Views/', '', n).replace('.cshtml', '')); continue
            if k == 'web': web.add(short(n))
            elif k == 'api': api.add(short(n))
            if '/Jobs/' in f: jobs.add(short(n).split('.')[0])
            for s, t in up[x]:
                if s in seen or t not in ('calls', 'api', 'ajax', 'action', 'includes', 'proc'): continue
                seen.add(s); q.append(s)
        memo[i] = r = (sorted(views) or sorted(web) or sorted(api) or sorted(jobs))[:5]
        return r
    def around(f, ln):
        return max((x for x in meth.get(f, []) if x[0] <= ln), default=(0, None))[1]
    section = lambda f: f.split('/')[2] if f.count('/') > 2 else f.split('/')[0]
    classes = {}                              # request classes (ServiceModel / Dto projects) for the bodies of the service calls
    for repo, rel in files.values():
        if repo != MM_REPOS[0] or not rel.endswith('.cs') or not re.search(r'ServiceModel|Dto', rel) or SKIP.search('/' + rel): continue
        try: text = ctx['read_text'](os.path.join(base, repo, rel))
        except OSError: continue
        for m in re.finditer(r'\bclass\s+(\w+)[^{;]*\{', text):
            d, i = 1, m.end()
            while d and i < len(text): d += {'{': 1, '}': -1}.get(text[i], 0); i += 1
            classes.setdefault(m.group(1), text[m.end():i - 1])
    code, model = [], []                      # AppService files that fill the request classes; entities, mappings, Dtos and data code to trace their values
    for repo, rel in files.values():
        if repo != MM_REPOS[0] or not rel.endswith('.cs') or SKIP.search('/' + rel) or not re.search(r'AppService|Domain|Data|Dto|ServiceModel|Controllers/', rel): continue
        try: text = ctx['read_text'](os.path.join(base, repo, rel))
        except OSError: continue
        model.append(text)
        if rel.endswith('AppService.cs'): code.append(text)
    js, web = [], []                          # web screens (what they post and load) and the web controllers / API paths between them and the services
    for repo, rel in files.values():
        if repo != MM_REPOS[1] or rel.endswith('.min.js') or not (rel.endswith('.js') and '/Scripts/Modules/' in '/' + rel or rel.endswith('.cs') and re.search(r'Controllers/|/Url/', rel)): continue
        try: (js if rel.endswith('.js') else web).append(ctx['read_text'](os.path.join(base, repo, rel)))
        except OSError: pass
    res = Src(model, js, web)
    def call(key, name):
        """r[9] of a service row: configuration key, its UAT address, and how the method calls it (verb, address, token, body)."""
        spec = CALLS.get(name.split('.')[-1])
        info = {'k': key, 'u': CFG_URL.get(key, ''), 'n': NAMES.get(name.split('.')[-1], '')}
        if spec:
            v, p, tok, body = spec
            if isinstance(body, tuple): b, j = body_of(dto_tree(classes, body[1], body[2]), builder(code, body[1], res))
            else: b = pretty(body); j = text_json(b)
            info.update(v=v, p=p, t=tok, b=b, j=j if v != 'GET' else '', h='utsToken' if tok is TOK_UTS else 'Authorization')
        return info
    out, seen = [], set()
    def add(r):
        k = (r[0], r[3], r[4])
        if k not in seen: seen.add(k); out.append(r)
    # --- 1. service addresses read from the configuration table (ConfigurationDictionary["X"]) and address literals in the code
    for fid, (repo, rel) in files.items():
        if repo not in MM_REPOS or SKIP.search('/' + rel) or not rel.endswith(('.cs', '.config', '.json')): continue
        try: text = ctx['read_text'](os.path.join(base, repo, rel))
        except OSError: continue
        f = f'{repo}/{rel}'
        lines = text.split('\n')
        live = lambda pos: not re.search(r'(//|^\s*\*)', text[text.rfind('\n', 0, pos) + 1:pos].replace('://', ''))      # not in a comment line
        for m in CFG_RE.finditer(text):
            key = m.group(1) or m.group(2)
            if not live(m.start()): continue
            ln = text.count('\n', 0, m.start()) + 1
            node = around(f, ln)
            name = short(kind[node][1]) if node else rel.split('/')[-1]
            c = CFG.get(key)
            if key == CMBASE:            # "ExternalAPI/UpdateSurgeryPackageRequestStatus" next to the base address
                lit = re.search(r'"/?(ExternalAPI/\w+)"', ' '.join(lines[ln - 1:ln + 1]))
                if not lit: continue          # the web controllers' base address: the calls are their CmOperations routes (below)
                c = ('cm', 'POST', '/' + lit.group(1))
            if not c: continue
            if c[0] == 'svc':
                add([f'SVC {c[1][1]}', section(f), name, f'{f}:{ln}', 'C', chips(node) or [f'ayar {key}'], 0, c[1][0], c[2], call(key, name)])
            else:
                k_, disp = http_key(c[1], c[2])
                add([k_, section(f), name, f'{f}:{ln}', 'C', chips(node) or [f'ayar {key}'], 0, disp])
        for m in re.finditer(r'(?i)https?://([a-z0-9.\-]+)[^\s"\'<>]*', text):
            host = m.group(1).lower()
            hit = ILAC if 'ilactibbicihaz' in m.group(0) else next((s for h, s in HOSTS if h in host), None)
            if not hit or not live(m.start()) or 'ornek.com' in host: continue
            ln = text.count('\n', 0, m.start()) + 1
            node = around(f, ln)
            add([f'SVC {hit[1]}', section(f), short(kind[node][1]) if node else rel.split('/')[-1], f'{f}:{ln}', 'C',
                 chips(node) or (['ayar dosyası'] if rel.endswith(('.json', '.config')) else ['adres sabiti']), 0, hit[0], host,
                 {'k': '', 'u': m.group(0), 'n': 'Ayar yoksa kullanılan yedek adres' if 'ContainsKey' in text[m.start() - 300:m.start()] else 'Kodda sabit adres'}])
    # --- 2. web side: PostMethod<T>(req, CmOperations.X(), _cmApiUrl) -> the CM ExternalAPI action (route constants in WebApiUrl/CmOperations.cs)
    ops = {(c, n): r for c, n, r in db.execute("SELECT cls, name, extra FROM defs WHERE kind='mmop'")}
    for fid, sk, sp, sc, sn, a, b, c, ln in db.execute("SELECT fid, skind, sproj, scls, sname, a, b, c, line FROM refs WHERE rtype='mmop' AND a LIKE 'Cm%'"):
        route = ops.get((a, b))
        if not route: continue
        repo, rel = files[fid]
        f = f'{repo}/{rel}'
        node = around(f, ln)
        k_, disp = http_key({'Get': 'GET', 'Put': 'PUT', 'Delete': 'DELETE'}.get(c, 'POST'), '/' + route)
        add([k_, section(f), f'{sc}.{sn}', f'{f}:{ln}', 'C', chips(node) or [f'{a}.{b}()'], 0, disp])
    # --- 3. MM / DepoPlus tables and procedures CM or E-Nabız code reaches: the MM side of those keys
    refs = {}
    for rp in ctx['REPOS']:
        nm = os.path.basename(rp)
        if nm in MM_REPOS: continue
        for dp, dn, fn in os.walk(rp):
            dn.sort(); fn.sort()   # same order on Windows and Linux
            if SKIP.search(dp + os.sep): dn[:] = []; continue
            for fl in fn:
                if not fl.lower().endswith(('.pkb', '.prc', '.fnc', '.trg', '.vw', '.cs')): continue
                try: text = ctx['read_text'](os.path.join(dp, fl))
                except OSError: continue
                up_ = text.upper()
                if 'DEPOPLUS' not in up_ and 'MM_' not in up_: continue
                for m in MMREF.finditer(text):
                    if re.search(r'(--|//)', text[text.rfind('\n', 0, m.start()) + 1:m.start()]): continue
                    if m.group(4): s, a, b = 'DEPOPLUS', m.group(4).upper(), m.group(5).upper()
                    else: s, a, b = m.group(1).upper(), m.group(2).upper(), (m.group(3) or '').upper()
                    if a.startswith('SQ_') or a.endswith('_SEQ') or b in ('NEXTVAL', 'CURRVAL'): continue
                    call = text[m.end():m.end() + 3].lstrip().startswith('(')
                    pre = up_[max(0, m.start() - 40):m.start()]
                    tab = re.search(r'(FROM|JOIN|INTO|UPDATE|MERGE\s+INTO|DELETE\s+FROM|DELETE)\s*$', pre)
                    if b or a.startswith('PCK_') or call and not tab: key = 'PROC ' + '.'.join(x for x in (s, a, b) if x)
                    elif tab or s != 'DEPOPLUS' or a.startswith(('T_', 'V_', 'AP_')): key = f'TABLE {s}.{a}'
                    else: continue
                    refs.setdefault(key, nm)
    tabnode = {n: i for i, (k, n, f, l) in kind.items() if k == 'table'}
    procnode = {n: i for i, (k, n, f, l) in kind.items() if k == 'proc'}
    mm_src = lambda s: kind[s][2].startswith(MM_REPOS)
    for key, who in sorted(refs.items()):
        t, name = key.split(' ', 1)
        p = name.split('.')
        mmname = '.'.join([ALIAS.get(p[0], p[0])] + p[1:])
        node = (tabnode if t == 'TABLE' else procnode).get(mmname)
        users = [(s, ty) for s, ty in up[node] if mm_src(s) and ty in ('reads', 'writes', 'proc', 'calls')] if node is not None else []
        if users:
            w = [s for s, ty in users if ty == 'writes'][:4]
            r = [s for s, ty in users if ty == 'reads'][:0 if w else 4]
            c = [s for s, ty in users if ty in ('proc', 'calls')][:4]
            for s, mode in [(x, 'W') for x in w] + [(x, 'R') for x in r] + [(x, 'C') for x in c]:
                f = kind[s][2]
                add([key, section(f), short(kind[s][1]), f'{f}:{kind[s][3]}', mode, chips(s) or [f'{"yazan" if mode == "W" else "okuyan" if mode == "R" else "çağıran"} MM kodu'], 0])
        else:
            f = kind[node][2] if node is not None else ''
            add([key, 'DB', mmname, f'{f}:{kind[node][3]}' if f else 'MM veritabanı (kaynağı repoda yok)', 'S',
                 ['MM kodunda erişim bulunamadı' if node is not None else f'{"MM tablosu" if t == "TABLE" else "DepoPlus / MM paketi"}, {who} kullanıyor'], 1])
    return out + jobs(ctx)


# MM's scheduled work (map tab "Zamanlanmış işler"). (name, part, file, anchor regex, how often, what it reaches, what it does)
# how often: ('cron', file, regex) 5-field cron read from the file (tz 'utc': Hangfire without a time zone, shown with TR = UTC+3),
# ('cfg', file, regex, enable regex) cron + Enabled flag in appsettings, ('need', file, regex, key) registered only when the config has key,
# ('re', regex, state[, why off]) a literal in the job's own file, ('fix', text, state) no schedule in the code,
# ('db', interval, text, state, why off) UAT snapshot. r[9] marks: "Ne işe yarar:" / "Ne işe yarardı:", "Kapalı:" (web/core/bridge.js splits on them).
# Row: [key, part, class, file:line, 'C', [], 0, how often, what it reaches, what it does, 'çalışıyor' | 'kapalı']
SCH, UTSI = 'Demo.MM/Demo.MM.Scheduler/Startup.cs', 'Demo.MM/Demo.MM.Service.UTS/HangfireJobInitializer.cs'
UTSJ, ITSJ = 'Demo.MM/Demo.MM.Service.UTS/BackgroundJobs/SendUts.cs', 'Demo.MM/Demo.MM.Service.UTS/BackgroundJobs/ItsCreateFromSpec.cs'
SCHED, HANG = 'Demo.MM.Scheduler (cron)', 'Demo.MM.Service.UTS (Hangfire)'
sch = lambda cls: ('cron', SCH, r'AddCronJob<' + cls + r'>[\s\S]*?\n\s*c\.CronExpression = @"([^"]*)"')
hang = lambda job: ('cron', UTSI, '"' + re.escape(job) + r'",\s*x => x\.\w+\([^)]*\),\s*"([^"]+)"', 'utc')
TRANSFER = 'STK_DEPO.KABUL_STOK_NAKIL'
ACCEPT = ('RequestTransfer servisine (AcceptWaitingStockTransferListByJob) {} türüyle istek atar; otomatik kabul türü {} olan depolara gelen bekleyen '
          'transferleri (STK_DEPO.T_STOK_ISLEM_GECICI; sterilizasyon deposuna gelen Reuse Blue satırları hariç) IDA001 kullanıcısıyla '
          'STK_DEPO.KABUL_STOK_NAKIL prosedürüyle kabul eder.')
TRACEY = 'Tracey → ÜTS / İTS (Sağlık Bakanlığı)'
JOBS = [
    ('Aylık transfer kabulü', SCHED, 'Demo.MM/Demo.MM.Scheduler/Jobs/TransferJobs/MonthlyAcceptStockTransferJob.cs', r'class MonthlyAcceptStockTransferJob',
     sch('MonthlyAcceptStockTransferJob'), TRANSFER, ACCEPT.format('Monthly', 'aylık') + ' Önceki ayın transferlerini alır.'),
    ('Günlük transfer kabulü', SCHED, 'Demo.MM/Demo.MM.Scheduler/Jobs/TransferJobs/DailyAcceptStockTransferJob.cs', r'class DailyAcceptStockTransferJob',
     sch('DailyAcceptStockTransferJob'), TRANSFER, ACCEPT.format('Daily', 'günlük') + ' Bu ayın (ayın 1\'inde önceki ayın) transferlerini alır.'),
    ('Transfer anında kabul', SCHED, 'Demo.MM/Demo.MM.Scheduler/Jobs/TransferJobs/TimeOfTransferAcceptStockTransferJob.cs',
     r'class TimeOfTransferAcceptStockTransferJob', sch('TimeOfTransferAcceptStockTransferJob'), TRANSFER,
     ACCEPT.format('TimeOfTransfer', '"transfer anında"') + ' Dünden bu yana gelenlere bakar.'),
    ('Bitmemiş istasyon sayımlarını iptal', SCHED, 'Demo.MM/Demo.MM.Scheduler/Jobs/CountingJobs/DailyNotFinishedStationCountCancelJob.cs',
     r'class DailyNotFinishedStationCountCancelJob', sch('DailyNotFinishedStationCountCancelJob'), 'STK_DEPO.T_ADET',
     'Counting servisine (CancelNotFinishedStationCountByJob) istek atar; aktif, bileşenli istasyonlara bağlı depolarda dün başlatılıp hâlâ '
     '"Started" durumunda kalan sayımları IDA001 kullanıcısıyla iptal eder. Adı "Daily" olsa da sık çalışır.'),
    ('Mail bildirimi oluştur', SCHED, 'Demo.MM/Demo.MM.Scheduler/Jobs/MailNotificationJobs/MinutelyMailNotificationCreateJob.cs',
     r'class MinutelyMailNotificationCreateJob', sch('MinutelyMailNotificationCreateJob'), 'STK_MAGAZA.T_MAIL_BILDIRIM',
     'MailDefinition servisine (CreateMailNotification) istek atar; mail gerektiren stok hareketlerini (STK_MAGAZA.V_STOK_ISLEM_MAIL_YENI) '
     'okuyup STK_MAGAZA.T_MAIL_BILDIRIM\'a bildirim kaydı ekler.'),
    ('Mail bildirimi gönder', SCHED, 'Demo.MM/Demo.MM.Scheduler/Jobs/MailNotificationJobs/MinutelyMailNotificationSenderJob.cs',
     r'class MinutelyMailNotificationSenderJob', sch('MinutelyMailNotificationSenderJob'), 'MIRTH.T_EMAIL (mail)',
     'MailDefinition servisine (SendWaitingNotificationByJob) istek atar; gönderilmemiş bildirimleri (min altı stok, eksi bakiye, istasyon arızası '
     'vb.) tanımlı alıcılara HTML mail olarak MIRTH.T_EMAIL\'e yazar ve gönderildi işaretler.'),
    ('Günlük stok sıfırlama', SCHED, 'Demo.MM/Demo.MM.Scheduler/Jobs/TransferJobs/DailyResetStocksJob.cs', r'class DailyResetStocksJob',
     sch('DailyResetStocksJob'), 'STK_DEPO.SET_STOK_ISLEM',
     'Warehouse servisine (StockCard/DailyResetStocksJob) istek atar; günlük sıfırlanacak depo / ürün stoklarını (STK_DEPO.V_DAILY_RESET_STOK) '
     'okuyup eksi miktarlı stok düzeltme hareketiyle (SET_STOK_ISLEM, IDA001) sıfırlar.'),
    ('Günlük min-max değişim maili', SCHED, 'Demo.MM/Demo.MM.Scheduler/Jobs/MailNotificationJobs/DailyMinMaxLog.cs', r'class DailyMinMaxLog',
     sch('DailyMinMaxLog'), 'Log servisi (Elastic) → MIRTH.T_EMAIL',
     'MailDefinition servisine (SendDailyMinMaxLog) istek atar; Log servisinden (api/minmaxlog, Elasticsearch) son 24 saatin min-max değişim '
     'loglarını alıp şube bazında "Min-Max Değişim Bildirimi" maili olarak MIRTH.T_EMAIL\'e yazar.'),
    ('UTSJobPoolNight (ÜTS kuyruğu hazırla)', HANG, UTSJ, r'public void Run\(\)', hang('UTSJobPoolNight'), 'STK_DEPO.T_UTS_BILDIRIM_BASLIK / DETAIL',
     'PKG_DEPOPLUS_UTS ile ERP stoklarını T_UTS\'e taşır, birkaç gün önceki kullanımları hazırlar ve gönderilmemişleri ÜTS bildirim satırı '
     '(TRACEY_STATUS = F) olarak yazar. Tracey\'e gönderimi SendUTSJobHourly yapar.'),
    ('SendUTSJobHourly (ÜTS gönderimi)', HANG, UTSJ, r'public async Task RunBatch\(\)', hang('SendUTSJobHourly'), TRACEY,
     'Bekleyen (TRACEY_STATUS = F) ÜTS bildirimlerini Tracey üzerinden ÜTS\'ye gönderir (alım kabulü ya da kullanım / verme), sonucu '
     'T_UTS_BILDIRIM_BASLIK / DETAIL\'e yazar. Adı "Hourly" olsa da daha sık çalışır.'),
    ('ITS_Create_From_Spec_<şube>', HANG + ', şube başına', ITSJ, r'public async Task Run\(string facilityCode\)',
     ('need', UTSI, r'"ITS_Create_From_Spec_" \+ item,\s*x => x\.Run\(item\),\s*"([^"]+)"', 'FacilityCodes'), TRACEY,
     'Şubenin gönderilmemiş T_ITS_SPEC kayıtlarından (en çok 1000) İTS bildirimi oluşturup Tracey\'e gönderir, T_ITS_SPEC.IS_GONDER = 1 yapar.'),
    ('Sarf İptal Bildirimi Oluşturma', HANG, ITSJ, r'public async Task ConsumeCancelJob\(\)', hang('Sarf İptal Bildirimi Oluşturma'),
     'STK_DEPO.T_ITS_BILDIRIM_BASLIK / DETAIL',
     'İptal bekleyen (IS_SEND = -1) T_ITS_SPEC satırlarından CONSUME_CANCEL tipli İTS bildirimi yazar ve satırı siler; Tracey\'e gönderimi '
     '"Its Hızlı Gönderim" yapar.'),
    ('ITS - Process Incomings', HANG, ITSJ, r'public async Task ProcessItsIncomings\(\)', hang('ITS - Process Incomings'),
     'STK_DEPO.T_ITS_INCOMING_BILDIRIMLER_* → İTS bildirimi, QR stok kartı',
     'Gelen İTS bildirimlerini (MIRTH_STATUS = Q) partiler hâlinde işler: barkoddan ürünü bulur, iptal / mal alım için İTS bildirimi ve '
     'QR stok kartı hareketi yazar. Dış servis çağırmaz. Tracey bir bildirim gönderdiğinde (UTS/SaveItsIncoming) ayrıca hemen kuyruğa da alınır.'),
    ('Its Hızlı Gönderim', HANG, ITSJ, r'public async Task RunBatchItsSend\(\)', hang('Its Hızlı Gönderim'), TRACEY,
     'Son 30 dakikada oluşmuş, bekleyen (TRACEY_STATUS = F) İTS bildirimlerini Tracey\'e gönderir ve detayları T / E işaretler. '
     'Daha eski bekleyenleri bu iş yeniden denemez.'),
    ('Uts Temizleme', HANG, UTSJ, r'public async Task RunClearNoStockRecords\(\)', hang('Uts Temizleme'), 'STK_DEPO.T_UTS',
     'Son 2 ay ile 5 gün öncesi arasında hata almış (IS_SEND = 5) T_UTS satırlarını sıfırlayıp ÜTS bildirim hazırlığını yeniden dener. '
     'Koddaki "saatlik" yorumu yanlış; günde bir çalışır.'),
    ('EWayBill Üretim Tarihi Güncelleme', HANG, UTSJ, r'public async Task UpdateEWayBillProductionDate\(\)', hang('EWayBill Üretim Tarihi Güncelleme'),
     'STK_DEPO.T_EWAYBILLS_DETAY_ERP',
     'Üretim tarihi boş e-irsaliye detaylarını aynı lot ve ürünün ÜTS bildirimindeki üretim tarihiyle günceller. Yalnız veritabanı içi.'),
    ('Hatalı UTS Bildirimleri Yeniden Gönder', HANG, UTSJ, r'public async Task RetryFailedNotifications\(\)',
     hang('Hatalı UTS Bildirimleri Yeniden Gönder'), TRACEY,
     '"Accept UTS Notification failed" hatası almış ÜTS bildirimlerinin hatalı (E) detaylarını bekleyene (F) çekip Tracey\'e yeniden gönderir.'),
    ('ornek İlaç/Tıbbi Cihaz Gönderim', HANG, 'Demo.MM/Demo.MM.Service.UTS/BackgroundJobs/ornekIlacTibbiJob.cs',
     r'public class ornekIlacTibbiJob', hang('ornek İlaç/Tıbbi Cihaz Gönderim'), 'ornek İlaç / Tıbbi Cihaz',
     'Bekleyen tedarikçi iade detaylarını T_TEDARIKCI_CLOUD_DRUG_MEDICAL_LOG\'a yazıp ornek\'a gönderir, logu SENT / ERROR yapar ve '
     'sonucu mail olarak MIRTH.T_EMAIL\'e ekler.'),
    ('ITS Havuz Otomatik Sarf (Günlük)', HANG + ', appsettings', 'Demo.MM/Demo.MM.Service.UTS/BackgroundJobs/ItsPoolSarfJob.cs', r'public class ItsPoolSarfJob',
     ('cfg', 'Demo.MM/Demo.MM.Service.UTS/appsettings.json', r'"ItsPoolSarf"[^}]*?"Cron":\s*"([^"]+)"', r'"ItsPoolSarf"[^}]*?"Enabled":\s*(true|false)'),
     TRACEY + ', MIRTH.T_EMAIL',
     'DEMO-5311: karekodla izlenmeyen havuz kalemlerinde önceki günün şube bazlı net tüketimi kadar seriyi mal alım havuzundan SARF edip '
     'Tracey\'e gönderir; çalışmayı T_ITS_POOL_CONSUME_BASLAT / LOG\'a, "ITS Otomatik Sarf Raporu" mailini MIRTH.T_EMAIL\'e yazar.'),
    ('MailWorker (boş şablon)', 'Demo.MM.MailWorker (arka plan servisi)', 'Demo.MM/Demo.MM.MailWorker/Worker.cs', r'class Worker : BackgroundService',
     ('re', r'Task\.Delay\((\d+), stoppingToken\)', 'kapalı', 'proje Demo.MM.sln\'de yok, iş mantığı yazılmamış; kullanılmıyor.'), '—',
     'Boş .NET Worker Service şablonu: yalnız "Worker running at" logu yazar, mail göndermez.'),
    ('PM.SET_PM_DEPOPLUS_PATIENT_ADM_INFO (günlük)', 'PM şeması (Oracle DBMS_JOB 1581)', '', '',
     ('db', 'TRUNC(SYSDATE+1)+0.017/24', 'her gün 00:01', 'kapalı', 'Oracle job\'u BROKEN durumda; son çalışma 12.02.2025.'),
     'MIRTH.PM_DEPOPLUS_PATIENT_ADM_INFO → DepoPlus',
     'Günün PM randevularından DepoPlus (MM Plus) şubelerinin 104 uzmanlık hastalarını MIRTH.PM_DEPOPLUS_PATIENT_ADM_INFO\'ya DepoPlus hasta kabul mesajı '
     'olarak ekler.'),
    ('PM.SET_PM_DEPOPLUS_PATIENT_ADM_INFO (5 dk)', 'PM şeması (Oracle DBMS_JOB 1582)', '', '',
     ('db', 'SYSDATE+5/1440', '5 dakikada bir', 'kapalı', 'Oracle job\'u BROKEN durumda; son çalışma 07.05.2025.'),
     'MIRTH.PM_DEPOPLUS_PATIENT_ADM_INFO → DepoPlus',
     'Aynı prosedürü gün içinde tekrar çalıştırır; o gün yazılmamış hastaları ekler.'),
]
# what each job is for (r[9] ends with "Ne işe yarar: ..." / "Ne işe yarardı: ..." for an off job)
NE = {
    'Aylık transfer kabulü': 'aylık otomatik kabul tanımlı depolara gelen transferlerin, kimse kabul ekranından onaylamadan ay başında stoğa girmesi',
    'Günlük transfer kabulü': 'günlük otomatik kabul tanımlı depolara gelen transferler, kimse kabul ekranından onaylamadan her gece stoğa girer',
    'Transfer anında kabul': 'anında kabul tanımlı depolara gönderilen malzeme dakikalar içinde alan deponun stoğuna geçer; depo kabul için beklemez',
    'Bitmemiş istasyon sayımlarını iptal': 'önceki günden yarım kalan istasyon sayımları kapanır; istasyon yeni sayıma ve stok hareketine açık kalır (olası)',
    'Mail bildirimi oluştur': 'min altı stok, eksi bakiye gibi durumlar için gönderilecek uyarı mailleri kuyruğa alınır',
    'Mail bildirimi gönder': 'depo ve eczane sorumluları kritik stok durumlarını ve istasyon arızalarını mail ile öğrenir',
    'Günlük stok sıfırlama': 'günlük sıfırlanacak diye işaretli depo / ürünlerde her gün stok sıfırdan başlar; ertesi güne bakiye taşınmaz',
    'Günlük min-max değişim maili': 'şube sorumluları gün içinde değişen min-max stok seviyelerini tek mailde görür',
    'UTSJobPoolNight (ÜTS kuyruğu hazırla)': 'ÜTS\'ye bildirilmesi zorunlu tıbbi cihaz kullanımları gönderilmeye hazır hâle gelir',
    'SendUTSJobHourly (ÜTS gönderimi)': 'tıbbi cihaz alım ve kullanım bildirimleri ÜTS\'ye zamanında ulaşır',
    'ITS_Create_From_Spec_<şube>': 'şubenin ilaç sarflarını İTS\'ye bildirirdi',
    'Sarf İptal Bildirimi Oluşturma': 'geri alınan ilaç sarfları İTS\'de de iptal edilir; İTS kayıtları stokla tutarlı kalır',
    'ITS - Process Incomings': 'İTS\'den gelen mal alım ve iptal bildirimleri karekodlu stoğa işlenir; gelen ilaçlar karekodla izlenebilir',
    'Its Hızlı Gönderim': 'yeni oluşan İTS bildirimleri birkaç dakika içinde İTS\'ye ulaşır',
    'Uts Temizleme': 'hata almış ÜTS kayıtları yeniden denenir; bildirimi eksik kalan tıbbi cihaz kullanımı azalır',
    'EWayBill Üretim Tarihi Güncelleme': 'e-irsaliye kalemlerinde eksik üretim tarihi tamamlanır; lot takibi doğru bilgiyle yapılır (olası)',
    'Hatalı UTS Bildirimleri Yeniden Gönder': 'ÜTS\'nin reddettiği alım kabul bildirimleri elle müdahale gerekmeden yeniden gönderilir',
    'ornek İlaç/Tıbbi Cihaz Gönderim': 'ilaç ve tıbbi cihaz tedarikçi iadeleri ornek\'a iletilir; sonucu mail ile izlenir',
    'ITS Havuz Otomatik Sarf (Günlük)': 'karekodla tek tek okutulmayan havuz kalemlerinin tüketimi İTS\'ye toplu sarf olarak bildirilir; İTS stoğu fiili tüketimle eşleşir',
    'MailWorker (boş şablon)': 'mail gönderimi için açılmış, ancak içi doldurulmamış (olası)',
    'PM.SET_PM_DEPOPLUS_PATIENT_ADM_INFO (günlük)': 'DepoPlus\'un günün randevulu hastalarını tanıması için hasta kabul bilgisini DepoPlus\'a aktarırdı (olası)',
    'PM.SET_PM_DEPOPLUS_PATIENT_ADM_INFO (5 dk)': 'gün içinde yeni randevu alan hastaları da DepoPlus\'a aktarırdı (olası)',
}
ne = lambda name, state: f' Ne işe yar{"ardı" if state == "kapalı" else "ar"}: {NE[name]}.' if name in NE else ''
CRON_F = re.compile(r'^(\*|\d+(-\d+)?(,\d+(-\d+)?)*)(/\d+)?$')


def cron_tr(expr, tz=None):
    """5-field cron -> Turkish ('10 dakikada bir', 'her gün 00:05', 'ayın 1'i 00:00'); None when the expression is not valid."""
    f = expr.split()
    if len(f) != 5 or not all(CRON_F.match(x) for x in f): return None
    mi, hr, dom, mon, dow = f
    shift = 3 if tz == 'utc' else 0
    hm = lambda h, m: f'{(int(h) + shift) % 24:02d}:{int(m):02d}'
    if (dom, mon, dow) != ('*', '*', '*'):
        if mon == dow == '*' and dom.isdigit() and hr.isdigit() and mi.isdigit(): return f"her ayın {dom}'i {hm(hr, mi)}"
        return f'cron {expr}'
    if hr == '*':
        if mi in ('*', '*/1'): return 'dakikada bir'
        return f'{mi[2:]} dakikada bir' if mi.startswith('*/') else f'saatte bir (:{int(mi):02d})' if mi.isdigit() else f'cron {expr}'
    if not mi.isdigit(): return f'cron {expr}'
    if hr.startswith('*/'):
        return f'{hr[2:]} saatte bir' + (' (TR ' + ', '.join(hm(h, mi) for h in range(0, 24, int(hr[2:]))) + ')' if shift else '')
    if re.fullmatch(r'\d+(,\d+)*', hr):
        return 'her gün ' + ', '.join(hm(h, mi) for h in hr.split(',')) + (' (TR; Hangfire UTC)' if shift else '')
    return f'cron {expr}'


def jobs(ctx):
    out, repo = [], next((r for r in ctx['REPOS'] if os.path.basename(r) == MM_REPOS[0]), None)
    if not repo: return out
    text = lambda rel: ctx['read_text'](os.path.join(repo, rel)) if os.path.exists(os.path.join(repo, rel)) else ''
    for name, part, rel, anchor, how, target, desc in JOBS:
        state, why = 'çalışıyor', ''
        if how[0] == 'db':
            out.append([f'JOB {name}', part, name.split(' ')[0], 'UAT dba_jobs', 'C', [], 0, how[2], target,
                        f'{desc} (interval: {how[1]}){ne(name, how[3])} Kapalı: {how[4]}', how[3]])
            continue
        src = text(rel)
        if not src: continue
        a = re.search(anchor, src)
        ln = src.count('\n', 0, a.start()) + 1 if a else 1
        every = '?'
        if how[0] in ('cron', 'need', 'cfg'):
            m = re.search(how[2], text(how[1]))
            if m:
                every = cron_tr(m.group(1), how[3] if how[0] == 'cron' and len(how) > 3 else None)
                if every is None: every, state, why = f'geçersiz cron "{m.group(1)}"', 'kapalı', \
                    f' Kapalı: cron ifadesi "{m.group(1)}" geçersiz; Cronos bunu job kurulurken ayrıştıramaz, iş hiç tetiklenmez (aynı servisin açılışını da durdurabilir).'
            if how[0] == 'need' and not any(f'"{how[3]}"' in text(f'Demo.MM/Demo.MM.Service.UTS/{c}') for c in ('appsettings.json', 'appsettings.Development.json')):
                state, why = 'kapalı', f' Kapalı: yalnız config\'te "{how[3]}" listesi varsa kurulur; repodaki appsettings\'te yok.'
            if how[0] == 'cfg':
                e = re.search(how[3], text(how[1]))
                if e and e.group(1) == 'false': state, why = 'kapalı', ' Kapalı: appsettings\'te Enabled = false.'
                if every and every != '?': every += ' (sunucu saati)'
        elif how[0] == 're':
            m = re.search(how[1], src)
            if m: every = f'{int(m.group(1)) // 1000} saniyede bir'
            state = how[2]
            if len(how) > 3: why = f' Kapalı: {how[3]}'
        else: every, state = how[1], how[2]
        out.append([f'JOB {name}', part, os.path.basename(rel).replace('.cs', ''), f'{MM_REPOS[0]}/{rel}:{ln}', 'C', [], 0, every, target,
                    desc + ne(name, state) + why, state])
    return out


def main(argv=None):                # quick look: python -I codemap.py bridge-mm
    import sqlite3, sys
    from core.config import DB_PATH, REPOS
    from core.db import meta
    from core.text import read_text
    r = rows(sqlite3.connect(DB_PATH), {'read_text': read_text, 'REPOS': REPOS, 'meta': meta})
    from collections import Counter
    sys.stdout.reconfigure(encoding='utf-8')
    print(len(r), Counter(x[0].split()[0] + ' ' + x[4] for x in r))
    for x in r: print(x)
