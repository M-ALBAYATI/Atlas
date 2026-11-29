"""Angular parser (E-Nabız and CM Admin front ends): components, services, http calls, templates, routes, dialogs, menus."""
import bisect, json, os, re

from domains.medical.cmadmin.code.facts import ad_tpl
from core.config import AD_REPOS
from core.parsers.razor_js import CALL_JS, mask_js
from core.text import Lines, blank, call_args, ng_text


# components (@Component selector + template), services (methods -> ApiService('Controller', 'action') -> ASP.NET Core attribute routes),
# routes (RouterModule, lazy modules), the static menu (NbMenuItem[]), dataset config (dataset-info.service.ts), template elements (*ngIf, (click))
NG_UI_RT = frozenset(('ngui', 'ngchild', 'nghead', 'ngroute', 'ngrmod', 'ngmod', 'ngmenu', 'ngds', 'ngdsl', 'ngenum', 'ngopen', 'ngnav', 'ngself', 'ngperm', 'ngset', 'ngfn', 'ngdi'))
NG_CLASS_RE = re.compile(r'\bexport\s+(?:default\s+)?(?:abstract\s+)?class\s+(\w+)[^{;]*\{')
NG_PARAM_RE = re.compile(r'(?:(?:private|public|protected|readonly)\s+)+(\w+)\s*:\s*([\w.]+)')
NG_METH_RE = re.compile(r'(?m)^[ \t]*(?:(?:public|private|protected|static|async|override)\s+)*(?!(?:if|for|while|switch|catch|function|return|constructor|else|new|do|try)\b)'
                        r'([A-Za-z_$][\w$]*)\s*(?:<[^<>()]*>)?\s*\((?:[^()]|\([^()]*\))*\)\s*(?::\s*[^{;=()]+)?\{')
NG_GEN = r'(?:<(?:[^<>]|<(?:[^<>]|<[^<>]*>)*>)*>)?'
NG_HTTP_RE = re.compile(r'\bthis\.(\w+)\s*\.\s*(get|post|put|delete|download|request|generateUrl)\s*' + NG_GEN + r'\s*\(')
NG_CALL_RE = re.compile(r'\bthis\.(\w+)\s*\.\s*(\w+)\s*' + NG_GEN + r'\s*\(')
NG_SELF_RE = re.compile(r'\bthis\.(\w+)\s*\(')
NG_NEW_RE = re.compile(r'\bnew\s+([A-Z]\w+)\s*\(')
NG_OPEN_RE = re.compile(r'\bthis\.(\w+)\s*\.\s*open\s*\(\s*(\w+)\b')
NG_NAV_RE = re.compile(r'\bthis\.(\w+)\s*\.\s*(navigate|navigateByUrl)\s*\(')
NG_WIN_RE = re.compile(r'\bwindow\.open\s*\(')
NG_PERM_RE = re.compile(r'\bthis\.(\w+)\s*\.\s*has\s*\(\s*[\'"](\w+)[\'"]\s*\)')
NG_SET_RE = re.compile(r'\bthis\.(\w+)\s*=(?![=>])')
NG_LIB = re.compile(r'(?:Nb|Mat|Http|Router$|ActivatedRoute|DatePipe|DomSanitizer|FormBuilder|ChangeDetector|ElementRef|Renderer|NgZone|Location$|Injector)')
NG_HOW = {'NbDialogService': 'dialog', 'NbWindowService': 'window', 'MatDialog': 'mat'}
NG_TAG_RE = re.compile(r'<(/?)([A-Za-z][\w:-]*)((?:[^>"\']|"[^"]*"|\'[^\']*\')*?)(/?)>', re.S)
NG_ATTR_RE = re.compile(r'([^\s"\'<>/=]+)(?:\s*=\s*(?:"([^"]*)"|\'([^\']*)\'))?')
NG_VOID = frozenset('input img br hr meta link area base col source wbr'.split())
NG_CONT = frozenset(('nb-card', 'nb-tab', 'nb-accordion-item', 'mat-tab', 'fieldset'))
NG_CLICK_SKIP = frozenset('if for while switch catch return typeof function setTimeout alert confirm parseInt'.split())

def ng_lit(s):
    m = re.fullmatch(r'\s*([\'"`])(.*?)\1\s*', s or '', re.S)
    return m.group(2) if m else None

def ng_split(s, ch):
    """top-level split of a TS expression on ch (strings, brackets respected)."""
    out, d, q, st = [], 0, None, 0
    for i, c in enumerate(s):
        if q:
            if c == q and s[i - 1] != '\\': q = None
        elif c in '\'"`': q = c
        elif c in '([{': d += 1
        elif c in ')]}': d -= 1
        elif c == ch and d == 0: out.append(s[st:i]); st = i + 1
    return out + [s[st:]]

def ng_paths(expr):
    """'Registration/' + id -> ['Registration/{x}']; a ? b : c -> both alternatives; [..] (router.navigate) -> joined with '/'."""
    e = (expr or '').strip()
    if e.startswith('[') and e.endswith(']'): e = " + '/' + ".join(ng_split(e[1:-1], ','))
    t = ng_split(e, '?')
    if len(t) == 2 and len(alts := ng_split(t[1], ':')) == 2: return ng_paths(alts[0]) + ng_paths(alts[1])
    parts = []
    for p in ng_split(e, '+'):
        v = ng_lit(p)
        if v is not None: parts.append(re.sub(r'\$\{[^}]*\}', '{x}', v))
        elif p.strip(): parts.append('{x}')
    s = re.sub(r'(?:\{x\})+', '{x}', ''.join(parts)).split('?')[0]
    return [re.sub(r'/+', '/', s).strip('/')]

def ng_template(t, off, line):
    """template facts: ngui (clickable: label, targets f:method r:route x:host, section/condition/kind), ngchild (embedded component tag),
    nghead (first heading). Conditions are the *ngIf / *nbIsGranted / *hasPerm chain around the element."""
    h = re.sub(r'<!--.*?-->', lambda m: blank(m.group(0)), t, flags=re.S)
    out, st, head = [], [], False
    def inner(tag, e):
        m = re.compile(r'</' + re.escape(tag) + r'\s*>', re.I).search(h, e, e + 3000)
        return h[e:m.start()] if m else ''
    for m in NG_TAG_RE.finditer(h):
        tag = m.group(2).lower()
        if m.group(1):
            for k in range(len(st) - 1, -1, -1):
                if st[k][0] == tag: del st[k:]; break
            continue
        a = {}
        for am in NG_ATTR_RE.finditer(m.group(3)):
            a.setdefault(am.group(1), am.group(2) if am.group(2) is not None else am.group(3) or '')
        cond = None
        if '*ngIf' in a: cond = re.split(r';\s*(?:else|then)\b|\bas\s+\w+\s*$', a['*ngIf'])[0].strip().rstrip(';')
        elif '*nbIsGranted' in a: cond = f'nbIsGranted({a["*nbIsGranted"]})'
        elif '*hasPerm' in a: cond = f'hasPerm({a["*hasPerm"]})'
        cs = [x[1] for x in st if x[1]] + ([cond] if cond else [])
        cstr = ' && '.join(f'({c})' if '||' in c else c for c in cs)[:400]
        sec = next((x[2] for x in reversed(st) if x[2]), '')
        p, cls = off + m.start(), a.get('class', '')
        if tag in ('h1', 'h2', 'h3', 'h4', 'h5', 'h6', 'nb-card-header') or re.search(r'\b(?:card-header-title|page-title|title)\b', cls):
            tx = ng_text(re.split(r'<(?:button|a|input|nb-(?!icon)|dhg-|select)\b', inner(tag, m.end()), maxsplit=1)[0])    # a card header's own title, not its buttons
            if tx:
                if not head: out.append(('nghead', tx, '', '', line(p))); head = True
                box = next((x for x in reversed(st) if x[0] in NG_CONT), None)
                if box is not None and not box[2]: box[2] = tx
        tg = []
        for k in ('(click)', '(dblclick)'):
            for c in CALL_JS.finditer(a.get(k, '')):      # a component method may be named delete() / new()
                if c.group(1) not in NG_CLICK_SKIP: tg.append('f:' + c.group(1))
        rl = a.get('routerLink') if 'routerLink' in a else None
        if rl is None and '[routerLink]' in a: rl = ng_paths(a['[routerLink]'])[0]
        if rl: tg.append('r:' + rl.strip('/'))
        hr = a.get('href') or ''
        if re.match(r'(?i)https?://', hr): tg.append('x:' + re.sub(r'(?i)^https?://([^/?#"\']+).*', r'\1', hr)[:60])
        if tg:
            tx = ng_text(inner(tag, m.end())) if tag not in NG_VOID and not m.group(4) else ''
            ic = re.search(r'<nb-icon[^>]*\bicon="([\w-]+)"', inner(tag, m.end())[:400]) if tag not in NG_VOID else None
            lab = tx or ng_text(a.get('nbTooltip') or a.get('title') or a.get('placeholder') or a.get('aria-label') or '') or (f'(ikon) {ic.group(1)}' if ic else '')
            ek = 'button' if tag == 'button' or 'nbButton' in a else 'link' if tag == 'a' else 'item'
            out.append(('ngui', lab, ' '.join(dict.fromkeys(tg))[:600], f'{sec}\x1f{cstr}\x1f{ek}', line(p)))
        if '-' in tag: out.append(('ngchild', tag, '', f'{sec}\x1f{cstr}\x1f{"for" if "*ngFor" in a else ""}', line(p)))
        if tag not in NG_VOID and not m.group(4):
            ttl = a.get('tabTitle') or ng_lit(a.get('[tabTitle]', '')) or ''
            st.append([tag, cond, ng_text(ttl) if tag in NG_CONT else ''])
    return out

def parse_ng(repo, rel, text):
    proj = os.path.basename(os.path.normpath(repo))
    line = Lines(text)
    if rel.endswith('.html'):
        if proj in AD_REPOS: text = ad_tpl(text); line = Lines(text)      # CM Admin: Angular 17+ control flow, Material tooltips / icons
        return [], [('nghtml', proj, '', rel) + r for r in ng_template(text, 0, line)]
    js, defs, refs = mask_js(text), [], []
    pair, stk = {}, []
    for m in re.finditer(r'[{}\[\]()]', js):
        c = m.group(0)
        if c in '{[(': stk.append(m.start())
        elif stk: pair[stk.pop()] = m.start()
    opens = sorted(o for o in pair if js[o] == '{')
    closes = sorted(pair[o] for o in opens)
    depth = lambda p: bisect.bisect_left(opens, p) - bisect.bisect_left(closes, p)
    code = lambda p: js[p] == text[p]
    fsrc = ('ngfile', proj, '', rel)
    def objs(o):          # { } objects directly inside the array / object opened at o
        i, e = o + 1, pair.get(o, o)
        while i < e:
            if js[i] == '{' and i in pair: yield i, pair[i]; i = pair[i] + 1
            elif js[i] in '[(' and i in pair: i = pair[i] + 1
            else: i += 1
    def key_lit(o, e, k):
        km = re.search(r'\b' + k + r'\s*:\s*([\'"`])', js[o:e])
        if not km: return None
        s = o + km.end()
        return text[s:js.find(km.group(1), s)]
    def flat(o, e, k):    # object text with the k: [ ... ] value blanked (route children / menu children)
        km = re.search(r'\b' + k + r'\s*:\s*\[', js[o:e])
        if not km: return js[o:e + 1], None, text[o:e + 1]
        a = o + km.end() - 1
        return js[o:a] + ' ' * (pair[a] - a + 1) + js[pair[a] + 1:e + 1], a, text[o:a] + ' ' * (pair[a] - a + 1) + text[pair[a] + 1:e + 1]
    # routes: path / component / lazy module / guards, flattened with the parent path inside this file
    if re.search(r'RouterModule\s*\.\s*for(?:Root|Child)', text):
        def walk(arr, prefix, guards, parent):
            for o, e in objs(arr):
                fl, ch, tf = flat(o, e, 'children')
                path = key_lit(o, o + len(fl), 'path') or ''
                cm = re.search(r'\bcomponent\s*:\s*(\w+)', fl)
                lz = re.search(r'''import\(\s*['"]([^'"]+)['"]\s*\)[\s\S]*?\w+\s*=>\s*\w+\.(\w+)|loadChildren\s*:\s*['"]([^'"#]+)#(\w+)['"]''', tf)
                gm = re.search(r'\bcanActivate\s*:\s*\[([^\]]*)\]', fl)
                g2 = guards + (re.findall(r'\w+', gm.group(1)) if gm else [])
                full = '/'.join(x for x in (prefix, path) if x)
                info = {'lazy': (lz.group(2) or lz.group(4)) if lz else '', 'guard': g2, 'redirect': key_lit(o, o + len(fl), 'redirectTo') or '',
                        'parent': parent, 'perm': (re.search(r'''\bperm\s*:\s*['"](\w+)''', tf) or [None, ''])[1]}
                refs.append(fsrc + ('ngroute', full, cm.group(1) if cm else '', json.dumps(info), line(o)))
                if ch is not None: walk(ch, full, g2, cm.group(1) if cm else parent)
        for m in re.finditer(r'\b(?:Routes|Route\s*\[\s*\])\s*=\s*\[', js): walk(m.end() - 1, '', [], '')
        for m in NG_CLASS_RE.finditer(js):
            refs.append(fsrc + ('ngrmod', m.group(1), 'root' if re.search(r'RouterModule\s*\.\s*forRoot', text) else 'child', '', line(m.start())))
    if 'NbMenuItem' in text:
        def menu(arr, group):
            for o, e in objs(arr):
                fl, ch, _ = flat(o, e, 'children')
                t = key_lit(o, o + len(fl), 'title') or ''
                refs.append(fsrc + ('ngmenu', t, key_lit(o, o + len(fl), 'link') or '', group, line(o)))
                if ch is not None: menu(ch, t)
        for m in re.finditer(r'NbMenuItem\s*\[\s*\]\s*=\s*\[', js): menu(m.end() - 1, '')
    if rel.endswith('dataset-info.service.ts'):      # dataset number -> endpoint (API controller), title, button flags
        dm = re.search(r'\bdatasets\s*=\s*\{', js)
        if dm:
            o0 = dm.end() - 1
            for m in re.finditer(r'(\d+)\s*:\s*\{', js[o0:pair.get(o0, o0)]):
                o = o0 + m.end() - 1
                if depth(o) != depth(o0) + 1 or o not in pair: continue
                im = re.search(r'\binfo\s*:\s*\{', js[o:pair[o]])
                if not im: continue
                io = o + im.end() - 1
                body = js[io:pair[io]]
                info = {'title': key_lit(io, pair[io], 'title') or '', 'flags': {k: v == 'true' for k, v in re.findall(r'\b(\w+)\s*:\s*(true|false)\b', body)},
                        'sub': re.findall(r'DatasetType\.(\w+)', (re.search(r'subDatasets\s*:\s*\[([^\]]*)\]', body) or [None, ''])[1]),
                        'subTitle': key_lit(io, pair[io], 'subTitle') or '', 'cols': []}
                cm_ = re.search(r'\bcolumns\s*:\s*\{', js[o:pair[o]])
                if cm_ and depth(o + cm_.start()) == depth(o) + 1:          # table columns: key, title, type, editable, field type
                    co = o + cm_.end() - 1
                    for k_ in re.finditer(r'(\w+)\s*:\s*\{', js[co:pair.get(co, co)]):
                        ko = co + k_.end() - 1
                        if depth(ko) != depth(co) + 1 or ko not in pair: continue
                        kb = js[ko:pair[ko]]
                        info['cols'].append([k_.group(1), key_lit(ko, pair[ko], 'title') or '', key_lit(ko, pair[ko], 'type') or '',
                                             bool(re.search(r'\beditable\s*:\s*true', kb)), (re.search(r'fieldType\s*:\s*\w+\.(\w+)', kb) or [None, ''])[1], line(ko)])
                refs.append(fsrc + ('ngds', m.group(1), key_lit(io, pair[io], 'endpoint') or '', json.dumps(info, ensure_ascii=False), line(o)))
        pm_ = re.search(r'\bpatientDatasets\s*=\s*\[([^\]]*)\]', js)
        if pm_: refs.append(fsrc + ('ngdsl', 'patientDatasets', ','.join(re.findall(r'DatasetType\.(\w+)', text[pm_.start():pm_.end()])), '', line(pm_.start())))
    if re.search(r'\benum\s+DatasetType\b', text):
        for m in re.finditer(r'(\w+)\s*=\s*(\d+)', text[text.index('DatasetType'):]): refs.append(fsrc + ('ngenum', m.group(1), m.group(2), '', 0))
    for cm in NG_CLASS_RE.finditer(js):
        cls, o = cm.group(1), cm.end() - 1
        if o not in pair: continue
        e = pair[o]
        prev = max([x.end() for x in NG_CLASS_RE.finditer(js, 0, cm.start())] or [0])
        dec = [x for x in re.finditer(r'@(Component|Injectable|NgModule|Directive|Pipe)\s*\(', js[prev:cm.start()])]
        dk = dec[-1].group(1) if dec else ''
        dtext = text[prev + dec[-1].start():cm.start()] if dec else ''
        if dk == 'NgModule':
            im = re.search(r'\bimports\s*:\s*\[([^\]]*)\]', dtext)
            for rm in re.findall(r'\b(\w+RoutingModule)\b', im.group(1) if im else ''): refs.append(fsrc + ('ngmod', cls, rm, '', line(cm.start())))
            continue
        varmap = {}
        ct = re.compile(r'\bconstructor\s*\(').search(js, o, e)
        spans = []
        if ct and depth(ct.start()) == depth(o) + 1:
            args, j = call_args(js, text, ct.end() - 1)
            for s_, e_ in args:
                pm = NG_PARAM_RE.search(text[s_:e_])
                if pm: varmap[pm.group(1)] = pm.group(2).split('.')[-1]
            b = js.find('{', j)
            if b in pair: spans.append((b, pair[b], 'constructor', line(ct.start())))
        if proj in AD_REPOS:       # CM Admin: fields filled by inject(X) / new X(..) (ExternalLookupService, RecordActions, MatDialog)
            for fm in re.finditer(r'(?m)^[ \t]*(?:(?:private|public|protected|readonly)\s+)*(\w+)\s*(?::[^=;\n]+)?=\s*(?:inject\(\s*(\w+)|new\s+([A-Z]\w+)\s*\()', text[o:e]):
                if depth(o + fm.start(1)) == depth(o) + 1: varmap.setdefault(fm.group(1), fm.group(2) or fm.group(3))
        for mm in NG_METH_RE.finditer(js, o + 1, e):
            p = mm.start(1)
            if depth(p) != depth(o) + 1 or mm.end() - 1 not in pair: continue
            spans.append((mm.end() - 1, pair[mm.end() - 1], mm.group(1), line(p)))
        spans.sort()
        mnames = {s[2] for s in spans}
        if dk == 'Component':
            sel = (re.search(r'''\bselector\s*:\s*['"]([^'"]+)''', dtext) or [None, ''])[1]
            tu = re.search(r'''\btemplateUrl\s*:\s*['"]([^'"]+)''', dtext)
            tpl = os.path.normpath(os.path.join(os.path.dirname(rel), tu.group(1))).replace('\\', '/') if tu else ''
            defs.append(('ng', proj, '', cls, line(cm.start()), f'{sel}\x1f{tpl}'))
            it = re.search(r'\btemplate\s*:\s*`', dtext)
            if it:
                s0 = prev + dec[-1].start() + it.end()
                if proj in AD_REPOS:       # CM Admin inline template: same preprocessing, lines counted in the converted text
                    tt, l0 = ad_tpl(text[s0:text.find('`', s0)]), line(s0)
                    refs += [('ng', proj, '', cls) + r for r in ng_template(tt, 0, lambda p, t=tt, l0=l0: l0 + t.count('\n', 0, p))]
                else: refs += [('ng', proj, '', cls) + r for r in ng_template(text[s0:text.find('`', s0)], s0, line)]
            src = lambda fn: ('ng', proj, '', cls)
            for t, v in varmap.items(): refs.append(('ng', proj, '', cls, 'ngdi', v, t, '', line(cm.start())))
        else:
            for b, _, n, ln in spans: defs.append(('ngsvc', proj, cls, n, ln, ''))
            src = lambda fn: ('ngsvc', proj, cls, fn or '(sınıf)')
        def meth(p):
            best = ''
            for b, be, n, _ in spans:
                if b < p < be: best = n
            return best
        for b, _, n, ln in spans: refs.append(src(n) + ('ngfn', n, '', '', ln))
        seen, used = set(), set()
        def add(rt, a, b_, fn, p, c=None):      # c: the fact's own c field (ngapi: "VERB method"), else the method
            k = (rt, a, b_, fn)
            if k in seen: return
            seen.add(k); used.add(fn); refs.append(src(fn) + (rt, a, b_, fn if c is None else c, line(p)))
        for m in NG_HTTP_RE.finditer(text, o, e):
            if not code(m.start()): continue
            typ = varmap.get(m.group(1), '')
            if typ not in ('ApiService', 'HttpClient'): continue
            args, _ = call_args(js, text, m.end() - 1)
            a0 = text[args[0][0]:args[0][1]] if args else ''
            fn, verb = meth(m.start()), {'download': 'GET', 'generateUrl': '', 'request': ''}.get(m.group(2), m.group(2).upper())
            if typ == 'HttpClient':      # this.http.get(environment.apiUrl + '/Transmission/' + id + '/RequestXml')
                if 'apiUrl' not in a0: continue
                for pth in ng_paths(a0.split('apiUrl', 1)[1].lstrip(' +') or "''"):
                    c, _, rest = pth.partition('/')
                    add('ngapi', c, rest, fn, m.start(), f'{verb} {fn}')
                continue
            ctrl = ng_lit(a0)
            if len(args) < 2: continue
            for pth in ng_paths(text[args[1][0]:args[1][1]]): add('ngapi', ctrl if ctrl and re.fullmatch(r'\w+', ctrl) else '*', pth, fn, m.start(), f'{verb} {fn}')
        for m in NG_CALL_RE.finditer(text, o, e):
            typ = varmap.get(m.group(1), '')
            if not code(m.start()) or not typ or typ in ('ApiService',) or NG_LIB.match(typ): continue
            add('ngcall', typ, m.group(2), meth(m.start()), m.start())
        for m in NG_NEW_RE.finditer(text, o, e):          # new DatasetTablesource(..): the component drives that class's methods
            if code(m.start()) and not NG_LIB.match(m.group(1)): add('ngnew', m.group(1), '', meth(m.start()), m.start())
        for m in NG_SELF_RE.finditer(text, o, e):
            if code(m.start()) and m.group(1) in mnames: add('ngself', m.group(1), '', meth(m.start()), m.start())
        def rowlab(p):        # a table column's custom button (title: 'Detay', renderComponent, onComponentInitFunction: ... open)
            w = text[max(o, p - 600):p]
            tm = list(re.finditer(r'''\btitle\s*:\s*['"]([^'"]+)['"]''', w))
            return tm[-1].group(1) if tm and re.search(r'\b(?:renderComponent|onComponentInitFunction)\b', w[tm[-1].end():]) else ''
        for m in NG_OPEN_RE.finditer(text, o, e):
            how = NG_HOW.get(varmap.get(m.group(1), ''))
            if not code(m.start()) or not how: continue
            tm = re.search(r'''\btitle\s*:\s*['"]([^'"]+)''', text[m.end():m.end() + 300].split(');')[0])
            add('ngopen', m.group(2), f'{how}\x1f{tm.group(1) if tm else ""}\x1f{rowlab(m.start())}', meth(m.start()), m.start())
        for m in NG_NAV_RE.finditer(text, o, e):
            if not code(m.start()) or varmap.get(m.group(1)) != 'Router': continue
            args, _ = call_args(js, text, m.end() - 1)
            if args: add('ngnav', ng_paths(text[args[0][0]:args[0][1]])[0], f'navigate\x1f{rowlab(m.start())}', meth(m.start()), m.start())
        for m in NG_WIN_RE.finditer(text, o, e):
            if not code(m.start()): continue
            args, _ = call_args(js, text, m.end() - 1)
            a0 = text[args[0][0]:args[0][1]].strip() if args else ''
            fn = meth(m.start())
            if re.fullmatch(r'\w+', a0):        # const url = '/pages/x/' + id; window.open(url)
                b0 = next((b for b, be, n, _ in spans if n == fn), o)
                vm = list(re.finditer(rf'\b(?:const|let|var)\s+{a0}\s*=\s*([^;]+);|\b{a0}\s*=(?![=>])\s*([^;]+);', text[b0:m.start()]))
                a0 = (vm[-1].group(1) or vm[-1].group(2)) if vm else a0
            cu = re.search(r'createUrlTree\(\s*(\[[^\]]*\])', a0)       # router.serializeUrl(router.createUrlTree(['/pages/x', id]))
            if cu: a0 = cu.group(1)
            add('ngnav', ng_paths(a0)[0] if not re.fullmatch(r'\w+', a0) else '', f'window\x1f{rowlab(m.start())}', fn, m.start())
        for m in NG_PERM_RE.finditer(text, o, e):
            if not code(m.start()): continue
            sm = NG_SET_RE.search(text, m.end(), min(e, m.end() + 300))
            add('ngperm', m.group(2), sm.group(1) if sm else '', meth(m.start()), m.start())
        for m in NG_SET_RE.finditer(text, o, e):
            if code(m.start()) and depth(m.start()) > depth(o) + 1: add('ngset', m.group(1), '', meth(m.start()), m.start())
        if dk != 'Component' and '' in used: defs.append(('ngsvc', proj, cls, '(sınıf)', line(cm.start()), ''))
    return defs, refs
