"""Razor / JS parser: urls, partials and scripts of .cshtml / .js, and the clickable UI elements of a screen (buttons, links,
menus, tabs) with the JS function and url each one reaches."""
import bisect, re

from core.text import Lines, blank, call_args, lit, mm_rel, proj_path, project_of


URL_RE = re.compile(r'(?<=[/"\'])(?:[Cc][Mm]/(?=\w+/\w))?([A-Za-z_]\w*)/([A-Za-z_]\w*)(?=[\s"\'/?#)&+]|$)')
RAZOR_RE = re.compile(r'\b(Url\.Action|Html\.Action|Html\.RenderAction|Html\.BeginForm|Ajax\.BeginForm|Html\.ActionLink)\s*\(')
PARTIAL_RE = re.compile(r'\bHtml\.(?:Partial|RenderPartial|PartialAsync)\s*\(\s*"([^"]+)"')
SCRIPT_RE = re.compile(r'<script[^>]*\bsrc\s*=\s*["\']([^"\']+?\.js)\b', re.I)

def parse_web(rel, text):
    proj = project_of(rel)
    kind = 'view' if rel.endswith('.cshtml') else 'js'
    inproj = proj_path(rel)
    defs, refs = [(kind, proj, '', inproj, 1, '')], []
    src = (kind, proj, '', inproj)
    line, seen = Lines(text), set()
    folder = ''
    fm = re.match(r'(?i)Views/([^/]+)/', inproj)
    if fm and fm.group(1).lower() != 'shared': folder = fm.group(1)
    def add(rt, a, b, c, pos):
        k = (rt, a.lower(), b.lower())
        if k not in seen: seen.add(k); refs.append(src + (rt, a, b, c, line(pos)))
    for m in URL_RE.finditer(text): add('url', m.group(1), m.group(2), '', m.start())
    if kind == 'view':
        for m in RAZOR_RE.finditer(text):
            seg = text[m.end():m.end() + 300].split(')', 1)[0]
            ls = re.findall(r'"([^"]*)"', seg)
            if m.group(1) == 'Html.ActionLink': ls = ls[1:]
            if ls and re.fullmatch(r'\w+', ls[0]):
                ctrl = ls[1] if len(ls) > 1 and re.fullmatch(r'\w+', ls[1]) else folder
                if ctrl: add('urlact', ctrl, ls[0], '', m.start())
        for m in PARTIAL_RE.finditer(text): add('partial', m.group(1), folder, '', m.start())
        for m in SCRIPT_RE.finditer(text):
            add('script', re.sub(r'^.*?(?:@\w+|~)?/', '', m.group(1), count=1) if '/' in m.group(1) else m.group(1), '', '', m.start())
    refs += [src + r for r in parse_ui(text, kind, folder, line, mm_rel(rel))]
    return defs, refs

JS_TOK = re.compile(r'@\*.*?\*@|<!--.*?-->|//[^\n]*|/\*.*?\*/|"(?:\\.|[^"\\\n])*"|\'(?:\\.|[^\'\\\n])*\'|`(?:\\.|[^`\\])*`', re.S)
def mask_js(text):
    """Comments -> \\x01 (kept apart from code), string contents -> blanks; offsets and newlines kept."""
    def rep(m):
        s = m.group(0)
        if s[0] in '/@<': return re.sub(r'[^\n]', '\x01', s)
        return s[0] + blank(s[1:-1]) + s[-1]
    return JS_TOK.sub(rep, text)

FN_RES = [re.compile(r'\bfunction\s+([A-Za-z_$][\w$]*)\s*\([^()]*\)\s*\{'),
          re.compile(r'(?<![\w$])([A-Za-z_$][\w$]*)\s*(?::|=(?![=>]))\s*(?:async\s+)?function\b\s*[\w$]*\s*\([^()]*\)\s*\{'),
          re.compile(r'(?<![\w$])([A-Za-z_$][\w$]*)\s*=\s*(?:async\s*)?(?:\([^()]*\)|[A-Za-z_$][\w$]*)\s*=>\s*\{'),
          re.compile(r'\$\(\s*["\']([#.][\w-]+)["\']\s*\)\s*\.\s*(?:(?:on|live|bind)\s*\(\s*["\'](?:click|change|dblclick)[^"\']*["\']\s*,\s*|'
                     r'(?:click|change|dblclick)\s*\(\s*)function\b[^{]*\{'),
          re.compile(r'\.(?:on|delegate)\s*\(\s*["\'](?:click|change|dblclick)[^"\']*["\']\s*,\s*["\']([#.][\w-]+)[^"\']*["\']\s*,\s*function\b[^{]*\{')]
TRIGGER_RE = re.compile(r'\$\(\s*["\']([#.][\w-]+)["\']\s*\)\s*\.\s*(?:click\s*\(\s*\)|trigger\s*\(\s*["\']click["\']\s*\))')
JS_KW = frozenset('if for while switch catch return function typeof new else do try with in of var let const this delete void '
                  'parseInt parseFloat setTimeout setInterval clearTimeout clearInterval alert confirm isNaN String Number Boolean '
                  'Array Object Date Math JSON RegExp Error Promise encodeURIComponent decodeURIComponent escape unescape eval require '
                  '$ jQuery console debugger super await async'.split())
SUBMIT_RE = re.compile(r'\$\(\s*["\']#([\w-]+)["\']\s*\)\s*\.\s*submit\s*\(\s*\)')
BEGINFORM_RE = re.compile(r'\b(?:Html|Ajax)\.BeginForm\s*\(')
FORMTAG_RE = re.compile(r'<form\b([^>]*\baction\s*=[^>]*)>', re.I)
CB_NAMES = frozenset('success error complete beforeSend done fail always then callback onSuccess onError onClose onOpen onLoad '
                     'afterClose beforeClose afterShow beforeShow open close click change render init data dataSrc ajax url fn'.split())
DIV_GROUPS = {'followplan': 'Takip planı', 'policlinic': 'Poliklinik', 'inpatient': 'Yatan hasta', 'chemotherapy': 'Kemoterapi',
              'maternity': 'Gebelik', 'assessment': 'Değerlendirme', 'report': 'Rapor', 'education': 'Eğitim', 'criticalcare': 'Yoğun bakım'}
CALL_JS = re.compile(r'(?<![\w$.])([A-Za-z_$][\w$]*)\s*\(')
UA_RE = re.compile(r'Url\.Action\(\s*"(\w+)"\s*(?:,\s*"(\w+)")?')
RES_RE = re.compile(r'@?(?:Html\.Raw\(\s*)?(?:@?\w+\.)*Resources\.(\w+)(?:\s*\))?')
ATTR_RE = re.compile(r'(?<![\w-])(onclick|data-href|data-url|href|id|class|title|value|type|data-refresh-func|data-run-function|'
                     r'data-toggle|aria-label)\s*=\s*(?:"([^"]*)"|\'([^\']*)\')', re.I)
TAG_RE = re.compile(r'<(a|button|input|li|span|div|i|img|td|tr|label|h[1-5]|legend|ul)\b|</(div|ul)\s*>', re.I)
TOGGLE_RE, A_RE = re.compile(r'<(?:button|a)\b', re.I), re.compile(r'<a\b', re.I)
HEAD_RE = re.compile(r'<(h[1-5]|legend)\b[^>]*>(.*?)</\1\s*>|<(\w+)[^>]*\bclass\s*=\s*"[^"]*\b(?:caption|modal-title|panel-title)\b[^"]*"[^>]*>(.*?)</\3\s*>', re.I | re.S)

def ui_text(s):
    s = RES_RE.sub(lambda m: '{R:' + m.group(1) + '}', s)
    s = re.sub(r'@?(?:\w+\.)*GetDictionaryEntry\(\s*"([^"{}]+)"\s*\)', lambda m: '{D:' + m.group(1) + '}', s)     # MM: STK_MAGAZA.T_DICTIONARY key
    s = re.sub(r'(?is)<(span|div|label)\b[^>]*display\s*:\s*none[^>]*>.*?</\1\s*>', ' ', s)      # hidden text is not a label
    s = re.sub(r'<[^>]*>|@\*.*?\*@|&nbsp;|&\w+;', ' ', s, flags=re.S)
    s = re.sub(r'@\((?:[^()]|\([^()]*\))*\)|@[\w.]+(?:\((?:[^()]|\([^()]*\))*\))?', ' ', s)
    s = re.sub(r'\s+', ' ', s).strip(' -:|•')
    return s[:100]

def norm_cond(c):
    c = re.sub(r'\s+', ' ', c).strip().replace('AuthorizationHelper.IsAuthorized', 'Yetki')
    while re.fullmatch(r'\((?:[^()]|\([^()]*\))*\)', c): c = c[1:-1].strip()
    m = re.fullmatch(r'([^&|]+?) ([=!])= (true|false)', c)          # X == true -> X, X != true -> !X
    if m: c = m.group(1) if (m.group(2) == '=') == (m.group(3) == 'true') else '!' + m.group(1)
    return c[:200]

def paren_end(s, i=0):
    """index of the ')' that closes the '(' just before s[i]; -1 if none."""
    d = 0
    for k in range(i, len(s)):
        if s[k] == '(': d += 1
        elif s[k] == ')':
            d -= 1
            if d < 0: return k
    return -1

def neg_cond(c):
    m = re.fullmatch(r'([^&|]+?) ([=!])= ([^\s&|]+)', c)
    if m: return f'{m.group(1)} {"!" if m.group(2) == "=" else "="}= {m.group(3)}'
    if re.fullmatch(r'![\w.]+(?:\("[^"]*"\)|\(\))?', c): return c[1:]
    return '!' + c if re.fullmatch(r'[\w.]+(?:\("[^"]*"\)|\(\))?', c) else f'!({c})'

KENDO_BTN_RE = re.compile(r'\$\(\s*["\']([#.][\w-]+)["\']\s*\)\s*\.\s*kendoButton\s*\(\s*\{[^{}]*?\bclick\s*:\s*function\b[^{]*\{')   # MM: $('#btn').kendoButton({ click: function () {..} })

def parse_ui(text, kind, folder, line, mm=False):
    """Facts for the screen map. JS: fn (definition), fnurl (fn -> Ctrl/Action), fncall (fn -> other fn). Views also:
    ui (clickable element: label, targets, section/condition/kind) and uipart (where a partial is placed)."""
    out = []
    n = len(text)
    if kind == 'js': js, regs = mask_js(text), [(0, n)]
    else:   # only the inline <script> blocks are JS; the rest is HTML (+Razor)
        parts, last, regs = [], 0, []
        for m in re.finditer(r'(<script\b(?![^>]*\bsrc\s*=)[^>]*>)(.*?)</script\s*>', text, re.I | re.S):
            parts += [blank(text[last:m.start(2)]), mask_js(m.group(2))]; last = m.end(2); regs.append((m.start(2), m.end(2)))
        js = ''.join(parts) + blank(text[last:])
    rs = [r[0] for r in regs]
    def code(p):        # inside a script region and not in a comment
        i = bisect.bisect_right(rs, p) - 1
        return i >= 0 and p < regs[i][1] and js[p] != '\x01'
    match, st = {}, []
    for m in re.finditer(r'[{}]', js):
        if m.group(0) == '{': st.append(m.start())
        elif st: match[st.pop()] = m.start()
    spans = []
    for i, rx in enumerate(FN_RES + [KENDO_BTN_RE] if mm else FN_RES):
        for m in rx.finditer(text):
            p = m.start(1) if i < 3 else m.start()
            if not code(p) or js[p] != text[p]: continue
            o = m.end() - 1
            if o in match and m.group(1) not in CB_NAMES: spans.append((o, match[o], m.group(1) if i < 3 else '$' + m.group(1), m.start()))
    spans.sort()
    for o, e, name, p in spans: out.append(('fn', name, '', '', line(p)))
    # '?' = url only tested (listUrl.indexOf("Nurse/Education")): the fn dispatches on a url var its callers set
    pts = [(m.start(), 'u', ('?' if re.search(r'(?:indexOf|includes)\(\s*["\'][^"\']*$', text[max(0, m.start() - 60):m.start()]) else '')
            + f'{m.group(1)}/{m.group(2)}') for m in URL_RE.finditer(text) if code(m.start())]
    pts += [(m.start(), 'u', f'{m.group(2) or folder}/{m.group(1)}') for m in UA_RE.finditer(text) if code(m.start()) and (m.group(2) or folder)]
    # url constants: var MEDICAL_CARD_URL = '@Html.Raw(medicalCardUrl)' (Razor: medicalCardUrl = Url.Content("~/Ehr/MedicalCard")) -> each use is that url
    consts = {}
    for m in re.finditer(r'\b(?:var|let|const)\s+([A-Za-z_$][\w$]*)\s*=\s*["\']([^"\'\n]{2,120})["\']\s*;', text):
        if not code(m.start()): continue
        v = m.group(2)
        r = re.fullmatch(r'@(?:Html\.Raw\(\s*)?([A-Za-z_]\w*)\s*\)?', v)
        if r:
            d = re.search(r'\b' + re.escape(r.group(1)) + r'\s*=\s*Url\.Content\(\s*"~?/([^"]+)"', text)
            v = '/' + d.group(1) if d else ''
        u = URL_RE.search(v) if v else None
        if u and v.count('/') <= 4: consts[m.group(1)] = (m.end(), f'{u.group(1)}/{u.group(2)}')
    for name, (end, url) in consts.items():
        pts += [(m.start(), 'u', url) for m in re.finditer(r'(?<![\w$.])' + re.escape(name) + r'\b', text) if m.start() > end and code(m.start())]
    pts += [(m.start(), 'c', m.group(1)) for m in CALL_JS.finditer(js) if m.group(1) not in JS_KW]
    pts += [(m.start(), 'c', '@form#' + m.group(1)) for m in SUBMIT_RE.finditer(text) if code(m.start())]   # $('#frm').submit()
    pts += [(m.start(), 'c', '$' + m.group(1)) for m in TRIGGER_RE.finditer(text) if code(m.start())]       # $('#btn').click()
    pts.sort()
    stack, si, seen = [], 0, set()
    for pos, typ, val in pts:
        while si < len(spans) and spans[si][0] <= pos: stack.append(spans[si]); si += 1
        while stack and stack[-1][1] < pos: stack.pop()
        fn = next((s for s in reversed(stack) if s[0] < pos <= s[1]), None)
        name = fn[2] if fn else ''
        if typ == 'c' and (not fn or val == name): continue
        if not fn and kind == 'js': continue          # top-level code of shared js files: not tied to one screen
        k = (name, typ, val.lower())
        if k in seen: continue
        seen.add(k); out.append(('fnurl' if typ == 'u' else 'fncall', name, val, '', line(pos)))
    if kind == 'view': out += ui_elements(text, js, folder, line, mm)
    return out

def ui_elements(text, js, folder, line, mm=False):
    # HTML only: scripts, styles, razor and html comments blanked
    h = re.sub(r'(?is)<script\b.*?</script\s*>|<style\b.*?</style\s*>|@\*.*?\*@|<!--.*?-->', lambda m: blank(m.group(0)), text)
    # razor if/else blocks -> condition stack per position
    conds, st, last_if, bm = [], [], {}, {}
    for m in re.finditer(r'[{}]', h):
        p = m.start()
        if m.group(0) == '{':
            win = h[max(0, p - 400):p]
            win = re.sub(r'(?<![:"\'])//[^\n]*', '', re.split(r'[{}]', win)[-1])     # @if (x) // comment
            c = own = None
            if re.search(r'\belse\s*$', win): c = neg_cond(last_if.get(len(st), '?'))
            else:
                ifs = [x for x in re.finditer(r'\bif\s*\(', win)]
                if ifs:
                    body = win[ifs[-1].end():].rstrip()
                    if body.endswith(')') and paren_end(body) == len(body) - 1:      # if (a) return x; foreach (..) {: not the if's block
                        c = own = norm_cond(body[:-1])
                        if re.search(r'\belse\s+if\s*\($', win[:ifs[-1].end()]): c = neg_cond(last_if.get(len(st), '?')) + ' && ' + c
            st.append((p, c, own))
        elif st:
            o, c, own = st.pop()
            bm[o] = p
            if c: conds.append((o, p, c))
            if own: last_if[len(st)] = own
            elif not c: last_if.pop(len(st), None)
    # forms: @using (Html.BeginForm / Ajax.BeginForm("Act", "Ctrl", ...)) { ... } and <form action="/Ctrl/Act">: submit buttons post there
    forms, out = [], []
    for m in BEGINFORM_RE.finditer(h):
        args, j = call_args(h, h, m.end() - 1)
        a = [lit(h, s) for s in args[:2]] + [None, None]
        ob = re.match(r'\s*\)\s*\{', h[j + 1:j + 40])
        if a[0] and re.fullmatch(r'\w+', a[0]) and ob and (j + ob.end()) in bm:
            u = f'{a[1] if a[1] and re.fullmatch(r"\w+", a[1]) else folder}/{a[0]}'
            idm = re.search(r'@?id\s*=\s*"([\w-]+)"', h[m.end():j])
            forms.append((j + ob.end(), bm[j + ob.end()], u, idm.group(1) if idm else ''))
    for m in FORMTAG_RE.finditer(h):
        u, e = URL_RE.search(m.group(1)), h.find('</form', m.end())
        idm = re.search(r'\bid\s*=\s*["\']([\w-]+)', m.group(1))
        if u and e > 0: forms.append((m.start(), e, f'{u.group(1)}/{u.group(2)}', idm.group(1) if idm else ''))
    for s, e, u, i in forms:
        if i: out += [('fn', '@form#' + i, '', '', line(s)), ('fnurl', '@form#' + i, u, '', line(s))]
    # containers: div / ul spans
    divs, ul, sd, su = [], [], [], []
    for m in TAG_RE.finditer(h):
        t = (m.group(1) or '').lower()
        if t == 'div': sd.append(m.start())
        elif t == 'ul': su.append(m.start())
        elif m.group(2):
            ct = m.group(2).lower()
            if ct == 'div' and sd: divs.append((sd.pop(), m.end()))
            elif ct == 'ul' and su: ul.append((su.pop(), m.end()))
    def tag_end(p):
        d = 0
        for j in range(p, min(len(h), p + 3000)):
            c = h[j]
            if c == '(': d += 1
            elif c == ')': d -= 1
            elif c == '>' and d <= 0: return j
        return p
    def attrs(p):
        e = tag_end(p)
        a = {}
        for m in ATTR_RE.finditer(h, p, e):
            a.setdefault(m.group(1).lower(), m.group(2) if m.group(2) is not None else m.group(3))
        return a, e
    def inner(tag, e):
        m = re.compile(r'</' + tag + r'\s*>', re.I).search(h, e, e + 1500)
        return h[e + 1:m.start()] if m else ''
    # section titles: dropdown menus (toggle label), tab panes (tab label), containers that start with a heading
    secs = []     # (start, end, title, prio)
    tabs = {}
    for m in A_RE.finditer(h):
        a, e = attrs(m.start())
        if (a.get('data-toggle') or '').lower() == 'tab' and (a.get('href') or '').startswith('#'):
            tabs[a['href'][1:]] = ui_text(inner('a', e))
    dstart = sorted(divs)
    for s, e in divs:
        a, te = attrs(s)
        cl = a.get('class') or ''
        if a.get('id') in tabs: secs.append((s, e, tabs[a['id']], 2))
        elif re.search(r'\bpage-footer\b', cl): secs.append((s, e, 'Alt butonlar', 0))
        elif (g := re.search(r'\bdiv([A-Z]\w+|followplan)\b', cl)): secs.append((s, e, DIV_GROUPS.get(g.group(1).lower(), g.group(1)), 1))
    for m in HEAD_RE.finditer(h):
        title = ui_text(m.group(2) if m.group(1) else m.group(4))
        if not title or title[0] in '(.' or title.count('{R:') > 2: continue
        p = m.start()
        best = None
        for s, e in dstart:          # outermost container that opens shortly before the heading
            if s > p: break
            if e > p and p - s < 700: best = (s, e) if best is None or s < best[0] else best
        if best: secs.append((best[0], best[1], title, 1))
    for s, e in ul:
        a, te = attrs(s)
        if 'dropdown-menu' not in (a.get('class') or ''): continue
        tg = None
        for m in TOGGLE_RE.finditer(h, max(0, s - 1500), s):
            ta, tte = attrs(m.start())
            if 'dropdown-toggle' in (ta.get('class') or '') or (ta.get('data-toggle') or '').lower() == 'dropdown':
                tg = (m.start(), ta, tte)
        if tg:
            tt = re.match(r'button|a', h[tg[0] + 1:tg[0] + 7], re.I).group(0)
            secs.append((s, e, ui_text(inner(tt, tg[2])) or ui_text(tg[1].get('title', '')) or tg[1].get('id', ''), 3))
    secs.sort()
    def section(p):       # the two innermost titled containers, outer › inner
        ts = [x[2] for x in sorted((x for x in secs if x[0] < p < x[1] and x[2]), key=lambda x: (x[0], x[3]))]
        ts = [t for i, t in enumerate(ts) if not i or t != ts[i - 1]]
        return ' › '.join(ts[-2:])
    def cond(p): return ' && '.join(c for o, e, c in sorted(conds) if o < p < e)[:400]
    for m in TAG_RE.finditer(h):
        t = (m.group(1) or '').lower()
        if not t or t in ('div', 'ul'): continue
        p = m.start()
        a, e = attrs(p)
        cls, tgl = a.get('class') or '', (a.get('data-toggle') or '').lower()
        oc = a.get('onclick') or ''
        hrefs = [a.get(k) or '' for k in ('data-href', 'data-url', 'href')]
        hasurl = any(x and not x.startswith(('#', 'javascript')) for x in hrefs)
        ek = 'tab' if tgl == 'tab' else 'toggle' if ('dropdown-toggle' in cls or tgl == 'dropdown') else \
             'button' if t == 'button' or t == 'input' and (a.get('type') or '').lower() in ('button', 'submit', 'image') else 'link' if t == 'a' else 'other'
        if t == 'input' and ek != 'button': continue
        if ek == 'other' and not (oc or hasurl or a.get('data-run-function')): continue
        if t in ('h1', 'h2', 'h3', 'h4', 'h5', 'legend', 'ul', 'div', 'span', 'i', 'img', 'td', 'tr', 'label', 'li') and ek == 'other' and not (oc or hasurl): continue
        if t == 'li' and re.search(r'<(a|button)\b', inner('li', e)[:600], re.I) and not oc: continue
        tg = []
        for x in hrefs + [oc]:
            for u in URL_RE.finditer(x or ''): tg.append(f'u:{u.group(1)}/{u.group(2)}')
            for u in UA_RE.finditer(x or ''): tg.append(f'u:{u.group(2) or folder}/{u.group(1)}')
        typ = (a.get('type') or '').lower()
        if t == 'button' and typ in ('', 'submit') or t == 'input' and typ in ('submit', 'image'):
            tg += [f'u:{u}' for s, e, u, _ in forms if s < p < e][-1:]
        hr = a.get('href') or ''
        if re.match(r'(?i)https?://', hr): tg.append('x:' + re.sub(r'(?i)^https?://([^/?#"\']+).*', r'\1', hr)[:60])
        for c in CALL_JS.finditer(oc):
            nm = c.group(1)
            if nm in JS_KW or nm == 'displayMessage' and ek != 'tab': continue
            am = re.match(r'\s*\(((?:[^()]|\([^()]*\))*)\)', oc[c.end() - 1:])
            sa = re.search(r'["\']([A-Za-z_]\w{2,})["\']', am.group(1)) if am else None
            tg.append(f'f:{nm}' + (f'({sa.group(1)})' if sa else ''))
        tg += ['h:' + x.group(1) for x in TRIGGER_RE.finditer(oc)]           # onclick="$('#btnGoToToday').click()"
        for k in ('data-refresh-func', 'data-run-function'):
            if a.get(k) and re.fullmatch(r'[\w$]+', a[k]): tg.append('f:' + a[k])
        if a.get('id') and re.fullmatch(r'[\w-]+', a['id']): tg.append('h:#' + a['id'])
        tg += ['h:.' + c for c in cls.split()[:8] if re.fullmatch(r'[\w-]+', c)]
        lab = '' if t in ('input',) else ui_text(re.sub(r'(?is)<span[^>]*\bbadge\b[^>]*>.*?</span\s*>', ' ', inner(t, e)))   # no count badges
        lab = lab or ui_text(a.get('value') or '') or ui_text(a.get('title') or '') or ui_text(a.get('aria-label') or '')
        if mm and len(re.sub(r'\W', '', lab)) < 3:      # MM: icon buttons bound by id in JS; the label is the title of the box around them
            tm = re.findall(r'\btitle\s*=\s*"(@[\w.]+\(\s*"[^"]*"\s*\)|[^"]*)"', h[max(0, p - 300):p])
            lab = ui_text(tm[-1]) if tm else ''
        if not lab and not any(x[0] in 'uf' for x in tg) and not (mm and any(x.startswith('h:#') for x in tg)): continue
        lab = lab or ('Kapat' if re.search(r'fa-(?:times|close)\b', inner(t, e)[:300]) else '')
        tg = list(dict.fromkeys(tg))
        out.append(('ui', lab or ('#' + a['id'] if a.get('id') else ''), ' '.join(tg)[:600], f'{section(p)}\x1f{cond(p)}\x1f{ek}', line(p)))
    for m in PARTIAL_RE.finditer(h): out.append(('uipart', m.group(1), '', f'{section(m.start())}\x1f{cond(m.start())}', line(m.start())))
    return out

UI_RT = frozenset(('ui', 'uipart', 'fn', 'fnurl', 'fncall'))
