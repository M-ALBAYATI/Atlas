"""A running job for the page's Testler > Akış without Claude and without a browser: an item's last local test run is played again as if it
ran now, through the runner's own progress writer (server/atlas_is.py Akis), so the local API and the page show it live.

  python -I tests/canli_akis.py DEMO-2183 [--sn 75] [--plan] [--dok] [--bekle 600]
  python -I tests/canli_akis.py DEMO-2183 --geri        puts the item's job states back (after a run that was cut)

Needs a local try-out's state (server/settings.json Root) with a finished test of the item (state/testler/<KEY>/<run>/sonuc.json and g/).
The page is the local preview with the API (.claude/launch.json "atlas-yerel", server/yerel.py). --sn: how long the test takes; --plan: the
run's expectations are shown as an approved plan's steps; --dok: the item's documentation job runs beside it; --bekle: seconds the ended
job stays before the item's own states come back. Nothing is written to Jira, UAT or the test record; the played run's folder is removed.
"""
import argparse, glob, json, os, shutil, sys, threading, time, types

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'server'))
import atlas_is as IS                                                # noqa: E402

S = json.load(open(os.path.join(ROOT, 'server', 'settings.json'), encoding='utf-8-sig'))
STATE = os.path.join(S['Root'], 'state')
IS.srv = types.SimpleNamespace(STATE=STATE, log=lambda m: print(m, flush=True))
DURUM, AKIS = os.path.join(STATE, 'test-durum'), os.path.join(STATE, 'test-akis')
tr = lambda fmt, t=None: time.strftime(fmt, time.gmtime((t or time.time()) + 3 * 3600))


def yaz(p, d):
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p + '.tmp', 'w', encoding='utf-8') as f: json.dump(d, f, ensure_ascii=False, indent=1)
    os.replace(p + '.tmp', p)


def oku(p):
    try: return json.load(open(p, encoding='utf-8'))
    except (OSError, ValueError): return None


def yedek(k): return os.path.join(STATE, f'deneme-yedek-{k}.json')


def geri(k):
    """the item's job states and progress as they were before the play; the played runs' folders go"""
    y = oku(yedek(k))
    if not y: print('yedek yok'); return
    for p, d in y['dosyalar'].items():
        if d is None:
            try: os.remove(p)
            except OSError: pass
        else: yaz(p, d)
    for d in y['klasorler']: shutil.rmtree(d, ignore_errors=True)
    os.remove(yedek(k)); print(f'{k}: önceki durum geri kondu')


def olay(name, **a): return {'type': 'assistant', 'message': {'id': f'm{time.time_ns()}', 'content': [{'type': 'tool_use', 'name': name, 'input': a}]}}


def test(k, src, run, sn, plan):
    b = IS.sonuc_oku(os.path.join(src, 'sonuc.json'))
    M = [m for m in b.get('maddeler') or [] if isinstance(m, dict)]
    if plan:
        for m in M: m['kaynak'] = 'plan'
    pl = {'adimlar': [{'is': m['madde'], 'beklenen': ''} for m in M]} if plan else None
    g = os.path.join(run, 'g'); os.makedirs(g)
    ts = time.time()
    yaz(os.path.join(DURUM, k + '.json'), {'key': k, 'durum': 'calisiyor', 'istek': tr('%Y-%m-%d %H:%M'), 'basla': tr('%Y-%m-%d %H:%M'), 'bas_ts': int(ts), 'baslatan': 'Deneme'})
    ak = IS.Akis(k, 'test', run, g, ts, pl)
    u = sn / (8 + 6 * len(M))                                       # one beat; a step takes six
    bekle = lambda n=1: time.sleep(u * n)
    rol = 'doktor'
    ak.asama('hazirlik'); bekle(1.5)
    ak.asama('tarayici'); bekle(2)
    ak.asama('istek')
    for e in (olay('Read', file_path=run + '/madde.json'), olay('mcp__veritabani__nesne_ara'), olay('mcp__veritabani__sorgu'), olay(f'mcp__tarayici_{rol}__browser_navigate'),
              olay(f'mcp__tarayici_{rol}__browser_snapshot')):
        ak.olay(e); bekle(.5)
    bos = [{'madde': m['madde'], 'durum': 'edilemedi', 'neden': 'sure_doldu', 'kaynak': m.get('kaynak', 'madde')} for m in M]
    yaz(os.path.join(run, 'sonuc.json'), {'maddeler': bos}); ak.olay(olay('Write', file_path=run + '/sonuc.json'))
    for i, m in enumerate(M):
        r = 'hemsire' if 'hemsire' in ' '.join(m.get('gorseller') or []) else rol
        for e in (olay(f'mcp__tarayici_{r}__hasta_sec', hasta='1'), olay(f'mcp__tarayici_{r}__browser_navigate'), olay(f'mcp__tarayici_{r}__browser_click'),
                  olay(f'mcp__tarayici_{r}__browser_click'), olay(f'mcp__tarayici_{r}__browser_snapshot'), olay(f'mcp__tarayici_{r}__browser_hover')):
            ak.olay(e); bekle(.7)
        for n in m.get('gorseller') or []:
            f = os.path.join(src, 'g', n + '.png')
            if os.path.isfile(f) and not os.path.isfile(os.path.join(g, n + '.png')):
                shutil.copy(f, g); ak.olay(olay(f'mcp__tarayici_{r}__gorsel_al', ad=n)); bekle(.6)
        ak.olay(olay('Read', file_path=g + '/x.png')); bekle(.6)
        bos[i] = m; yaz(os.path.join(run, 'sonuc.json'), {**{a: v for a, v in b.items() if a != 'maddeler'}, 'maddeler': bos})
        ak.olay(olay('Edit', file_path=run + '/sonuc.json')); bekle(.6)
    for e in (olay(f'mcp__tarayici_{rol}__hasta_sec', hasta='test'), olay('Edit', file_path=run + '/sonuc.json'), olay('Read', file_path=run + '/sonuc.json')):
        ak.olay(e); bekle(.7)
    ak.asama('rapor'); bekle(2)
    b = IS.duzelt(IS.sonuc_oku(os.path.join(run, 'sonuc.json')), g)
    ak.bitir('bitti', b['sonuc'], b)
    yaz(os.path.join(DURUM, k + '.json'), {'key': k, 'durum': 'bitti', 'basla': tr('%Y-%m-%d %H:%M', ts), 'bas_ts': int(ts), 'bitis': tr('%Y-%m-%d %H:%M'), 'sonuc': b['sonuc'],
                                           'id': tr('%Y%m%d-%H%M%S') + '-0000', 'dk': int((time.time() - ts) // 60), 'baslatan': 'Deneme'})   # an id no record has: the page shows the state's own row with "PDF al" (the API then answers that there is no record)
    print(f'test {k}: bitti ({b["sonuc"]})', flush=True)


def dok(k, src, run, sn):
    g = os.path.join(run, 'g'); shutil.copytree(os.path.join(src, 'g'), g)
    ts = time.time()
    yaz(os.path.join(DURUM, k + '.dok.json'), {'key': k, 'durum': 'calisiyor', 'istek': tr('%Y-%m-%d %H:%M'), 'basla': tr('%Y-%m-%d %H:%M'), 'bas_ts': int(ts), 'baslatan': 'Deneme'})
    ak = IS.Akis(k, 'dok', run, g, ts)
    ak.asama('hazirlik'); time.sleep(sn * .15)
    ak.asama('yazim')
    for e in (olay('Read', file_path=run + '/madde.json'), olay('Read', file_path=run + '/test-sonuc.json'), olay('Read', file_path=g + '/a.png'), olay('Read', file_path=g + '/b.png')):
        ak.olay(e); time.sleep(sn * .1)
    with open(os.path.join(run, 'dokuman.html'), 'w', encoding='utf-8') as f:
        f.write('<h1>Deneme</h1>' + ''.join(f'<figure><img src="g/{n}"></figure>' for n in sorted(os.listdir(g))[:3]))
    ak.olay(olay('Write', file_path=run + '/dokuman.html')); time.sleep(sn * .15)
    ak.asama('rapor'); time.sleep(sn * .1)
    ak.bitir('bitti')
    st0 = oku(yedek(k))['dosyalar'].get(os.path.join(DURUM, k + '.dok.json')) or {}
    yaz(os.path.join(DURUM, k + '.dok.json'), {'key': k, 'durum': 'bitti', 'basla': tr('%Y-%m-%d %H:%M', ts), 'bas_ts': int(ts), 'bitis': tr('%Y-%m-%d %H:%M'), 'pdf': st0.get('pdf'),
                                               'dk': int((time.time() - ts) // 60), 'baslatan': 'Deneme'})
    print(f'dokuman {k}: bitti', flush=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('key'); ap.add_argument('--sn', type=float, default=75); ap.add_argument('--plan', action='store_true'); ap.add_argument('--dok', action='store_true')
    ap.add_argument('--bekle', type=float, default=0); ap.add_argument('--geri', action='store_true')
    a = ap.parse_args(); k = a.key
    if not IS.KEY.fullmatch(k): raise SystemExit('madde anahtarı geçersiz')
    if a.geri: return geri(k)
    if os.path.exists(yedek(k)): raise SystemExit('önceki deneme geri alınmamış: önce --geri')
    src = next((os.path.dirname(f) for f in sorted(glob.glob(os.path.join(STATE, 'testler', k, '*', 'sonuc.json')), reverse=True)
                if glob.glob(os.path.join(os.path.dirname(f), 'g', '*.png'))), None)
    if not src: raise SystemExit(f'{k} için görselli bir yerel test yok ({os.path.join(STATE, "testler", k)})')
    rid = tr('%Y%m%d-%H%M%S')
    runs = [os.path.join(STATE, 'testler', k, rid)] + ([os.path.join(STATE, 'dokumanlar', k, rid)] if a.dok else [])
    files = [os.path.join(DURUM, k + '.json'), os.path.join(AKIS, k + '.json')] + ([os.path.join(DURUM, k + '.dok.json'), os.path.join(AKIS, k + '.dok.json')] if a.dok else [])
    yaz(yedek(k), {'dosyalar': {p: oku(p) for p in files}, 'klasorler': runs})
    try:
        th = threading.Thread(target=dok, args=(k, src, runs[1], a.sn * .6)) if a.dok else None
        if th: th.start()
        test(k, src, runs[0], a.sn, a.plan)
        if th: th.join()
        if a.bekle: print(f'biten iş {a.bekle:.0f} sn kalıyor', flush=True); time.sleep(a.bekle)
    finally: geri(k)


if __name__ == '__main__':
    main()
