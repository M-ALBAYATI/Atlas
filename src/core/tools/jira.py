"""Pull every Jira item of a release scope into domains/medical/shared/jira/data/jira_items.js (for the "Jira maddeleri" area).

python -I codemap.py jira "Aralık 2026" [takımlar, varsayılan CM,MM]
python -I codemap.py jira --attachments   (only refresh the read copies of the item PDFs: Ozet / Test)
Reads JIRA_USER / JIRA_TOKEN from the environment (read-only REST search on example). Page by page: after every page the new items
are appended to domains/medical/shared/jira/data/jira_items.js, so a stop half way keeps what came. Items already in the file keep everything written in them
(hand-made maps stay); only their Jira fields (JIRA_OWN: status, people, scope) take what Jira says now (refresh_items). Main project from Application Modules ("MM / ..." -> mm, "CM / Admin" -> ad, "CM / E-Nabız" -> en, other CM -> cm).
Tester = whoever moved the item out of UAT (changelog), assignee = who has it now, bu = Business Unit (whom the item is for), desc / cmt = Jira description and comments as plain text, att = Jira attachments, PDFs only [file name, id] (only the link is kept, the file stays in Jira; images, videos and other files are not kept so the data stays small), log = work log per person.
Jira serves attachments only as downloads, so after a pull the item PDFs ("<KEY> Ozet.pdf" summary, "<KEY> Test.pdf" /cm-test report) are copied next to the map (attachments/<id>.pdf)
for reading in the browser; Jira stays the source, copies whose attachment is gone are removed.
"""
import ast, base64, datetime, json, os, re, sys, urllib.parse, urllib.request

SITE = 'https://example.atlassian.net'
from core.config import ATTACH_DIR as EK, web_file

DATA = web_file('jira', 'data', 'jira_items.js')
F = ['summary', 'status', 'customfield_10467', 'customfield_12330', 'customfield_12363', 'customfield_10460', 'customfield_10454', 'worklog', 'assignee', 'attachment', 'description', 'comment', 'customfield_10468']


def get(url):
    tok = base64.b64encode(f"{os.environ['JIRA_USER']}:{os.environ['JIRA_TOKEN']}".encode()).decode()
    req = urllib.request.Request(url, headers={'Authorization': 'Basic ' + tok, 'Accept': 'application/json'})
    with urllib.request.urlopen(req, timeout=60) as r: return json.load(r)


def adf(n, d=0):
    # Jira's rich text (ADF) as plain text the page draws again (jira.js jrRich): paragraphs on their own lines, "• " bullets and "1. "
    # numbers (two spaces per nesting level), "## " headings, links as [text](address), mentions by name. Bold is not kept: "**Şifre**:"
    # would hide "Şifre:" from the mask
    if isinstance(n, list): return ''.join(adf(x, d) for x in n)
    if not isinstance(n, dict): return ''
    t = n.get('type')
    if t == 'text':
        s = n.get('text', '')
        h = next((m.get('attrs', {}).get('href') for m in n.get('marks') or [] if m.get('type') == 'link'), None)
        return f'[{s}]({h})' if h and h != s and re.match(r'https?://\S+$', h) else s
    if t == 'hardBreak': return '\n'
    if t == 'mention': return '@[' + str((n.get('attrs') or {}).get('text', '')).lstrip('@') + ']'      # the page draws it as a name badge
    if t == 'emoji': return (n.get('attrs') or {}).get('text', '')
    if t in ('inlineCard', 'blockCard'): return (n.get('attrs') or {}).get('url', '') + ('\n' if t == 'blockCard' else '')
    if t in ('mediaSingle', 'mediaGroup', 'media'): return ''
    if t in ('bulletList', 'orderedList'):
        out, start = '', int((n.get('attrs') or {}).get('order') or 1)
        for i, li in enumerate(n.get('content') or []):
            lines = [l for l in adf((li or {}).get('content', []), d + 1).split('\n') if l.strip()]
            if not lines: continue
            out += '  ' * d + ('• ' if t == 'bulletList' else f'{start + i}. ') + lines[0].strip() + '\n' + ''.join(l + '\n' for l in lines[1:])
        return out
    s = adf(n.get('content', []), d)
    if t == 'listItem': return '• ' + s.strip() + '\n'
    if t == 'heading': return '## ' + s.strip() + '\n'
    if t in ('paragraph', 'codeBlock', 'blockquote', 'rule'): return s.strip() + '\n'
    return s


# secrets and personal data analysts paste into items (test accounts, Basic Auth, tokens, TC kimlik no, patient names / numbers): the value is kept out of the map
KEY = r'[\w-]*(?:password|passwd|pwd|parola|şifre|sifre|secret|token|api[ _-]?key)\w*'
SECRET_RE = re.compile(r"""(?i)(["']?""" + KEY + r"""["']?\s*[:=]\s*["']?)([^\s;,"'<>]+)""")
LOOSE_RE = re.compile(r'(?i)\b((?:password|parola|şifre|sifre)\w*\s+)(?=\S*\d)(?=\S*[^\W\d])([^\s;,"\'<>]{6,})')  # "parola Abc123": no separator, letters + digits
AUTH_RE = re.compile(r'(?i)\b(Basic|Bearer)\s+(?=[A-Za-z0-9+/=._-]*[0-9=])[A-Za-z0-9+/=._-]{12,}')
NAME_RE = re.compile(r"""(?i)(["']?(?:hasta[ _]?ad[iı]?|hasta[ _]?soyad[iı]?|hasta[ _]?ad[ _]?soyad[iı]?|ad[iı]?[ _]?soyad[iı]?|patient[ _]?name)["']?\s*[:=]\s*["']?)([^"'<>\n,;]+)""")
XNAME_RE = re.compile(r'(?i)(<(hasta\w*ad\w*|ad\w*soyad\w*)>)([^<]+)(</\2>)')
TCKN_RE = re.compile(r'(?<!\d)[1-9]\d{10}(?!\d)')
# patient identifiers: "hasta no: 12345", "hastano=12345", "pat_id=...", "protokol no 123", "acc_no=VNA...", "12345678 no'lu hasta"
PNO_RE = re.compile(r"""(?i)((?:\b|(?<=_))(?:hasta[ _]?(?:no|numaras[ıi]|id)|hastano|pat(?:ient)?_?id|protokol[ _]?no|protocol[ _]?no|acc(?:ession)?_?no|gelis[ _]?no|geliş[ _]?no)\b[\s:='"#.-]{0,4})([A-Za-z]{0,3}\d{4,})""")
NOLU_RE = re.compile(r"(?<![\w*])\d{5,12}(?=\s*(?:no|nolu|no'lu|no’lu|numaralı)\s+hasta)", re.I)


def _tckn(m):
    d = [int(c) for c in m.group(0)]
    ok = (sum(d[0:9:2]) * 7 - sum(d[1:8:2])) % 10 == d[9] and sum(d[:10]) % 10 == d[10]
    return '***********' if ok else m.group(0)


def mask(s):
    s = SECRET_RE.sub(r'\1***', s); s = re.sub(r'(\*\*\*\s*/\s*)[^\s;,"\'<>]+', r'\1***', s)  # "kullanıcı/şifre: u / p"
    s = LOOSE_RE.sub(r'\1***', s); s = AUTH_RE.sub(r'\1 ***', s)
    s = NAME_RE.sub(r'\1***', s); s = XNAME_RE.sub(r'\1***\4', s)
    s = PNO_RE.sub(lambda m: m.group(1) + '*' * len(m.group(2)), s); s = NOLU_RE.sub(lambda m: '*' * len(m.group(0)), s)
    return TCKN_RE.sub(_tckn, s)


def cmt_time(s):
    """a comment's time of day in Turkey (HH:MM) from Jira's created (2026-11-11T14:05:33.000+0300); '' when it cannot be read"""
    import datetime
    try: return datetime.datetime.strptime(s, '%Y-%m-%dT%H:%M:%S.%f%z').astimezone(datetime.timezone(datetime.timedelta(hours=3))).strftime('%H:%M')
    except (TypeError, ValueError): return ''


def txt(n): return mask(re.sub(r'\n{2,}', '\n', adf(n)).strip())


def app_of(mod, team=''):
    # Development Team decides MM; inside the CM team the module tells CM Admin / E-Nabız / CM
    if (team or '').upper() == 'MM': return 'mm'
    m = (mod or '').lower()
    if m.startswith('mm'): return 'mm'
    if 'admin' in m: return 'ad'
    if 'e-nabız' in m or 'enabiz' in m: return 'en'
    return 'cm'


def tester(key):
    """Who moved the item out of UAT: '' when nobody did, None when Jira did not answer (the caller keeps what it has; 23.11.2026)"""
    try:
        h = get(f'{SITE}/rest/api/3/issue/{key}/changelog?maxResults=100')
        for v in h.get('values', []):
            for it in v.get('items', []):
                if it.get('field') == 'status' and (it.get('fromString') or '').upper() == 'UAT':
                    return v['author']['displayName']
    except Exception: return None
    return ''


FWD = ('TEST', 'UAT', 'PRELIVE', 'DONE')     # development finished
CRUT = ('CODE REVIEW', 'UNIT TEST')     # one column on Pano (jira_pano.js JP_JOIN)


def was_test(key):
    """True when the item reached Test (or later) once, e.g. now Fail Test / In Progress after a failed test: its development counts as done.
    None when Jira did not answer (the caller keeps what it has; 23.11.2026)."""
    try:
        h = get(f'{SITE}/rest/api/3/issue/{key}/changelog?maxResults=100')
        return any(it.get('field') == 'status' and (it.get('toString') or '').upper() in FWD for v in h.get('values', []) for it in v.get('items', []))
    except Exception: return None


def mark_was_test(scope):
    """python -I codemap.py jira --was-test "Aralık 2026": wt:1 on the items of the scope that are back before Test but reached Test once"""
    s = open(DATA, encoding='utf-8').read()
    sc = json.dumps(scope, ensure_ascii=False)
    blocks = re.split(r'\n(?=\{app:)', s)
    n = 0
    for i, b in enumerate(blocks):
        if not b.startswith('{app:') or (f'publish:{sc}' not in b and f"publish:'{scope}'" not in b): continue
        # the fields are read like refresh_items reads them: a wt written anywhere in the item (also ',wt:1}' at its end, or wt:0) is
        # found and changed in place; a second wt is never added (the last one would win in JS; 23.11.2026)
        fs, end = item_fields(b)
        if end < 0 or 'key' not in fs or 'status' not in fs: continue
        val = lambda f: ast.literal_eval(b[fs[f][0]:fs[f][1]].strip())
        try: key, st, cur = val('key'), val('status'), val('wt') if 'wt' in fs else 0
        except (ValueError, SyntaxError): continue
        if cur == 1 or str(st).upper() in FWD or st in ('Declined', 'Planning', 'In Analysis', 'Fail Analysis', 'Waiting for Development'): continue
        if was_test(key):
            f = 'wt' if 'wt' in fs else 'status'
            a, z = fs[f]; raw = b[a:z]; a += len(raw) - len(raw.lstrip()); z -= len(raw) - len(raw.rstrip())
            blocks[i] = b[:a] + '1' + b[z:] if f == 'wt' else b[:z] + ',wt:1' + b[z:]
            n += 1; print(key, st, '-> daha önce Test\'e gitmiş', flush=True)
    open(DATA, 'w', encoding='utf-8', newline='\n').write('\n'.join(blocks))
    print(f'{n} madde işaretlendi')


TIMES = web_file('jira', 'data', 'jira_times.js')


def times(scope=''):
    """python -I codemap.py jira --times ["Ekim 2026" | ""]: per item priority, created, since when in the current status, first day in Test or later
    (read-only Jira search with changelog) -> jira_times.js, JIRA_T = {"DEMO-8941": {p: priority, c: created, s: status since, t: first Test day, a: [[file, id, bytes]], it: issue type, ep: parent summary, r: who opened it (reporter), h: who held it (assignee history, names)}}"""
    s = open(DATA, encoding='utf-8').read()
    sc = json.dumps(scope, ensure_ascii=False)
    keys = [re.search(r'''key:["'](DEMO-\d+)''', b).group(1) for b in re.split(r'\n(?=\{app:)', s)
            if b.startswith('{app:') and (not scope or f'publish:{sc}' in b or f"publish:'{scope}'" in b)]
    T = {}
    if os.path.exists(TIMES):
        m = re.search(r'JIRA_T=(\{.*\});$', open(TIMES, encoding='utf-8').read(), re.M)
        if m: T = json.loads(m.group(1))
    for i in range(0, len(keys), 50):
        part = keys[i:i + 50]
        r = get(f'{SITE}/rest/api/3/search/jql?' + urllib.parse.urlencode({'jql': f'key in ({",".join(part)})', 'maxResults': 50, 'fields': 'priority,created,status,attachment,issuetype,parent,reporter', 'expand': 'changelog'}))
        for it in r.get('issues', []):
            hist(it)
            f, ch = it['fields'], [(h['created'][:10], x.get('toString') or '') for h in sorted((it.get('changelog') or {}).get('histories', []), key=lambda h: h['created'])
                                   for x in h.get('items', []) if x.get('field') == 'status']
            pv = scope_moves(it)
            fw = [d for d, to in ch if to.upper() in FWD]
            # Code Review + Unit Test are one column on Pano: the day the item entered that pair (the start of its last run there)
            cr = ''
            if ch and ch[-1][1].upper() in CRUT:
                for d, to in reversed(ch):
                    if to.upper() not in CRUT: break
                    cr = d
            # everyone who held the item (assignee history; names only, in the order they first got it)
            hs, at = [], ''
            for h in sorted((it.get('changelog') or {}).get('histories', []), key=lambda h: h['created']):
                for x in h.get('items', []):
                    if x.get('field') == 'assignee':
                        for n in (x.get('fromString'), x.get('toString')):
                            if n and n not in hs: hs.append(n)
                        at = h['created'][:16].replace('T', ' ')
            T[it['key']] = {'p': (f.get('priority') or {}).get('name', ''), 'c': f['created'][:10], 's': ch[-1][0] if ch else f['created'][:10], 't': fw[0] if fw else '',
                           'a': [[a['filename'], a['id'], a.get('size', 0)] for a in f.get('attachment') or []],
                           'it': (f.get('issuetype') or {}).get('name', ''), 'ep': ((f.get('parent') or {}).get('fields') or {}).get('summary', ''),
                           'r': (f.get('reporter') or {}).get('displayName', ''), **({'h': hs} if hs else {}), **({'at': at} if at else {}), **({'cr': cr} if cr else {}), **({'v': pv} if pv else {})}
        print(f'{min(i + 50, len(keys))}/{len(keys)}', flush=True)
    X = moved_out()
    open(TIMES, 'w', encoding='utf-8', newline='\n').write(
        '// Jira item dates (core/tools/jira.py --times): p priority, c created, s since when in the current status, t first day in Test or later ("" = never), cr since when in Code Review / Unit Test (only items there now), a attachments [file, id, bytes], it issue type, ep parent (epic) summary, r who opened it (reporter), h who held it (assignee history), at when the current assignee got it (Jira time, "YYYY-MM-DD HH:MM"; only items whose assignee changed), v scope history [[day, from, to]] (Jira "Publish", only moved items)\n'
        'const JIRA_T=' + json.dumps(dict(sorted(T.items())), ensure_ascii=False, separators=(',', ':')) + ';\n'
        '// the day the scope history was read, and the items moved out of the current scope into a scope Atlas does not hold: {key: {c created, p scope now, v history}}\n'
        f'const JIRA_TV={json.dumps(datetime.date.today().isoformat())};\n'
        'const JIRA_TX=' + json.dumps(dict(sorted(X.items())), ensure_ascii=False, separators=(',', ':')) + ';\n')
    print(f'{len(T)} madde, kapsamdan çıkan {len(X)} madde: {TIMES}')


SCOPE_F = 'customfield_10454'     # Jira "Publish" (Planned Publish Date): the scope


def hist(it):
    """the item's whole changelog: a search answers with the last histories only when there are more (total > maxResults)"""
    c = it.get('changelog') or {}
    H = c.get('histories') or []
    if c.get('total', 0) > len(H):
        H, at = [], 0
        while True:
            p = get(f'{SITE}/rest/api/3/issue/{it["key"]}/changelog?' + urllib.parse.urlencode({'startAt': at, 'maxResults': 100}))
            H += p.get('values', [])
            at += len(p.get('values', []))
            if p.get('isLast', True) or not p.get('values'): break
        it['changelog'] = {'histories': H, 'total': len(H)}


def scope_moves(it):
    """[[day, from, to]]: the item's scope changes, oldest first ('' = no scope); the scope given on the day the item was opened is left out
    (the page reads it from the created day and the first change), which keeps the file small"""
    v = [[h['created'][:10], x.get('fromString') or '', x.get('toString') or '']
         for h in sorted((it.get('changelog') or {}).get('histories', []), key=lambda h: h['created'])
         for x in h.get('items', []) if x.get('fieldId') == SCOPE_F]
    return slim_moves(v, (it.get('fields') or {}).get('created', '')[:10])


def slim_moves(v, created):
    return v[1:] if v and not v[0][1] and v[0][0] == created else v


def moved_out(teams='CM,MM'):
    """{key: {c, p, v}}: items that left the current scope (JIRA.scope) for a scope Atlas does not hold (a later one): one search of the items
    of other scopes changed since the scope's analysis began, keeping those whose history leaves the current scope. Read only."""
    m = re.search(r"""JIRA=\{scope:(["'])(.*?)\1""", open(DATA, encoding='utf-8').read())
    if not m: return {}
    scope, held, start = m.group(2), [], None
    try:
        P = open(web_file('jira', 'jira_pubdata.js'), encoding='utf-8').read()
        for o in re.finditer(r"""\{sc:(["'])(.*?)\1([^{}]*)\}""", P):
            held.append(o.group(2))
            if o.group(2) == scope:
                d = re.findall(r"\d{4}-\d{2}-\d{2}", o.group(3))
                start = min(d) if d else None
    except OSError: pass
    if scope not in held: held.append(scope)
    jql = (f'project = DEMO AND cf[10454] is not EMPTY AND cf[10454] not in ({",".join(json.dumps(s, ensure_ascii=False) for s in held)})'
           + (f' AND updated >= "{start}"' if start else ' AND updated >= -120d')
           + (' AND cf[10467] in (' + ','.join(f'"{t}"' for t in teams.split(',')) + ')' if teams else ''))
    X, token = {}, None
    while True:
        q = {'jql': jql, 'maxResults': 50, 'fields': f'created,{SCOPE_F}', 'expand': 'changelog'}
        if token: q['nextPageToken'] = token
        r = get(f'{SITE}/rest/api/3/search/jql?' + urllib.parse.urlencode(q))
        for it in r.get('issues', []):
            hist(it)
            v = scope_moves(it)
            if any(a == scope for _, a, _ in v):
                X[it['key']] = {'c': it['fields']['created'][:10], 'p': (it['fields'].get(SCOPE_F) or {}).get('value', ''), 'v': v}
        token = r.get('nextPageToken')
        if r.get('isLast', True) or not token: break
    return X


def attachments():
    want = {i for f, i in re.findall(r'\[["\'](DEMO-\d+ (?:Ozet|Test)\.pdf)["\'],\s*["\'](\d+)["\']\]', open(DATA, encoding='utf-8').read(), re.I)}
    os.makedirs(EK, exist_ok=True)
    for n in os.listdir(EK):
        if n[:-4] not in want: os.remove(os.path.join(EK, n))
    tok = base64.b64encode(f"{os.environ['JIRA_USER']}:{os.environ['JIRA_TOKEN']}".encode()).decode()
    for i in want - {n[:-4] for n in os.listdir(EK)}:
        req = urllib.request.Request(f'{SITE}/rest/api/3/attachment/content/{i}', headers={'Authorization': 'Basic ' + tok})
        with urllib.request.urlopen(req, timeout=60) as r: open(os.path.join(EK, i + '.pdf'), 'wb').write(r.read())
    print(f'attachments: {len(want)} madde PDF\'i (özet / test) okunur kopyada', flush=True)


# the fields of an item that Jira owns: an item already in the file (a hand-written map) gets them from Jira on every pull, the rest stays as written
JIRA_OWN = ('status', 'wt', 'publish', 'dev', 'analyst', 'test', 'assignee')
FIELD = re.compile(r'\s*([A-Za-z_]\w*):')


def item_fields(b):
    """({name: (start, end)}, index of the closing brace): the spans of the values of an item's own fields in one block of jira_items.js.
    Text in quotes (also `template` text) and nested values are stepped over, so a 'status:' written inside a note or a hand-written map is
    never taken for the field. Text between the fields that is not a field (a comment) gives -1: such an item is not refreshed."""
    out, q, depth, cur, i = {}, '', 0, None, 0
    while i < len(b):
        c = b[i]
        if q:
            if c == '\\': i += 1
            elif c == q: q = ''
        elif c in '"\'`': q = c
        else:
            if c in '{[': depth += 1
            elif c in '}]': depth -= 1
            if (depth == 1 and c in '{,') or (depth == 0 and c in '}]'):
                if cur: out[cur[0]] = (cur[1], i)
                cur = None
                if depth == 0: return out, i
                m = FIELD.match(b, i + 1)
                if m: cur = (m.group(1), m.end()); i = m.end(); continue
                if not re.match(r'\s*\}', b[i + 1:i + 200]): return out, -1     # neither a field nor the end ('…,}'): a comment, unknown text
        i += 1
    return out, -1


def refresh_items(s, upd):
    """(new text, number of items changed): the items of upd = {key: {field: value}} already in the text (jira_items.js) take the new values of
    those fields; every other field and all the text around stays as it is. A field the item lacks is added before its closing brace when it
    has a value; a value equal to the written one is left untouched (no change for quotes alone). The changed item is read again before it is
    kept: if its fields cannot be read back with the new values (text this reader does not know), the item stays as it was."""
    blocks, n = re.split(r'\n(?=\{app:)', s), 0
    for j, b in enumerate(blocks):
        if not b.startswith('{app:'): continue
        fs, end = item_fields(b)
        if 'key' not in fs or end < 0: continue
        try: key = ast.literal_eval(b[fs['key'][0]:fs['key'][1]].strip())
        except (ValueError, SyntaxError): continue
        if key not in upd: continue
        edits, adds, want = [], [], {}
        for f, v in upd[key].items():
            text = json.dumps(v, ensure_ascii=False)
            if f in fs:
                a, z = fs[f]
                raw = b[a:z]
                try: same = ast.literal_eval(raw.strip()) == v
                except (ValueError, SyntaxError): same = False
                if not same:                                   # the spaces and line breaks around the value stay
                    edits.append((a + len(raw) - len(raw.lstrip()), z - len(raw) + len(raw.rstrip()), text)); want[f] = v
            elif v: adds.append(f'{f}:{text}'); want[f] = v
        if adds:                                               # a hand-written item may end with a comma: '…scripts:[],}'
            edits.append((end, end, ('' if b[:end].rstrip().endswith(',') else ',') + ','.join(adds)))
        if not edits: continue
        nb = b
        for a, z, text in sorted(edits, reverse=True): nb = nb[:a] + text + nb[z:]
        nfs, nend = item_fields(nb)
        try: ok = nend >= 0 and set(nfs) == set(fs) | set(want) and ast.literal_eval(nb[nfs['key'][0]:nfs['key'][1]].strip()) == key \
            and all(ast.literal_eval(nb[nfs[f][0]:nfs[f][1]].strip()) == v for f, v in want.items())
        except (ValueError, SyntaxError): ok = False
        if not ok:
            print(f'{key}: madde metni okunamadı, Jira alanları yenilenmedi (olduğu gibi kaldı)', flush=True)
            continue
        blocks[j] = nb; n += 1
    return '\n'.join(blocks), n


def pull(scope, teams='CM,MM'):
    # who are we? Jira answers searches of an unknown user with an empty list, so say it plainly
    if not os.environ.get('JIRA_USER') or not os.environ.get('JIRA_TOKEN'):
        sys.exit('JIRA_USER ya da JIRA_TOKEN bu terminalde tanımlı değil: setx sonrası YENİ bir terminal aç.')
    try: print('Jira kullanıcısı:', get(f'{SITE}/rest/api/3/myself').get('displayName'), flush=True)
    except Exception as e: sys.exit(f'Jira girişi olmadı ({e}). JIRA_USER e-postası ya da JIRA_TOKEN yanlış.')
    s = open(DATA, encoding='utf-8').read()
    PH = 'Haritası henüz çıkarılmadı'
    sc = json.dumps(scope, ensure_ascii=False)
    s = '\n'.join(l for l in s.split('\n') if not (l.startswith('{app:') and PH in l and f'publish:{sc}' in l))
    s = re.sub(r',\s*\n\]\};', '\n]};', s)
    have = set(re.findall(r"key:'?\"?(DEMO-\d+)", s))
    # only our team (Jira "Development Team", cf[10467]); a second argument picks another team, "" = every team
    teams = [t for t in teams.split(',') if t]
    jql = f'project = DEMO AND cf[10454] = "{scope}"' + (' AND cf[10467] in (' + ','.join(f'"{t}"' for t in teams) + ')' if teams else '') + ' ORDER BY updated DESC'
    token, total, upd = None, 0, {}
    while True:
        q = {'jql': jql, 'maxResults': 50, 'fields': ','.join(F)}
        if token: q['nextPageToken'] = token
        r = get(f'{SITE}/rest/api/3/search/jql?' + urllib.parse.urlencode(q))
        out = []
        for i in r.get('issues', []):
            k = i['key']
            f = i['fields']
            name = lambda v: [x['displayName'] for x in (v or [])]
            st = f['status']['name']
            t = tester(k) if st.upper() in ('PRELIVE', 'DONE') else ''
            wt = st in ('In Progress', 'Code Review', 'Unit Test', 'Fail Test') and was_test(k)
            if k in have:     # already in the file (a hand-written map): only its Jira fields are refreshed, after the pages (refresh_items)
                upd[k] = {'status': st, 'wt': 1 if wt else 0, 'publish': scope, 'dev': name(f.get('customfield_12330')), 'analyst': name(f.get('customfield_12363')),
                          'test': t or 'Henüz test edilmedi', 'assignee': (f.get('assignee') or {}).get('displayName', '')}
                for p in ('dev', 'analyst'):     # an empty Developers / Analyst field in Jira does not erase the names written by hand
                    if not upd[k][p]: del upd[k][p]
                if t is None: del upd[k]['test']     # Jira did not answer the history question: the tester and the mark stay as they are
                if wt is None: del upd[k]['wt']
                continue
            mod = (f.get('customfield_10460') or {}).get('value', '')
            logs = {}
            for w in (f.get('worklog') or {}).get('worklogs', []):
                n = w['author']['displayName']; logs[n] = logs.get(n, 0) + w['timeSpentSeconds'] // 60
            out.append('{' + ','.join(f'{a}:{json.dumps(b, ensure_ascii=False)}' for a, b in (
                ('app', app_of(mod, (f.get('customfield_10467') or {}).get('value', ''))), ('key', k), ('title', re.sub(r'^(OK-|\+ |cb - )', '', f['summary'].strip())), ('status', st),
                *((('wt', 1),) if wt else ()), ('module', mod), ('bu', (f.get('customfield_10468') or {}).get('value', '')),
                ('publish', scope), ('dev', name(f.get('customfield_12330'))), ('analyst', name(f.get('customfield_12363'))),
                ('test', t or 'Henüz test edilmedi'), ('assignee', (f.get('assignee') or {}).get('displayName', '')), ('att', [[a['filename'], a['id']] for a in f.get('attachment') or [] if a['filename'].lower().endswith('.pdf')]),
                ('desc', txt(f.get('description'))), ('cmt', [[c['author']['displayName'], '.'.join(reversed(c['created'][:10].split('-'))), txt(c.get('body')), cmt_time(c['created'])] for c in (f.get('comment') or {}).get('comments', [])]), ('log', [[n, m] for n, m in logs.items()]),
                ('note', 'Haritası henüz çıkarılmadı: yalnız Jira bilgisi (başlık, kişiler, aşama, süre).'),
                ('commits', []), ('screens', []), ('code', []), ('procs', []), ('tables', []), ('scripts', []))) + '}')
            have.add(k)
        if out:
            s = s.rstrip()
            assert s.endswith(']};')
            s = s[:-3].rstrip() + ',\n' + ',\n'.join(out) + '\n]};\n'
            open(DATA, 'w', encoding='utf-8', newline='\n').write(s)
        total += len(out)
        print(f'page: {len(r.get("issues", []))} read, {len(out)} new, total new {total}', flush=True)
        token = r.get('nextPageToken')
        if r.get('isLast', True) or not token: break
    if upd:
        cur = open(DATA, encoding='utf-8').read()
        new, n = refresh_items(cur, upd)
        if n: open(DATA, 'w', encoding='utf-8', newline='\n').write(new)
        print(f'{n} / {len(upd)} madde yenilendi (dosyada olan maddelerin yalnız Jira alanları)', flush=True)
    attachments()


def main(argv):
    if argv[:1] == ['--attachments']: attachments()
    elif argv[:1] == ['--was-test']: mark_was_test(argv[1] if len(argv) > 1 else 'Aralık 2026')
    elif argv[:1] == ['--times']: times(argv[1] if len(argv) > 1 else '')
    else: pull(argv[0] if argv else 'Aralık 2026', *argv[1:2]); times(argv[0] if argv else 'Aralık 2026')
