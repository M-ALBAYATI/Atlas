"""E-Nabız column meanings (map tab "Kolon anlamları", view enc): every ENABIZ E_NABIZ_* table column from the EF mappings, with its
meaning from the ministry's public guides.
The json / sql / csv files named below live in domains/medical/enabiz/data/.

  python -I codemap.py en-columns fetch   reads https://rehber.enabiz.gov.tr (package structure: field, type, description, SKRS code
                                      system guid; the site's own menu request, only the package number is sent) and
                                      https://skrs.saglik.gov.tr/Anasayfa/SkrsCodeSystemList (code system names) into enabiz_rehber.json
  python -I codemap.py en-columns skrs    reads the code lists (Kodu, Adı) of the SKRS code systems the columns use into enabiz_skrs_kod.json
  python -I codemap.py en-columns skrsdetay writes enabiz_skrs_detay_rapordb.sql (SKRS_DETAIL rows of the values still unnamed, for Toad)
  python -I codemap.py en-columns rapordb writes enabiz_degerler_rapordb.sql (value counts of the type columns, for Toad on RAPORDB)
  python -I codemap.py en-columns build   ENabizV3 code (EF configurations, Domain entities, Model [XmlElement]) + enabiz_rehber.json
                                      -> domains/medical/enabiz/web/data/enabiz_cols.js (const ENCOL), included in the map by web/shell.html; the map never goes online

Column -> package field: entity property -> the Model property with the same name (X, XValue, XId -> X) in the Model folder of the
entity's package -> its [XmlElement("FIELD")]; else a field of the package with the column's own name. Meaning: the guide's
description of that field (or of the same field in another package); without one, its SKRS code system; the base columns
(ENabizEntity) and enabiz_columns_kod.json (E-Nabız's own columns, from the code) from the code; else "anlamı bulunamadı".
Values of the type columns (enum, flag, SKRS, code list): enabiz_columns_deger.json, from the PREPARE_* procedures, the CM source columns
on PREPROD (GROUP BY counts, no patient data) and the code; with the real E_NABIZ_* counts from RAPORDB when enabiz_degerler_rapordb.sql
is run there."""
import html, json, os, re, sys, time, urllib.parse, urllib.request
from collections import defaultdict
from html.parser import HTMLParser

from core.config import data_file, web_file

CACHE = data_file('enabiz', 'enabiz_rehber.json')
OUT = web_file('enabiz', 'data', 'enabiz_cols.js')
REHBER, SKRS = 'https://rehber.enabiz.gov.tr', 'https://skrs.saglik.gov.tr/Anasayfa/SkrsCodeSystemList'

# ---------- fetch (network, read only)
class Rows(HTMLParser):
    """rows (cell texts) of the first <table>; a nested table stays as text of its cell"""
    def __init__(self):
        super().__init__(); self.depth, self.rows, self.cell, self.row, self.done = 0, [], None, None, False
    def handle_starttag(self, t, a):
        if self.done: return
        if t == 'table':
            self.depth += 1
            if self.depth > 1 and self.cell is not None: self.cell.append(' ')
        elif self.depth == 1 and t == 'tr': self.row = []
        elif self.depth == 1 and t in ('td', 'th'): self.cell = []
        elif self.cell is not None and t in ('td', 'th', 'tr', 'br'): self.cell.append(' ')
    def handle_endtag(self, t):
        if self.done: return
        if t == 'table':
            self.depth -= 1
            self.done = self.depth == 0
        elif self.depth == 1 and t in ('td', 'th') and self.cell is not None:
            self.row.append(re.sub(r'\s+', ' ', ''.join(self.cell)).strip()); self.cell = None
        elif self.depth == 1 and t == 'tr' and self.row is not None: self.rows.append(self.row); self.row = None
    def handle_data(self, d):
        if self.cell is not None: self.cell.append(d)

def get(url, data=None):
    req = urllib.request.Request(url, data=urllib.parse.urlencode(data).encode() if data else None,
                                 headers={'Content-Type': 'application/x-www-form-urlencoded; charset=UTF-8', 'X-Requested-With': 'XMLHttpRequest'})
    return urllib.request.urlopen(req, timeout=60).read().decode('utf-8', 'replace')

def package(no):
    """[[field, 'V' data set | 'G' group | '' element, type, description, code system guid]]"""
    p = Rows(); p.feed(get(f'{REHBER}/Home/PaketDetay', {'key': f'prod:{no}'}))
    out, last = [], None
    for r in p.rows:
        if len(r) >= 6 and r[1] in ('VeriSeti', 'Oge', 'Grup'):
            last = [r[0].split(' ')[0], {'VeriSeti': 'V', 'Grup': 'G'}.get(r[1], ''), r[4], r[5][:400], '']; out.append(last)
        m = re.search(r'codeSystemGuid\s*string\s*([0-9a-fA-F]{8}-[0-9a-fA-F-]{27,28})', ' '.join(r))
        if m and last and not last[4]: last[4] = m.group(1).lower()
    return out

def fetch():
    home = get(REHBER + '/')
    pk = {}
    for no, title in re.findall(r"GetPage\('prod',\s*'(\d+)'\)[^>]*>\s*(?:<[^>]+>\s*)*\d+\s*(?:<[^>]+>\s*)*([^<]+)", home):
        pk.setdefault(no, re.sub(r'\s+', ' ', html.unescape(title)).strip())
    if not pk: pk = {no: '' for no in re.findall(r"GetPage\('prod',\s*'(\d+)'\)", home)}
    res = {}
    for no, title in pk.items():
        try: res[no] = [title, package(no)]
        except Exception as e: print(no, 'okunamadı:', e); continue
        time.sleep(0.3)
    sk = {}
    for r in re.findall(r'<tr[^>]*>(.*?)</tr>', get(SKRS), re.S):
        c = [re.sub(r'\s+', ' ', html.unescape(re.sub(r'<[^>]+>', ' ', x))).strip() for x in re.findall(r'<td[^>]*>(.*?)</td>', r, re.S)]
        if len(c) >= 5 and re.fullmatch(r'[0-9a-fA-F-]{36}', c[1]): sk[c[1].lower()] = [c[0], c[4]]
    json.dump({'fetched': time.strftime('%Y-%m-%d'), 'rehber': res, 'skrs': sk}, open(CACHE, 'w', encoding='utf-8'), ensure_ascii=False, indent=0)
    print(f'{len(res)} paket, {sum(len(v[1]) for v in res.values())} alan, {len(sk)} SKRS kod sistemi -> {CACHE}')

SKRS_KOD = data_file('enabiz', 'enabiz_skrs_kod.json')      # {fetched, K: {guid: [name, total codes, [[code, name, 1 active | 0 passive]]]}}

def fetch_skrs():
    """code lists (Kodu, Adı, Durum) of the SKRS code systems the columns use: the site's own requests, only the list's number is sent
    (home page GetPage('<no>', '<guid>') -> POST Anasayfa/KodSistemDetay id=<no>)"""
    s = open(OUT, encoding='utf-8').read()
    used = {r[4] for t in json.loads(s[s.index('{'):s.rstrip().rindex(';')])['T'] for r in t[5] if r[4]}
    home = get(SKRS.rsplit('/Anasayfa', 1)[0] + '/')
    ids = {g.lower(): n for n, g in re.findall(r"GetPage\('(\d+)',\s*'([0-9a-fA-F-]{36})'\)", home)}
    names = json.load(open(CACHE, encoding='utf-8')).get('skrs', {})
    out, miss = {}, []
    for g in sorted(used):
        if g not in ids: miss.append(g); continue
        try: h = get(SKRS.rsplit('/Anasayfa', 1)[0] + '/Anasayfa/KodSistemDetay', {'id': ids[g]})
        except Exception as e: print(g, 'okunamadı:', e); continue
        i = h.find('id="KodListe"')
        if i < 0: miss.append(g); continue
        p = Rows(); p.feed(h[h.rfind('<table', 0, i):])
        hd = [lc.upper() for lc in p.rows[0]] if p.rows else []
        ck, ca, cd = (next((i for i, x in enumerate(hd) if x.startswith(k)), None) for k in ('KOD', 'ADI', 'DURUM'))
        if ck is None or ca is None: miss.append(g); continue
        rows = [[r[ck], r[ca], 0 if cd is not None and len(r) > cd and r[cd].lower().startswith('pasif') else 1] for r in p.rows[1:] if len(r) > max(ck, ca) and r[ck]]
        out[g] = [names.get(g, [''])[0], len(rows), rows]
        time.sleep(0.3)
    json.dump({'fetched': time.strftime('%Y-%m-%d'), 'K': out}, open(SKRS_KOD, 'w', encoding='utf-8'), ensure_ascii=False, indent=0)
    print(f'{len(out)} SKRS kod listesi ({sum(v[1] for v in out.values())} kod), bulunamayan {len(miss)} -> {SKRS_KOD}')

# ---------- build (offline: code + cache)
SCALAR = {'long', 'int', 'short', 'byte', 'decimal', 'double', 'float', 'string', 'DateTime', 'bool', 'Guid', 'char', 'byte[]', 'TimeSpan'}
TYPE_TR = {'long': 'NUMBER', 'int': 'NUMBER', 'short': 'NUMBER', 'byte': 'NUMBER', 'decimal': 'NUMBER', 'double': 'NUMBER', 'float': 'NUMBER',
           'string': 'VARCHAR2', 'DateTime': 'DATE', 'bool': 'NUMBER', 'Guid': 'RAW', 'char': 'CHAR', 'byte[]': 'BLOB', 'TimeSpan': 'INTERVAL'}   # Oracle type of the C# type
BASE = {   # ENabizEntity / ENabizSubDatasetEntity columns (ENabizEntityConfiguration, ENabizSubDatasetEntityConfiguration)
    'ID': 'Kaydın tekil numarası (birincil anahtar).',
    'BILGI': 'Bakanlığa gönderimden dönen sonuç ya da hata mesajı (en çok 200 karakter).',
    'ENABIZ_TRANSMISSION_STATUSU_ID': 'Gönderim durumu: gönderilecek, gönderildi, hata, güncellenecek … (SentStatus tablosuna bağlantı).',
    'EKLE_TARIH': 'Kaydın eklendiği zaman (varsayılan SYSDATE).',
    'UPDATE_DATE': 'Kaydın son güncellendiği zaman.',
    'EKLE_KULLANICI': 'Kaydı ekleyen kullanıcı.',
    'UPDATE_USER': 'Kaydı son güncelleyen kullanıcı.',
    'AKTIF': 'Kayıt aktif mi (1) pasif mi (0).',
    'PATIENT_RECORD_ID': 'Bağlı olduğu hasta kaydı (101 Hasta Kayıt, E_NABIZ_PATIENT_RECORD_101.ID).',
}

def cs_files(root):
    for dp, dn, fn in os.walk(root):
        dn.sort(); fn.sort()   # same order on Windows and Linux
        dn[:] = [d for d in dn if d.lower() not in ('bin', 'obj', '.vs', '.git')]
        for f in fn:
            if f.endswith('.cs'): yield os.path.join(dp, f)

def read(p):
    return open(p, encoding='utf-8-sig', errors='replace').read()

KOD_FILE = data_file('enabiz', 'enabiz_columns_kod.json')     # {"TABLE.COLUMN": meaning}: E-Nabız's own columns, read from how the code fills them
KOD = json.load(open(KOD_FILE, encoding='utf-8')) if os.path.exists(KOD_FILE) else {}
DEGER_FILE = data_file('enabiz', 'enabiz_columns_deger.json')  # {"TABLE.COLUMN" | "*.COLUMN": {k, v: [[value, count, meaning]], s, x, n}}: values of the type columns
DEGER = json.load(open(DEGER_FILE, encoding='utf-8')) if os.path.exists(DEGER_FILE) else {}
SKRS_DETAY_SQL, SKRS_DETAY_CSV = data_file('enabiz', 'enabiz_skrs_detay_rapordb.sql'), data_file('enabiz', 'enabiz_skrs_detay_rapordb.csv')
SUBE_FILE = data_file('enabiz', 'enabiz_subeler.json')      # {src, S: {SUBEKODU: SUBEADI}}: KLINIK.FACILITIES, code and name only

def skrs_detay_sql():
    """enabiz_skrs_detay_rapordb.sql: the SKRS_DETAIL rows (the app's own SKRS copy in RAPORDB) of the real values no list named yet,
    by row id and, for longer values (LOINC, kurum), by code; lookup rows only"""
    s = open(OUT, encoding='utf-8').read()
    vs = sorted({v[0] for t in json.loads(s[s.index('{'):s.rstrip().rindex(';')])['T'] for r in t[5] if r[8] and 'RAPORDB' in r[8].get('s', '')
                 for v in r[8]['v'] if 'bulunamad' in v[2] and re.fullmatch(r'[\w.-]{1,40}', v[0])})
    ids, kods = [v for v in vs if v.isdigit()], [v for v in vs if len(v) >= 4 or '-' in v]
    inl = lambda col, xs: ' OR '.join(f"{col} IN ({', '.join(repr(x) for x in xs[i:i + 900])})" for i in range(0, len(xs), 900)) or '1 = 0'
    open(SKRS_DETAY_SQL, 'w', encoding='utf-8').write("-- E-Nabız: haritada anlamı bulunamayan değerlerin SKRS karşılığı (domains/medical/enabiz/code/columns.py skrsdetay ile üretildi). RAPORDB, ENABIZ; Toad'da çalıştırın.\n"
        "-- Yalnız SKRS kod tablosu okunur (ENABIZ.SKRS_DETAIL: uygulamanın SKRS kopyası), hasta verisi yok. Sonucu ; ayraçlı CSV olarak\n"
        '-- domains/medical/enabiz/data/enabiz_skrs_detay_rapordb.csv adıyla kaydedin, sonra: python -I codemap.py en-columns build\n'
        'SELECT S.SYSTEM_CODE, S.SYSTEM_NAME, D.ID, D.CODE, D.NAME FROM ENABIZ.SKRS_DETAIL D JOIN ENABIZ.SKRS S ON S.ID = D.SKRS_ID\n'
        f"WHERE {inl('TO_CHAR(D.ID)', ids)}\n   OR {inl('D.CODE', kods)}\nORDER BY 1, 3;\n")
    print(f'{len(ids)} id, {len(kods)} kod -> {SKRS_DETAY_SQL}')

RAPOR_SQL, RAPOR_CSV = data_file('enabiz', 'enabiz_degerler_rapordb.sql'), data_file('enabiz', 'enabiz_degerler_rapordb.csv')
BOYUT_FILE = data_file('enabiz', 'enabiz_rapordb_boyut.json')    # {src, T: {table: rows}}: RAPORDB ALL_TABLES.NUM_ROWS of the ENABIZ tables
BOYUT = json.load(open(BOYUT_FILE, encoding='utf-8'))['T'] if os.path.exists(BOYUT_FILE) else {}

RAPOR_SKIP = {    # not counted: their values are clear from the code
    'E_NABIZ_TRANSMISSION', 'E_NABIZ_TRANSMISSION_DATASET', 'E_NABIZ_GONDERILECEKLER', 'E_NABIZ_GUNLUK_TRANSMISSION', 'E_NABIZ_RE_GONDER',     # sending queue / log
    'E_NABIZ_HATA_LISTE_RE_GONDER', 'E_NABIZ_PATIENT_RECORD_ERROR', 'E_NABIZ_ERROR_LISTING', 'E_NABIZ_TRANSMISSION_STATUSU',               # errors, status list
    'E_NABIZ_ICD_MSVS', 'E_NABIZ_ERAPOR_MENU', 'E_NABIZ_BED_AYARLARI', 'E_NABIZ_KLINIK_DETAILS_901'}                        # settings, mappings
RAPOR_MIN = 100     # tables with fewer rows: a distribution says nothing
RAPOR_KISI = {'E_NABIZ_PATIENT_RECORD_101'}    # patient registration: never counted
RAPOR_KISI_KOLON = re.compile(r'CINSIYET|UYRUK|ULKE|ADRES|TELEFON|YABANCI|SOSYAL_GUVENCE|BLOOD_GRUBU|PATIENT_TYPES|DOGUM|ICD|TANISI|_TANI$|MORFOLOJI|OLAY_ID')   # personal, contact, diagnosis
RAPOR_HUCRE = 5     # values seen fewer times are not listed (small cells)
RAPOR_UST = 15      # a column lists only its most frequent values; DEGER_SAYISI tells how many there are

def sample(t):
    """SAMPLE BLOCK percent for a table: 0.1 above 100 million rows, 1 above 5 million, else all rows (100)"""
    n = BOYUT.get(t, 0)
    return 0.1 if n > 100_000_000 else 1 if n > 5_000_000 else 100

def rapordb_sql():
    """enabiz_degerler_rapordb.sql: value counts of every type column (DEGER t=1) in the real ENABIZ tables, to run in Toad on RAPORDB
    and save as enabiz_degerler_rapordb.csv (TABLO;KOLON;DEGER;ADET); only the type column itself is read, no patient column.
    Tables / columns missing in the database are skipped (dynamic SQL over TUM_TAB_COLUMNS) and listed with DEGER '#YOK'. Each table is
    read once (all its type columns UNPIVOTed, then GROUP BY), by default only the rows of the last PRM.GUN days (EKLE_TARIH)."""
    cols = defaultdict(list)       # from the built map data: DEGER columns + the SKRS columns (their code list from enabiz_skrs_kod.json)
    s = open(OUT, encoding='utf-8').read()
    for t in json.loads(s[s.index('{'):s.rstrip().rindex(';')])['T']:
        for r in t[5]:
            if BOYUT and BOYUT.get(t[0], 0) < RAPOR_MIN: continue       # missing, empty or tiny in RAPORDB
            if t[0] in RAPOR_SKIP or t[0] in RAPOR_KISI or RAPOR_KISI_KOLON.search(r[0]): continue
            if r[8] and r[8].get('t') and not re.match(r'(clob|blob)', r[1], re.I): cols[t[0]].append(r[0])
    smp = lambda t: f' SAMPLE BLOCK ({sample(t)})' if sample(t) < 100 else ''
    q = [f"SELECT '{t}' T, '{c}' C, {i // 12} N, {sample(t)} S, '{smp(t)}' SMP, {round(100 / sample(t))} F FROM DUAL"
         for t, cs in cols.items() for i, c in enumerate(cs)]     # 12 columns a scan: the SQL text stays under 4000
    open(RAPOR_SQL, 'w', encoding='utf-8').write("-- E-Nabız tip kolonlarının değer dağılımı (domains/medical/enabiz/code/columns.py rapordb ile üretildi). RAPORDB'de ENABIZ şemasını gören kullanıcıyla Toad'da çalıştırın.\n"
        "-- Her tablo bir kez okunur (o tablonun bütün tip kolonları birlikte, 12'den çoksa 12'şerli); varsayılan yalnız son 365 günün kayıtları (EKLE_TARIH).\n"
        "-- 5 milyondan büyük tablolardan örneklem okunur (SAMPLE BLOCK: 100 milyon üstü %0,1, 5-100 milyon %1); ADET örneklemden ölçeklenmiş yaklaşık sayıdır,\n"
        "-- ORNEK yüzdeyi verir. Script'e alınmayanlar: RAPORDB'de olmayan ya da 100 satırdan az tablolar; gönderim kuyruğu / kayıt (GONDERIM,\n"
        "-- GONDERIM_DATASET, GONDERILECEKLER, GUNLUK_GONDERIM, RE_SEND), hata (HASTA_KAYIT_HATA, HATA_LISTESI, ERROR_LIST_RE_SEND, GONDERIM_STATUSU)\n"
        "-- ve ayar / eşleme tabloları (ICD_MSVS, ERAPOR_MENU, YATAK_AYARLARI, KLINIK_DETAYLARI_901): değerleri koddan belli.\n"
        "-- KVKK: hasta kayıt tablosu (HASTA_KAYIT_101) ve kişisel / iletişim / tanı kolonları (cinsiyet, uyruk, ülke, adres, telefon, yabancı hasta,\n"
        "-- sosyal güvence, kan grubu, hasta tipi, doğum, ICD / tanı, morfoloji, olay no) alınmadı; " + str(RAPOR_HUCRE) + " kayıttan az görülen değer listelenmez.\n"
        f"-- Her kolonun yalnız en sık {RAPOR_UST} değeri gelir; DEGER_SAYISI kolonda kaç farklı değer olduğunu verir.\n"
        "-- Bütün kayıtlar için PRM'de GUN 0 yapın (büyük tablolarda uzar). Olmayan tablo / kolon hata vermez, DEGER '#YOK' satırıyla listelenir.\n"
        "-- Yalnız tip kolonlarının kendisi okunur, hasta kolonu yok. Sonucu ; ayraçlı CSV olarak domains/medical/enabiz/data/enabiz_degerler_rapordb.csv adıyla kaydedin,\n"
        '-- sonra: python -I codemap.py en-columns build\n'
        'WITH PRM AS (SELECT 365 GUN FROM DUAL),\n'
        'P AS (\n' + '\nUNION ALL '.join(q) + '\n),\n'
        "K AS (SELECT P.T, P.C, P.N, P.S, P.SMP, P.F, A.OWNER FROM P JOIN TUM_TAB_COLUMNS A ON A.TABLO_ADI = P.T AND A.COLUMN_ADI = P.C AND A.OWNER IN ('ENABIZ', USER)\n"
        "      AND A.BILGILERI_TIP NOT IN ('CLOB', 'BLOB', 'NCLOB', 'LONG')),\n"
        "G AS (SELECT K.OWNER, K.T, K.S, CAST('SELECT KOLON_X KOLON, DEGER_X DEGER, ROUND(COUNT(*) * ' || K.F || ') ADET FROM (SELECT '\n"
        "             || LISTAGG('TO_CHAR(' || K.C || ') ' || K.C, ', ') WITHIN GROUP (ORDER BY K.C) || ' FROM ' || K.OWNER || '.' || K.T || K.SMP\n"
        "             || MAX(CASE WHEN PRM.GUN > 0 AND EXISTS (SELECT 1 FROM TUM_TAB_COLUMNS D WHERE D.OWNER = K.OWNER AND D.TABLO_ADI = K.T AND D.COLUMN_ADI = 'EKLE_TARIH')\n"
        "                         THEN ' WHERE EKLE_TARIH >= SYSDATE - ' || PRM.GUN END)\n"
        "             || ') UNPIVOT INCLUDE NULLS (DEGER_X FOR KOLON_X IN (' || LISTAGG(K.C || ' AS ''' || K.C || '''', ', ') WITHIN GROUP (ORDER BY K.C)\n"
        "             || ')) GROUP BY KOLON_X, DEGER_X HAVING COUNT(*) >= " + str(RAPOR_HUCRE) + "' AS VARCHAR2(4000)) Q\n"
        "      FROM K, PRM GROUP BY K.OWNER, K.T, K.N, K.S, K.SMP, K.F)\n"
        'SELECT TABLO, KOLON, DEGER, ADET, ORNEK, DEGER_SAYISI FROM (\n'
        'SELECT G.T TABLO, X.KOLON, X.VALUE, X.COUNT, G.S ORNEK, COUNT(*) OVER (PARTITION BY G.T, X.KOLON) DEGER_SAYISI,\n'
        '       ROW_SAYI() OVER (PARTITION BY G.T, X.KOLON ORDER BY X.COUNT DESC) RN FROM G,\n'
        "  XMLTABLE('/ROWSET/ROW' PASSING DBMS_XMLGEN.GETXMLTYPE(G.Q)\n"
        "    COLUMNS KOLON VARCHAR2(128) PATH 'KOLON', DEGER VARCHAR2(4000) PATH 'DEGER', ADET NUMBER PATH 'ADET') X\n"
        f') WHERE RN <= {RAPOR_UST}\n'
        "UNION ALL SELECT P.T, P.C, '#YOK', NULL, NULL, NULL FROM P WHERE NOT EXISTS (SELECT 1 FROM K WHERE K.T = P.T AND K.C = P.C)\n"
        'ORDER BY 1, 2, 4 DESC NULLS LAST;\n')
    print(f'{len(q)} kolon -> {RAPOR_SQL}')

def rapordb_counts():
    """real counts from enabiz_degerler_rapordb.csv into DEGER: the values become the real table's (meaning kept by value)"""
    if not os.path.exists(RAPOR_CSV): return 0
    import csv
    real, smp, many = defaultdict(list), {}, {}
    with open(RAPOR_CSV, encoding='utf-8-sig', errors='replace') as f:
        for r in csv.reader(f, delimiter=';' if ';' in f.readline() else ','):
            if len(r) >= 4 and r[3].strip().isdigit():
                if r[0].strip() in RAPOR_KISI or RAPOR_KISI_KOLON.search(r[1]) or int(r[3]) < RAPOR_HUCRE: continue    # an older export: never take these in
                k = f'{r[0].strip()}.{r[1].strip()}'
                real[k].append((r[2].strip(), int(r[3])))
                if len(r) > 4 and re.fullmatch(r'[\d.,]+', r[4].strip()) and float(r[4].strip().replace(',', '.')) < 100: smp[k] = r[4].strip()
                if len(r) > 5 and r[5].strip().isdigit(): many[k] = int(r[5])
    for k, vs in real.items():
        d = DEGER.setdefault(k, {'k': 'enum', 'v': [], 's': '', 't': 1})
        mean = {v[0]: v[2] for v in d['v']}
        d['v'] = [[v or 'NULL', n, mean.get(v, 'anlamı bulunamadı') if v else 'boş'] for v, n in sorted(vs, key=lambda x: -x[1])[:60]]
        d['s'] = 'RAPORDB ENABIZ.' + k + ' gerçek dağılımı' + (' · anlamlar: ' + d['s'] if d['s'] else '')
        if k in smp: d['n'] = f'sayılar %{smp[k]} örneklemden ölçeklenmiş yaklaşık değer' + (' · ' + d['n'] if d.get('n') else '')
        if many.get(k, 0) > len(vs): d['n'] = f'{many[k]} farklı değer; en sık {len(vs)} tanesi' + (' · ' + d['n'] if d.get('n') else '')
    return len(real)

def build(en):
    nr = rapordb_counts()
    if nr: print(f'{nr} kolonun gerçek dağılımı {RAPOR_CSV} dosyasından')
    cache = json.load(open(CACHE, encoding='utf-8'))
    skv = json.load(open(SKRS_KOD, encoding='utf-8')) if os.path.exists(SKRS_KOD) else {'K': {}}
    sdid, sdkod = {}, {}        # SKRS_DETAIL (RAPORDB, the app's own copy of the SKRS lists): row id -> (guid, list, code, name); (guid, code) -> name
    if os.path.exists(SKRS_DETAY_CSV):
        import csv
        with open(SKRS_DETAY_CSV, encoding='utf-8-sig', errors='replace') as f:
            for r in csv.reader(f, delimiter=';' if ';' in f.readline() else ','):
                if len(r) >= 5 and r[2].strip().isdigit():
                    g_, ad, i, k, a = (x.strip() for x in r[:5]); sdid[i] = (g_.lower(), ad, k, a); sdkod[(g_.lower(), k)] = a
    sube = json.load(open(SUBE_FILE, encoding='utf-8'))['S'] if os.path.exists(SUBE_FILE) else {}
    def fill(col, g, dv):
        """names for the real values nothing named yet: SKRS_DETAIL row id / code, CM şube, ordinal columns (KACINCI_)"""
        if not dv or 'RAPORDB' not in dv.get('s', ''): return dv
        def nm(v, m):
            if m and 'bulunamad' not in m: return m
            if 'SUBEKODU' in col: return sube.get(v, m)
            if col.startswith('KACINCI') and v.isdigit(): return f'{v}.'
            if 'LOINC' in col: return sdkod_loinc[v] + ' (LOINC)' if v in sdkod_loinc else m
            if g and (g, v) in sdkod: return sdkod[(g, v)]
            if v in sdid and (sdid[v][0] == g if g else re.search(r'SKRS_?ID$', col) or len(v) >= 3):
                return sdid[v][3]
            return m
        return {**dv, 'v': [[v, n, nm(v, m)] for v, n, m in dv['v']]}
    sdkod_loinc = {k: a for (g_, k), a in sdkod.items() if g_.startswith('39aef8d6')}
    def skrs_values(dv, g):
        """values of a column: DEGER's, with the SKRS code names for values it could not name; an SKRS column without DEGER gets its code list"""
        if g not in skv['K']: return dv or 0
        sname, tot, lst = skv['K'][g]
        nm = {k: a + ('' if ak else ' (pasif)') for k, a, ak in lst}
        src = f"SKRS: {sname} kod listesi (skrs.saglik.gov.tr, {skv['fetched']})"
        if dv and dv['v']:
            byid = {v for v, _, _ in dv['v'] if v in sdid and sdid[v][0] == g}
            if 'RAPORDB' in dv['s'] and (byid or sum(v in nm for v, _, _ in dv['v']) * 2 < len(dv['v'])): return dv     # the column holds SKRS_DETAIL row ids, not codes
            dv = {**dv, 'v': [[v, n, nm[v] if v in nm and (not m or 'bulunamad' in m) else m] for v, n, m in dv['v']]}
            return {**dv, 's': dv['s'] + ' · ' + src} if src not in dv['s'] else dv
        lst = sorted(lst, key=lambda x: -x[2])[:60]
        return {**(dv or {}), 'k': 'skrs' if tot <= 60 else 'kod-listesi', 'v': [[k, None, nm[k]] for k, _, _ in lst], 's': src, 't': 1,
                **({'n': f'SKRS listesinde {tot} kod; ilk 60 gösteriliyor (kolonda gerçekte kullanılanlar RAPORDB dağılımıyla gelir)'} if tot > 60 else {})}
    reh, sk = cache['rehber'], cache['skrs']
    # Domain entities: class -> (base, folder, {prop: type})
    ents, enums = {}, set()
    for p in [*cs_files(os.path.join(en, 'ENabizWeb.Domain')), *cs_files(os.path.join(en, 'ENabizWeb.CrossCutting'))]:
        t = read(p)
        enums.update(re.findall(r'\benum\s+(\w+)', t))
        if 'ENabizWeb.Domain' not in p: continue
        rel = os.path.relpath(p, os.path.join(en, 'ENabizWeb.Domain')).replace('\\', '/')
        for m in re.finditer(r'class\s+(\w+)(?:<[^>]*>)?\s*(?::\s*([\w.]+))?[^{]*\{', t):
            body = t[m.end():]
            props = {}
            for q in re.finditer(r'public\s+(?:virtual\s+|override\s+|new\s+)*([\w.<>\[\]?]+)\s+(\w+)\s*\{\s*get', body):
                if q.group(2) in props: continue
                props[q.group(2)] = q.group(1)
            nm = re.search(r'\bclass\s+\w+', body)          # stop at the next class in the same file
            if nm: props = {k: v for k, v in props.items() if body.find(f' {k} ') < nm.start()} or props
            ents[m.group(1)] = (m.group(2) or '', rel.split('/')[0] if '/' in rel else '', props)
    def eprops(c, d=0):
        if c not in ents or d > 5: return {}
        b, _, pr = ents[c]
        return {**eprops(b.split('.')[-1], d + 1), **pr}
    def scalar(ty):
        b = ty.rstrip('?')
        return b in SCALAR or b in enums
    # Model: folder -> {property: xml element}
    xml = defaultdict(dict)
    for p in cs_files(os.path.join(en, 'ENabizWeb.Model')):
        t = read(p)
        folder = os.path.relpath(p, os.path.join(en, 'ENabizWeb.Model')).replace('\\', '/').split('/')[0]
        for m in re.finditer(r'\[XmlElement\("([A-Za-z0-9_]+)"\)\][^;{]*?public\s+[\w.<>\[\]?]+\s+(\w+)\s*\{', t, re.S):
            x, pr = m.group(1), m.group(2)
            for k in {pr, re.sub(r'Value$', '', pr)}: xml[folder].setdefault(k, x)
    # EF configurations: config class -> (base config, entity, table, {prop: (column, column type)}, line)
    cfg = {}
    for p in cs_files(os.path.join(en, 'ENabizWeb.Database')):
        t = read(p)
        for m in re.finditer(r'class\s+(\w+)(?:<\w+>)?\s*:\s*(\w+)<(\w+)>', t):
            body = t[m.end():]
            nxt = re.search(r'\n\s*(?:public|internal)\s+(?:abstract\s+)?class\s', body)
            body = body[:nxt.start()] if nxt else body
            tab = re.search(r'ToTable\(\s*(?:"(\w+)"|Constant\.DatasetTable\([\w.]*DatasetType\.(\w+)\))', body)
            cols, oc = {}, []
            for q in re.finditer(r'Property\(\s*\w+\s*=>\s*\w+\.(\w+)\s*\)((?:\s*\.\w+\([^;]*?\))*)\s*;', body):
                cn = re.search(r'HasColumnName\(\s*"(\w+)"\s*\)', q.group(2)); ct = re.search(r'HasColumnType\(\s*"([^"]+)"\s*\)', q.group(2))
                cols[q.group(1)] = (cn.group(1) if cn else None, ct.group(1) if ct else '')
                if cn: oc.append((q.group(1), cn.group(1), ct.group(1) if ct else ''))
            ign = set(re.findall(r'Ignore\(\s*\w+\s*=>\s*\w+\.(\w+)', body))
            ln = t.count('\n', 0, m.start()) + 1
            cfg[m.group(1)] = (m.group(2), m.group(3), tab.group(1) or ('@' + tab.group(2)) if tab else '', cols, ign,
                               os.path.relpath(p, en).replace('\\', '/') + f':{ln}', oc)
    dstab = {}      # Constant.DatasetTable: "case DatasetType.X: return "E_NABIZ_..."" (fall-through cases share the table)
    for p in cs_files(os.path.join(en, 'ENabizWeb.CrossCutting')):
        pend = []
        for m in re.finditer(r'case\s+DatasetType\.(\w+)\s*:|return\s+"(E_NABIZ_\w+)"', read(p)):
            if m.group(1): pend.append(m.group(1))
            else:
                for k in pend: dstab.setdefault(k, m.group(2))
                pend = []
    def ccols(c, d=0):
        if c not in cfg or d > 5: return {}, set()
        b = cfg[c][0]
        bc, bi = ccols(b, d + 1)
        return {**bc, **cfg[c][3]}, bi | cfg[c][4]
    # field lookup: package -> {field: (description, guid)}; any package -> [(no, description, guid)]
    pf, anyf = {}, defaultdict(list)
    for no, (title, fs) in reh.items():
        pf[no] = {}
        for f, k, ty, d, g in fs:
            if k: continue
            if f not in pf[no] or (d and not pf[no][f][0]): pf[no][f] = (d, g)
            anyf[f].append((no, d, g))
    tables, stats = [], defaultdict(int)
    ptype = {}      # owned-type (OwnsOne) properties: their type from any Domain class
    for _, _, pr in ents.values():
        for k, v in pr.items():
            if scalar(v): ptype.setdefault(k, v)
    for c, (base, ent, tab, own, ign, where, oc) in sorted(cfg.items()):
        if not tab: continue
        name = dstab.get(tab[1:], '') if tab.startswith('@') else tab
        if not name.startswith('E_NABIZ_'): continue
        folder = ents.get(ent, ('', '', {}))[1]
        no = (re.match(r'(\d{3})_', folder) or re.search(r'_(\d{3})$', name) or [None, ''])[1]
        mfold = re.sub(r'^\d+_', '', folder)
        xm = {**xml.get(mfold, {})}
        if not xm:      # Model folder named differently: the one with the most properties in common
            pr = set(eprops(ent))
            best = max(xml, key=lambda f: len(pr & set(xml[f])), default=None)
            if best and len(pr & set(xml[best])) >= 3: xm = xml[best]
        mp, ig = ccols(c)
        rows, lst = [], []
        for prop, ty in eprops(ent).items():
            if prop in ig or not scalar(ty): continue
            col, coltype = mp.get(prop, (None, ''))
            lst.append((prop, ty, col or prop, coltype))
        have = {x[2] for x in lst}
        for prop, col, coltype in oc:       # columns of owned types (OwnsOne): not properties of the entity itself
            if col not in have and prop not in ig: have.add(col); lst.append((prop, ptype.get(prop, ''), col, coltype))
        for prop, ty, col, coltype in lst:
            fld = next((xm[k] for k in (prop, prop + 'Value', re.sub(r'Id$', '', prop)) if k in xm), None)
            if not fld and no in pf and col in pf[no]: fld = col
            d, g, src, pno = '', '', '', ''
            if fld:
                if no in pf and fld in pf[no]: d, g = pf[no][fld]; pno = no
                elif anyf.get(fld):
                    pno, d, g = max(anyf[fld], key=lambda x: (bool(x[1]), bool(x[2])))
                if not d:       # the same field described in another package
                    o = next((x for x in anyf.get(fld, ()) if x[1]), None)
                    if o: d = o[1]; g = g or o[2]
            sname = sk[g][0] if g in sk else ''
            if d: src = 'rehber'
            elif g: src = 'skrs'; d = f'{sname.capitalize()} kod listesinden seçilen değer.' if g in sk else 'SKRS kod listesinden seçilen değer.'
            elif col in BASE: src = 'kod'; d = BASE[col]
            elif KOD.get(f'{name}.{col}'): src = 'kod'; d = KOD[f'{name}.{col}']
            elif fld and fld.isupper(): src = 'alan'; d = fld.replace('_', ' ').capitalize() + '.'
            else: src = ''; d = ''
            stats[src or 'yok'] += 1
            rows.append([col, (coltype or TYPE_TR.get(ty.rstrip('?'), 'NUMBER' if ty.rstrip('?') in enums else ty or 'VARCHAR2')).upper(),
                         d, f'{pno} · {fld}' if fld and pno else (fld or ''), g, sname, src, prop,
                         fill(col, g, skrs_values(DEGER.get(f'{name}.{col}') or DEGER.get(f'*.{col}'), g)) or 0])
        for k, dv in DEGER.items():      # columns only the PREPARE_* procedures write (no EF mapping)
            if k.startswith(name + '.') and k[len(name) + 1:] not in have:
                stats['kod'] += 1
                rows.append([k[len(name) + 1:], '', (re.search(r'PREPARE_\w+', dv['s']) or ['PREPARE_*'])[0] + ' prosedürü yazar.', '', '', '', 'kod', '', dv])
        tables.append([name, ent, no, reh.get(no, ['', []])[0], where, rows, BOYUT.get(name, -1) if BOYUT else None])
    tables.sort(key=lambda t: (t[2] or '999', t[0]))
    data = {'fetched': cache['fetched'], 'rehber': REHBER, 'skrs': SKRS, 'T': tables}
    open(OUT, 'w', encoding='utf-8').write('// generated by domains/medical/enabiz/code/columns.py build (' + time.strftime('%Y-%m-%d') + '): E-Nabız column meanings, see that file\n'
                                           'const ENCOL=' + json.dumps(data, ensure_ascii=False, separators=(',', ':')) + ';\n')
    n = sum(len(t[5]) for t in tables)
    print(f"{len(tables)} tablo, {n} kolon: rehber {stats['rehber']}, SKRS {stats['skrs']}, alan adından {stats['alan']}, koddan {stats['kod']}, bulunamadı {stats['yok']} -> {OUT}")

def main(argv):
    sys.stdout.reconfigure(encoding='utf-8')
    if argv[:1] == ['fetch']: fetch()
    elif argv[:1] == ['rapordb']: rapordb_sql()
    elif argv[:1] == ['skrs']: fetch_skrs()
    elif argv[:1] == ['skrsdetay']: skrs_detay_sql()
    elif argv[:1] == ['build']:
        en = argv[1] if len(argv) > 1 else os.path.join(os.path.expanduser('~'), 'source', 'repos', 'ENabizV3')
        build(en)
    else: print(__doc__)
