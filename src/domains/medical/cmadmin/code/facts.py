"""CM Admin (CmWebAdminPresentation Angular + WebApi ASP.NET Core): its C# facts (repositories, EF mapping, config)
and its Angular 17+ template preprocessing."""
import json, re

from core.text import blank, ng_text, project_of


# Angular service: this.http.post(environment.apiUrl + '/Nurse/GetAllNurseDiagnosis/', ..) -> [Route("api/[controller]")] + [HttpPost("X")]
# -> Application service (IXApplicationService _x) -> Repository (IXRepository _x; BaseRepository<T> Create / Update / GetAll) -> EF entity
# (IEntityTypeConfiguration / BaseAuditableEntityConfiguration ToTable("T", "SCHEMA")) -> table; HekimKarne raw SQL and BEGIN X(..) procs.
AD_LAYER = {'Application': 'util', 'Repositories': 'dal'}      # Controllers -> api (cs_layer); everything else stays cs
AD_WRITE = r'(?:Add|AddRange|AddAsync|AddRangeAsync|Update|UpdateRange|Remove|RemoveRange|Attach)'
AD_SKIP = frozenset('Database ChangeTracker Model Set SaveChanges SaveChangesAsync Entry Find Add Update Remove AddRange RemoveRange UpdateRange Attach'.split())
AD_LIT = re.compile(r'(?:\$@|@\$|\$|@)?"((?:[^"\\\n]|\\.|"")*)"')

def ad_facts(rel, text, masked, line):
    """file facts: class routes, BaseRepository<E> repositories, DbSet properties, EF mappings (ToTable / ToView with schema, HasColumnName,
    HasKey, HasOne / HasMany + WithX + HasForeignKey / HasPrincipalKey) and the entity properties a navigation's type comes from."""
    defs = []
    live = re.sub(r'//[^\n]*|/\*.*?\*/', lambda m: blank(m.group(0)), text, flags=re.S)       # comments out, strings kept
    for m in re.finditer(r'\[\s*Route\s*\(\s*"([^"]*)"\s*\)\s*\]\s*(?:\[[^\]]*\]\s*)*(?:public\s+)?(?:abstract\s+|sealed\s+)?class\s+(\w+)', live):
        defs.append(('adroute', '', m.group(2), '', line(m.start()), m.group(1)))
    for m in re.finditer(r'\bclass\s+(\w+)\s*:\s*BaseRepository\s*<\s*(\w+)\s*>', masked): defs.append(('adbase', '', m.group(1), 'BaseRepository', line(m.start()), m.group(2)))
    for m in re.finditer(r'\bDbSet\s*<\s*(?:\w+\.)*(\w+)\s*>\s*\??\s+(\w+)\s*\{', masked): defs.append(('addbset', '', 'ApplicationDbContext', m.group(2), line(m.start()), m.group(1)))
    heads = list(re.finditer(r'\bclass\s+(\w+)\s*(?:<\s*(\w+)\s*>)?\s*(?::\s*(BaseAuditableEntityConfiguration|IEntityTypeConfiguration)\s*<\s*(?:\w+\.)*(\w+)\s*>)?[^{;]*\{', masked))
    for i, m in enumerate(heads):
        cls, base, ent = m.group(1), m.group(3), m.group(4) or (m.group(2) if 'Configuration' in m.group(1) else None)
        body_s, body_e = m.end(), heads[i + 1].start() if i + 1 < len(heads) else len(text)
        if base or ent and m.group(2):            # a mapping class (the abstract base keeps its generic parameter T as the entity)
            defs.append(('adcfg', '', cls, ent, line(m.start()), base if base == 'BaseAuditableEntityConfiguration' else ''))
            body = live[body_s:body_e]
            for st in body.split(';'):
                ln = line(body_s + body.find(st))
                tm = re.search(r'\.To(Table|View)\(\s*"(\w+)"\s*(?:,\s*"(\w+)")?\s*\)', st)
                if tm: defs.append(('adtable', '', cls, ent, ln, f'{(tm.group(3) or "KLINIK_ADM").upper()}.{tm.group(2).upper()}' + ('|V' if tm.group(1) == 'View' else '')))
                pc = re.search(r'\.Property\(\s*(\w+)\s*=>\s*\1\.(\w+)\s*\)[\s\S]*?\.HasColumnName\(\s*"(\w+)"', st)
                if pc: defs.append(('adcol', '', cls, ent, ln, f'{pc.group(2)}|{pc.group(3).upper()}'))
                hk = re.search(r'\.HasKey\(\s*(\w+)\s*=>\s*(?:\1\.(\w+)|new\s*\{([^}]*)\})', st)
                if hk: defs.append(('adkey', '', cls, ent, ln, ','.join(re.findall(r'\.(\w+)', hk.group(3) or '')) or hk.group(2)))
                elif re.search(r'\.HasNoKey\(\s*\)', st): defs.append(('adkey', '', cls, ent, ln, ''))
                hr = re.search(r'\.Has(One|Many)\s*(?:<\s*(?:\w+\.)*(\w+)\s*>)?\(\s*(?:(\w+)\s*=>\s*\3\.(\w+))?\s*\)', st)
                if hr:
                    wm = re.search(r'\.With(One|Many)\(\s*(?:(\w+)\s*=>\s*\2\.(\w+))?\s*\)', st)
                    fk = re.search(r'\.HasForeignKey\s*(?:<\s*(\w+)\s*>)?\(\s*(\w+)\s*=>\s*(?:\2\.(\w+)|new\s*\{([^}]*)\})', st)
                    pk = re.search(r'\.HasPrincipalKey\s*(?:<\s*\w+\s*>)?\(\s*(\w+)\s*=>\s*\1\.(\w+)', st)
                    defs.append(('adrel', '', cls, ent, ln, json.dumps({'k': hr.group(1).lower(), 'nav': hr.group(4) or '', 't': hr.group(2) or '',
                                 'inv': wm.group(3) or '' if wm else '', 'fk': (fk.group(3) or ','.join(re.findall(r'\.(\w+)', fk.group(4) or ''))) if fk else '',
                                 'on': fk.group(1) or '' if fk else '', 'pk': pk.group(2) if pk else ''})))
        elif re.search(r'\btypeof\s*\(', body := live[body_s:body_e]):       # RecordRepository: (typeof(A), nameof(A.X), typeof(B), nameof(B.Y)) links EF does not map
            for lm in re.finditer(r'\(\s*typeof\(\s*(\w+)\s*\)\s*,\s*nameof\(\s*\w+\.(\w+)\s*\)\s*,\s*typeof\(\s*(\w+)\s*\)\s*,\s*nameof\(\s*\w+\.(\w+)\s*\)\s*\)', body):
                defs.append(('adlref', '', cls, '', line(body_s + lm.start()), f'{lm.group(1)}.{lm.group(2)}|{lm.group(3)}.{lm.group(4)}'))
        if not (base or ent and m.group(2)) and project_of(rel) == 'Domain':          # entity properties: a navigation's type names the related entity
            for pm in re.finditer(r'\bpublic\s+(?:virtual\s+)?((?:\w+\.)*\w+(?:\s*<\s*(?:\w+\.)*\w+\s*>)?\??)\s+(\w+)\s*\{\s*get', masked[body_s:body_e]):
                t = re.sub(r'^.*<\s*(?:\w+\.)*(\w+)\s*>.*$', r'\1', pm.group(1)).split('.')[-1].rstrip('?')
                if t[:1].isupper() and t not in ('String', 'DateTime', 'Decimal', 'Guid', 'Boolean', 'Int32', 'Int64'):
                    defs.append(('adprop', '', cls, pm.group(2), line(body_s + pm.start()), t))
    return defs

def ad_refs(body, ob, cls, varmap, adb):
    """one method's entity / table use: Set<E>(), Find<E>(), DbSet properties (context.NurseDiagnosiss), context.Add(var), BaseRepository
    Create / Update / GetAll; written when a write call names the entity (Set<E>().Add, var = Set<E>(); var.Add ..), else read - but a method
    that saves without a write call (tracked change, soft delete) writes what it touches. Raw SQL tables and BEGIN X(..) procs from strings."""
    out, ents, props, wr = [], {}, {}, set()
    for m in re.finditer(r'\.\s*Set\s*<\s*(?:\w+\.)*(\w+)\s*>\s*\(|\bFind\s*<\s*(?:\w+\.)*(\w+)\s*>\s*\(', body): ents.setdefault(m.group(1) or m.group(2), m.start())
    for m in re.finditer(r'\b\w*[cC]ontext\s*\.\s*(\w+)\b(?!\s*[(<])', body):
        if m.group(1) not in AD_SKIP: props.setdefault(m.group(1), m.start())
    typ = lambda v: (varmap.get(v) or '').split('.')[-1]
    for m in re.finditer(r'\b\w*[cC]ontext\s*\.\s*(' + AD_WRITE + r')\s*\(\s*(\w+)', body):
        t = typ(m.group(2))
        if t and t not in ('List', 'IEnumerable', 'ICollection', 'var'): ents.setdefault(t, m.start()); wr.add(t)
    if cls in adb:
        for m in re.finditer(r'(?:\bbase\s*\.\s*|(?<![\w.]))(Create|Update|GetAll)\s*\(', body):
            ents.setdefault(adb[cls], m.start())
            if m.group(1) != 'GetAll': wr.add(adb[cls])
    for m in re.finditer(r'\.\s*Set\s*<\s*(?:\w+\.)*(\w+)\s*>\s*\(\s*\)\s*\.\s*' + AD_WRITE + r'\b', body): wr.add(m.group(1))
    for m in re.finditer(r'\b\w*[cC]ontext\s*\.\s*(\w+)\s*\.\s*' + AD_WRITE + r'\b', body): wr.add('@' + m.group(1))
    held = {}                 # var x = context.Set<E>() / context.Prop; then x.Add(..)
    for m in re.finditer(r'\b(\w+)\s*=\s*[\w.]*?[cC]ontext\s*\.\s*(?:Set\s*<\s*(?:\w+\.)*(\w+)\s*>\s*\(\s*\)|(\w+))\s*;', body):
        held[m.group(1)] = m.group(2) or '@' + m.group(3)
    for m in re.finditer(r'\b(\w+)\s*\.\s*' + AD_WRITE + r'\s*\(', body):
        if m.group(1) in held: wr.add(held[m.group(1)])
    saves = bool(re.search(r'\bSaveChanges(?:Async)?\s*\(', body))
    w = lambda k: 'w' if k in wr or saves and not wr else 'r'
    for e, p in ents.items(): out.append(('adef', e, w(e), '', p))
    for e, p in props.items(): out.append(('adset', e, w('@' + e), '', p))
    for m in AD_LIT.finditer(ob):
        s = m.group(1)
        for t in re.finditer(r'(?i)\b(FROM|JOIN|INTO|UPDATE|DELETE\s+FROM|DELETE|MERGE\s+INTO)\s+([A-Z_][A-Z0-9_]*)\s*\.\s*([A-Z_][A-Z0-9_$#]*)\b', s):
            out.append(('adsql', f'{t.group(2)}.{t.group(3)}'.upper(), 'r' if t.group(1).upper() in ('FROM', 'JOIN') else 'w', '', m.start()))
        for p in re.finditer(r'(?i)\bBEGIN\s+([\w$#.]+)\s*\(', s): out.append(('adproc', p.group(1).upper(), '', '', m.start()))
    return out

AD_CF_RE = re.compile(r'@(else\s+if|if|else|for|empty|switch|case|default|defer|placeholder|loading|error)\b\s*')
def ad_paren(h, i):
    """index of the ')' closing the '(' at i (quotes respected)."""
    d, q = 0, None
    for j in range(i, len(h)):
        c = h[j]
        if q:
            if c == q: q = None
        elif c in '"\'`': q = c
        elif c == '(': d += 1
        elif c == ')':
            d -= 1
            if d == 0: return j
    return len(h) - 1

def ad_title(expr):
    """[title]="'DHG İlaç ' + (receivedData?.ID ? 'Düzenleme' : 'Ekleme')" -> 'DHG İlaç Ekleme / Düzenleme'."""
    lits = re.findall(r"'([^']*)'", expr or '')
    if not lits: return ''
    if len(lits) >= 3 and '?' in expr: return f'{lits[0].strip()} {lits[2].strip()} / {lits[1].strip()}'.strip()
    return ' '.join(x.strip() for x in lits if x.strip())

def ad_tag(t):
    if re.match(r'<app-dialog-header\b', t):                 # the dialog's title component -> a heading the template reader sees
        m = re.search(r'''\[title\]\s*=\s*"([^"]*)"|(?<![\w\[.-])title\s*=\s*"([^"]*)"''', t)
        ttl = (ad_title(m.group(1)) if m.group(1) is not None else m.group(2)) if m else ''
        return (f'<h2>{ttl}</h2>' if ttl else '') + t
    if re.search(r'(?<![\[\w.-])matTooltip\s*=', t) and not re.search(r'(?<![\[\w.-])title\s*=', t): t = re.sub(r'(?<![\[\w.-])matTooltip(\s*=)', r'title\1', t, 1)
    if '[attr.aria-label]' in t and not re.search(r'(?<![\[\w.-])aria-label\s*=', t):
        t = re.sub(r'''\[attr\.aria-label\]\s*=\s*"'([^']*)'[^"]*"''', lambda m: f'aria-label="{m.group(1).strip(" ,")}"', t)
    return t

def ad_tpl(h):
    """a CM Admin template (Angular 17+) for ng_template: @if / @else if / @else / @for / @switch blocks -> <cfblock *ngIf="..">, matTooltip ->
    title, [attr.aria-label]="'X, ' + .." -> aria-label, <mat-icon>edit</mat-icon> -> <nb-icon icon="edit">, the dialog header's title ->
    <h2>. Newlines are kept, so line numbers stay right."""
    out, i, n, st, chain = [], 0, len(h), [], None        # st: open blocks (conditions of their if-chain, switch expression)
    submit = None                                          # <form (ngSubmit)="save()">: its submit button runs save()
    while i < n:
        c = h[i]
        if h.startswith('<!--', i):
            j = h.find('-->', i); j = n if j < 0 else j + 3; out.append(h[i:j]); i = j; continue
        if c == '<' and i + 1 < n and (h[i + 1].isalpha() or h[i + 1] == '/'):
            mi = re.compile(r'<mat-icon\b([^>]*)>\s*([\w-]+)\s*</mat-icon\s*>').match(h, i)
            if mi: out.append(f'<nb-icon{mi.group(1)} icon="{mi.group(2)}"></nb-icon>' + '\n' * mi.group(0).count('\n')); i = mi.end(); continue
            j, q = i + 1, None
            while j < n:
                ch = h[j]
                if q:
                    if ch == q: q = None
                elif ch in '"\'': q = ch
                elif ch == '>': break
                j += 1
            tg = h[i:j + 1]
            if re.match(r'<form\b', tg): submit = (re.search(r'\(ngSubmit\)\s*=\s*"([^"]*)"', tg) or [None, None])[1]
            elif re.match(r'</form\b', tg): submit = None
            elif submit and re.match(r'<button\b', tg) and re.search(r'\btype\s*=\s*"submit"', tg) and '(click)' not in tg: tg = tg[:-1] + f' (click)="{submit}">'
            if re.match(r'<(?:button|a)\b', tg) and not re.search(r'(?<![\[\w.-])(?:title|aria-label|matTooltip)\s*=', tg):
                e_ = re.compile(r'</(?:button|a)\s*>').search(h, j, j + 800)          # {{ isSaving ? 'Kaydediliyor…' : 'Kaydet' }}: the last literal
                inner = h[j + 1:e_.start()] if e_ else ''
                if '{{' in inner and not ng_text(inner):
                    lits = re.findall(r"'([^'{}]+)'", ''.join(re.findall(r'\{\{(.*?)\}\}', inner, re.S)))
                    if lits: tg = tg[:-1] + f' aria-label="{lits[-1].strip()}">'
            out.append(ad_tag(tg)); i = j + 1; continue
        if h.startswith('{{', i):
            j = h.find('}}', i); j = n if j < 0 else j + 2; out.append(h[i:j]); i = j; continue
        m = AD_CF_RE.match(h, i) if c == '@' else None
        if m:
            kw, j, expr = re.sub(r'\s+', ' ', m.group(1)), m.end(), ''
            if j < n and h[j] == '(':
                k = ad_paren(h, j); expr, j = h[j + 1:k], k + 1
                while j < n and h[j] in ' \t\r\n': j += 1
            if j >= n or h[j] != '{': out.append(c); i += 1; continue      # an @ in text, not a block
            expr = re.split(r';', expr)[0].strip().replace('"', "'")         # "x; as y", "row of rows; track row.id"
            conds = None
            if kw == 'if': conds, cond = [expr], expr
            elif kw in ('else if', 'else') and chain:
                conds = chain + ([expr] if kw == 'else if' else [])
                cond = ' && '.join([f'!({x})' for x in chain] + ([expr] if kw == 'else if' else []))
            elif kw == 'case' and st and st[-1][1]: cond = f'{st[-1][1]} === {expr}'
            else: cond = ''
            st.append((conds if kw in ('if', 'else if') else None, expr if kw == 'switch' else ''))
            out.append((f'<cfblock *ngIf="{cond}">' if cond else '<cfblock>') + '\n' * h.count('\n', i, j + 1)); i, chain = j + 1, None; continue
        if c == '}' and st:
            conds, _ = st.pop(); out.append('</cfblock>'); i += 1
            k = i
            while k < n and h[k] in ' \t\r\n': k += 1
            chain = conds if conds and h.startswith('@else', k) else None
            continue
        out.append(c); i += 1
    return ''.join(out)
