"""Ekran ⇄ Tablo for every project: screen -> request (A) -> layer columns -> terminal (a proc, or a Repository / DAL method that touches
tables itself) -> tables. One data shape for CM, MM, E-Nabız and CM Admin; the page (web/core/flowview.js) draws them all the same way.

A project only says which node kinds make its layers (FLOW_APPS): Razor projects (CM, MM) call MVC actions from views / JS, Angular
projects (E-Nabız, CM Admin) call API actions from components through an Angular service."""
import json, os, re
from collections import defaultdict, deque

from core.config import REPOS, REPOS_ROOT
from core.text import read_text


LAYER = {'web': 0, 'api': 1, 'util': 2, 'dal': 3, 'proc': 4}


def layer_chains(kind, down, ptab, pi, aid, layer=None):
    # the "Ekran → Tablo" flow, one column per layer: for each request (same order as A) the links between the layered nodes it walks
    # through (CM: MVC action -> WebAPI -> Utility -> DAL -> proc). Shared C# helpers, calls inside a layer (util->util, api->api) are
    # passed through: the link goes from the last box shown. A terminal (a node with tables: a proc, or an EF Repository / DAL method)
    # hangs from the last layer box above it, and so do the procs it calls. A chain that skips a layer keeps that column empty. Only
    # links on a path to a terminal with tables are kept.
    # refs: -1 = the request itself, -(p+2) = terminal p of P, i >= 0 = node i of n/k (k: the node's layer)
    layer = layer or {k: v for k, v in LAYER.items() if k != 'proc'}
    nodes, ni, out = [], {}, []
    def ref(x, a):
        if x == a: return -1
        if x in pi: return -(pi[x] + 2)
        if x not in ni: ni[x] = len(nodes); nodes.append(x)
        return ni[x]
    for a in aid:
        seen, q, ed = {(a, a)}, deque([(a, a)]), set()
        while q:
            x, anc = q.popleft()
            for d in down[x]:
                k = kind[d][0]
                if k == 'table': continue
                nanc = anc
                if ptab.get(d) and d in pi: ed.add((anc, d))
                elif k != 'proc' and k in layer and layer[k] > layer.get(kind[anc][0], -1):
                    ed.add((anc, d)); nanc = d
                if (d, nanc) not in seen: seen.add((d, nanc)); q.append((d, nanc))
        keep = {d for _, d in ed if d in pi}
        while True:        # keep only links that lead to a kept terminal
            more = {s for s, d in ed if d in keep and s not in keep}
            if not more: break
            keep |= more
        out.append([v for s, d in sorted(ed) if d in keep for v in (ref(s, a), ref(d, a))])
    return {'n': [kind[x][1] for x in nodes], 'k': [layer.get(kind[x][0], 0) for x in nodes], 'e': out}


SHARED_FILE = 20      # a JS / partial used by this many views or more is common plumbing (layout, e-imza, form parts), not a screen's own
VERB_ATTR = re.compile(r'\[\s*(?:Http(Get|Post|Delete|Put)\b|AcceptVerbs\s*\(\s*HttpVerbs\.(Get|Post|Delete|Put))', re.I)
CALL_VERB = re.compile(r'''\b(?:type|method)\s*:\s*['"](POST|DELETE|PUT|GET)['"]|\$\.(post|get|getJSON)\s*\(''', re.I)
NG_VERB = re.compile(r'''\.\s*(get|post|put|delete|patch)\s*(?:<[^>()]*>)?\s*\(''', re.I)
EVT_OPEN = re.compile(r'''\.(?:on|bind|live|delegate|one)\s*\(\s*['"][^'"]*(?:click|change|submit|key|blur|select|input|drop|hidden|shown)|'''
                      r'''\.(?:click|change|submit|dblclick|keyup|keydown|blur|select)\s*\(\s*function|\bfunction\s+[A-Za-z_$][\w$]*\s*\(|'''
                      r'''[A-Za-z_$][\w$]*\s*[:=]\s*(?:async\s+)?function\b|[A-Za-z_$][\w$]*\s*=\s*\([^()]*\)\s*=>''')
READY_OPEN = re.compile(r'''\$\(\s*document\s*\)\s*\.\s*ready\s*\(|\$\(\s*(?:function|\(\s*\)\s*=>)|window\.onload|DOMContentLoaded|\$\(\s*window\s*\)\s*\.\s*(?:on\s*\(\s*['"]load|load\s*\()''')
HANDLER = re.compile(r'''\$\(\s*['"]([#.][\w-]+)[^'"]*['"]\s*\)\s*\.\s*(?:on|bind|live|one)\s*\(\s*['"](\w+)|'''
                     r'''\$\(\s*['"]([#.][\w-]+)[^'"]*['"]\s*\)\s*\.\s*(click|change|submit|dblclick|keyup|keydown|blur|select)\s*\(|'''
                     r'''\.(?:on|delegate)\s*\(\s*['"](\w+)[^'"]*['"]\s*,\s*['"]([#.][\w-]+)|'''
                     r'''\bfunction\s+([A-Za-z_$][\w$]*)\s*\(|([A-Za-z_$][\w$]*)\s*[:=]\s*(?:async\s+)?function\b|([A-Za-z_$][\w$]*)\s*=\s*\([^()]*\)\s*=>''')
EVT_TR = {'click': 'tıklanınca', 'dblclick': 'çift tıklanınca', 'change': 'değişince', 'submit': 'gönderilince', 'keyup': 'yazılınca',
          'keydown': 'yazılınca', 'blur': 'alandan çıkınca', 'select': 'seçilince', 'shown': 'popup açılınca', 'show': 'popup açılınca',
          'hidden': 'popup kapanınca', 'input': 'yazılınca', 'ngModelChange': 'değişince', 'selectionChange': 'seçilince',
          'onChange': 'değişince', 'valueChange': 'değişince', 'keyup.enter': 'Enter\'a basılınca', 'ngSubmit': 'gönderilince'}
CALLBACKS = {'success', 'error', 'complete', 'beforeSend', 'done', 'fail', 'always', 'then', 'callback', 'cb', 'onSuccess', 'onError', 'onComplete'}
RES_TXT = re.compile(r'@?(?:Html\.Raw\(\s*)?(?:@?\w+\.)*Resources\.(\w+)(?:\s*\))?')
ATTR_TXT = re.compile(r'''\b(?:title|data-original-title|aria-label|value|placeholder|data-title|matTooltip|nzTooltipTitle|label)\s*=\s*["']([^"']{2,60})["']''', re.I)
# Angular component methods that run as the screen opens
NG_OPEN = {'constructor', 'ngOnInit', 'ngAfterViewInit', 'ngOnChanges', 'ngAfterContentInit', 'ngDoCheck'}
NG_METHOD = re.compile(r'^\s*(?:(?:public|private|protected|async|static|override)\s+)*([A-Za-z_$][\w$]*)\s*\([^;]*$')
TS_KEYWORDS = {'if', 'for', 'while', 'switch', 'catch', 'function', 'return', 'subscribe', 'then', 'pipe', 'map', 'filter', 'forEach', 'next', 'error', 'complete', 'setTimeout', 'switchMap', 'mergeMap', 'concatMap', 'exhaustMap', 'tap', 'finalize', 'catchError', 'debounceTime', 'distinctUntilChanged', 'of', 'forkJoin', 'combineLatest', 'takeUntil', 'async', 'await', 'new', 'super', 'else', 'try', 'do', 'debounce', 'throttle', 'find', 'some', 'every', 'reduce', 'sort', 'push', 'emit', 'open', 'afterClosed', 'subscribeOn', 'startWith', 'toPromise', 'lastValueFrom', 'firstValueFrom', 'delay', 'retry', 'share', 'shareReplay', 'pipe'}


class CallSites:
    # reads the code around an edge (file, line) to tell how a screen calls a request: the HTTP verb at the call, whether it runs
    # while the page opens (render, Html.Action, document-ready / top-level script, ngOnInit) or on a user action, and where (button,
    # link, function)
    def __init__(self, db):
        self.cache, self.base = {}, {os.path.basename(r): os.path.dirname(r) for r in REPOS}
        try: self.res = {k.lower(): v for k, v in db.execute('SELECT k, v FROM res')}
        except Exception: self.res = {}
    def lines(self, f):
        if f not in self.cache:
            p = os.path.join(self.base.get(f.split('/')[0], REPOS_ROOT), *f.split('/'))
            try: self.cache[f] = read_text(p).split('\n')
            except OSError: self.cache[f] = []
        return self.cache[f]
    def verb_of_action(self, f, line):
        ls = self.lines(f) if f else []
        for x in reversed(ls[max(0, line - 9):max(0, line - 1)]):
            m = VERB_ATTR.search(x)
            if m: return (m.group(1) or m.group(2)).upper()
            if x.strip().endswith('}') or x.strip().endswith(';'): break       # the previous member ends: no attribute
        return ''
    def ng_verb(self, f, line):
        # an Angular service method's HTTP call: this.http.post<…>(…) on the edge line or just below
        ls = self.lines(f)
        for x in ls[max(0, line - 1):line + 6]:
            m = NG_VERB.search(x)
            if m: return m.group(1).upper().replace('PATCH', 'PUT')
        return ''
    def call(self, f, line, etype):
        # -> (verb or '', 'load' | 'act', how): how = ('load',) ('embed',) ('evt', event, selector) ('fn', name) ('link', line) ('act',)
        ls = self.lines(f)
        if not ls or line < 1: return '', 'act', ('act',)
        if f.endswith('.ts'): return self.ng_call(ls, line)
        here = ls[line - 1]
        if etype == 'action' and re.search(r'Html\.(?:Render)?Action\s*\(', here): return 'GET', 'load', ('embed',)
        m = None
        for x in ls[max(0, line - 4):line + 10]:
            m = CALL_VERB.search(x)
            if m: break
        verb = ((m.group(1) or m.group(2) or '').upper().replace('GETJSON', 'GET')) if m else ''
        if re.search(r'\bon\w+\s*=|\bhref\s*=|window\.open|location\.href', here, re.I):
            # the element around it: from its opening "<tag" (a few lines up, attributes may span lines) to a few lines down
            up = next((k for k in range(line - 1, max(-1, line - 9), -1) if re.search(r'<(a|button|input|span|i|li|div|img)\b', ls[k], re.I)), line - 1)
            return verb, 'act', ('link', '\n'.join(ls[up:line + 5]))
        # walk back over the code before the call: every still-open "{" is a block the call sits in; its header says what it is
        text = '\n'.join(ls[max(0, line - 300):line - 1]) + '\n' + here
        sc = text.lower().rfind('<script')
        if sc >= 0: text = text[sc:]                                      # only this <script> block
        depth = 0
        for m in reversed(list(re.finditer(r'[{}]', text))):
            if m.group(0) == '}': depth += 1
            elif depth: depth -= 1
            else:
                head = re.split(r'[;{}]', text[max(0, m.start() - 200):m.start()])[-1]     # only the statement opening this block
                if READY_OPEN.search(head) or not EVT_OPEN.search(head): continue
                h = HANDLER.search(head)
                if h and (h.group(1) or h.group(3)): return verb, 'act', ('evt', h.group(2) or h.group(4), h.group(1) or h.group(3))
                if h and h.group(6): return verb, 'act', ('evt', h.group(5), h.group(6))
                fn = h and (h.group(7) or h.group(8) or h.group(9))
                if fn in CALLBACKS: continue                 # success: function () {..}: an ajax callback, the block around it tells where
                if fn: return verb, 'act', ('fn', fn)
                return verb, 'act', ('act',)
        # document-ready or top-level script: runs as the page opens (a POST there still counts as an action on the data)
        return verb, ('act' if verb in ('POST', 'DELETE', 'PUT') else 'load'), ('load',)
    def ng_call(self, ls, line):
        # an Angular component calling a service: the class method around the call (ngOnInit / constructor: the screen opens)
        depth = 0
        for k in range(line - 1, max(-1, line - 400), -1):
            x = ls[k] if k < line - 1 else ls[k][:0]
            depth += x.count('}') - x.count('{')
            if depth < 0:
                for j in range(k, max(-1, k - 4), -1):          # the header may start a line or two above its "{"
                    m = NG_METHOD.match(ls[j])
                    if m and m.group(1) not in TS_KEYWORDS:
                        n = m.group(1)
                        return '', ('load' if n in NG_OPEN else 'act'), (('load',) if n in NG_OPEN else ('ngfn', n))
                depth = 0
        return '', 'act', ('act',)
    def text(self, s):
        s = RES_TXT.sub(lambda m: self.res.get(m.group(1).lower(), m.group(1)), s or '')
        s = re.sub(r'\{\{[^}]*\}\}|\[[\w.]+\]="[^"]*"|<[^>]*>?|@\w+(?:\.\w+)*(?:\([^)]*\))?|&nbsp;|[\r\n\t]+', ' ', s)      # a tag cut at the window end too
        s = re.sub(r'\s+', ' ', s).strip(' :-|')
        if re.search(r'[<>"={}]', s): return ''                                          # still markup / code: not a name
        return s[:34] + '…' if len(s) > 35 else s
    def elem(self, pat, files):
        # the visible name of the element a handler / onclick belongs to: its title / value / aria-label, else its own text
        for f in files:
            if ('j', f) not in self.cache: self.cache[('j', f)] = '\n'.join(self.lines(f))
            src = self.cache[('j', f)]
            for m in re.finditer(pat, src):
                a = ATTR_TXT.search(m.group(0))
                t = self.text(a.group(1)) if a else ''
                if not t: t = self.text(src[m.end():m.end() + 160].split('</')[0])
                if t: return t
        return ''
    def label(self, how, files):
        k = how[0]
        if k == 'load': return 'açılışta'
        if k == 'embed': return 'açılışta (sayfaya gömülü)'
        if k == 'evt':
            ev, sel = EVT_TR.get(how[1].lower(), how[1] + ' olayında'), how[2]
            pat = (r'<\w+\b[^>]*\bid\s*=\s*["\']' + re.escape(sel[1:]) + r'["\'][^>]*>') if sel[0] == '#' else \
                  (r'<\w+\b[^>]*\bclass\s*=\s*["\'][^"\']*\b' + re.escape(sel[1:]) + r'\b[^"\']*["\'][^>]*>')
            t = self.elem(pat, files)
            return f'«{t}» {ev}' if t else f'{sel} {ev}'
        if k == 'fn':
            t = self.elem(r'<\w+\b[^>]*\bon\w+\s*=\s*["\'][^"\']*\b' + re.escape(how[1]) + r'\s*\([^>]*>', files)
            return f'«{t}» düğmesi' if t else f'{how[1]}() çağrılınca'
        if k == 'ngfn':
            # the template element bound to the method: (click)="save()" -> «Kaydet» tıklanınca
            html = [f[:-3] + '.html' for f in files if f.endswith('.ts')]
            pat = r'<\w+\b[^>]*\(([\w.]+)\)\s*=\s*["\'][^"\']*\b' + re.escape(how[1]) + r'\s*\([^>]*>'
            for f in html:
                if ('j', f) not in self.cache: self.cache[('j', f)] = '\n'.join(self.lines(f))
                m = re.search(pat, self.cache[('j', f)])
                if m:
                    t = self.elem(re.escape(m.group(0)), [f])
                    ev = EVT_TR.get(m.group(1), m.group(1) + ' olayında')
                    return f'«{t}» {ev}' if t else f'{how[1]}() {ev}'
            return f'{how[1]}() çağrılınca'
        if k == 'link':
            m, a = re.search(r'<\w+\b[^>]*>', how[1]), ATTR_TXT.search(how[1])
            t = self.text(a.group(1)) if a else (self.text(how[1][m.end():].split('</')[0]) if m else '')
            pop = re.search(r'fancy|popup|modal|window\.open|data-width', how[1], re.I)
            if not t:          # an icon link: name it from its id (btnHemoglobin -> Hemoglobin)
                i = re.search(r'''\bid\s*=\s*["']([\w-]+)["']''', how[1])
                if i: t = re.sub(r'^(btn|lnk|link|ico|icon|a)(?=[A-Z_-])[_-]?', '', i.group(1)) or i.group(1)
                return f'«{t}» ikonu' + (' (popup)' if pop else '') if t else ('popup bağlantısı' if pop else 'bağlantı')
            return f'«{t}» ' + ('popup bağlantısı' if pop else 'bağlantısı')
        return 'ekrandaki bir işlemde'
    @staticmethod
    def where(f, line, how):
        tail = {'evt': lambda: f' {how[2]} {how[1]}', 'fn': lambda: f' {how[1]}()', 'ngfn': lambda: f' {how[1]}()', 'load': lambda: ' açılış', 'embed': lambda: ' Html.Action'}
        return f'{os.path.basename(f)}:{line}' + tail.get(how[0], lambda: '')()


RET_RE = re.compile(r'\breturn\s+([^;]{1,300});', re.S)
TYPE_AT = re.compile(r'\b(?:Get|Post|Put|Delete)\w*\s*<\s*([\w.]+(?:<[\w.]+>)?)\s*>')


def step_name(kind, n):
    k = kind
    if k == 'api': return n.split(':')[-1].replace('Controller.', '.')
    if k == 'util': return re.sub(r'^Utility\.', '', n.split(':')[-1]) + ' (servis)'
    if k == 'dal': return re.sub(r'^DAL\.', '', n.split(':')[-1]) + ' (veri)'
    return n + ' (prosedür)'


def action_steps(db, kind, aid, cs, step_kinds=('api', 'util', 'proc')):
    # what each request does, read from its own code: the calls it makes in line order (with the model type the call returns) and
    # what its last "return" gives back. -> per A index [[step, detail], ...], return text
    ln = {i: (f, l) for i, f, l in db.execute("SELECT id, file, line FROM nodes WHERE kind IN ('web','api')")}
    out_e = defaultdict(list)
    for s, d, t, l in db.execute("SELECT src, dst, type, line FROM edges WHERE type IN ('api','calls','proc')"):
        out_e[s].append((l or 0, d))
    res = []
    for a in aid:
        f, l0 = ln.get(a, ('', 0))
        ls = cs.lines(f) if f else []
        body, end = '', l0
        if ls and l0:                      # the method body: from its first "{" to the matching "}"
            depth, started, buf = 0, False, []
            for k in range(l0 - 1, min(len(ls), l0 + 600)):
                x = ls[k]; buf.append(x)
                for c in x:
                    if c == '{': depth += 1; started = True
                    elif c == '}': depth -= 1
                if started and depth <= 0: end = k + 1; break
            body = '\n'.join(buf)
        steps, seen = [], set()
        for l, d in sorted(out_e[a]):
            k, n = kind[d]
            if k not in step_kinds or n in seen or (end > l0 and not l0 <= l <= end): continue
            seen.add(n)
            tm = TYPE_AT.search(ls[l - 1]) if ls and 0 < l <= len(ls) else None
            steps.append([step_name(k, n), tm.group(1).split('.')[-1] if tm else ''])
        rets = RET_RE.findall(body)
        r = re.sub(r'\s+', ' ', rets[-1]).strip() if rets else ''
        m = re.match(r'(PartialView|View|Json|RedirectToAction|Redirect|File|Content|PartialViewResult|HttpNotFound|new\s+HttpStatusCodeResult|Ok|BadRequest|NotFound|NoContent|CreatedAtAction|StatusCode)\s*\(\s*(?:"([^"]+)")?', r)
        if not r: ret = ''
        elif m and m.group(1) == 'PartialView': ret = f'{m.group(2) or "kendi"} parça görünümünü (HTML) döndürür'
        elif m and m.group(1) == 'View': ret = f'{m.group(2) + " " if m.group(2) else ""}ekranını açar (View)'
        elif m and m.group(1) == 'Json': ret = 'sonucu JSON olarak döndürür'
        elif m and m.group(1) in ('RedirectToAction', 'Redirect'): ret = f'{m.group(2) or "başka sayfa"} sayfasına yönlendirir'
        elif m and m.group(1) == 'File': ret = 'dosya döndürür (indirme / PDF)'
        elif m and m.group(1) == 'Content': ret = 'düz metin döndürür'
        elif m and m.group(1) in ('Ok', 'CreatedAtAction', 'NoContent'): ret = 'sonucu döndürür (başarılı)'
        elif m and m.group(1) in ('BadRequest', 'NotFound', 'StatusCode'): ret = 'hata durumu döndürür'
        elif re.match(r'(?:await\s+)?_?\w+(?:Service|Repository|Manager|Helper)?\.\w+\s*\(', r): ret = 'çağırdığı servisin sonucunu döndürür'
        else: ret = 'döndürür: ' + (r[:70] + '…' if len(r) > 70 else r)
        res.append([steps[:8], ret])
    return res


def load_notes(app, kind, aid):
    # hand-written "Ne yapar" texts (domains/medical/<app>/data/flow_notes.json): 'aksiyon' by request name -> {A index: [...]},
    # 'prosedur' by terminal name (mapped to its P index in the page)
    nf = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), 'domains', 'medical', app, 'data', 'flow_notes.json')
    if not os.path.exists(nf): return {}, {}
    nm, js = {kind[a][1]: i for i, a in enumerate(aid)}, json.load(open(nf, encoding='utf-8'))
    acts = js.get('aksiyon') if isinstance(js.get('aksiyon'), dict) else {k: v for k, v in js.items() if k != '_'}
    return {nm[k]: v for k, v in acts.items() if k in nm}, js.get('prosedur') or {}


VERB_C = {'GET': 'G', 'POST': 'P', 'DELETE': 'D', 'PUT': 'U'}


def razor_screens(db, kind, nav, aid, presets, app='cm', step_kinds=('api', 'util', 'proc')):
    # "Ekran ⇄ Tablo" by screen for a Razor project (CM, MM): screens as the analyst knows them (titles from the UI map) with the files
    # that make them up: the view, its partials and the JS it includes (common files left out). For each screen the MVC actions (index
    # in A) those files call, or that render the view, as [file, action] pairs.
    # row: [titles, view, files, pairs flat (file index in files, A index, bits), places]
    titles = defaultdict(list)
    for name, p in nav['presets'].items():
        if name not in presets: continue
        for n in p['n']:
            t, k, v = n[0], n[1], n[4]
            if v and v.endswith('.cshtml') and k not in ('kok', 'dis', 'bolum') and t not in titles[v]: titles[v].append(t)
    byname = {n: i for i, (k, n) in kind.items() if k == 'view'}
    sub, users, calls, rend = defaultdict(set), defaultdict(int), defaultdict(dict), defaultdict(set)
    ai = {a: i for i, a in enumerate(aid)}
    cs, cverb, sites = CallSites(db), defaultdict(set), defaultdict(list)
    # calls[file][A index] = bits: 1 runs as the page opens, 2 a user action on the page (save, delete, a button, a popup);
    # sites[(file, A index)] = [(code file, line, how)] for the "where is it called" line
    for s, d, t, f, ln in db.execute("SELECT src, dst, type, file, line FROM edges WHERE type IN ('includes','partial','ajax','action','renders')"):
        if t in ('includes', 'partial'): sub[s].add(d); users[d] += 1
        elif t == 'renders':
            if s in ai: rend[d].add(ai[s])
        elif d in ai:
            v, k, how = cs.call(f, ln, t)
            if v: cverb[ai[d]].add(v)
            calls[s][ai[d]] = calls[s].get(ai[d], 0) | (1 if k == 'load' else 2)
            if len(sites[(s, ai[d])]) < 3: sites[(s, ai[d])].append((f, ln, how))
    nfile = {i: f for i, f in db.execute("SELECT id, file FROM nodes WHERE kind IN ('view','js')")}
    # HTTP verb per action: the controller attribute, else the verb its callers use (POST wins), else GET (MVC default)
    nl = {i: (f, ln) for i, f, ln in db.execute("SELECT id, file, line FROM nodes WHERE kind='web'")}
    verbs = []
    for a in aid:
        v = cs.verb_of_action(*nl.get(a, ('', 0)))
        cv = cverb[len(verbs)]
        verbs.append(v or next((x for x in ('DELETE', 'PUT', 'POST') if x in cv), 'GET'))
    out = []
    for v, ts in sorted(titles.items(), key=lambda x: x[1][0]):
        root = byname.get(v)
        if root is None: continue
        files, q = [root], [root]
        while q:
            for d in sub[q.pop()]:
                if d in files or users[d] >= SHARED_FILE: continue
                files.append(d); q.append(d)
        bits = defaultdict(int)                      # (file index, A index) -> load / action bits; POST / DELETE / PUT is never "load"
        for a in rend[root]: bits[(0, a)] |= 1
        for fi, f in enumerate(files):
            for a, b in calls[f].items(): bits[(fi, a)] |= b
        for (fi, a), b in list(bits.items()):
            if verbs[a] in ('POST', 'DELETE', 'PUT'): bits[(fi, a)] = 2
        # where each pair is called: "label\tfile:line …" (up to two places), "ekranı açar" for the action that renders the view
        vfiles = [nfile[f] for f in files if nfile.get(f) and nfile[f].endswith('.cshtml')]
        def place(fi, a):
            ss = sites.get((files[fi], a)) or []
            if not ss: return 'ekranı açar\t' if a in rend[root] else ''
            lb = list(dict.fromkeys(cs.label(h, vfiles) for _, _, h in ss))[:2]
            return ' · '.join(lb) + '\t' + ' · '.join(cs.where(f, ln, h) for f, ln, h in ss[:2])
        prs = sorted(bits.items())
        if bits: out.append([ts[:6], v, [kind[f][1] for f in files], [x for (fi, a), b in prs for x in (fi, a, b)], [place(fi, a) for (fi, a), _ in prs]])
    notes, pnotes = load_notes(app, kind, aid)
    return {'s': out, 'm': [VERB_C[v] for v in verbs], 'd': action_steps(db, kind, aid, cs, step_kinds), 'x': notes, 'y': pnotes}


def angular_screens(db, kind, nav, aid, presets, app, code):
    # the same for an Angular project (E-Nabız, CM Admin): a screen is a component (titles from the UI map); it calls Angular service
    # methods, which send the HTTP request to an API action (A). Pairs carry the service method between (pre, index in PRE).
    # row: [titles, component, [component file], pairs flat (0, A index, bits), places, pre per pair]
    titles = defaultdict(list)
    for name, p in nav['presets'].items():
        if name not in presets: continue
        for n in p['n']:
            t, k, v = n[0], n[1], n[4]
            if v and v.endswith('.ts') and k not in ('kok', 'dis', 'bolum') and t not in titles[v]: titles[v].append(t)
    ai = {a: i for i, a in enumerate(aid)}
    cs, sites = CallSites(db), defaultdict(list)
    comp = {f: i for i, k, f in db.execute("SELECT id, kind, file FROM nodes WHERE kind='ng'") if i in code}
    svc_api, svc_svc, ng_svc = defaultdict(list), defaultdict(set), defaultdict(list)
    for s, d, t, f, ln in db.execute("SELECT src, dst, type, file, line FROM edges WHERE type IN ('ajax','calls')"):
        if s not in code: continue
        if t == 'ajax' and kind[s][0] == 'ngsvc' and d in ai: svc_api[s].append((d, f, ln))
        elif t == 'calls' and kind[s][0] == 'ngsvc' and kind[d][0] == 'ngsvc': svc_svc[s].add(d)
        elif t == 'calls' and kind[s][0] == 'ng' and kind[d][0] == 'ngsvc': ng_svc[s].append((d, f, ln))
    def apis(svc):       # the API actions a service method reaches (through other service methods too)
        seen, q, out = {svc}, [svc], []
        while q:
            x = q.pop()
            out += [(a, f, ln) for a, f, ln in svc_api[x]]
            for y in svc_svc[x]:
                if y not in seen: seen.add(y); q.append(y)
        return out
    nl = {i: (f, ln) for i, f, ln in db.execute("SELECT id, file, line FROM nodes WHERE kind='api'")}
    cverb = defaultdict(set)
    PRE, pi = [], {}
    out = []
    for v, ts in sorted(titles.items(), key=lambda x: x[1][0]):
        root = comp.get(v)
        if root is None: continue
        bits, place, pre = defaultdict(int), {}, {}
        for svc, f, ln in ng_svc[root]:
            _, k, how = cs.call(f, ln, 'calls')
            for a, sf, sl in apis(svc):
                vb = cs.ng_verb(sf, sl)
                if vb: cverb[ai[a]].add(vb)
                key = (0, ai[a])
                bits[key] |= 1 if k == 'load' else 2
                if key not in pre:
                    if svc not in pi: pi[svc] = len(PRE); PRE.append(kind[svc][1])
                    pre[key] = pi[svc]
                place.setdefault(key, [])
                if len(place[key]) < 2: place[key].append((f, ln, how))
        if not bits: continue
        prs = sorted(bits.items())
        out.append([ts[:6], v, [v], [x for (fi, a), b in prs for x in (fi, a, b)],
                    [' · '.join(dict.fromkeys(cs.label(h, [v]) for _, _, h in place[key])) + '\t' + ' · '.join(cs.where(f, ln, h) for f, ln, h in place[key]) for key, _ in prs],
                    [pre[key] for key, _ in prs]])
    verbs = []
    for a in aid:
        v = cs.verb_of_action(*nl.get(a, ('', 0)))
        cv = cverb[len(verbs)]
        verbs.append(v or next((x for x in ('DELETE', 'PUT', 'POST', 'GET') if x in cv), 'GET'))
    for r in out:              # a POST / DELETE / PUT never counts as "opening the screen"
        e = r[3]
        for j in range(0, len(e), 3):
            if verbs[e[j + 1]] in ('POST', 'DELETE', 'PUT'): e[j + 2] = 2
    notes, pnotes = load_notes(app, kind, aid)
    return {'s': out, 'm': [VERB_C[v] for v in verbs], 'd': action_steps(db, kind, aid, cs, ('util', 'dal', 'proc')), 'x': notes, 'y': pnotes, 'pre': PRE}


# per project: which node kind is the request a screen sends (A), which kinds make the layer columns after it (one merged column in
# the page), where the screens come from (UI map presets) and whether the front end is Razor or Angular
FLOW_APPS = {
    'mm': {'entry': 'web', 'layer': {'web': 0, 'api': 1, 'util': 2, 'dal': 3}, 'front': 'razor', 'presets': ('MM',)},
    'en': {'entry': 'api', 'layer': {'api': 0, 'util': 1, 'dal': 2}, 'front': 'angular', 'presets': ('E-Nabız',), 'app': 'enabiz'},
    'ad': {'entry': 'api', 'layer': {'api': 0, 'util': 1, 'dal': 2}, 'front': 'angular', 'presets': ('CM Admin',), 'app': 'cmadmin'},
}


def flow_export(db, kind, code, nav, key):
    # one project's Ekran ⇄ Tablo data, the same shape as CM's: A [name, callers, terminals], L layer chains, P terminals, T tables,
    # pt terminal -> [[table, 'W'|'R']], SCR screens. code: the project's own code nodes (procs / tables anywhere count)
    cfg = FLOW_APPS[key]
    down, ptab = defaultdict(list), defaultdict(dict)
    for s, d, t in db.execute('SELECT src, dst, type FROM edges'):
        if t in ('api', 'calls', 'proc'):
            if s in code or kind[s][0] == 'proc': down[s].append(d)
        elif t in ('reads', 'writes') and (s in code or kind[s][0] == 'proc') and kind[s][0] != 'trigger':
            if ptab[s].get(d) != 'W': ptab[s][d] = 'W' if t == 'writes' else 'R'
    T, P, ti, pi, A, aid = [], [], {}, {}, [], []
    def idx(lst, m, k):
        if k not in m: m[k] = len(lst); lst.append(kind[k][1])
        return m[k]
    for a, (k, n) in sorted(kind.items(), key=lambda x: x[1][1]):
        cm_ = n.split(':')[-1].split('.')
        if k != cfg['entry'] or a not in code or (len(cm_) == 2 and cm_[0] == cm_[1]): continue      # a controller's constructor is no request
        seen, q, procs = {a}, deque([a]), set()
        while q:
            for d in down[q.popleft()]:
                if d in seen: continue
                seen.add(d)
                if ptab.get(d): procs.add(d)
                if kind[d][0] == 'table': continue
                q.append(d)
        if procs: A.append([n, [], sorted(idx(P, pi, p) for p in procs)]); aid.append(a)
    if not A: return None
    pt = {pi[p]: [[idx(T, ti, t), m] for t, m in ptab[p].items()] for p in list(pi)}
    L = layer_chains(kind, down, ptab, pi, aid, cfg['layer'])
    app = cfg.get('app', key)
    scr = (razor_screens(db, kind, nav, aid, cfg['presets'], app, ('api', 'util', 'proc')) if cfg['front'] == 'razor'
           else angular_screens(db, kind, nav, aid, cfg['presets'], app, code))
    # callers per request for the module mode (the files / components that call it), from the screens
    for r in scr['s']:
        e = r[3]
        for j in range(0, len(e), 3):
            c = A[e[j + 1]][1]
            if r[1] not in c and len(c) < 8: c.append(r[1])
    PK = [kind[x][0] for x in (sorted(pi, key=pi.get))]
    return {'A': A, 'L': L, 'P': P, 'T': T, 'pt': pt, 'pk': PK, 'SCR': scr}
