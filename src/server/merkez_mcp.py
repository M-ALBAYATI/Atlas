"""Test ve dokümantasyon Claude'unun "veritabani" MCP'si: UAT veritabanını salt okunur okuyan stdio araçları.

  python -I server/merkez_mcp.py --port <aracının portu>        (jeton: ortam değişkeni ATLAS_VT_JETON)

- Merkez'a kendisi gitmez ve Merkez anahtarını hiç görmez: yalnız işi yürüten Atlas sürecinin 127.0.0.1'de açtığı aracıya
  (codemap_server.py MerkezAraci) iş başına üretilmiş tek kullanımlık jetonla gider. Aracı iş bitince kapanır, jeton geçersizleşir.
- Ortam aracıda sabittir (UAT); DDL ve başka ortam aracı yoktur. Yazma (veri_yaz) yalnız MM işinde vardır: MM_ şemalarında tek INSERT ya da
  WHERE'li UPDATE, aracı denetler ve iş klasörüne yazar (veri.sql, veri-geri.sql). Sorgu denetimi, satır sınırı ve KVKK denetimi aracıda ve Merkez'dadır.
Yalnız standart kütüphane."""
import json, os, sys, urllib.error, urllib.request

ARACLAR = [
    {'name': 'nesne_ara', 'description': "UAT'ta adına göre tablo, view, paket, prosedür, fonksiyon ve kolon arar. Tablo ya da kolon adını tahmin etme, "
                                         "önce bununla bul. Joker yoksa adın içinde geçenler bulunur; % ya da * joker.",
     'inputSchema': {'type': 'object', 'properties': {'ara': {'type': 'string', 'description': 'aranan ad ya da parçası (ör. PKG_EHR_SIPARIS, TEST_DATE)'},
                                                       'sema': {'type': 'string', 'description': 'şema (ör. KLINIK); boşsa hepsi'}}, 'required': ['ara']}},
    {'name': 'tablo_yapisi', 'description': "UAT'ta bir tablonun ya da view'ın kolonları, tipleri ve boş geçilebilirliği.",
     'inputSchema': {'type': 'object', 'properties': {'tablo': {'type': 'string'}, 'sema': {'type': 'string'}}, 'required': ['tablo']}},
    {'name': 'kaynak', 'description': "UAT'ta paket, prosedür, fonksiyon, trigger ya da view kaynağı. Büyük paketlerde önce sorgu ile satırı bul "
                                      "(SELECT line, text FROM all_source WHERE owner = .. AND name = .. AND type = 'PACKAGE BODY' AND UPPER(text) LIKE '%PROCEDURE X%'), "
                                      "sonra o bölümü satir_bas / satir_son ile iste. Yanıt en çok 80 bin karakterdir.",
     'inputSchema': {'type': 'object', 'properties': {'nesne': {'type': 'string'}, 'sema': {'type': 'string'},
                                                       'tur': {'type': 'string', 'description': 'PACKAGE, PACKAGE BODY, PROCEDURE, FUNCTION, TRIGGER, VIEW'},
                                                       'satir_bas': {'type': 'integer', 'minimum': 1}, 'satir_son': {'type': 'integer', 'minimum': 1}},
                     'required': ['nesne']}},
    {'name': 'sorgu', 'description': "UAT'ta tek bir salt okunur SELECT ya da WITH (en çok 200 satır). Yalnız test hastasının ve maddenin kayıtlarına bak; "
                                     "kişi verisi (ad, soyad, TCKN, telefon, adres, e-posta, doğum tarihi) isteme: böyle sorgu reddedilir, "
                                     "kişisel kolonsuz (hasta no, tarih, kod, sayı) yeniden sor, denetimi atlatmaya çalışma. Arayüzde yaptığın kaydı "
                                     "(Kaydet, Güncelle, Sil) doğrulayan sorguya dogrulama ver: sorgu ve sonucu test videosunun altında gösterilir.",
     'inputSchema': {'type': 'object', 'properties': {'sql': {'type': 'string'}, 'limit': {'type': 'integer', 'minimum': 1, 'maximum': 200},
                                                       'dogrulama': {'type': 'string', 'maxLength': 120,
                                                                     'description': "yalnız kaydı doğrulayan sorguda: neyin doğrulandığı, kısa (ör. \"Kısıtlama formu kaydı\"). "
                                                                                    "Bu sorguda en çok 5 satır ve 8 kolon iste; kayıt yoksa da ver (0 satır kanıttır)."}},
                     'required': ['sql']}},
]
# yalnız MM işinde (aracı ATLAS_VT_YAZ=1 verir; kullanıcı kararı, 16.11.2026): test verisi için tek INSERT ya da WHERE'li UPDATE, MM_ şemalarında
YAZ = {'name': 'veri_yaz', 'description': "UAT'ta MM test verisi yazar: MM_ şemalarından birindeki tabloya tek INSERT INTO (tercihen şablon satırdan "
                                         "INSERT … SELECT) ya da WHERE'li UPDATE; hemen COMMIT edilir. DELETE, DDL ve PL/SQL yoktur. Metin kolonuna "
                                         "'ATLAS TEST' işareti koy. amac: ne için (bir cümle); geri: isteğe bağlı, bu satırı geri alan SQL (yalnız kayıt için; çalıştırılmaz).",
       'inputSchema': {'type': 'object', 'properties': {'sql': {'type': 'string'}, 'amac': {'type': 'string'}, 'geri': {'type': 'string'}},
                       'required': ['sql', 'amac']}}
if os.environ.get('ATLAS_VT_YAZ') == '1': ARACLAR.append(YAZ)


def cagir(port, jeton, ad, args):
    req = urllib.request.Request(f'http://127.0.0.1:{port}/{ad}', json.dumps(args or {}).encode(),
                                 {'Content-Type': 'application/json', 'Authorization': 'Bearer ' + jeton})
    try:
        with urllib.request.urlopen(req, timeout=600) as r: d = json.loads(r.read().decode('utf-8'))
    except urllib.error.HTTPError as e:
        try: d = json.loads(e.read().decode('utf-8'))
        except ValueError: d = {'hata': f'aracı {e.code}'}
    except OSError: d = {'hata': 'veritabanı aracısı kapalı (iş bitmiş ya da durdurulmuş olabilir)'}
    if d.get('hata'): raise RuntimeError(d['hata'])
    return d.get('metin', '')


def main(argv):
    port = argv[argv.index('--port') + 1] if '--port' in argv else ''
    jeton = os.environ.get('ATLAS_VT_JETON', '')
    if not port.isdigit() or not jeton: sys.stderr.write(__doc__); return 2
    sys.stdin.reconfigure(encoding='utf-8'); sys.stdout.reconfigure(encoding='utf-8')
    for line in sys.stdin:
        try: m = json.loads(line)
        except ValueError: continue
        mid, method = m.get('id'), m.get('method')
        if mid is None: continue                          # bildirim
        if method == 'initialize':
            res = {'protocolVersion': (m.get('params') or {}).get('protocolVersion', '2025-03-26'), 'capabilities': {'tools': {}},
                   'serverInfo': {'name': 'veritabani', 'version': '1'}}
        elif method == 'tools/list': res = {'tools': ARACLAR}
        elif method == 'tools/call':
            p = m.get('params') or {}
            try:
                if p.get('name') not in {a['name'] for a in ARACLAR}: raise RuntimeError('araç yok')
                res = {'content': [{'type': 'text', 'text': cagir(port, jeton, p['name'], p.get('arguments'))}]}
            except Exception as e: res = {'content': [{'type': 'text', 'text': str(e)[:2000]}], 'isError': True}
        elif method == 'ping': res = {}
        else:
            sys.stdout.write(json.dumps({'jsonrpc': '2.0', 'id': mid, 'error': {'code': -32601, 'message': 'yöntem yok'}}) + '\n'); sys.stdout.flush(); continue
        sys.stdout.write(json.dumps({'jsonrpc': '2.0', 'id': mid, 'result': res}, ensure_ascii=False) + '\n'); sys.stdout.flush()
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
