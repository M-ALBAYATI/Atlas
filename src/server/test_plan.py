"""Test planı (16.11.2026): before "Testi başlat", the page asks for a short plan, the analyst edits it and approves it; the approved plan
goes to the test job (atlas_is.py), its Claude tests by it and the report shows it ("Onaylanan plan", who approved it and when).

POST /api/v1/test-plan/<KEY> with the person's Jira login (checked with Jira: GET /myself, nothing kept): one short Claude run, synchronous
(nginx waits 120 s): a fast model (PlanModel, default haiku; PlanEffort, default low), no tools, one turn, PlanLimit seconds (default 75).
Input: the item's Jira text (description and comments, already masked by the Jira fetch) and its test card (codemap_api.item_card: screens to
test with their menu paths, open items to test with it, other screens the changed code reaches, database). Answer: {plan, sn}.
Limit PlanSaatlik a person an hour (default 30). The plan is not kept here: it is written into the test run's record when the test starts
(test-iste {"plan": ...}; codemap_api.plan_shape). Standard library only."""
import json, os, re, shutil, subprocess, threading, time

RUNS = threading.BoundedSemaphore(3)
HITS, HITS_LOCK = {}, threading.Lock()                           # Jira accountId -> the times of its asks (this process only)
SECRET_RE = re.compile(r'TOKEN|PASS|SECRET|KEY|PAT$|SMTP|MERKEZ|JIRA|SIFRE|CODEMAP_API', re.I)
CLAUDE_OWN = ('CLAUDE_CODE_OAUTH_TOKEN', 'ANTHROPIC_API_KEY')
AD = {'cm': 'CM', 'mm': 'MM', 'ad': 'CM Admin'}
ROLES = {'cm': ('Doktor', 'Hemşire', 'Eczane'), 'mm': ('MM depo',), 'ad': ('CM Admin',)}
RULES = {'cm': 'Test önce test hastası üzerinde yapılır; gerekirse başka bir UAT hastası da açılır ve kayıt yapılır (UAT hastaları gerçek değil). '
                'Kaydet, Güncelle ve Sil denenir; ayar (Özellik Aç / Kapat) değiştirilip her haliyle denenir. İmza ve dış gönderim (e-imza, Medula, '
                'E-Nabız\'a gönder, e-Reçete, SMS, e-posta) kapalıdır. Maddenin denenmesi için olması gereken veri (izolasyon, alerji, tanı, order, ilaç, '
                'yatış vb.) testten önce, girildiği ekrandan girilir. UAT verisi denemeliktir: test sonunda geri alma adımı yoktur.',
         'mm': "UAT'ta MM ekranlarında Kaydet, Ekle, Güncelle ve Sil denenir; isteğin gerektirdiği her yazma adımı plana konur. Testin eklediği kayıtta metin alanına \"ATLAS TEST\" yazılır. UAT verisi denemeliktir: test sonunda geri alma adımı yoktur.",
         'ad': "UAT'ta CM Admin ekranlarında Kaydet, Ekle, Güncelle ve Sil denenir; isteğin gerektirdiği her yazma adımı plana konur. Testin eklediği kayıtta metin alanına \"ATLAS TEST\" yazılır. UAT verisi denemeliktir: test sonunda geri alma adımı yoktur."}

SYSTEM = """Sen Atlas'ın test planlayıcısısın. Bir Jira maddesinin UAT'ta tarayıcıyla nasıl test edileceğini kısa bir plan olarak çıkarırsın;
planı analist okuyup düzeltecek, sonra test Claude'u bu plana göre test edecek.
Yalnız sana verilen MADDE ve KART bilgisini kullan; ekran adı, menü yolu ya da düğme uydurma. Kartta yolu olan ekranın yolunu olduğu gibi yaz;
yolu yoksa ekranın adını yaz. İsteğin son hali en yeni yorumlara göredir. En yeni yorum bir hata ya da düzeltme isteği anlatıyorsa (madde testten
geri dönmüştür) ortam adımından sonraki ilk adım odur: yorumdaki işlem yapılır, beklenen yorumdaki hatanın görülmemesidir.
Bir adım birkaç alanı ya da durumu sayıyorsa (birkaç tarih alanı, birkaç rapor türü) hepsini adıyla yaz.
EKRANLARIN SEKMELERİ verildiyse ve test o ekranın formunu dolduruyorsa form bütün sekmeleriyle kaydedilir: her sekme sırasıyla ayrı adımdır,
adım sekmenin adıyla başlar ("<sekme adı>: bütün sorular doldurulur, Kaydet"), beklenen kaydın başarılı olması, sekmenin bütün
cevaplarının veritabanında görülmesi ve o sekmedeki değişikliktir;
değişikliği olmayan sekme de adım olur.
Test bir kayıt yapıyorsa (EKRANLARIN KAYIT DÜĞMELERİ'nde Kaydet ya da Güncelle var, ya da isteğin işi bir kayıttır) yeni kayıt adımlarından sonra
şu adımlar da kendiliğinden yazılır, istekte geçmese de: "Güncelleme: kayıt yeniden açılır, <her sekmede / bölümde> birkaç cevap değiştirilir,
kaydedilir" (beklenen: yeniden açınca ve veritabanında yeni değer), "Bozulma kontrolü: değiştirilmeyen alanlar, öbür sekmeler ve kitleme"
(beklenen: eski değerinde), Sil ya da İptal et düğmesi varsa en son "Silme: kayıt silinir" (beklenen: listeden kalkar, veritabanında aktif
değildir). İstekte yazmayan genel denetimi
(mükerrer kayıt engeli, en uzun değer, yetki, sıralama) adım yapma.
Adımlar 3-12 tanedir; her adım tek iş ve gözle görülebilen bir beklenen sonuçtur (ör. "Tanı ekle" / "Tanı listede görünür"). Önce değişikliğin ortamda
göründüğünü doğrulayan adım, sonra isteğin kendisi, sonunda gerekiyorsa komşu ekranın açıldığı adım gelir. Test kuralına aykırı ya da tarayıcıdan
yapılamayan kısmı (imza, dış gönderim, başka birimin onayı, yalnız veritabanında görülen) adım yapma: "edilemez" listesine nedeniyle yaz.
Maddenin görülebilmesi için önceden olması gereken veri (ör. hastada aktif izolasyon, alerji, tanı, order, ilaç, yatış; MM'de stoklu malzeme,
bekleyen transfer) "test verisi yok" diye "edilemez"e yazılmaz: planın ilk adımları "Veri hazırlama: <veri> girilir" olur (ekran ve menü yolu kartta
varsa onu, yoksa verinin girildiği ekranın adını yaz; beklenen: veri kaydedilir ve görünür). Geri alma adımı yazılmaz. Gereken
veriyi "veri" listesine de yaz. Adım sınırı (3-12) bu adımlarla birliktedir.
Metin Türkçe, kısa, sade ve edilgen olsun. Kişi adı, hasta verisi, şifre yazma.
Çıktın yalnız tek satır JSON olsun, başka hiçbir şey yazma:
{"rol": "<ROLLER'den biri>", "ekran": "<asıl test edilecek ekranın arayüzdeki adı>", "yol": "<menü yolu ya da boş>",
 "adimlar": [{"is": "<yapılacak iş>", "beklenen": "<beklenen sonuç>"}],
 "edilemez": [{"kisim": "<test edilemeyecek kısım>", "neden": "<kısa neden>"}],
 "veri": ["<gereken test verisi; yoksa boş liste>"]}"""


def limit_ok(aid, S):
    n = int(S.get('PlanSaatlik', 30)); t = time.time()
    with HITS_LOCK:
        h = [x for x in HITS.get(aid, []) if t - x < 3600]
        if len(h) >= n: HITS[aid] = h; return False
        HITS[aid] = h + [t]
    return True


def claude_env():
    return {k: v for k, v in os.environ.items() if k in CLAUDE_OWN or not SECRET_RE.search(k)}


def proje(api, x):
    a = x.get('app'); a = a if isinstance(a, list) else [a]
    return next((p for p in ('mm', 'ad', 'cm') if p in a), 'cm')


def prompt_of(api, k, x, p):
    card = api.item_card(k, {'cap': ['20']})
    cm = [f"- {c[1]}: {str(c[2])[:1500]}" for c in (x.get('cmt') or [])[-8:] if len(c) > 2]
    L = [f'MADDE: {k} · {x.get("title") or ""}', f'PROJE: {AD[p]}', f'ROLLER: {", ".join(ROLES[p])}',
         f'TEST KURALI: {RULES[p]}', '', 'AÇIKLAMA:', str(x.get('desc') or '(yok)')[:5000]]
    if cm: L += ['', 'YORUMLAR (eskiden yeniye):'] + cm
    L += ['', 'KART:', card.get('metin') or '']
    from server import atlas_is
    sk, kd = {}, {}
    with api.db() as c:
        for s in x.get('screens') or []:
            if len(s) > 2 and s[0] not in sk:
                t = atlas_is.sekmeler(c, s[2])
                if t: sk[s[0]] = t
                d = atlas_is.kayit_dugmeleri(c, s[2])
                if d: kd[s[0]] = d
    if sk: L += ['', 'EKRANLARIN SEKMELERİ (sırasıyla):'] + [f'- {a}: ' + ' | '.join(t) for a, t in sk.items()]
    if kd: L += ['', 'EKRANLARIN KAYIT DÜĞMELERİ:'] + [f'- {a}: ' + ', '.join(t) for a, t in kd.items()]
    return api.masked('\n'.join(L))[:24000]


def plan_of(out):
    """the plan from Claude's answer (the last JSON object in it), cut to its shape; None when there is none"""
    m = re.search(r'\{.*\}', out or '', re.S)
    if not m: return None
    try: d = json.loads(m.group(0))
    except ValueError: return None
    if not isinstance(d, dict): return None
    s = lambda v, n: re.sub(r'\s+', ' ', str(v or '')).strip()[:n]
    st = [{'is': s(a.get('is'), 300), 'beklenen': s(a.get('beklenen'), 300)} for a in (d.get('adimlar') or []) if isinstance(a, dict) and s(a.get('is'), 300)][:12]
    if not st: return None
    return {'rol': s(d.get('rol'), 40), 'ekran': s(d.get('ekran'), 200), 'yol': s(d.get('yol'), 300), 'adimlar': st,
            'edilemez': [{'kisim': s(a.get('kisim'), 300), 'neden': s(a.get('neden'), 200)} for a in (d.get('edilemez') or []) if isinstance(a, dict) and s(a.get('kisim'), 300)][:8],
            'veri': [s(v, 300) for v in (d.get('veri') or []) if s(v, 300)][:8]}


def make(api, k, auth, S):
    """POST /test-plan/<KEY>: {plan, sn}"""
    who = api.jira_me(auth)                                       # 401 with giris: the page opens the Jira login
    x = api.jira_items()['by'].get(k)
    if not x: raise api.Bad(404, f'{k} maddesi haritada yok.')
    api.test_allowed(x)
    if not limit_ok(who['id'], S): raise api.Bad(429, f"Saatte en çok {S.get('PlanSaatlik', 30)} plan istenir; planı atlayarak test başlatılabilir.")
    claude = shutil.which('claude')
    if not claude: raise api.Bad(503, 'Sunucuda Claude yok; planı atlayarak test başlatılabilir.')
    p = proje(api, x)
    prompt = prompt_of(api, k, x, p)
    empty = os.path.join(api.ROOT, 'state', 'plan-bos'); os.makedirs(empty, exist_ok=True)
    cmd = [claude, '-p', '--model', str(S.get('PlanModel') or 'haiku'), '--effort', str(S.get('PlanEffort') or 'low'), '--max-turns', '1',
           '--tools', '', '--strict-mcp-config', '--setting-sources', 'project', '--no-session-persistence', '--system-prompt', SYSTEM]
    t0 = time.time()
    if not RUNS.acquire(timeout=20): raise api.Bad(503, 'Claude şu an meşgul; planı atlayarak test başlatılabilir.')
    try:
        r = subprocess.run(cmd, input=prompt, cwd=empty, env=claude_env(), capture_output=True, text=True, encoding='utf-8', errors='replace',
                           timeout=int(S.get('PlanLimit', 75)))
    except subprocess.TimeoutExpired:
        api.log(f'test-plan {k} {who["ad"]}: süre doldu'); raise api.Bad(504, 'Plan süre sınırında gelmedi; planı atlayarak test başlatılabilir.')
    finally: RUNS.release()
    plan = plan_of(r.stdout)
    api.log(f'test-plan {k} {who["ad"]}: {time.time() - t0:.1f}s, çıkış {r.returncode}' + ('' if plan else ', plan yok'))
    if not plan:
        why = 'Claude hesabında oturum açık değil' if 'Failed to authenticate' in r.stdout + r.stderr else 'Claude geçerli bir plan yazmadı'
        raise api.Bad(502, why + '; planı atlayarak test başlatılabilir.')
    return {'plan': api.masked(plan), 'sn': round(time.time() - t0, 1)}
