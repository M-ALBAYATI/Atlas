"""Claude'a sor (16.11.2026): the server side of the page's "Claude'a sor" chat (web/core/sor.js).

POST /sor {soru, adaylar, sekme, gecmis[, derin]} with the person's Jira login (Authorization: Basic, checked with Jira: GET /myself, nothing
kept) starts one Claude run in the background and answers {is: <id>}; GET /sor/<id> -> {durum: calisiyor | bitti | hata, yanit, git,
kaynaklar, kod}; POST /sor/<id> {durdur: true} ends it (nginx waits 120 s at most: the page asks for the state). Limit per Jira account:
SorSaatlik / SorGunluk; "Kodda ve veritabanında ara" (derin) SorDerinSaatlik / SorDerinGunluk.
One run (user's decision, 16.11.2026; it was two before: a map run, then a code run): the server reads the map itself, read only, with the
API's own functions (bul / etki / tablo / madde kartı, the Jira scope's counts for a Jira question) and puts it in the prompt with today's
earlier questions; Claude answers from it at once, and when it is not enough it reads the code in the same run (run_one). kod: the run used
its tools (more than one turn). Every run: an empty settings source, no session kept, no secrets in its environment but Claude's own login.
The answer is masked (core/tools/jira.py mask); every question goes to state/sor-log.jsonl. Standard library only.
Pictures (17.11.2026): gorseller, at most 3 PNG / JPG of 2 MB each (the page pastes or picks them and makes them smaller); checked by their
bytes and handed to Claude in its stdin (--input-format stream-json), never written to disk or the log (the log keeps only their count)."""
import collections, datetime, json, os, re, shutil, subprocess, threading, time

MAX_SORU, MAX_YANIT = 400, 1500
MAX_GORSEL, MAX_GORSEL_B = 3, 2 * 1024 * 1024                    # pictures per question, bytes per picture
HITS, HITS_LOCK = {}, threading.Lock()                           # Jira accountId -> the times of its questions (this process only)
RUNS = threading.BoundedSemaphore(3)                             # at most 3 Claude runs at a time
SECRET_RE = re.compile(r'TOKEN|PASS|SECRET|KEY|PAT$|SMTP|MERKEZ|JIRA|SIFRE|CODEMAP_API', re.I)
CLAUDE_OWN = ('CLAUDE_CODE_OAUTH_TOKEN', 'ANTHROPIC_API_KEY')     # Claude's own login (the server's environment file): kept, everything else secret goes
ID_RE = re.compile(r"[A-Za-z][\w$#]*(?:\.[\w$#]+)*")
KEY_IN = re.compile(r'\b[A-Z][A-Z0-9]{1,15}-\d{1,7}\b')



LIMITS = {'': ('SorSaatlik', 20, 'SorGunluk', 100), 'derin': ('SorDerinSaatlik', 5, 'SorDerinGunluk', 30), 'kayit': ('SorKayitSaatlik', 200, 'SorKayitGunluk', 2000)}


def limit_ok(aid, S, kind=''):
    """questions an hour and a day per Jira account (LIMITS: the map step, the code step); False when it is used up"""
    hk, hd, gk, gd = LIMITS[kind]
    now, h, g, k = time.time(), int(S.get(hk, hd)), int(S.get(gk, gd)), (kind, aid)
    with HITS_LOCK:
        L = [t for t in HITS.get(k, []) if now - t < 86400]
        if len([t for t in L if now - t < 3600]) >= h or len(L) >= g: HITS[k] = L; return False
        L.append(now); HITS[k] = L; return True


def limit_msg(S, kind=''):
    hk, hd, gk, gd = LIMITS[kind]
    return f"{'Kodda arama' if kind else 'Soru'} sınırı doldu (saatte {S.get(hk, hd)}, günde {S.get(gk, gd)})."


def names(q):
    """the names in the question written as in code (TABLE, PCK_X.PROC, Views/..., CamelCase) and item keys"""
    out = []
    for w in ID_RE.findall(q):
        if ('_' in w or '.' in w or re.fullmatch(r'[A-Z0-9]{3,}', w) or re.search(r'[a-z][A-Z]', w)) and w not in out: out.append(w)
    return KEY_IN.findall(q.upper()) + [w for w in out if not KEY_IN.fullmatch(w.upper())]


def map_text(api, q, adaylar):
    """what the map says about the question's names and the page's entries, as plain text (read only; at most ~12 000 characters)"""
    L, seen = [], set()

    def add(t):
        if t and t not in seen: seen.add(t); L.append(t)
    keys = [w for w in names(q) if KEY_IN.fullmatch(w)]
    ids = [w for w in names(q) if not KEY_IN.fullmatch(w)]
    for a in adaylar:                                            # the page's entries: their names too
        if re.search(r'kolonu$|Tablo|Prosedür|tablosu', a.get('t', '')): ids.append(a.get('l', ''))
    for k in keys[:2]:
        try: add('MADDE ' + k + ':\n' + api.card_text(api.item_card(k, {'cap': ['30']}))[:4000])
        except Exception as e: add(f'MADDE {k}: {e}')
    for n in [x for i, x in enumerate(ids) if x and x not in ids[:i]][:5]:
        base = n.split('.')
        try: hits = api.find(n, '', 8) or (api.find(base[-1], '', 8) if len(base) > 1 else [])
        except Exception: hits = []
        if hits: add(f'BUL "{n}": ' + '; '.join(f"{h['tur']} {h['ad']}" for h in hits))
        for t in ([n] + ([base[-2]] if len(base) > 1 else [])):                 # a table (or TABLE.COLUMN): its column meanings
            try: cm = api.col_meanings(t)
            except Exception: cm = None
            if not cm: continue
            col = base[-1].upper() if t != n else ''
            cols = [c for c in cm['kolonlar'] if not col or str(c['kolon']).upper() == col][:40]
            add(f"KOLON ANLAMLARI {cm['proje']} {cm['tablo']}{' (' + cm['aciklama'] + ')' if cm.get('aciklama') else ''}:\n" +
                '\n'.join(f"  {c['kolon']} {c.get('tip', '')}: {c.get('anlam', '')}" for c in cols))
            break
        procs_tabs = [h['ad'] for h in hits if h['tur'] in ('proc', 'table')][:2]
        if procs_tabs:
            try:
                for r in api.impact(procs_tabs):
                    add(f"ETKİ {r['ad']}: prosedür {len(r['prosedur'])} · web action {len(r['web'])} · ekran (view) {len(r['view'])} · Angular {len(r['ng'])}\n"
                        f"  ekranlar: {', '.join((r['view'] + r['ng'])[:15])}\n  aksiyonlar: {', '.join(r['web'][:15])}" +
                        (f"\n  yazan / okuyan prosedürler: {', '.join(r['prosedur'][:15])}" if r['prosedur'] else ''))
            except Exception: pass
    t = '\n\n'.join(L)
    return t[:12000] if t else 'Haritada bu sorunun adlarıyla bir şey bulunamadı.'


def inputs(api, b):
    soru = re.sub(r'\s+', ' ', str(b.get('soru') or '')).strip()
    if len(soru) < 4: raise api.Bad(400, 'Soru en az 4 harf olmalı.')
    ad = [{'t': str(a.get('t', ''))[:60], 'l': str(a.get('l', ''))[:200], 's': str(a.get('s', ''))[:200]}
          for a in (b.get('adaylar') or [])[:5] if isinstance(a, dict)]
    return soru[:MAX_SORU], ad


def pictures(api, b):
    """gorseller: [data URL or base64] -> [(media type, base64)]: a real PNG (signature, IHDR) or JPEG (SOI), at most MAX_GORSEL of MAX_GORSEL_B"""
    import base64
    v = b.get('gorseller') or []
    if not isinstance(v, list): raise api.Bad(400, 'görüntüler liste olmalı')
    if len(v) > MAX_GORSEL: raise api.Bad(400, f'En çok {MAX_GORSEL} görüntü eklenir.')
    out = []
    for x in v:
        if not isinstance(x, str): raise api.Bad(400, 'görüntü metin olmalı')
        x = re.sub(r'^data:image/(?:png|jpeg);base64,', '', x.strip())
        if len(x) > MAX_GORSEL_B * 4 // 3 + 8: raise api.Bad(413, 'Görüntü en çok 2 MB olmalı.')
        try: d = base64.b64decode(x, validate=True)
        except ValueError: raise api.Bad(400, 'görüntü base64 olmalı')
        if len(d) > MAX_GORSEL_B: raise api.Bad(413, 'Görüntü en çok 2 MB olmalı.')
        if d[:8] == b'\x89PNG\r\n\x1a\n' and d[12:16] == b'IHDR': t = 'image/png'
        elif d[:3] == b'\xff\xd8\xff': t = 'image/jpeg'
        else: raise api.Bad(400, 'Görüntü PNG ya da JPG olmalı.')
        out.append((t, base64.b64encode(d).decode('ascii')))
    return out


def history(b):
    """today's earlier questions and Claude's answers in this person's chat (the page sends at most 4; cut short)"""
    L = []
    for h in (b.get('gecmis') or [])[-4:]:
        if isinstance(h, dict) and h.get('soru'):
            L.append(f"- Soru: {str(h['soru'])[:400]}" + (f"\n  Yanıt: {str(h.get('yanit') or '')[:600]}" if h.get('yanit') else ''))
    return ('BUGÜNKÜ SOHBETTE ÖNCEKİ SORULAR (bağlam; SORU bunlara atıf yapıyor olabilir):\n' + '\n'.join(L) + '\n\n') if L else ''


JIRA_Q = re.compile(r'kapsam|madde|yazılımcı|yazilimci|developer|analist|tester|test eden|test ed|en çok|en az|kaç tane|kimde|kime|kim(?:in|ler)?\b|'
                    r'aşama|statü|durum|jira|bekleyen|bekliyor|gündür|açık|aç(?:mış|an|tı|ıl)|kapanan|biten|log|efor|puan|release|publish|go.?live|canlıya|takvim|uat ne zaman|geliştirme ne zaman|\b(?:ocak|şubat|mart|nisan|mayıs|haziran|temmuz|'
                    r'ağustos|eylül|ekim|kasım|aralık)\b', re.I)
JIRA_DONE = ('Test', 'UAT', 'PRELIVE', 'Done')                    # completed = Test and after (CLAUDE.md 6)
JIRA_TABS = {'genel': 'jyon', 'ekip': 'jekip', 'pano': 'jpano', 'maddeler': 'jira', 'publish': 'jpub'}   # Claude's "sekme" -> the page's Jira tab


def jira_text(api, q):
    """a question about the Jira items (who, how many, which stage in a scope): the scope's items counted per person and role, stage,
    project and logged time, as the page's Jira tab counts them. The scope: one named in the question ("Ekim 2026"), else the current one"""
    if not JIRA_Q.search(q) and not KEY_IN.search(q.upper()): return ''
    try: J = api.jira_items()
    except Exception: return ''
    items = J.get('items') or []
    scopes = sorted({str(x.get('publish') or '') for x in items if x.get('publish')}, key=len, reverse=True)
    ql = q.lower().replace('İ', 'i').replace('I', 'ı')
    low = lambda s: s.lower().replace('İ', 'i').replace('I', 'ı')
    scope = (next((s for s in scopes if low(s) in ql), None) or
             next((s for s in sorted(scopes, key=lambda s: s[-4:], reverse=True) if re.search(r'\b' + re.escape(low(s.split()[0])), ql)), None) or J.get('scope') or '')
    X = [x for x in items if x.get('publish') == scope]
    if not X: return ''
    C = collections.Counter
    st, app = C(x.get('status') or '?' for x in X), C(x.get('app') if isinstance(x.get('app'), str) else '+'.join(x.get('app') or []) for x in X)

    def per(role):
        tot, done = C(), C()
        for x in X:
            v = x.get(role)
            names = [n for n in (v if isinstance(v, list) else [v]) if n and n != 'Henüz test edilmedi']
            for n in names:
                tot[n] += 1
                if x.get('status') in JIRA_DONE: done[n] += 1
        return ', '.join(f'{n} {c} (tamamlanan {done[n]})' for n, c in tot.most_common(25)) or 'yok'
    logs = C()
    for x in X:
        for r in x.get('log') or []:
            if isinstance(r, list) and len(r) > 1 and isinstance(r[1], (int, float)): logs[r[0]] += r[1]
    try: T = api.js_const(api.web_file('jira', 'data', 'jira_times.js'), 'JIRA_T') or {}
    except Exception: T = {}
    rep = C(str((T.get(x.get('key')) or {}).get('r') or '') for x in X)
    rep.pop('', None)
    devs = {n for x in X for n in (x.get('dev') if isinstance(x.get('dev'), list) else [x.get('dev')]) if n}
    today = api.tr_dt().date()

    def days(k):
        try: return (today - datetime.date.fromisoformat(str((T.get(k) or {}).get('s') or ''))).days
        except ValueError: return None
    opn = sorted(((days(x.get('key')), x) for x in X if x.get('status') not in JIRA_DONE + ('Declined',) and not x.get('wt')), key=lambda d: -(d[0] or -1))
    acan = (', '.join(f'{n} {c}' + (' (yazılımcı)' if n in devs else '') for n, c in rep.most_common(30))
            if rep else "bu veride yok (Jira'nın bir sonraki çekiminde gelir)")
    PRI = {'Blocker': 'Blocker', 'Highest': 'Blocker', 'High': 'Yüksek', 'Medium': 'Orta', 'Medium (migrated)': 'Orta', 'Low': 'Düşük', 'Lowest': 'Düşük'}
    pri = lambda x: PRI.get(str((T.get(x.get('key')) or {}).get('p') or ''), 'Orta')          # as Genel Bakış (jira_yon.js JYP)
    bek = '; '.join(f"{x.get('key')} {str(x.get('title') or '')[:50]} [{x.get('status')}, kimde: {x.get('assignee') or '-'}, öncelik {pri(x)}, "
                    f"{'?' if d is None else d} gündür bu aşamada]" for d, x in opn[:40]) or 'yok'
    oc = C(pri(x) for _, x in opn)
    blk = '; '.join(f"{x.get('key')} {str(x.get('title') or '')[:50]} [{x.get('status')}, kimde: {x.get('assignee') or '-'}]" for _, x in opn if pri(x) == 'Blocker') or 'yok'
    dec = sum(1 for x in X if x.get('status') == 'Declined')
    return ('JİRA (kapsam ' + scope + f', {len(X) - dec} madde; Declined (iptal) {dec} madde bu sayıya katılmaz, Atlas da katmaz; kapsamlar: {", ".join(sorted(scopes))}):\n'
            f'  aşamalar: {", ".join(f"{k} {v}" for k, v in st.most_common())}\n'
            f'  projeler (cm CM, en E-Nabız, mm MM, ad CM Admin): {", ".join(f"{k} {v}" for k, v in app.most_common())}\n'
            f'  yazılımcılar (Developers alanı; madde sayısı): {per("dev")}\n'
            f'  analistler: {per("analyst")}\n  test eden (UAT testini geçiren): {per("test")}\n  atanan (şu an kimde): {per("assignee")}\n'
            f'  log süresi (saat): {", ".join(f"{n} {round(m / 60)}" for n, m in logs.most_common(20)) or "yok"}\n'
            f'  maddeyi açan (Jira reporter; madde sayısı): {acan}\n'
            f'  açık maddelerin önceliği: {", ".join(f"{k} {v}" for k, v in oc.most_common()) or "yok"}; açık Blocker maddeler: {blk}\n'
            f'  açık maddeler (Test\'e geçmemiş; en uzun bekleyen önce, en çok 40): {bek}\n'
            '  Not: tamamlanan = Test ve sonrası (Test, UAT, PRELIVE, Done). Gün: maddenin statüsünün son değiştiği günden bugüne.\n'
            + cal_text(api, scope) + '\n')


def cal_text(api, scope):
    """the scope calendar (jira_pubdata.js PUBS: analysis, development, UAT, go-live; PMO), all scopes' go-live days, the releases deployed
    in the scope's window (jira_releases.js, DevOps; jira_pubdata.js PUB, by hand) and CM's publish days (jira_pubdays.js: master_2.0)"""
    d = lambda s: '.'.join(reversed(str(s).split('-')))
    try:
        P = api.js_const(api.web_file('jira', 'jira_pubdata.js'), 'PUBS', True) or []
        R = api.js_const(api.web_file('jira', 'data', 'jira_releases.js'), 'JIRA_REL') or {}
        PD = api.js_const(api.web_file('jira', 'data', 'jira_pubdays.js'), 'JIRA_PD') or {}
    except Exception: return ''
    P = [x for x in P if isinstance(x, dict) and x.get('sc')]
    s = next((x for x in P if x['sc'] == scope), None)
    if not s: return ''
    rng = lambda k: f"{d(s[k][0])} - {d(s[k][1])}" if isinstance(s.get(k), list) and len(s[k]) == 2 else '-'
    i = P.index(s)
    a, z = (P[i - 1]['live'] if i else (s.get('an') or s.get('dev') or [''])[0]), s.get('live') or ''
    names = {'cm': 'CM', 'en': 'E-Nabız', 'mm': 'MM', 'ad': 'CM Admin'}
    rel = sorted(((r[1], names.get(k, k) + (' ' + r[3] if len(r) > 3 and r[3] else '') + ' #' + str(r[0]) + (' ' + r[4] if len(r) > 4 else ''))
                  for k, rows in R.items() for r in rows if isinstance(r, list) and len(r) > 1 and a < r[1] <= max(z, a)), reverse=True)
    pd = sorted(((k, v) for k, v in PD.items() if a < k <= max(z, a) and isinstance(v, dict)), reverse=True)
    return (f'  KAPSAM TAKVİMİ ({scope}; PMO): analiz {rng("an")}, geliştirme {rng("dev")}, UAT ve hata düzeltme {rng("uat")}, go-live (publish) {d(z)}\n'
            f'  bütün kapsamların go-live günleri: {", ".join(x["sc"] + " " + d(x.get("live", "")) for x in P)}\n'
            f'  bu kapsamda çıkılan release\'ler (DevOps; gün, proje, numara, saat): {"; ".join(d(g) + " " + n for g, n in rel[:15]) or "yok"}\n'
            f'  CM publish günleri (master_2.0; gün: commit, madde): {"; ".join(d(k) + f" {v.get(chr(99), 0)} commit, {len(v.get(chr(107)) or [])} madde" for k, v in pd[:12]) or "yok"}\n'
            '  Not: "publish" kapsamın go-live günüdür; release ve publish günleri Jira > Publish sekmesindedir.\n')


def prompt_of(api, b, soru, ad):
    return history(b) + jira_text(api, soru) + (f"SORU: {soru}\nAÇIK SEKME: {str(b.get('sekme') or '')[:80]}\n\nSAYFA ADAYLARI (sayfanın kendi aramasında bulduğu):\n" +
            ('\n'.join(f"{i}. {a['t']}: {a['l']} — {a['s']}" for i, a in enumerate(ad)) or 'yok') + '\n\nHARİTA:\n' +
            map_text(api, ' '.join([soru] + [str(h.get('soru') or '')[:400] for h in (b.get('gecmis') or [])[-2:] if isinstance(h, dict)]), ad))   # "bu kolon": the names of the last questions too


def claude_env():
    return {k: v for k, v in os.environ.items() if k in CLAUDE_OWN or not SECRET_RE.search(k)}


def why(out, err, rc):
    """why a Claude run gave no answer, in short Turkish (the log and the questions' record carry it)"""
    t = (out or '') + '\n' + (err or '')
    if re.search(r'not logged in|/login|invalid api key|authentication', t, re.I): return 'Sunucuda Claude oturumu açık değil.'
    if re.search(r'usage limit|rate limit|limit reached', t, re.I): return 'Claude hesap sınırına ulaştı.'
    if re.search(r'max.?turns', t, re.I): return 'Claude tur sınırında bitiremedi.'
    line = next((l.strip() for l in t.splitlines() if l.strip()), '')
    return f'Claude yanıt veremedi (çıkış {rc}' + (f': {line[:160]}' if line else '') + ').'



def answer(api, out, err, ad, rc=0):
    """Claude's JSON line -> {yanit, git, kaynaklar, bulundu}, or Bad with the reason (why)"""
    m = re.search(r'\{.*\}', out or '', re.S)
    try: d = json.loads(m.group(0)) if m else {}
    except ValueError: d = {}
    if not isinstance(d, dict) or not d.get('yanit'):
        w = api.mask(why(out, err, rc)); api.log('sor: ' + w)
        raise api.Bad(502, w)
    git, i = {}, d.get('aday')
    if isinstance(i, int) and not isinstance(i, bool) and 0 <= i < len(ad): git = {'t': ad[i]['t'], 'l': ad[i]['l']}
    elif isinstance(d.get('ara'), str) and d['ara'].strip(): git = {'ara': d['ara'].strip()[:120]}
    if d.get('sekme') in JIRA_TABS and not git.get('t'): git = {'sekme': JIRA_TABS[d['sekme']]}
    ks = [api.mask(str(k))[:200] for k in (d.get('kaynaklar') or []) if isinstance(k, str)][:8]
    return {'yanit': api.mask(str(d['yanit']))[:MAX_YANIT], 'git': git, 'kaynaklar': ks, 'bulundu': d.get('bulundu')}


# ---------- the log (user's decision, 16.11.2026): every question, one JSON line in state/sor-log.jsonl (outside git): who (the Jira name),
# when (Turkey's time), the question (masked), where the answer was found (sayfa: the page's own index; claude: the map with Claude; kod: the
# code and UAT's dictionary), Claude's short answer, the time it took, the tab it led to, the error. Read on the server only: no page view
# and no reading end (user's decision, 16.11.2026).

LOG_LOCK = threading.Lock()


def log_file(api): return os.path.join(api.ROOT, 'state', 'sor-log.jsonl')


def git_txt(g):
    g = g or {}
    return (f"{g['t']}: {g['l']}" if g.get('t') and g.get('l') else ('Ara: ' + g['ara']) if g.get('ara') else
            ('Jira: ' + next((k for k, v in JIRA_TABS.items() if v == g['sekme']), g['sekme'])) if g.get('sekme') else '')


def kayit(api, who, soru, nerede, **k):
    r = {'kim': (who or {}).get('ad') or '?', 'saat': api.tr_dt().strftime('%Y-%m-%d %H:%M:%S'), 'soru': api.mask(soru)[:MAX_SORU], 'nerede': nerede}
    for x, v in k.items():
        if v in (None, '', []): continue
        r[x] = api.mask(v)[:MAX_YANIT] if isinstance(v, str) else v
    try:
        with LOG_LOCK, open(log_file(api), 'a', encoding='utf-8') as f: f.write(json.dumps(r, ensure_ascii=False) + '\n')
    except OSError as e: api.log(f'sor kaydı yazılamadı: {type(e).__name__}')


def page_log(api, b, auth, S):
    """POST /sor-kayit {soru, yanit, git: {t, l}, ms}: an answer the page found by itself (the entry the person opened)"""
    who = api.jira_me(auth)
    soru, _ = inputs(api, b)
    if not limit_ok(who['id'], S, 'kayit'): raise api.Bad(429, 'Kayıt sınırı doldu.')
    ms = b.get('ms') if isinstance(b.get('ms'), (int, float)) and not isinstance(b.get('ms'), bool) else None
    g = b.get('git') if isinstance(b.get('git'), dict) else {}
    kayit(api, who, soru, 'sayfa', yanit=str(b.get('yanit') or '')[:300], git=git_txt({'t': str(g.get('t', ''))[:60], 'l': str(g.get('l', ''))[:200]}),
          sn=round(ms / 1000, 2) if ms is not None else None)
    return {'tamam': True}



def ask(api, b, auth, S):
    """POST /sor {soru, adaylar, sekme, gecmis[, derin]}: starts the one Claude run in the background: {is}. derin: true is the page's
    "Kodda ve veritabanında ara" (the code is read even when the map seems to answer; its own limit)"""
    who = api.jira_me(auth)                                       # 401 with giris: the page opens the Jira login
    soru, ad = inputs(api, b)
    img = pictures(api, b)
    kod = b.get('derin') is True
    if not limit_ok(who['id'], S, 'derin' if kod else ''):
        e = limit_msg(S, 'derin' if kod else ''); kayit(api, who, soru, 'claude', hata=e); raise api.Bad(429, e)
    claude = shutil.which('claude')
    if not claude: kayit(api, who, soru, 'claude', hata='Sunucuda Claude yok.'); raise api.Bad(503, 'Sunucuda Claude yok.')
    import secrets
    jid = secrets.token_hex(8)
    with JOBS_LOCK:
        for k in [k for k, j in JOBS.items() if time.time() - j['t0'] > 3600]: JOBS.pop(k, None)
        JOBS[jid] = {'durum': 'calisiyor', 't0': time.time(), 'p': None, 'dur': False, 'jira': False}
    prompt = prompt_of(api, b, soru, ad) + ('\n\nKullanıcı kodda ve veritabanında da bakılmasını istedi: HARİTA yetse bile yanıtı kodla doğrula.'
                                            if b.get('derin') is True else '') + (
        f'\n\nKullanıcı soruya {len(img)} görüntü ekledi (çoğunlukla Atlas ya da uygulama ekran görüntüsü): görüntüye bakarak yanıtla; '
        'görüntüdeki hasta adı, numarası ya da kişi bilgisini yanıta yazma.' if img else '')
    jira = bool(JIRA_Q.search(soru)) and not names(re.sub(KEY_IN.pattern, ' ', soru, flags=re.I))      # a Jira question: the code is not read
    with JOBS_LOCK: JOBS[jid]['jira'] = jira
    threading.Thread(target=run_one, args=(api, jid, claude, prompt, ad, who, soru, S, jira, img), daemon=True).start()
    return {'is': jid}


# ---------- the one Claude run (user's decision, 16.11.2026: one run, about 15 s): the map's text is in the prompt; when it answers, Claude
# answers at once without a tool; when it is not enough, the same run reads the code: Grep / Glob / Read in the server's repo clones (the
# working folder; no Bash, no writing, no web) and UAT's data dictionary through Merkez (read only: nesne_ara, tablo_yapisi, kaynak; never
# sorgu, no row data: KVKK). SorModel (default sonnet), SorEffort (low), SorTur turns (default 16), SorLimit seconds (default 100).

ONE = """Sen Atlas'ın "Claude'a sor" yardımcısısın. Atlas, hastanenin CM (Clinical Management), MM (Material Management), E-Nabız ve CM Admin
uygulamalarının kod haritasıdır: ekranlar, butonlar, aksiyonlar, prosedürler, tablolar, kolon anlamları ve Jira maddeleri.
Sıra:
1. Önce sana verilen HARİTA ve JİRA bölümlerine bak. Soruyu yanıtlıyorsa hiç araç kullanmadan hemen yanıtla.
2. Yetmiyorsa (ör. bir ekranın davranışı, rengi, ne zaman ne çıktığı) aynı çalışmada kodu oku: Grep / Glob / Read ile REPOLAR'daki
   klasörlerde ara (ekran: CM'de Views/*.cshtml ve Scripts/*.js; prosedür / tablo: KLN_DB). Gerekirse veritabani araçlarıyla UAT'ın veri
   sözlüğüne bak (nesne_ara, tablo_yapisi, kaynak; satır verisi okunmaz).
Hızlı ol: hedef 15 saniye. En çok birkaç hedefli arama yap (önce dosya adıyla Glob, sonra dar bir Grep); bulduğun ilk güvenilir kaynakla
yanıtla. Uydurma; bulamadıysan "bulunamadı" de.
JİRA bölümü kapsamın maddelerinin sayımıdır (kişi, rol, aşama, proje, log süresi, maddeyi açan, açık maddelerin kaç gündür beklediği);
KAPSAM TAKVİMİ (analiz, geliştirme, UAT, go-live / publish günü), release'ler ve publish günleri de oradadır; tarihleri oradan aynen al.
Toplam madde sayısını Declined hariç ver (Atlas'ın Genel Bakış'ı ve kapsam raporu da öyle sayar).
Jira sorusu kodda aranmaz; istenen alan yoksa bunu söyle ve en yakın bilgiyi ver. Jira sorusunda "sekme" ile yanıtın görüleceği Jira
sekmesini seç: kişi ve rol sayıları "ekip", madde listesi ya da tek madde "maddeler", aşama ve bekleme "pano", takvim, publish ve
release "publish", kapsamın genel sayıları "genel".
Sorudaki ekran adı (ör. "agenda" = Ajanda) belirleyicidir: başka bir ekranın tablosuyla yanıt verme.
Yanıt Türkçe, kısa (en çok 4 cümle; madde madde istenirse en çok 5 kısa madde, her biri yeni satırda "- " ile), sade ve edilgen olsun; kod adlarını olduğu gibi yaz. Ekip üyelerinin adları yazılabilir; hasta verisi,
şifre ya da bağlantı bilgisi yazma.
Son mesajın yalnız tek satır JSON olsun, başka hiçbir şey yazma:
{"yanit": "<kısa yanıt>", "aday": <SAYFA ADAYLARI'ndan sayfanın açacağı numara ya da null>, "ara": "<aday yoksa sayfanın Ctrl K'da arayacağı kısa ad (tablo, TABLE.KOLON, prosedür, ekran adı ya da madde anahtarı) ya da boş>", "kaynaklar": ["<repo/dosya:satır ya da UAT nesnesi; haritadan yanıtladıysan boş>"], "sekme": "<Jira sorusunda ekip | maddeler | pano | publish | genel, yoksa boş>"}"""
DB_TOOLS = ('nesne_ara', 'tablo_yapisi', 'kaynak')               # never sorgu: no row data (KVKK)
JOBS, JOBS_LOCK = {}, threading.Lock()                           # id -> {durum, yanit, git, kaynaklar, kod, hata, t0, p, dur}


def deep_state(jid):
    """GET /sor/<id>"""
    with JOBS_LOCK: j = dict(JOBS.get(jid) or {})
    if not j: return {'durum': 'yok'}
    return {k: v for k, v in j.items() if k in ('durum', 'yanit', 'git', 'kaynaklar', 'kod', 'hata', 'jira')} | {'sn': round(time.time() - j['t0'])}


def deep_stop(jid):
    """POST /sor/<id> {durdur: true}"""
    with JOBS_LOCK: j = JOBS.get(jid)
    if not j: return {'durum': 'yok'}
    j['dur'] = True
    if j.get('p'): kill(j['p'])
    return {'durum': 'durduruldu'}


def kill(p):
    if p.poll() is not None: return
    if os.name == 'nt': subprocess.run(['taskkill', '/PID', str(p.pid), '/T', '/F'], capture_output=True); return
    import signal
    try: os.killpg(p.pid, signal.SIGKILL)
    except (ProcessLookupError, PermissionError): p.kill()


def unwrap(out):
    """claude -p --output-format json: {result, num_turns, ...} -> (the answer text, turns); turns > 1: tools were used (the code was read).
    stream-json (a question with pictures): one JSON per line, the last {type: result} is the same object"""
    try: w = json.loads(out or '')
    except ValueError:
        w = None
        for l in reversed((out or '').splitlines()):
            if not l.startswith('{') or '"result"' not in l: continue
            try: w = json.loads(l)
            except ValueError: continue
            if isinstance(w, dict) and w.get('type') == 'result': break
            w = None
        if w is None: return ('' if (out or '').lstrip().startswith('{') else out or ''), None
    return (str(w.get('result') or ''), w.get('num_turns')) if isinstance(w, dict) else (out or '', None)


def run_one(api, jid, claude, prompt, ad, whom, soru, S, jira, img=()):
    who, n, t0, n_img = whom['ad'], len(soru), time.time(), len(img)

    def done(**k):
        with JOBS_LOCK:
            if jid in JOBS: JOBS[jid].update(k, p=None)
        kayit(api, whom, soru, 'kod' if k.get('kod') else 'claude', yanit=k.get('yanit'),
              hata=k.get('hata') or ('durduruldu' if k.get('durum') == 'durduruldu' else ''),
              sn=round(time.time() - t0, 1), git=git_txt(k.get('git')), kaynaklar=k.get('kaynaklar'), gorsel=n_img or None)
    vt, cfg = None, None
    repos = os.environ.get('CODEMAP_REPOS_ROOT') or os.path.join(api.ROOT, 'repos')
    rn = [r['Name'] for r in S.get('Repos', []) if isinstance(r, dict) and os.path.isdir(os.path.join(repos, r.get('Name', '')))]
    if not RUNS.acquire(timeout=60): return done(durum='hata', hata='Claude şu an meşgul; biraz sonra yeniden deneyin.')
    try:
        if S.get('SorVeritabani', True) and not jira:
            try:
                from server import codemap_server as srv           # its MerkezAraci: Merkez's key stays in this process
                vt = srv.MerkezAraci.opened('sor ' + jid)
            except BaseException as e: api.log(f'sor {jid}: veritabanı aracısı yok ({type(e).__name__})')
            if vt:
                inner = vt.cagir

                def guard(ad_, a, inner=inner):
                    if ad_ not in DB_TOOLS: raise ValueError('bu araç kullanılamaz')
                    return inner(ad_, a)
                vt.cagir = guard
        d = os.path.join(api.ROOT, 'state', 'sor'); os.makedirs(d, exist_ok=True)
        cfg = os.path.join(d, jid + '.json')
        json.dump({'mcpServers': vt.mcp() if vt else {}}, open(cfg, 'w', encoding='utf-8'))
        db = [f'mcp__veritabani__{t}' for t in DB_TOOLS] if vt else []
        tools = [] if jira else ['Read', 'Grep', 'Glob']
        cmd = [claude, '-p', '--output-format', 'json', '--model', str(S.get('SorModel') or 'sonnet'), '--effort', str(S.get('SorEffort') or 'low'),
               '--max-turns', str(1 if jira else int(S.get('SorTur', 16))), '--tools', *(tools or ['']),
               '--allowedTools', *(tools + db or ['Read']), '--disallowedTools', 'mcp__veritabani__sorgu', 'Bash', 'WebFetch', 'WebSearch',
               '--mcp-config', cfg, '--strict-mcp-config', '--setting-sources', 'project', '--no-session-persistence', '--system-prompt', ONE]
        if img: cmd[2:4] = ['--input-format', 'stream-json', '--output-format', 'stream-json', '--verbose']   # the pictures go in stdin, not to a file
        env = claude_env(); env['ENABLE_TOOL_SEARCH'] = 'false'
        text = (prompt + ('' if jira else '\n\nREPOLAR (çalışma klasöründe): ' + ', '.join(rn) +
                ('\nVERİTABANI: UAT sözlüğü açık (nesne_ara, tablo_yapisi, kaynak).' if vt else '\nVERİTABANI: bu çalışmada yok.')))
        if img:
            text = json.dumps({'type': 'user', 'message': {'role': 'user', 'content': [{'type': 'text', 'text': text}] + [
                {'type': 'image', 'source': {'type': 'base64', 'media_type': t, 'data': d}} for t, d in img]}}) + '\n'
            img = None                                            # only the stdin text holds them now (until the run ends)
        p = subprocess.Popen(cmd, cwd=repos, env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
                             encoding='utf-8', errors='replace', **({'start_new_session': True} if os.name != 'nt' else {}))
        with JOBS_LOCK:
            if jid in JOBS: JOBS[jid]['p'] = p
        try: out, err = p.communicate(text, timeout=int(S.get('SorLimit', 100)))
        except subprocess.TimeoutExpired:
            kill(p); p.communicate()
            api.log(f'sor {who}: süre doldu'); return done(durum='hata', hata='Claude süre sınırında yanıt vermedi.')
        with JOBS_LOCK: stopped = (JOBS.get(jid) or {}).get('dur')
        if stopped: return done(durum='durduruldu')
        res, turns = unwrap(out)
        kod = bool(turns and turns > 1)
        api.log(f'sor {who}: {n} harf, {time.time() - t0:.1f}s, {turns} tur, çıkış {p.returncode}' + (' (veritabanı açık)' if vt else ''))
        try: a = answer(api, res, (res if n_img else out or '') + '\n' + (err or ''), ad, p.returncode)
        except api.Bad as e: return done(durum='hata', hata=str(e))
        done(durum='bitti', yanit=a['yanit'], git=a['git'], kaynaklar=a['kaynaklar'] if kod else [], kod=kod)
    except Exception as e:
        api.log(f'sor {jid}: {type(e).__name__}: {e}'); done(durum='hata', hata='Claude çalıştırılamadı.')
    finally:
        RUNS.release()
        if vt:
            try: vt.close()
            except Exception: pass
        if cfg:
            try: os.remove(cfg)
            except OSError: pass
