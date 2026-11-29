"""C# parser (regex, no compiler): classes, methods, calls between layers, procedure names, EF / SQL table use.

One parser serves all four apps; the MM and CM Admin dialects live in domains/medical/mm/code/facts.py and domains/medical/cmadmin/code/facts.py,
E-Nabız's EF facts in en_facts below."""
import os, re

from domains.medical.cmadmin.code.facts import ad_facts, ad_refs
from domains.medical.mm.code.facts import MM_HTTP_RE, mm_api_route, mm_ef_refs, mm_facts, mm_perms, mm_route_key, mm_sql_refs
from core.text import Lines, blank, call_args, cs_layer, lit, mask_cs, mm_rel, project_of


KEYWORDS = set('if for foreach while switch catch using lock fixed return new else nameof typeof sizeof when do try finally '
               'delegate base this checked unchecked default throw await get set add remove where select from'.split())
CLASS_RE = re.compile(r'\b(class|struct|interface|enum|namespace|record)\s+([\w.]+)')
METH_RE = re.compile(r'(\w+)\s*(?:<[^<>()]*(?:<[^<>()]*>[^<>()]*)*>)?\s*\((?:[^()]|\([^()]*\))*\)\s*'
                     r'(?:where\b[^{]*|:\s*(?:base|this)\s*\((?:[^()]|\([^()]*\))*\))?\s*$')
VAR_RE = re.compile(r'\b((?:[A-Z_]\w*\.)*[A-Z_]\w*)(?:<[^;(){}=]*?>)?(?:\[\])?\??\s+(_?[A-Za-z]\w*)\s*(?=[;=,)]|\{\s*get\b)')   # fields, locals, params, properties
NEW_RE = re.compile(r'\b(\w+)\s*=\s*new\s+([\w.]+)\s*\(')
MCALL_RE = re.compile(r'(?:\bnew\s+([\w.]+)\s*\([^()]*\)|\b((?:this\.|base\.)?[A-Za-z_][\w.]*?))\s*\.\s*(\w+)\s*(?:<[^<>()]*(?:<[^<>()]*>)?[^<>()]*>)?\s*\(')
BCALL_RE = re.compile(r'(?<![\w.])(\w+)\s*(?:<[^<>()]*(?:<[^<>()]*>)?[^<>()]*>)?\s*\(')
API_RE = re.compile(r'\b(Get|Post|GetList|GetInATask|GetListMoreTimeout|GetCollection|GetAsync|PostAsync|GetListAsync)\s*<[^()]*?>\s*\(')
EXEC_RE = re.compile(r'\b(Execute\w*)\s*(?:<[^()]*?>)?\s*\(')
ADO_EXEC = {'ExecuteReader', 'ExecuteNonQuery', 'ExecuteScalar', 'ExecuteXmlReader', 'ExecuteReaderAsync', 'ExecuteNonQueryAsync'}
VIEW_RE = re.compile(r'\b(PartialView|View)\s*\(')
PCONST_RE = re.compile(r'\b(\w*ProcedureName)\s*\.\s*(\w+)\b')
PROC_LIT_RE = re.compile(r'^(?:\w+\.)?\w*PCK_\w+\.\w+$', re.I)
PCONST_DEF_RE = re.compile(r'public\s+(?:static\s+)?(?:const\s+|readonly\s+)?string\s+(\w+)\s*(?:=>\s*|\{\s*get\s*\{\s*return\s+|=\s*)"([^"]+)"')
SKIP_TYPES = set('String Convert Math List Dictionary DateTime Guid Task Enumerable Console Encoding Regex Path File Directory '
                 'Int32 Int64 Decimal Double Boolean Array JsonConvert Json Object Type HttpContext Session Request Response '
                 'ViewBag ViewData TempData Url Html Server StringBuilder Exception Thread TimeSpan Environment Activator'.split())

def parse_cs(rel, text, ad=False):
    defs, refs = [], []
    masked = mask_cs(text)
    line = Lines(text)
    if os.path.basename(rel).lower().endswith('procedurename.cs'):
        cm = re.search(r'\bclass\s+(\w+)', masked)
        live = re.sub(r'(?m)^[ \t]*//[^\n]*|/\*.*?\*/', lambda m: blank(m.group(0)), text, flags=re.S)   # skip commented-out constants
        for m in PCONST_DEF_RE.finditer(live):
            defs.append(('pconst', '', cm.group(1) if cm else 'ProcedureName', m.group(1), line(m.start()), m.group(2)))
        return defs, refs
    varmap = {}
    for m in VAR_RE.finditer(masked):
        if m.group(1) not in ('return', 'else'): varmap.setdefault(m.group(2), m.group(1))
    for m in NEW_RE.finditer(masked): varmap[m.group(1)] = m.group(2)
    proj = project_of(rel)
    en = proj.startswith('ENabizWeb')
    mmf = mm_rel(rel)
    tent, dbset = {}, {}       # E-Nabız: class -> TEntity of its generic base; DbSet property -> entity
    if en:
        defs += en_facts(rel, text, masked, line, varmap, tent, dbset)
    adb = {}                   # CM Admin: repository class -> entity of its BaseRepository<E>
    if ad:
        defs += ad_facts(rel, text, masked, line)
        adb = {d[2]: d[5] for d in defs if d[0] == 'adbase'}
    croute, consts = {}, {}    # MM: class -> [Route("api/[controller]/[action]")]; const string X = ".." of the file (PermissionList)
    if mmf:
        defs += mm_facts(rel, text, masked, line)
        for m in re.finditer(r'\[\s*Route\s*\(\s*"([^"]*)"\s*\)\s*\]\s*(?:\[[^\]]*\]\s*)*(?:public\s+)?(?:abstract\s+|sealed\s+)?class\s+(\w+)', text): croute[m.group(2)] = m.group(1)
        consts = dict(re.findall(r'\bconst\s+string\s+(\w+)\s*=\s*"([^"]*)"', text))
    stack, last, methods = [], 0, []
    for t in re.finditer(r'[{};]', masked):
        c, pos = t.group(0), t.start()
        header = masked[last:pos]
        top = stack[-1] if stack else None
        if c == '{':
            cm = CLASS_RE.search(header)
            if cm and cm.group(1) in ('class', 'struct', 'interface', 'record'):
                stack.append(('class', cm.group(2)))
            elif cm and cm.group(1) == 'namespace': stack.append(('ns',))
            elif top and top[0] == 'class' and (mm := METH_RE.search(header)) and mm.group(1) not in KEYWORDS \
                    and '=' not in (re.sub(r'\[[^\[\]]*\]', ' ', header[:mm.start()]) if mmf else header[:mm.start()]).replace('=>', ''):   # MM: [Attr(Name = x)] above the action
                stack.append(('method', top[1], mm.group(1), last + mm.start(1)))
            else: stack.append(('block',))
        elif c == '}':
            if stack:
                e = stack.pop()
                if e[0] == 'method': methods.append((e[1], e[2], e[3], pos))
        elif top and top[0] == 'class' and '=>' in header:
            mm = METH_RE.search(header[:header.index('=>')])
            if mm and mm.group(1) not in KEYWORDS and '=' not in header[:mm.start()]:
                methods.append((top[1], mm.group(1), last + mm.start(1), pos))
        last = t.end()
    for cls, name, start, end in methods:
        layer = cs_layer(rel, cls)
        route = ''
        if (en or ad) and layer == 'api':        # [HttpGet("{id}/Send")] above the action: "GET {id}/Send"
            pre = text[max([e_ for c_, n_, s_, e_ in methods if e_ < start] or [0]):start]
            if ad: pre = re.sub(r'(?m)^\s*//[^\n]*', '', pre)       # CM Admin: //[HttpPost("X")] left above an action
            hm = list(re.finditer(r'\[\s*Http(Get|Post|Put|Delete|Patch)\s*(?:\(\s*(?:"([^"]*)"[^)]*)?\))?\s*\]', pre))
            if hm: route = f'{hm[-1].group(1).upper()} {hm[-1].group(2) or ""}'.strip()
        if mmf and layer in ('api', 'web'):
            pre = re.sub(r'(?m)^\s*//[^\n]*', '', text[max([e_ for c_, n_, s_, e_ in methods if e_ < start] or [0]):start])
            if layer == 'api': route = mm_api_route(proj, cls, name, croute.get(cls), pre)
            else: route = mm_perms(pre, text[start:end], consts)
        defs.append((layer, proj, cls, name, line(start), route))
        src = (layer, proj, cls, name)
        body, ob = masked[start:end], text[start:end]
        seen = set()
        def add(rt, a, b, c, pos):
            k = (rt, a, b, c)
            if k not in seen:
                seen.add(k); refs.append(src + (rt, a, b, c, line(start + pos)))
        for m in MCALL_RE.finditer(body):
            if m.group(1): typ, recv = m.group(1), ''
            else:
                recv = re.sub(r'^(this|base)\.', '', m.group(2))
                typ = varmap.get(recv) or (recv if recv[:1].isupper() else None)
            if typ and typ.split('.')[-1] not in SKIP_TYPES:
                add('call', typ, m.group(3), recv, m.start())
        for m in BCALL_RE.finditer(body):
            n = m.group(1)
            if n not in KEYWORDS and n != name and not body[max(0, m.start() - 4):m.start()].rstrip().endswith('new'):
                add('self', n, '', '', m.start())
        if layer == 'web':
            for m in API_RE.finditer(body) if not mmf else ():
                args, _ = call_args(body, ob, m.end() - 1)
                a = [lit(ob, s) for s in args[:3]]
                a += [None] * (3 - len(a))
                if m.group(1).startswith('Post') and a[0] and a[1]: ctrl, meth = a[0], a[1]
                else: ctrl, meth = (a[2] or ''), a[0]
                add('api', ctrl, meth or '?', m.group(1), m.start())
            for m in VIEW_RE.finditer(body):
                args, _ = call_args(body, ob, m.end() - 1)
                v = lit(ob, args[0]) if args else None
                add('view', v or name, cls[:-10], '', m.start())
        for m in EXEC_RE.finditer(body) if not en and not mmf and not ad else ():     # E-Nabız: anonymous "BEGIN X(..)" blocks, read below; MM: mm_sql_refs; CM Admin: ad_refs
            if m.group(1) in ADO_EXEC: continue
            args, _ = call_args(body, ob, m.end() - 1)
            if not args: continue
            a0 = ob[args[0][0]:args[0][1]].strip()
            v = lit(ob, args[0])
            pc = PCONST_RE.fullmatch(a0)
            if v is None and not pc and re.fullmatch(r'\w+', a0):   # local variable holding the name
                vm = re.search(r'\b' + a0 + r'\s*=\s*(?:@?"([^"]+)"|(\w*ProcedureName)\s*\.\s*(\w+))', ob)
                if vm: v = vm.group(1); pc = vm if vm.group(2) else None
            if v: add('proc', v, 'exec', '', m.start())
            elif pc: add('pconst', pc.group(pc.re.groups - 1), pc.group(pc.re.groups), 'exec', m.start())
            else: add('proc', '?', 'exec', a0[:60], m.start())
        for m in PCONST_RE.finditer(ob) if not mmf and not ad else (): add('pconst', m.group(1), m.group(2), 'ref', m.start())
        for m in re.finditer(r'"([^"\s]{5,120})"', ob) if not mmf and not ad else ():
            if PROC_LIT_RE.match(m.group(1)): add('proc', m.group(1), 'ref', '', m.start())
        if mmf:
            for m in MM_HTTP_RE.finditer(body):        # PostMethod<T>(req, TransferOperations.CreateTransfer(), _apiUrl): route constant -> API action
                args, _ = call_args(body, ob, m.end() - 1)
                for s_, e_ in args:
                    om = re.search(r'\b([A-Z]\w*)\s*\.\s*(\w+)\s*\(', ob[s_:e_])
                    lv = lit(ob, (s_, e_))
                    if om: add('mmop', om.group(1), om.group(2), m.group(1), m.start()); break
                    if lv and '/' in lv: add('mmroute', mm_route_key(lv), '', m.group(1), m.start()); break
            for m in re.finditer(r'\b(\w*Procedures)\s*\.\s*(\w+)\b', body): add('mmcref', m.group(1), m.group(2), '', m.start())
            for r_ in mm_sql_refs(ob): add(*r_)
            for r_ in mm_ef_refs(body): add(*r_)
        if ad:
            for r_ in ad_refs(body, ob, cls, varmap, adb): add(*r_)
        if en:
            for m in re.finditer(r'@?"((?:[^"]|"")*)"', ob):     # "BEGIN ENABIZ.PREPARE_901(:p1); END;" / "BEGIN {0}(..)" + string.Format(.., Constant.X)
                pm = re.search(r'(?i)\bBEGIN\s+([\w$.{}]+)\s*\(', m.group(1))
                if not pm: continue
                if '{' in pm.group(1):
                    cm = re.search(r'\bConstant\s*\.\s*(\w+)', ob[m.end():m.end() + 300])
                    if cm: add('pconst', 'Constant', cm.group(1), 'sql', m.start())
                else: add('proc', pm.group(1).upper(), 'sql', '', m.start())
            if layer == 'dal' and 'Configur' not in cls:        # EF: entities the method touches (not the mapping classes) (generic args, DbSet properties, the base Queryable/Table) -> tables
                ents = set(re.findall(r'(?:<|,)\s*(?:\w+\.)*([A-Z]\w*)\s*(?=[,>])', body))
                ents |= {e for p, e in dbset.items() if re.search(rf'\b{p}\b', body)}
                if re.search(r'\b(?:Queryable|Table)\b', body) and tent.get(cls): ents.add(tent[cls])
                w = 'w' if re.search(r'\.\s*(?:Add|AddRange|AddAsync|AddRangeAsync|Update|UpdateRange|Remove|RemoveRange)\s*\(|ExecuteSqlCommand|SaveChanges', body) else 'r'
                for x in sorted(ents): add('ef', x, w, '', 0)
    return defs, refs

def gen_split(s):
    out, d, st = [], 0, 0
    for i, c in enumerate(s):
        if c == '<': d += 1
        elif c == '>': d -= 1
        elif c == ',' and d == 0: out.append(s[st:i]); st = i + 1
    return [x.strip() for x in out + [s[st:]] if x.strip()]

def en_facts(rel, text, masked, line, varmap, tent, dbset):
    """E-Nabız C# facts beside the method parse: base classes (inherited methods), the Repository property of generic application
    services, EF entity -> table (EntityConfiguration ToTable / Constant.DatasetTable), schema and proc name constants (Constant.cs)."""
    defs = []
    for m in re.finditer(r'\bclass\s+(\w+)\s*(<[^>{]*>)?\s*:\s*([^{]+)\{', masked):
        cls = m.group(1)
        if m.group(2): defs.append(('genparams', project_of(rel), cls, '', line(m.start()), ','.join(gen_split(m.group(2)[1:-1]))))
        for i, b in enumerate(gen_split(re.split(r'\bwhere\b', m.group(3))[0])):
            name = re.sub(r'<.*', '', b, flags=re.S).split('.')[-1].strip()
            args = [a.split('.')[-1] for a in gen_split(b[b.index('<') + 1:b.rindex('>')])] if '<' in b and '>' in b else []
            if 'Configur' in cls + name and args and i == 0:
                nx = re.compile(r'\bclass\s+\w+').search(masked, m.end())
                tm = re.search(r'\.ToTable\(\s*(?:"(\w+)"|Constant\s*\.\s*DatasetTable\(\s*(?:[\w.]*\.)?DatasetType\s*\.\s*(\w+)\s*\))\s*(?:,\s*(?:"(\w+)"|Constant\s*\.\s*(\w+)))?\s*\)', text[m.start():nx.start() if nx else len(text)])
                if tm: defs.append(('eftable', cls, args[0], tm.group(1) or '@' + tm.group(2), line(m.start() + tm.start()), tm.group(3) or tm.group(4) or ''))
                body = text[m.start():nx.start() if nx else len(text)]
                for st in re.split(r';', body):       # builder.Property(s => s.X).HasColumnName("COL") / HasKey / HasOne(..).WithMany(..).HasForeignKey(..)
                    ln = line(m.start() + body.find(st))
                    pc = re.search(r'\.Property\(\s*(\w+)\s*=>\s*\1\.(\w+)\s*\)[\s\S]*?\.HasColumnName\(\s*"(\w+)"', st)
                    if pc: defs.append(('efcol', cls, pc.group(2), pc.group(3), ln, ''))
                    hk = re.search(r'\.HasKey\(\s*(\w+)\s*=>\s*(?:\1\.(\w+)|new\s*\{([^}]*)\})', st)
                    if hk: defs.append(('efkey', cls, '', ','.join(re.findall(r'\.(\w+)', hk.group(3) or '')) or hk.group(2), ln, ''))
                    hr = re.search(r'\.Has(One|Many)\(\s*(\w+)\s*=>\s*\2\.(\w+)\s*\)', st)
                    if hr:
                        fk = re.search(r'\.HasForeignKey(?:<\w+>)?\(\s*(\w+)\s*=>\s*(?:\1\.(\w+)|new\s*\{([^}]*)\})', st)
                        defs.append(('efrel', cls, hr.group(3), hr.group(1).lower(), ln, (fk.group(2) or ','.join(re.findall(r'\.(\w+)', fk.group(3) or ''))) if fk else ''))
            if re.match(r'I[A-Z]', name): continue
            defs.append(('inherit', project_of(rel), cls, name, line(m.start()), ','.join(args)))
            rp = [a for a in args if re.fullmatch(r'I\w+Repository', a)]
            if rp: varmap['Repository'] = rp[-1]
            if args and i == 0: tent[cls] = args[0]
    for pm in re.finditer(r'\b(\w+)\s*=>\s*Context\s*\.\s*Set\s*<\s*(?:\w+\.)*(\w+)\s*>', masked): dbset[pm.group(1)] = pm.group(2)
    if project_of(rel) == 'ENabizWeb.Domain':       # entity properties: the type of a navigation property (HasOne(s => s.X)) names the related entity
        for cm in re.finditer(r'\bclass\s+(\w+)[^{;]*\{', masked):
            nx = re.compile(r'\bclass\s+\w+').search(masked, cm.end())
            for pm in re.finditer(r'\bpublic\s+(?:virtual\s+)?([\w.]+(?:<[\w.]+>)?\??)\s+(\w+)\s*\{\s*get', masked[cm.end():nx.start() if nx else len(masked)]):
                defs.append(('efprop', '', cm.group(1), pm.group(2), 0, re.sub(r'^.*<([\w.]+)>$', r'\1', pm.group(1)).split('.')[-1].rstrip('?')))
    if os.path.basename(rel) == 'Constant.cs':
        sch = dict(re.findall(r'\b(\w+)\s*=>\s*"(\w+)"', text))
        for k, v in sch.items(): defs.append(('pconst', '', 'Constant', k, 1, v))
        for m in re.finditer(r'\b(\w+)\s*=\s*string\.Format\(\s*"\{0\}\.\{1\}"\s*,\s*(\w+)\s*,\s*"(\w+)"\s*\)', text):
            defs.append(('pconst', '', 'Constant', m.group(1), line(m.start()), f'{sch.get(m.group(2), m.group(2))}.{m.group(3)}'))
        for m in re.finditer(r'\bconst\s+string\s+(\w+)\s*=\s*"([^"]+)"', text): defs.append(('pconst', '', 'Constant', m.group(1), line(m.start()), m.group(2)))
        for m in re.finditer(r'case\s+DatasetType\s*\.\s*(\w+)\s*:\s*return\s+"(\w+)"', text): defs.append(('dstable', '', 'DatasetType', m.group(1), line(m.start()), m.group(2)))
    return defs
