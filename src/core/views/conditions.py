"""Display conditions ("çıkma şartı"): why a button / screen is shown (permission, profile, service, data, config, JS) and
where that value comes from; example screenshots and screen guides of a nav node."""
import bisect, json, os, re, sys
from collections import defaultdict, deque

from core.config import APPS, COND_PLAIN_FILE, guides_dir, shots_dir
from core.db import meta
from core.parsers.razor_js import JS_KW, norm_cond, paren_end
from core.queries import loc
from core.text import cut_txt, mask_cs, read_text
from core.views.angular import NgNav
from core.views.nav import NAV_KINDS, NOISE_PROCS, SERVICES, nav_build, nav_visible, nv_anc
from core.views.screen import load_presets


# each Razor condition is split into atoms (Yetki, profile, service, ViewBag/Model/Session/helper/config, JS) and every atom is followed
# to the line that sets its value (controller action, login API) and from there through the graph (api/calls/proc edges) to the procs
COND_KINDS = {'yetki': 'Yetki', 'profil': 'Profil', 'servis': 'Servis', 'veri': 'Veri', 'config': 'Ayar', 'js': 'Ekran içi kontrol', 'diger': 'Diğer'}
PROFILES = {'1': 'hekim', '2': 'hemşire', '3': 'yönetici', '11': 'vezne'}
LOGIN_API = 'CM/AtlasPlus.WebAPI/Controllers/AccountAPIController.cs'     # LoginSubmit (session user object) is filled here
LOGIN_WEB = 'CM/AtlasPlus.Web/Controllers/AccountController.cs'
ATOM_RE = re.compile(
    r'(?P<y>(?:[\w.]*\.)?Yetki\(\s*"(?P<yc>\w+)"\s*\))'
    r'|(?P<pr>(?:GetProfileTypeId\(\)|(?:\w+\.)*ProfileTypeId|\bprofileID)\s*(?P<pop>[=!]=)\s*(?P<pv>\d+))'
    r'|(?P<sl>[\w.]*ServiceList\.(?:IndexOf|Contains)\(\s*"(?P<sc>\w+)"\s*\)(?:\s*(?P<sop>>=|>|==|!=|<)\s*(?P<sv>-?\d+))?)'
    r'|(?P<si>(?:Medical)?ServiceId\s*(?P<siop>==|!=)\s*"(?P<sic>\w+)")'
    r'|(?P<qs>Request\.QueryString\[\s*"(?P<qk>\w+)"\s*\](?:\s*(?P<qop>==|!=)\s*"(?P<qv>[^"]*)")?)'
    r'|(?P<vb>ViewBag\.(?P<vbk>\w+)|ViewData\[\s*"(?P<vdk>\w+)"\s*\])'
    r'|(?P<ss>Session\[\s*"(?P<ssk>\w+)"\s*\])'
    r'|(?P<lg>SessionHelper\.GetCurrentUserParameters\(\)\.(?P<lgp>\w+)(?:\.\w+)*)'
    r'|(?P<dbg>HttpContext\.Current\.IsDebuggingEnabled)'
    r'|(?P<hp>(?P<hpc>[A-Z]\w*Helper|GlobalVariables)\.(?P<hpp>\w+)(?:\((?:[^()]|\([^()]*\))*\))?)'
    r'|(?P<md>\bModel\.(?P<mdp>\w+)(?:\.\w+)*)'
    r'|(?P<nv>(?<![\w.])1\s*==\s*2(?!\d)|(?<![\w.])false(?![\w.]))'
    r'|(?P<fn>(?<![\w.])(?P<fnn>[A-Za-z_]\w*)\((?P<fna>(?:[^()]|\([^()]*\))*)\))'
    r'|(?P<lv>(?<![\w."@])(?P<lvn>[a-z_]\w*)(?:\.\w+)*)')
JS_URL = re.compile(r'''urlApplicationPath\s*\+?\s*["']?/(\w+)/(\w+)|\burl\s*:\s*["']/?(?:cm/)?(\w+)/(\w+)''', re.I)
SHOWHIDE_RE = re.compile(r"""\$\(\s*["']([^"']+)["']\s*\)\s*\.\s*(?:(hide|show|toggle|remove|fadeIn|fadeOut)\s*\(|css\(\s*["']display["']\s*,\s*["']([\w-]+))""")
GENERIC_CLS = re.compile(r'(?:btn|blue|default|red|green|ok|refresh|icheck|form-control|hideWhenMaxWindow|fa|fas|far|fa-[\w-]+|m[lrtb]\d*|p[lrtb]?\d*|'
                         r'input-group[\w-]*|form-[\w-]+|icheck[\w-]*|pull-\w+|float-\w+|fancy-[\w-]+|dropdown-[\w-]+|text-[\w-]+|col-[\w-]+|btn-[\w-]+)')
LV_SKIP = frozenset('null true false string int bool var new typeof nameof is as in this and or not return foreach if else'.split())
FN_SKIP = frozenset('if for foreach while switch Equals Contains IndexOf Count Any All ToString Trim ToUpper ToLower IsNullOrEmpty IsNullOrWhiteSpace '
                    'FirstOrDefault Where Select Parse Convert Raw Partial Action'.split())
CS_KW = frozenset('new var string int bool null true false return if else foreach in out ref this base typeof await is as where select from '
                  'Convert String Int32 DateTime Math List Enumerable Guid decimal double long object'.split())
KIND_RANK = {'yetki': 0, 'servis': 1, 'profil': 2, 'config': 3, 'js': 4, 'veri': 5, 'diger': 6}

def cond_line(atoms, sep=' · '):
    """one-line summary for a card / CLI: "Servis: Anesteziyoloji · Yetki: CreateOrUpdateControlAnesthesia"."""
    return sep.join(dict.fromkeys(a['s'] for a in atoms))

class Cond:
    def __init__(self, sc):
        self.sc, self.db, self.base = sc, sc.db, meta(sc.db, 'base')
        self.lines, self.masks, self.spans, self.cache, self.scopes = {}, {}, {}, {}, {}
        self.rrend = defaultdict(list)
        for a, vs in sc.rend.items():
            for v in vs: self.rrend[v].append(a)
        self.meth, self.vfile, self.nfile = defaultdict(list), {}, {}
        for i, k, f, l in self.db.execute("SELECT id, kind, file, line FROM nodes WHERE kind IN ('web','api','util','dal','cs','view') AND file != ''"):
            self.nfile[i] = (f, l or 1)
            if k == 'view': self.vfile.setdefault(f, i)
            else: self.meth[f].append((l or 1, i))
        for v in self.meth.values(): v.sort()
        self.ctl = [p for p in sc.fid if p.startswith('CM/AtlasPlus.Web/') and p.endswith('.cs') and '/Controllers/' in p]
        self.webcs = [p for p in sc.fid if p.startswith(('CM/AtlasPlus.Web/', 'CM/AtlasPlus.Web.Common/')) and p.endswith('.cs')]

    def src(self, rel):
        if rel not in self.lines:
            try: self.lines[rel] = read_text(os.path.join(self.base, rel)).splitlines()
            except OSError: self.lines[rel] = []
        return self.lines[rel]

    def masked(self, rel):
        if rel not in self.masks: self.masks[rel] = mask_cs('\n'.join(self.src(rel))).split('\n')
        return self.masks[rel]

    def code(self, rel):
        k = ('code', rel)
        if k not in self.cache: self.cache[k] = [re.sub(r'(?<![:"\'\\])//.*', '', t) for t in self.src(rel)]
        return self.cache[k]

    def span(self, rel, line):
        """method / property / @functions body starting at (or just after) rel:line -> (start, end) lines."""
        k = (rel, line)
        if k not in self.spans:
            ml, d, opened, e = self.masked(rel), 0, False, line
            for x in range(line, min(len(ml), line + 6000) + 1):
                t = ml[x - 1]
                if not opened and ';' in t and '{' not in t and x > line: e = x; break      # expression-bodied: one statement
                for ch in t:
                    if ch == '{': d += 1; opened = True
                    elif ch == '}': d -= 1
                e = x
                if opened and d <= 0: break
            self.spans[k] = (line, e)
        return self.spans[k]

    def enclosing(self, rel, line):
        ms = self.meth.get(rel) or []
        j = bisect.bisect_right(ms, (line, 1 << 60)) - 1
        while j >= 0:
            l, i = ms[j]
            s, e = self.span(rel, l)
            if s <= line <= e: return i, s, e
            j -= 1
        return None

    def headers(self, rel, line, s):
        """if / foreach headers of the blocks around rel:line inside the method starting at s (their variables feed the value too)."""
        ml, st = self.masked(rel), []
        for x in range(s, line):
            for ch in ml[x - 1]:
                if ch == '{': st.append(x)
                elif ch == '}' and st: st.pop()
        out = []
        for x in st[1:][-3:]:       # the header may span lines: if (list.FindIndex(x =>\n ... ) > -1)\n{
            h = next((h for h in range(x, max(s, x - 8) - 1, -1) if re.search(r'\b(?:if|foreach|while)\s*\(', ml[h - 1])), None)
            if h and re.search(r'\b(?:if|foreach)\s*\(', ml[h - 1]): out += list(range(h, x + 1))
        return out

    def trace(self, rel, line, s, e):
        """lines of the method that feed the value set at rel:line: the statement, the locals/paths it reads (declarations,
        assignments, foreach sources, out args), transitively a few steps."""
        ml = self.masked(rel)
        def stmt(l):
            out = [l]
            while out[-1] < min(e, l + 6) and not ml[out[-1] - 1].rstrip().endswith((';', '{', '}')): out.append(out[-1] + 1)
            return out
        got, seen, todo = set(), set(), [line] + self.headers(rel, line, s)
        for _ in range(7):
            nxt = []
            for l in todo:
                if l in got: continue
                st = stmt(l); got.update(st)
                t = ' '.join(ml[x - 1] for x in st)
                m = re.search(r'(?<![=!<>+\-*/])=(?![=>])', t)
                rhs = t[m.end():] if m and not re.match(r'\s*(?:if|foreach|while)\b', t) else t
                for tok in re.findall(r'(?<![\w.])([A-Za-z_]\w*(?:\.[A-Za-z_]\w*)*)', rhs):
                    parts = tok.split('.')
                    if parts[0] in CS_KW or tok in seen: continue
                    seen.add(tok)
                    r = re.escape(parts[0])
                    if not re.match(r'[a-z_]', parts[0]):     # Capitalized: a local only if declared (var MedicalApprovalData = ..), else a type / initializer member
                        decl = re.compile(rf'(?:\bvar|\b[A-Za-z_][\w<>\[\]?.]*)\s+{r}\s*=(?![=>])')
                        if not any(decl.search(ml[x - 1]) for x in range(s, l)): continue
                    pats = [rf'(?<![\w.]){r}\s*[+\-]?=(?![=>])', rf'foreach\s*\([^;]*?\b{r}\s+in\b', rf'\bout\s+(?:var\s+|[\w.<>]+\s+)?{r}\b']
                    pats += [rf'(?<![\w.]){re.escape(".".join(parts[:k]))}\s*=(?![=>])' for k in range(2, len(parts) + 1)]
                    rx = re.compile('|'.join(pats))
                    nxt += [x for x in range(s, l) if x not in got and rx.search(ml[x - 1])]
            todo = nxt
            if not todo: break
        return sorted(got)

    def reach(self, start):
        """api/calls/proc edges from a node down to the first procs (no proc -> proc descent)."""
        seen, q, ps = {start}, deque([start]), []
        while q:
            i = q.popleft()
            if self.sc.kind[i][0] == 'proc': ps.append(i); continue
            for j, t in self.sc.down[i]:
                if t in ('api', 'calls', 'proc') and j not in seen and len(seen) < 600: seen.add(j); q.append(j)
        return ps

    def assign(self, rel, line):
        """value set at rel:line -> {at, m (method), ch (callees on the feeding lines), p (procs), tb (tables, when 1-2 procs)}."""
        out = {'at': f'{rel}:{line}', 'm': '', 'ch': [], 'p': [], 'tb': []}
        enc = self.enclosing(rel, line)
        if not enc: return out
        mid, s, e = enc
        out['m'] = self.sc.kind[mid][1]
        ls = self.trace(rel, line, s, e)
        rows = self.db.execute(f"SELECT dst, type FROM edges WHERE src=? AND type IN ('api','calls','proc') AND line IN ({','.join('?' * len(ls))}) "
                               'ORDER BY line', (mid, *ls)).fetchall()
        ps, ch = [], []
        for d, t in rows:
            if self.sc.kind[d][0] in ('table', 'view', 'js'): continue
            got = self.reach(d)
            if not got: continue
            if self.sc.kind[d][0] != 'proc' and self.sc.kind[d][1] not in ch: ch.append(self.sc.kind[d][1])
            ps += [p for p in got if p not in ps]
        if not ps:      # this.GetQuestionsWithEducations(..): a call the graph did not tie to the line -> a method of this file by name
            ml = self.masked(rel)
            for x in ls:
                for tok in re.findall(r'(?<![\w.])(?:this\.)?([A-Z]\w*)\s*\(', ml[x - 1]):
                    for _, i in self.meth.get(rel, []):
                        if i != mid and self.sc.kind[i][1].endswith('.' + tok) and (got := self.reach(i)):
                            ch.append(self.sc.kind[i][1]); ps += [p for p in got if p not in ps]
        if self.sc.kind[mid][0] == 'api':      # the web actions that call this API method (login: AccountController -> AccountAPIController)
            web = [self.sc.kind[w][1] for w, in self.db.execute("SELECT DISTINCT src FROM edges WHERE dst=? AND type='api'", (mid,)) if self.sc.kind[w][0] == 'web']
            out['w'] = web[:2]
        names = sorted({self.sc.kind[p][1] for p in ps} - NOISE_PROCS)
        out.update(ch=ch[:4], p=names[:8])
        if 0 < len(names) <= 2:
            tb = {}
            for p in ps:
                if self.sc.kind[p][1] in names:
                    for t, m in self.sc.tabs[p].items(): tb[self.sc.kind[t][1]] = m
            out['tb'] = sorted(tb, key=lambda t: (tb[t] != 'R', t))[:5]
        return out

    def grep(self, files, rx, first=True):
        hits = []
        for rel in files:
            for x, t in enumerate(self.code(rel), 1):
                if rx.search(t):
                    hits.append((rel, x))
                    if first: return hits
        return hits

    def actions(self, ctx):
        acts = []
        for v in (self.vfile.get(ctx.get('view') or ''), ctx.get('root')):
            for a in self.rrend.get(v, []):
                if a not in acts: acts.append(a)
        return acts

    def in_actions(self, ctx, rx):
        """lines matching rx in the first action rendering the element's view (or the screen's root view) that has any."""
        for a in self.actions(ctx):
            f, l = self.nfile.get(a, ('', 0))
            if not f: continue
            s, e = self.span(f, l)
            ml = self.code(f)
            hs = [(f, x) for x in range(s, e + 1) if rx.search(ml[x - 1])]
            if hs: return hs
        return None

    def best(self, hits):
        """several assignments (ViewData["X"] = "F"; if (data != null) ViewData["X"] = "T"): the first whose value reaches procs."""
        rs = [self.assign(*h) for h in hits[:6]]
        return next((r for r in rs if r['p']), rs[0]) if rs else None

    def ctl_files(self, ctx):
        own = list(dict.fromkeys(self.nfile[a][0] for a in self.actions(ctx) if a in self.nfile))
        return own + [f for f in self.ctl if f not in own]

    def login(self, prop):
        """a property of the session user object (LoginSubmit): filled once at login."""
        k = ('login', prop)
        if k not in self.cache:
            h = self.grep([LOGIN_API], re.compile(rf'_loginSubmit\.{prop}\s*=(?![=>])'))
            r = self.assign(*h[0]) if h else {'at': '', 'm': '', 'ch': [], 'p': [], 'tb': []}
            w = self.grep([LOGIN_WEB], re.compile(rf'(?:currentUserParameters|loginSubmit)\.{prop}\s*=(?![=>])'))
            if w: r = dict(r, at=f'{w[0][0]}:{w[0][1]}', at2=r['at'])     # the web login writes it into the session object
            self.cache[k] = r
        return self.cache[k]

    def helper_prop(self, cls, prop):
        """FeatureSwitchHelper.IsGybEnabled / PASHelper.IsPASActive / GlobalVariables.X -> (def file:line, config description, source)."""
        k = ('hp', cls, prop)
        if k in self.cache: return self.cache[k]
        res = None
        for rel in [p for p in self.webcs if p.endswith('/' + cls + '.cs')]:
            ls = self.src(rel)
            x = next((i for i, t in enumerate(ls, 1) if re.search(rf'\bpublic\b[^;=(]*\b{prop}\b\s*(?:\{{|\(|=>|$|=)', t)), None)
            if not x: continue
            s, e = self.span(rel, x)
            body = '\n'.join(ls[s - 1:e])
            src, desc, key = {'at': '', 'm': '', 'ch': [], 'p': [], 'tb': []}, '', ''
            m = re.search(r'ConfigKey\s*(?:\.Equals\(\s*|==\s*)"([^"]+)"', body)
            if m: key, desc, src = m.group(1), f'şube ayarı {m.group(1)} (FacilityConfiguration, girişte yüklenir)', self.login('FacilityConfiguration')
            elif (m := re.search(r'AppSettings\[\s*"([^"]+)"', body)): key, desc = m.group(1), f'web.config appSettings "{m.group(1)}"'
            elif (m := re.search(r'AppSettingsDictionary\[\s*"([^"]+)"', body)): key, desc = m.group(1), f'T_APP_CONFIG anahtarı {m.group(1)} (AppSettingsDictionary)'
            elif (m := re.search(r'IsActiveForCurrentUser\(\s*(\w+)', body)):
                c = re.search(rf'\b{m.group(1)}\s*=\s*"([^"]+)"', '\n'.join(ls))
                key = c.group(1) if c else m.group(1)
                tabs = sorted(set(re.findall(r'KLINIK\.(T_\w+)', '\n'.join(ls))))
                desc = f'özellik anahtarı {key} (FeatureSwitch; şube + hekim bazında)'
                src = dict(src, tb=tabs)
            else:
                inner = self.atoms(body.replace(';', ' '), {}, depth=2)
                if inner:
                    b = min(inner, key=lambda a: KIND_RANK[a['k']])
                    key, desc = b['v'], b['t']
                    src = {f: b.get(f, '' if f in ('at', 'm') else []) for f in ('at', 'm', 'ch', 'p', 'tb')}
            res = (f'{rel}:{x}', desc, key, src)
            break
        self.cache[k] = res
        return res

    def func(self, name, ctx):
        """@functions / @helper method of the view (or a C# method) -> (file, line, body text)."""
        files = [f for f in (ctx.get('view'), self.nfile.get(ctx.get('root'), ('',))[0]) if f] + ctx.get('scope', [])
        rx = re.compile(rf'^\s*(?:(?:public|private|protected|static|internal)\s+)*(?!return\b|new\b|await\b|else\b)[\w<>\[\]?.]+\s+{name}\s*\(')
        for rel in dict.fromkeys(files):
            ls = self.src(rel)
            x = next((i for i, t in enumerate(ls, 1) if rx.search(t)), None)
            if x:
                s, e = self.span(rel, x)
                return rel, x, '\n'.join(ls[s - 1:e])
        for f, l in self.db.execute("SELECT file, line FROM nodes WHERE kind IN ('cs','web') AND lname LIKE ? AND file LIKE 'CM/AtlasPlus.Web%'", ('%.' + name.lower(),)):
            s, e = self.span(f, l)
            return f, l, '\n'.join(self.src(f)[s - 1:e])
        return None

    def local(self, name, ctx, depth):
        """a Razor local (isRandevu, age, item.X in a foreach) -> declaration line and the atoms of its value."""
        for rel in [f for f in (ctx.get('view'),) if f] + ctx.get('scope', []):
            ls = self.src(rel)
            for x, t in enumerate(ls, 1):
                m = re.search(rf'foreach\s*\(\s*(?:var|[\w.<>]+)\s+{name}\s+in\s+(.+?)\)\s*(?:\{{|$)', t) or \
                    re.search(rf'(?<![\w.])(?:var|bool|int|string|double|decimal|long|DateTime\??|[A-Z][\w.<>]*\??)\s+{name}\s*=(?![=>])\s*([^;]+)', t) or \
                    re.search(rf'(?<![\w.]){name}\s*=(?![=>])\s*([^;]+)', t) if '@' in t or 'var ' in t or name in t else None
                if m: return rel, x, m.group(1).strip(), ('foreach' in m.group(0)), self.atoms(m.group(1), ctx, depth + 1) if depth < 2 else []
        return None

    def razor_js(self, rel, line):
        """JS condition guarding rel:line: (condition, line[, 'evt']). An else branch gives the negated if; a brace-less if on the line
        or alone on the line before counts; an event handler with no if around gives ('<selector> <event>', line, 'evt')."""
        ls = self.src(rel)
        cl = lambda x: re.sub(r'(?<![:"\'\\])//.*', '', ls[x - 1]) if 0 < x <= len(ls) else ''
        def if_of(t, alone=False):
            m = list(re.finditer(r'\bif\s*\(', t))
            k = paren_end(t, m[-1].end()) if m else -1
            return t[m[-1].end():k].strip() if k >= 0 and (not alone or not t[k + 1:].strip()) else None
        c = if_of(cl(line))
        if c: return c, line
        p = next((y for y in range(line - 1, max(0, line - 4), -1) if cl(y).strip()), 0)
        c = if_of(cl(p), True) if p and re.match(r'\s*(?:\}\s*)?(?:else\s+)?if\s*\(', cl(p)) else None
        if c: return c, p
        depth, neg, want = 0, False, False
        for x in range(line - 1, max(0, line - 150), -1):
            t = cl(x)
            for j in range(len(t) - 1, -1, -1):
                if t[j] == '}': depth += 1
                elif t[j] == '{':
                    depth -= 1
                    if (depth > 0) if want else (depth >= 0): continue      # want: the if block before an else
                    h = re.split(r'[;{}]', ' '.join(cl(y) for y in range(max(1, x - 3), x)) + ' ' + t[:j])[-1]
                    if re.search(r'\belse\s*$', h): neg, want, depth = True, True, 0; continue
                    c = if_of(h)
                    if c: return (f'!({c})' if neg else c), x
                    if re.search(r'\bfunction\b|=>', h):
                        ev = re.search(r'''\$\(\s*["']([^"']+)["']\s*\)\s*\.\s*(?:on\(\s*["']([\w.]+)|(click|change|keyup|blur|focus|dblclick))''', h)
                        return (f'{ev.group(1)} {ev.group(2) or ev.group(3)}', x, 'evt') if ev and not want else None
                    depth, want = 0, False
        return None

    def js_func(self, name, files):
        """JS function NAME defined in one of files -> (file, line, body text, max 80 lines)."""
        rx = re.compile(rf'(?:\bfunction\s+{re.escape(name)}\s*\(|(?<![\w$.]){re.escape(name)}\s*[:=]\s*(?:async\s+)?function\b)')
        for rel in files:
            ls = self.src(rel)
            x = next((i for i, t in enumerate(ls, 1) if rx.search(t)), None)
            if not x: continue
            d, e = 0, x
            for e in range(x, min(len(ls), x + 80) + 1):
                d += ls[e - 1].count('{') - ls[e - 1].count('}')
                if d <= 0 and e > x: break
            return rel, x, '\n'.join(ls[x - 1:e])
        return None

    def js_src(self, rel, x, c, ctx):
        """where a JS condition's values come from: Razor in it, in a var / function it uses, or the ajax call whose result it tests.
        -> (resolved source dict or None, [descriptions])"""
        files = list(dict.fromkeys([rel] + ctx.get('scope', [])))
        ls, texts, desc, unres = self.src(rel), [c], [], False
        for name, call in dict.fromkeys(re.findall(r'(?<![\w$.])([A-Za-z_$][\w$]*)\s*(\()?', re.sub(r'"[^"]*"|\'[^\']*\'', '""', c))):
            if name in JS_KW or name in ('true', 'false', 'null', 'undefined', 'parent', 'window', 'document', '$', 'urlApplicationPath'): continue
            if call:
                fd = self.js_func(name, files)
                if fd: texts.append(fd[2]); desc.append(f'{name}() ({fd[0].rsplit("/", 1)[-1]}:{fd[1]})')
                continue
            y = next((y for y in range(x, max(0, x - 400), -1) if re.search(rf'\b(?:var|let|const)\s+{re.escape(name)}\s*=(?!=)', ls[y - 1])), None)
            if y:
                rhs = ls[y - 1].split('=', 1)[1].strip().rstrip(';')
                texts.append(rhs); desc.append(f'{name} = {cut_txt(rhs, 70)} ({rel.rsplit("/", 1)[-1]}:{y})')
            else: unres = True
        segs = [s for t in texts for s in re.findall(r'@(?:\((?:[^()]|\([^()]*\))*\)|[\w.]+(?:\((?:[^()]|\([^()]*\))*\)|\.\w+|\[[^\]]*\])*)', t)]
        inner = [a for s in segs if not s.startswith(('@urlApplicationPath', '@Url', '@PlusLocal', '@Resources')) for a in self.atoms(s.lstrip('@'), ctx, 1) if a['k'] != 'diger']
        b = min(inner, key=lambda i: (not i.get('p'), not i.get('at'), KIND_RANK[i['k']])) if inner else None
        if b: return b, desc
        urls = [(rel, y, m) for t in texts[1:] for m in [JS_URL.search(t)] if m for y in [0]]
        if not urls and unres:      # result.IsSuccessed: the callback's ajax call a few lines above
            urls = [(rel, y, m) for y in range(x, max(0, x - 30), -1) for m in [JS_URL.search(ls[y - 1])] if m][:1]
        for f, y, m in urls:
            w = self.sc.web_of('/'.join(g for g in m.groups() if g))
            if not w: continue
            ps = sorted({self.sc.kind[p][1] for p in self.reach(w)} - NOISE_PROCS)
            tb = sorted({self.sc.kind[t][1] for p in self.reach(w) for t in self.sc.tabs[p]})[:5] if 0 < len(ps) <= 2 else []
            desc.append(f'ajax {"/".join(g for g in m.groups() if g)}')
            return {'at': f'{f}:{y}' if y else (self.nfile.get(w, ('', 0))[0] + f':{self.nfile.get(w, ("", 0))[1]}'), 'm': self.sc.kind[w][1], 'ch': [], 'p': ps[:8], 'tb': tb, 'v': self.sc.kind[w][1]}, desc
        return None, desc

    def js_atom(self, rel, line, ctx, note='', verb=''):
        r = self.razor_js(rel, line)
        if not r: return None
        c, x, ev = (r + ('',))[:3]
        ex = re.sub(r'\s+', ' ', c)
        fn = rel.rsplit('/', 1)[-1]
        if ev:
            sel, _, e = ex.rpartition(' ')
            e = {'click': 'tıklanınca', 'change': 'değişince', 'ifChecked': 'seçilince', 'dblclick': 'çift tıklanınca'}.get(e, e + ' olayında')
            return {'k': 'js', 'v': ex[:120], 'e': ex[:200], 's': f'JS: {cut_txt(sel, 30)} {e}' + (f' → {verb}' if verb else ''), 'at': f'{rel}:{x}',
                    't': f'Tarayıcıda olay ({fn}:{x}): {sel} {e}' + (f' {verb}' if verb else ' eklenir') + '.', 'm': '', 'ch': [], 'p': [], 'tb': []}
        if '@' not in c and re.search(r'AuthorizationHelper\.|GetProfileTypeId\(\)|ViewBag\.|ViewData\[|\bModel\.|Helper\.', c):    # Razor @if inside a <script> template
            aa = self.atoms(norm_cond(c), ctx)
            if aa: return min(aa, key=lambda i: (KIND_RANK[i['k']], not i.get('p')))
        b, desc = self.js_src(rel, x, c, ctx)
        codes = re.findall(r'["\']([0-9A-Z]\w)["\']', c) if re.search(r'(?i)servi', c + ' '.join(desc)) else []
        a = {'k': 'js', 'v': ex[:120], 'e': ex[:200], 's': 'JS: ' + cut_txt(re.split(r'[(;]', note)[0] if note else ex, 50) + (f' → {verb}' if verb else ''),
             't': f'Tarayıcıda JS koşulu ({fn}:{x}): if ({cut_txt(ex, 160)})' + (f' ise {verb}' if verb else ' ise eklenir') + (f'. {note}' if note else '')
                  + (f'. Servis kodları: {", ".join(f"{k} {SERVICES[k]}" if k in SERVICES else k for k in dict.fromkeys(codes))}' if codes else '')
                  + (f'. {"; ".join(desc)}' if desc else '') + (f'. Değer: {b["v"]} ({b["at"]})' if b else ''),
             'at': f'{rel}:{x}', 'm': '', 'ch': [], 'p': [], 'tb': []}
        if b: a.update(m=b.get('m', ''), ch=b.get('ch', []), p=b.get('p', []), tb=b.get('tb', []), at2=b['at'])
        return a

    def atoms(self, cond, ctx, depth=0):
        """Razor condition text -> resolved atoms (deduplicated by variable)."""
        out, seen = [], set()
        s = (cond or '').split(';')[0]
        for m in ATOM_RE.finditer(s):
            a = self.atom(m, s, ctx, depth)
            if not a or (a['k'], a['v']) in seen: continue
            seen.add((a['k'], a['v'])); out.append(a)
        return out

    def atom(self, m, s, ctx, depth):
        g = m.groupdict()
        ex = expr_at(s, m.start(), m.end())
        neg = ex.startswith('!')
        key = (m.group(0), ex, ctx.get('view'), ctx.get('root'), ctx.get('qs'), depth)
        if key in self.cache: return self.cache[key]
        blank_src = {'at': '', 'm': '', 'ch': [], 'p': [], 'tb': []}
        a = None
        if g['y']:
            c = g['yc']
            a = dict(self.login('UserAuthorizationProperties'), k='yetki', v=c, e=ex, s=('Yetki yok: ' if neg else 'Yetki: ') + c,
                     t=f'Kullanıcının yetki listesinde {c} {"yoksa" if neg else "varsa"} görünür. Liste girişte yüklenir: profil grubunun sayfa '
                       f'nesneleri (CEKIRDEK_PROFIL.SC_SAYFA_OBJECT.OBJECT_ADI = {c}), AuthorizationHelper.IsAuthorized.')
        elif g['pr']:
            p = PROFILES.get(g['pv'], g['pv']); eq = g['pop'] == '=='
            r = self.login('ProfileTypeId')
            w = self.grep([LOGIN_WEB], re.compile(r'\.ProfileTypeId\s*=\s*_' + {'1': 'doctor', '2': 'nurse', '11': 'cashier'}.get(g['pv'], 'x') + 'ProfileId'))
            a = dict(r, at=f'{w[0][0]}:{w[0][1]}' if w else r['at'], k='profil', v=f'ProfileTypeId {g["pop"]} {g["pv"]}', e=ex, s=f'Profil: {p}' + ('' if eq else ' değil'),
                     t=f'Giriş profili {p} {"ise" if eq else "değilse"} (ProfileTypeId {g["pop"]} {g["pv"]}; 1 hekim, 2 hemşire). Girişte kullanıcının '
                       'profil listesinden seçilir (hekim profili varsa 1).')
        elif g['sl'] or g['si'] or (g['qs'] and (g['qk'] or '').lower() == 'serviceid' and g['qv']):
            if g['sl']:
                code = g['sc']; neg = neg or (g['sop'] in ('==', '<') and g['sv'] in ('-1', '0'))
                where = 'hekimin servisleri arasında'
                r = self.model('LoginDoctorServiceList', ctx) if 'LoginDoctorServiceList' in m.group(0) else None
                r = r if r and r.get('at') else self.login('MedicalServiceList')
            elif g['si']:
                code, neg = g['sic'], g['siop'] == '!='
                where = 'açılan kaydın servisi'
                r = self.model('ServiceId', ctx) if 'Model.' in s else None
                r = r or dict(blank_src, at=ctx.get('qs', ''))
            else:
                code, neg = g['qv'], g['qop'] == '!='
                where = 'ekranı açan adresteki serviceId'
                r = dict(blank_src, at=ctx.get('qs', ''))
            nm = SERVICES.get(code, code)
            a = dict(r, k='servis', v=cut_txt(ex, 90), e=ex, s=f'Servis{" değil" if neg else ""}: {nm}',
                     t=f'{where[0].upper() + where[1:]} {code} - {nm} {"yoksa" if neg else "varsa" if g["sl"] else "ise"} görünür.')
        elif g['qs']:
            a = dict(blank_src, at=ctx.get('qs', ''), k='veri', v=f'Request.QueryString["{g["qk"]}"]', e=ex, s=f'Adres: {cut_txt(ex, 50)}',
                     t=f'Ekranı açan adresteki {g["qk"]} parametresine bakar: {ex}.')
        elif g['vb']:
            k = g['vbk'] or g['vdk']
            h = self.in_actions(ctx, re.compile(rf'ViewBag\.{k}\s*=(?![=>])|ViewData\[\s*"{k}"\s*\]\s*=(?![=>])'))
            approx = not h
            if not h:
                hs = self.grep(self.ctl_files(ctx), re.compile(rf'ViewBag\.{k}\s*=(?![=>])|ViewData\[\s*"{k}"\s*\]\s*=(?![=>])'))
                h = hs[:1] or None
            r = self.best(h) if h else dict(blank_src)
            a = dict(r, k='veri', v=f'ViewBag.{k}' if g['vbk'] else f'ViewData["{k}"]', e=ex, s=f'Veri: {cut_txt(ex, 50)}', ax=int(approx and bool(h)),
                     t=f'{ex} ise. Değeri ekranı açan aksiyon doldurur' + (f' ({r["m"]})' if r['m'] else '') + ('' if approx and h else '') + '.')
        elif g['ss']:
            hs = self.grep(self.webcs, re.compile(rf'Session\[\s*"{g["ssk"]}"\s*\]\s*=(?![=>])'))
            r = self.assign(*hs[0]) if hs else dict(blank_src)
            a = dict(r, k='veri', v=f'Session["{g["ssk"]}"]', e=ex, s=f'Oturum: {cut_txt(ex, 50)}', t=f'Oturumdaki {g["ssk"]} değerine bakar: {ex}.')
        elif g['lg']:
            r = self.login(g['lgp'])
            a = dict(r, k='veri', v=f'LoginSubmit.{g["lgp"]}', e=ex, s=f'Oturum: {cut_txt(ex, 50)}', t=f'Girişte yüklenen kullanıcı bilgisi {g["lgp"]}: {ex}.')
        elif g['dbg']:
            a = dict(blank_src, k='config', v='compilation debug', e=ex, s='Ayar: ' + ('debug kapalı' if neg else 'yalnız debug'),
                     t='web.config compilation debug="true" ' + ('değilse (UAT / canlı)' if neg else 'iken (geliştirme ortamı; UAT / canlıda görünmez)') + '.')
        elif g['hp']:
            hp = self.helper_prop(g['hpc'], g['hpp'])
            if hp:
                df, desc, key, r = hp
                a = dict(r, k='config' if key else 'veri',
                         v=f'{g["hpc"]}.{g["hpp"]}', e=ex, df=df, s=f'Ayar: {key or g["hpp"]}' + (' kapalı' if neg else ''),
                         t=f'{ex}: {desc or "yardımcı özellik"}' + (' kapalıysa' if neg else ' açıksa') + f' ({df.rsplit("/", 1)[-1]}).')
            else: a = dict(blank_src, k='diger', v=g['hp'], e=ex, s=cut_txt(ex, 50), t=f'{ex} (tanımı bulunamadı).')
        elif g['md']:
            r = self.model(re.sub(r'\.(?:Equals|Count|Any|Contains|FirstOrDefault|ToString|Length|Value|HasValue)$', '', m.group(0))[6:], ctx)
            a = dict(r or blank_src, k='veri', v=re.sub(r'\.(?:Equals|Count|Any|Contains|FirstOrDefault|ToString|Length)$', '', m.group(0)), e=ex,
                     s=f'Veri: {cut_txt(ex, 50)}', t=f'{ex} ise. Model ekranı açan aksiyonda doldurulur' + (f' ({r["m"]})' if r and r.get('m') else '') + '.')
        elif g['nv']:
            a = dict(blank_src, k='diger', v=g['nv'], e=ex, s='Hiç görünmez' if not neg else 'her zaman', t=f'Koşul hep yanlış ({ex}): kodda kapatılmış, görünmez.' if not neg else 'Koşul hep doğru.')
        elif g['fn']:
            n = g['fnn']
            if n in FN_SKIP or depth > 2: return None
            f = self.func(n, ctx)
            if f:
                rel, x, body = f
                own = set(re.findall(r'(?:\b(?:var|bool|int|string|double|decimal)\s+|=>\s*|[(,]\s*)(\w+)\s*(?:=(?![=>])|=>)', body))   # the method's own locals / lambda params
                inner = self.atoms(g['fna'], ctx, depth + 1) + [i for i in self.atoms(body.replace(';', ' '), ctx, depth + 1) if i['k'] != 'diger' and i['v'].split('.')[0] not in own]
                b = min(inner, key=lambda i: (KIND_RANK[i['k']], not i.get('p'), not i.get('at'))) if inner else None
                kd = b['k'] if b else 'veri'
                a = dict(b or blank_src, k=kd, v=f'{n}()', e=ex, df=f'{rel}:{x}',
                         s=(b['s'].split(':')[0] + ': ' if b and kd in ('yetki', 'servis', 'profil', 'config') else 'Veri: ') + cut_txt(ex, 50),
                         t=f'{ex}: {n}() ({rel.rsplit("/", 1)[-1]}:{x})' + (f' → {b["v"]}' if b else '') + (f'. {b["t"]}' if b and kd != 'veri' else '') + '.')
                if b and kd in ('yetki', 'servis', 'profil'): a['s'] = b['s'] + f' ({n})'
                codes = list(dict.fromkeys(re.findall(r'(?:SERVISKODU|ServiceId|SERVIS_ID)\s*==\s*"(\w+)"', body)))
                if codes and kd not in ('yetki', 'profil'):      # IsCardiolog(): DoctorServiceList.Any(x => x.SERVISKODU == "42" || ..)
                    nm = ', '.join(f'{c} {SERVICES[c]}' if c in SERVICES else c for c in codes)
                    a.update(k='servis', s=cut_txt(f'Servis: {nm}', 80) + f' ({n})', t=f'{ex}: {n}() ({rel.rsplit("/", 1)[-1]}:{x}) servis kodlarından birine bakar: {nm}'
                             + (f'; liste {b["v"]}' if b else '') + '.')
            else: a = dict(blank_src, k='diger', v=f'{n}()', e=ex, s=cut_txt(ex, 50), t=f'{ex} (fonksiyon tanımı bulunamadı).')
        elif g['lv']:
            n = g['lvn']
            if n in LV_SKIP or depth > 2: return None
            loc = self.local(n, ctx, depth)
            if loc:
                rel, x, rhs, loop, inner = loc
                b = min(inner, key=lambda i: (KIND_RANK[i['k']], not i.get('p'), not i.get('at'))) if inner else None
                kd = b['k'] if b and b['k'] != 'diger' else 'veri'
                a = dict(b or blank_src, k=kd, v=m.group(0), e=ex, df=f'{rel}:{x}', s=(b['s'] if b and kd in ('yetki', 'servis', 'profil') else 'Veri: ' + cut_txt(ex, 50)),
                         t=f'{ex}: ' + (f'liste satırı ({cut_txt(rhs, 60)} içindeki her kayıt)' if loop else f'{n} = {cut_txt(rhs, 80)}') + f' ({rel.rsplit("/", 1)[-1]}:{x})'
                           + (f' → {b["v"]}' if b else '') + '.')
                if not b: a['at'] = f'{rel}:{x}'
            else: a = dict(blank_src, k='diger', v=m.group(0), e=ex, s=cut_txt(ex, 50), t=f'{ex} (yerel değişken; tanımı bulunamadı).')
        if a:
            a.setdefault('df', ''); a['s'] = a['s'][:90]
            for f in ('ch', 'p', 'tb'): a[f] = list(a.get(f) or [])
        self.cache[key] = a
        return a

    def model(self, prop, ctx):
        """Model.X in a view -> the line of the rendering action that sets X (model.X = / X = in an initializer), else where the model is made."""
        k = ('model', prop, ctx.get('view'), ctx.get('root'))
        if k in self.cache: return self.cache[k]
        r, h, parts = None, None, prop.split('.')
        for n in range(len(parts), 0, -1):       # Model.SideBarModel.PatientInfo.Gender: model.SideBarModel.PatientInfo = x before model.SideBarModel = new ..
            q = re.escape('.'.join(parts[:n]))
            h = self.in_actions(ctx, re.compile(rf'(?:\.\s*{q}|^\s*{q}|[{{,]\s*{q})\s*=(?![=>])'))
            if h: break
        if h: r = self.best(h)
        else:
            for a in self.actions(ctx):
                f, l = self.nfile.get(a, ('', 0))
                if not f: continue
                s, e = self.span(f, l)
                ml = self.masked(f)
                v = next((re.search(r'View\((?:[^()]*,)?\s*(\w+)\s*\)', ml[x - 1]).group(1) for x in range(s, e + 1)
                          if re.search(r'\breturn\s+(?:Partial)?View\((?:[^()]*,)?\s*\w+\s*\)', ml[x - 1])), None)
                if v and v not in ('null',):
                    x = next((x for x in range(s, e + 1) if re.search(rf'(?<![\w.]){v}\s*=(?![=>])', ml[x - 1])), None)
                    if x: r = dict(self.assign(f, x), ax=1); break
        self.cache[k] = r
        return r

    def db_atoms(self, src, note, y=()):
        """DB-driven menu entries (screens.json db_items): page authorization + the table the menu comes from."""
        out = []
        for c in dict.fromkeys(list(y or ()) + re.findall(r'SC_SAYFA_OBJECT\.\d+ (\w+)', src or '') + re.findall(r'sayfa yetkisi (\w+)', note or '')):
            out.append(dict(self.login('UserAuthorizationProperties'), k='yetki', v=c, e=f'sayfa yetkisi {c}', s=f'Yetki: {c}', df='',
                            t=f'Kullanıcının yetki listesinde {c} varsa (sayfa yetkisi, CEKIRDEK_PROFIL.SC_SAYFA_OBJECT).'))
        if note or src:
            tb = re.match(r'([A-Z_]+\.[A-Z_]+)', src or '')
            short = re.sub(r'^(?:CEKIRDEK_PROFIL|KLINIK)\.', '', src or '') or cut_txt(note, 50)
            out.append({'k': 'veri', 'v': src or '', 'e': note or '', 's': 'Menü (DB): ' + short, 'df': '',
                        't': f'Menü veritabanından gelir ({src}): {note}' if src else note, 'at': '', 'm': '', 'ch': [], 'p': [], 'tb': [tb.group(1)] if tb else []})
        return out

    def mm_perm(self, act, p):
        """MM: rights of the MVC action that opens a screen: [DepoPlusAuthentication(PermissionList = .., RequireAdministrationRights = true)]
        and AuthList.Any(x => x.PROPERTY_KOD == "X") checks in its body. The list is the user's Core AuthList (api/Account/GetUserDetail),
        CEKIRDEK_PROFIL.SC_SAYFA_OBJECT.OBJECT_ADI of the profile's pages; DeveloperRight passes every check."""
        n = self.sc.kind.get(act, ('', ''))[1]
        if not n.startswith('DepoPlus.Web:'): return []
        c, _, m = n[len('DepoPlus.Web:'):].rpartition('.')
        r = self.db.execute("SELECT extra FROM defs WHERE kind='web' AND proj='DepoPlus.Web' AND cls=? AND name=? AND extra != ''", (c, m)).fetchone()
        if not r: return []
        f, l = self.nfile.get(act, ('', 0))
        pages, out = p.get('perm_pages') or {}, []
        for part in r[0].split(';'):
            kd, _, codes = part.partition('=')
            for code in codes.split(','):
                pg = pages.get(code)
                src = f'CEKIRDEK_PROFIL.SC_SAYFA_OBJECT.OBJECT_ADI = {code}' + (f' (sayfa {pg})' if pg else ' (UAT sayfa nesnelerinde yok)')
                out.append({'k': 'yetki', 'v': code, 'e': f'PermissionList "{code}"' if kd == 'perm' else f'PROPERTY_KOD == "{code}"', 'df': '',
                            's': ('Yetki: ' if kd == 'perm' else 'Yetki (aksiyon içinde): ') + code, 'at': f'{f}:{l}' if f else '', 'm': c + '.' + m, 'ch': ['Core api/Account/GetUserDetail (AuthList)'],
                            'p': [], 'tb': ['CEKIRDEK_PROFIL.SC_SAYFA_OBJECT'],
                            't': (f'Kullanıcının yetki listesinde {code} (ya da DeveloperRight) varsa açılır: {c}.{m} üzerindeki [DepoPlusAuthentication(.., RequireAdministrationRights = true)]; yoksa 403 / yetki uyarısı.'
                                  if kd == 'perm' else f'{c}.{m} aksiyonu içinde AuthList.Any(x => x.PROPERTY_KOD == "{code}") kontrolü; yoksa "yetkiniz bulunmamaktadır" hatası (çoğu zaman depo türüne göre).')
                                 + f' Liste girişte Core API\'den gelir (AuthList.PROPERTY_KOD = {src}).'})
        return out

    def in_script(self, loc):
        """'file:line' inside JS (a .js file or a <script> block of a view) -> (file, line), else None."""
        rel, _, ln = loc.rpartition(':')
        if not rel or not ln.isdigit(): return None
        if rel.endswith('.js'): return rel, int(ln)
        k = ('scr', rel)
        if k not in self.cache:
            t = '\n'.join(self.src(rel))
            self.cache[k] = [(t.count('\n', 0, m.start()) + 1, t.count('\n', 0, m.end()) + 1)
                             for m in re.finditer(r'<script\b(?![^>]*\bsrc\s*=)[^>]*>.*?</script\s*>', t, re.I | re.S)]
        return (rel, int(ln)) if any(a < int(ln) < b for a, b in self.cache[k]) else None

    def scope_of(self, vid):
        if vid not in self.scopes:
            try: views, js = self.sc.scope(vid)
            except Exception: views, js = [], []
            self.scopes[vid] = [self.sc.fpath[f] for _, f, _, _ in views if f in self.sc.fpath] + [self.sc.fpath[f] for f in js if f in self.sc.fpath]
        return self.scopes[vid]

    def toggles(self, btn, ctx):
        """JS that hides/shows the element by its id or own class (under an if / in an event): $('#id, #id2').hide(), $('.cls').show(),
        .css('display', 'none')."""
        rel, _, ln = btn.rpartition(':')
        if not rel or not ln.isdigit(): return []
        ls = self.src(rel)
        tag = ' '.join(ls[int(ln) - 1:int(ln) + 3])
        tag = tag[:tag.find('>') + 1 if '>' in tag else None]
        m = re.search(r'''\bid\s*=\s*["']([\w-]+)["']''', tag)
        cm = re.search(r'''\bclass\s*=\s*["']([^"'@]*)''', tag)
        sels = {'#' + m.group(1)} if m else set()
        sels |= {'.' + c for c in (cm.group(1).split() if cm else []) if not GENERIC_CLS.fullmatch(c)}
        if self.sc.app:          # MM: the tile around the button is what JS hides (<li class="li_Counting"> .. <button id=..>)
            li = next((x for x in range(int(ln) - 1, max(0, int(ln) - 16), -1) if x <= len(ls) and re.search(r'<li\b', ls[x - 1])), None)
            for t in ls[li - 1:int(ln) - 1] if li else ():
                for a_ in re.finditer(r'''\b(id|class)\s*=\s*["']([^"'@]*)''', t):
                    sels |= {'#' + a_.group(2)} if a_.group(1) == 'id' and re.fullmatch(r'[\w-]+', a_.group(2)) and a_.group(2) != 'dhg-inner' else \
                            {'.' + c for c in a_.group(2).split() if a_.group(1) == 'class' and not GENERIC_CLS.fullmatch(c) and not c.startswith('dhg-')}
        if not sels: return []
        out, seen = [], set()
        for f in dict.fromkeys([rel] + ctx.get('scope', [])):
            for x, t in enumerate(self.src(f), 1):
                mm = SHOWHIDE_RE.search(re.sub(r'(?<![:"\'])//.*', '', t))
                if not mm: continue
                hit = next((s for part in mm.group(1).split(',') for s in [part.split()[-1] if part.split() else ''] if s in sels), None)
                if not hit: continue
                verb = {'hide': 'gizlenir', 'show': 'gösterilir', 'fadeIn': 'gösterilir', 'fadeOut': 'gizlenir', 'remove': 'kaldırılır'}.get(mm.group(2) or '',
                        'gizlenir' if mm.group(3) == 'none' else 'gösterilir' if mm.group(3) else 'göster/gizle')
                a = self.js_atom(f, x, ctx, verb=verb)
                k = a and re.sub(r'^!\((.*)\)$', r'\1', a['e'])
                if not a or k in seen: continue
                seen.add(k); a['v'] = f'{hit}: ' + a['v']; out.append(a)
                if len(out) >= 3: return out
        return out

def expr_at(s, a, b):
    """the comparison around an atom: from a leading '!' to the next && / || / unmatched ')'."""
    st = a - 1 if a > 0 and s[a - 1] == '!' else a
    d, j = 0, b
    while j < len(s):
        c = s[j]
        if c == '(': d += 1
        elif c == ')':
            if d == 0: break
            d -= 1
        elif d == 0 and s.startswith(('&&', '||', ' | '), j): break
        j += 1
    return re.sub(r'\s+', ' ', s[st:j]).strip()

def nav_conds(nv, cd=None):
    """per nav node: own atoms (n['ca']: the button's Razor condition, DB menu note, JS that adds/hides it) and page atoms (n['cp']: a
    condition on (nearly) all of the screen's elements); returns the atom table. Inherited = ancestors' ca + cp (computed by readers)."""
    if isinstance(nv, NgNav): return nv.conds()
    cd = cd if cd and cd.sc.app == nv.sc.app else Cond(nv.sc)
    table, ix = [], {}
    def put(a):
        k = (a['k'], a['v'], a['s'], a.get('at', ''), a['t'])
        if k not in ix: ix[k] = len(table); table.append(a)
        return ix[k]
    nodes = nv.nodes
    for n in nodes:
        par = nodes[n['p']] if n['p'] is not None else None
        ctx = {'view': n.get('cv') or '', 'root': n.get('rv'), 'qs': par['f'] if par else ''}
        if n.get('rv') is not None: ctx['scope'] = cd.scope_of(n['rv'])
        own = []
        src = n.get('src') or ''
        if re.search(r'\.(?:cshtml|js):\d+$', src):          # nav_links: a button JS adds (Aşı Takvimi under 4 years)
            rel, _, ln = src.rpartition(':')
            rel = rel if '/' in rel else next((f for f in cd.sc.fid if f.endswith('/' + rel)), rel)     # "_UserReportsMenu.cshtml:56"
            a = cd.js_atom(rel, int(ln), dict(ctx, view=rel), note=n['c'])
            own += [a] if a else []
        elif src or n['k'] in ('menu', 'dis'):
            own += cd.db_atoms(src, n['c'], n['y'])
        elif n['c'] and not n.get('cpc'):
            own += cd.atoms(n['c'], ctx)
            n['co'] = int(' | ' in n['c'])
        elif not n['c'] and (bl := cd.in_script(n.get('b') or n.get('f') or '')):      # opened from JS code: the JS if around it
            own += [a for a in [cd.js_atom(*bl, dict(ctx, view=bl[0]))] if a]
        if n.get('b'): own += cd.toggles(n['b'], ctx)
        if src and n['svc'] and not any(x['k'] == 'servis' for x in own) and re.search(r'servisi \w\w', n['c'] or ''):     # nav_links note: "servisi 50"
            nm = ', '.join(f'{c} {SERVICES.get(c, c)}' for c in n['svc'] if c[0] != '!')
            own.append({'k': 'servis', 'v': ','.join(n['svc']), 'e': n['c'], 's': 'Servis: ' + cut_txt(nm, 60), 't': n['c'], 'at': src.replace('CM/', '', 1), 'df': '',
                        'm': '', 'ch': [], 'p': [], 'tb': re.findall(r'\b([A-Z_]+\.[A-Z_]{6,})\b', n['c'])})
        if getattr(nv, 'app', None) == 'mm' and n.get('act') is not None: own += cd.mm_perm(n['act'], nv.p)
        n['ca'] = list(dict.fromkeys(put(a) for a in own))
        pc = []
        if n.get('pc') and n.get('vi') is not None:
            vctx = {'view': cd.nfile.get(n['vi'], ('',))[0], 'root': n['vi'], 'qs': n['f'], 'scope': cd.scope_of(n['vi'])}
            pc = cd.atoms(n['pc'], vctx)
        n['cp'] = list(dict.fromkeys(put(a) for a in pc))
    return table

def cond_stats(nodes, table):
    from collections import Counter
    with_c = [n for n in nodes if n.get('ca')]
    kinds = Counter(table[i]['k'] for n in with_c for i in set(n['ca']))
    pairs = [table[i] for n in with_c for i in n['ca']]
    at = sum(1 for a in pairs if a.get('at'))
    pr = sum(1 for a in pairs if a.get('p') or a['k'] == 'yetki' and a.get('tb'))
    pct = lambda x: f'{100 * x / len(pairs):.0f}%' if pairs else '-'
    return {'nodes': len(with_c), 'kinds': dict(kinds.most_common()), 'atoms': len(pairs), 'at': pct(at), 'proc': pct(pr)}

def cond_detail(a):
    src = ' → '.join(x for x in ([', '.join(a.get('w', []))] if a.get('w') else []) + [a.get('m', '')] + a.get('ch', [])[:2] if x)
    return (f'{a["at"]}' if a.get('at') else 'kaynağı bulunamadı') + (f' · tanım {a["df"]}' if a.get('df') else '') + \
           (f' · {src}' if src else '') + (f' → {", ".join(a["p"][:4])}' if a.get('p') else '') + (f' [{", ".join(a["tb"][:4])}]' if a.get('tb') else '')

def nav_report(db, target, depth, service, with_ops, profile, cap, cond=False):
    pre = load_presets()
    if target in ('--list', 'list', ''):
        print('presets: ' + ', '.join(pre) + '  (or a view: nav Views/Ehr/MedicalCard.cshtml)'); return 0
    nv = nav_build(db, target, depth, profile, with_ops)
    if not nv: return 1
    code = None
    if service:
        code = next((c for c, nm in SERVICES.items() if service.lower() in (c.lower(), nm.lower()) or service.lower() in nm.lower()), service)
    vis, nodes = nav_visible(nv.nodes, code), nv.nodes
    table = nav_conds(nv) if cond else []
    kids = defaultdict(list)
    for n in nodes:
        if n['p'] is not None and vis[n['i']]: kids[n['p']].append(n['i'])
    from collections import Counter
    KN = {**NAV_KINDS, **((pre.get(next((k for k in pre if k.lower() == target.lower()), ''), {}) or {}).get('kinds') or {})}     # MM: dis = MM dışı
    cnt = Counter(KN[n['k']] for n in nodes if vis[n['i']] and n['r'] < 0)
    print(f'nav {target}{" · servis " + SERVICES.get(code, code) if code else ""}: ' + ', '.join(f'{k} {v}' for k, v in cnt.most_common())
          + f' · {sum(1 for n in nodes if vis[n["i"]] and n["r"] >= 0)} tekrar (→ yukarıda) · derinlik {depth}')
    if cond:
        st = cond_stats([n for n in nodes if vis[n['i']]], table)
        print(f'çıkma şartı: {st["nodes"]} düğümde şart (' + ', '.join(f'{COND_KINDS[k].lower()} {v}' for k, v in st['kinds'].items())
              + f'); {st["atoms"]} şartın {st["at"]} değerin atandığı satıra, {st["proc"]} prosedüre bağlandı')
    out = [0]
    def emit(s):
        out[0] += 1
        if out[0] <= cap: print(s)
    def walk(i, ind):
        n = nodes[i]
        lab = ' / '.join(x for x in n['l'] if x and x != n['t'])[:60]
        sv = ', '.join(('değil ' if s[0] == '!' else '') + SERVICES.get(s.lstrip('!'), s) for s in n['svc'])
        emit(f'{"  " * ind}{n["t"]} [{KN[n["k"]]}]' + (f' ← "{lab}"' if lab else '') + (f' {{{sv}}}' if sv else '')
             + (f' ({n["pr"]})' if n['pr'] else '') + (f' Yetki:{",".join(n["y"][:2])}' if n['y'] else '') + (f' ({n["o"]})' if n['o'] else '')
             + (f'  → yukarıda: {nodes[n["r"]]["t"]}' if n['r'] >= 0 else '') + (f'  {n["b"] or n["f"]}' if n['b'] or n['f'] else f'  {n["u"]}' if n['u'] else ''))
        if cond:
            pad = '  ' * ind + '    '
            for a in (table[j] for j in n['ca']): emit(f'{pad}şart: {a["s"]}  ({cond_detail(a)})')
            if n.get('cp'): emit(f'{pad}ekran içeriği şartı: {cond_line([table[j] for j in n["cp"]])}')
            inh = [table[j] for a in nv_anc(nodes, i) for j in nodes[a].get('ca', []) + nodes[a].get('cp', []) if j not in n['ca']]
            if inh: emit(f'{pad}üstten: {cut_txt(cond_line(inh), 200)}')
        for c in kids[i]: walk(c, ind + 1)
    walk(0, 0)
    if out[0] > cap: print(f'... {out[0] - cap} more lines (--cap N)')
    return 0

COND_PLAIN = COND_PLAIN_FILE   # analyst wording per condition: "kind|variable|expr" -> need / from

def cond_plain():
    try:
        with open(COND_PLAIN, encoding='utf-8-sig') as f: return json.load(f)
    except FileNotFoundError: return {}
    except (ValueError, OSError) as e: print(f'cond_plain.json unreadable ({e}); plain wording skipped', file=sys.stderr); return {}

def cond_export(table):      # atom -> [short, kind, sentence, variable, expr, set at, defined at, method, callees, procs, tables, web callers, need, from, hide (internal detail, not for analysts)]
    pl = cond_plain()
    def plain(a): return pl.get(f"{a['k']}|{a['v']}|{a.get('e', '')}") or {}
    return [[a['s'], a['k'], a['t'], a['v'], a.get('e', ''), a.get('at', ''), a.get('df', ''), a.get('m', ''), a.get('ch', []), a.get('p', []), a.get('tb', []),
             a.get('w', []), plain(a).get('need', ''), plain(a).get('from', ''), 1 if plain(a).get('hide') else 0] for a in table]

# example screenshots (UAT test patient) and guides live in the screen's project folder, linked relative to the built page

def shot_key(n):
    """file name of a nav node's example screenshot: the view (Ehr/Examination/Index -> ehr_examination_index), report types by Type"""
    v, u = n.get('v') or '', n.get('u') or ''
    if v.startswith('ENabizFrontend/'):   # E-Nabız (Angular): the component file -> enabiz_patient-detail
        return 'enabiz_' + os.path.basename(v).replace('.component.ts', '').replace('.ts', '').lower()
    if n['k'] == 'rapor' or 'NewReportPopup' in v:
        return 'rapor_' + (u.split('Type=')[-1] if 'Type=' in u else ''.join(ch for ch in n['t'] if ch.isalnum())[:30]).lower()
    return (v.replace('Views/', '').replace('.cshtml', '') if v else u.split('?')[0].strip('/')).replace('/', '_').lower()

def shot_of(n):
    if n['k'] not in ('ekran', 'popup', 'rapor', 'menu'): return ''
    k = shot_key(n)
    return next((f'{a}/screenshots/{k}.jpg' for a in APPS if k and os.path.exists(os.path.join(shots_dir(a), k + '.jpg'))), '')

# screen guides: <app>/guides/<shot_key>.pdf (user guide), <shot_key>.tech.pdf (technical)

def doc_of(n):
    if n['k'] not in ('ekran', 'popup', 'rapor', 'menu'): return ''
    k = shot_key(n)
    d = [next((f'{a}/guides/{k}{x}.pdf' for a in APPS if k and os.path.exists(os.path.join(guides_dir(a), k + x + '.pdf'))), '') for x in ('', '.tech')]
    return d if any(d) else ''

def nav_export(db, cd=None):
    # "Arayüz haritası" tab: per preset a flat node list (parent index); the page builds the tree
    out = {}
    for name, p in load_presets().items():
        if not isinstance(p, dict): continue
        nv = nav_build(db, name)
        table = nav_conds(nv, cd)
        out[name] = {'n': [[n['t'], n['k'], -1 if n['p'] is None else n['p'], n['l'], n['v'], n['f'], n['c'][:400], n['svc'], n['y'], n['pr'], n['r'],
                            n['s'], n['d'], n['u'], n['o'], n['b'], n['x'], n['ca'], n['cp'], n.get('co', 0), shot_of(n), doc_of(n)] for n in nv.nodes],
                     'C': cond_export(table), 'cst': cond_stats(nv.nodes, table), 'note': p.get('note', ''), 'dis': p.get('dis_note', ''), **({'app': p['app']} if p.get('app') else {}), **({'kinds': p['kinds']} if p.get('kinds') else {})}
    return {'presets': out, 'svc': SERVICES, 'kinds': NAV_KINDS, 'ck': COND_KINDS}
