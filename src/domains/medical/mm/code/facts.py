"""MM (DEMO.MM.CP.2.0 back end, DEMO.MM.CP.2.0.WEB DepoPlus web): its C# dialect (routes, permissions, EF and SQL
table use) and its .sql files."""
import bisect, re

from core.parsers.plsql import DECL_RE, FK_RE, READ_RE, SQL_TOK, WRITE_RE, cols_of, joins_in
from core.parsers.razor_js import paren_end
from core.text import CS_TOK, Lines, MM_SCHEMAS, blank, mm_name, project_of


# web: MVC action -> PostMethod<T>(req, XOperations.M(), url) -> "api/ctrl/Action" -> Demo.MM.Service.* [Route("api/[controller]/[action]")];
# legacy WCF: IXService -> ServiceImplementations.XService -> *BoundedContext ApplicationService -> Data (EF6).
# Data: EF (IEntityTypeConfiguration / EntityTypeConfiguration ToTable, DbSet properties), Dapper SQL text (DapperStringSqlQueries),
# ADO procs (CommandText = "STK_DEPO.X"), Procedures.X constants (UTS); .sql files: DDL (tables, FKs) and package bodies.
MM_HTTP_RE = re.compile(r'\b(Post|Get|Put|Delete)Method\s*<[^()]*?>\s*\(')
MM_CTX_RE = re.compile(r'\b(\w*(?:[cC]ontext|Ctx))\s*\.\s*(?:Set\s*<\s*(?:\w+\.)*(\w+)\s*>\s*\(|(\w+)\b(?!\s*[(<]))')
MM_CTX_SKIP = frozenset('Database ChangeTracker Model Configuration ConnStr ContextId'.split())

def mm_route_key(s):
    """'/api/Transfer/CreateTransfer?x=..' / $"api/Erp/X?w={id}" -> 'api/transfer/createtransfer'."""
    s = re.sub(r'\{[^}]*\}', '{x}', s.split('?')[0]).strip().strip('/').lower()
    return re.sub(r'/+', '/', s)

def mm_api_route(proj, cls, name, tpl, pre):
    """API action route: class [Route] template (default api/[controller]/[action]) + [HttpX("t")] / [Route("t")] on the action."""
    hm = list(re.finditer(r'\[\s*(?:Http\w+|Route)\s*\(\s*"([^"]*)"', pre))
    t = (tpl if tpl is not None else 'api/[controller]/[action]') if proj != 'DepoPlus.Service.ServiceImplementations' else ''
    if not t: return ''
    t = t.replace('[controller]', cls[:-10] if cls.endswith('Controller') else cls)
    t = t.replace('[action]', name) if '[action]' in t else t + ('' if hm else '/' + name)
    if hm and hm[-1].group(1): t = t.rstrip('/') + '/' + hm[-1].group(1)
    return mm_route_key(t)

def mm_perms(pre, body, consts):
    """MVC action rights: [DepoPlusAuthentication(.. PermissionList = "A,B" + C .., RequireAdministrationRights = true)] -> 'perm=A,B';
    AuthList.Any(x => x.PROPERTY_KOD == "X") checks in the body -> 'chk=X'. DeveloperRight (super user) is left out."""
    out = []
    for m in re.finditer(r'\[\s*DepoPlusAuthentication\s*\(([^\]]*)\)\s*\]', pre):
        a = m.group(1)
        pm = re.search(r'PermissionList\s*=\s*', a)
        if not pm or not re.search(r'RequireAdministrationRights\s*=\s*true', a): continue
        ex = re.split(r',(?=\s*\w+\s*=)', re.sub(r'"[^"]*"', lambda q: q.group(0).replace(',', '\x00'), a[pm.end():]))[0].replace('\x00', ',')
        val = ''.join(consts.get(p.strip(), '') if not p.strip().startswith('"') else p.strip().strip('"') for p in ex.split('+'))
        codes = [c.strip() for c in val.split(',') if c.strip() and c.strip() != 'DeveloperRight']
        if codes: out.append('perm=' + ','.join(codes))
    chk = [c for c in dict.fromkeys(re.findall(r'PROPERTY_KOD\s*==\s*"([^"]+)"', body)) if c != 'DeveloperRight']
    if chk: out.append('chk=' + ','.join(chk))
    return ';'.join(out)

def mm_sql_text(ob):
    """the string literals of a C# method joined in order (interpolation holes -> X, -- comments dropped), uppercased, with a map
    back to the literal positions: [(sql offset, code offset)]."""
    parts, pos, n = [], [], 0
    for m in CS_TOK.finditer(ob):
        s = m.group(0)
        if s[0] in "/'": continue
        q = s.index('"')
        body = s[q + 1:-1]
        if '$' in s[:q]: body = re.sub(r'\{\{|\}\}', ' ', body); body = re.sub(r'\{[^{}]*\}', ' X ', body)
        body = re.sub(r'--[^\n]*', ' ', body.replace('""', '"') if '@' in s[:q] else body.replace('\\n', ' ').replace('\\t', ' '))
        pos.append((n, m.start())); parts.append(body + ' '); n += len(body) + 1
    return ''.join(parts).upper(), pos

MM_QUAL_RE = re.compile(r'(?<![\w.$#])([A-Z_][A-Z0-9_]*)\s*\.\s*([A-Z_][A-Z0-9_$#]*)(?:\s*\.\s*([A-Z_][A-Z0-9_$#]*))?')
MM_BARE_RE = re.compile(r'(?<![\w.$#])([TV]_[A-Z0-9_$#]+)\b(?!\s*\.)')
def mm_sql_scan(sql):
    """SQL text (uppercased) -> [(kind, a, b, offset)]: tab (SCHEMA.TABLE, w/r), bare (T_X with no schema, w/r), proc (SCHEMA.[PKG.]NAME( ),
    join (a.COL = b.COL between two tables of one statement, aliases resolved)."""
    out, quals, bares = [], {}, set()
    def use(s, e):
        pre = sql[max(0, s - 3000):s]
        if pre.rstrip().endswith(','):
            while (p2 := re.sub(r'\([^()]*\)', ' X ', pre)) != pre: pre = p2
        if WRITE_RE.search(pre[-60:]): return 'w'
        return 'r' if READ_RE.search(pre) else None
    for m in MM_QUAL_RE.finditer(sql):
        s1, s2, s3 = m.groups()
        call = sql[m.end():m.end() + 3].lstrip().startswith('(') or re.match(r'\s*FROM\s+DUAL\b', sql[m.end():m.end() + 20])
        if s1 not in MM_SCHEMAS and not (s1.startswith(('PCK_', 'PKG_')) and not s3): continue
        if re.match(r'SEQ_|NEXTVAL$|CURRVAL$', s3 or s2) or s2.startswith('SEQ_'): continue
        u = use(m.start(), m.end())
        if call and not u or s3:
            if not u: out.append(('proc', mm_name(*[x for x in m.groups() if x]), 'sql', m.start()))
            continue
        if u and s1 in MM_SCHEMAS:
            t = mm_name(s1, s2); quals.setdefault(s2, t); out.append(('tab', t, u, m.start()))
    for m in MM_BARE_RE.finditer(sql):
        if sql[max(0, m.start() - 1)] == '.' or m.group(1) in quals: continue
        u = use(m.start(), m.end())
        if u: bares.add(m.group(1)); out.append(('bare', m.group(1), u, m.start()))
    if quals or bares:
        pos = 0
        for stmt in sql.split(';'):
            for (t1, c1, t2, c2), p in joins_in(stmt, frozenset(quals) | frozenset(bares), MM_SCHEMAS):
                out.append(('join', f'{quals.get(t1, "?." + t1)}.{c1}', f'{quals.get(t2, "?." + t2)}.{c2}', pos + p))
            pos += len(stmt) + 1
    return out

def mm_sql_refs(ob):
    """refs of one MM method: tables / procs / joins in its SQL text, ADO proc names (CommandText = "STK_DEPO.X")."""
    sql, pos = mm_sql_text(ob)
    out = []
    starts = [p[0] for p in pos]
    at = lambda o: pos[bisect.bisect_right(starts, o) - 1][1] if pos else 0
    for m in re.finditer(r'"\s*((?:[A-Za-z_]\w*\.){1,2}[A-Za-z_][\w$#]*)\s*"', ob):        # a literal that is just a proc name
        p = m.group(1).split('.')
        if m.group(1) != m.group(1).upper(): continue        # "DepoPlus.ItemCode": a dictionary key, not a proc
        if (p[0] in MM_SCHEMAS or p[0].startswith(('PCK_', 'PKG_')) and len(p) == 2) and not re.match(r'[TV]_|SEQ_|NEXTVAL$|CURRVAL$', p[-1]):
            out.append(('mmproc', mm_name(*p), 'exec', '', m.start()))
    if not re.search(r'\b(?:SELECT|INSERT|UPDATE|DELETE|MERGE|BEGIN|FROM|CALL)\b', sql): return out
    for k, a, b, o in mm_sql_scan(sql):
        rt = {'tab': 'mmsqlt', 'bare': 'mmtab', 'proc': 'mmproc', 'join': 'mmjoin'}[k]
        out.append((rt, a, b, '', at(o)))
    return out

def mm_ef_refs(body):
    """EF use in a method: _dbContext.StockCards / _context.Set<Item>() -> ('mmef', DbSet property | entity, p | e, w | r).
    w when the statement adds / updates / removes / attaches, or the queried entity is changed and saved later in the method (guess)."""
    out, seen = [], set()
    save = re.search(r'SaveChanges', body)
    for m in MM_CTX_RE.finditer(body):
        ent, prop = m.group(2), m.group(3)
        if prop in MM_CTX_SKIP or not (ent or prop) or prop and not prop[:1].isupper() or m.group(1).lower().endswith(('httpcontext', 'actioncontext', 'filtercontext')): continue
        e = body.find(';', m.end())
        st = body[m.end():e if e > 0 else len(body)]
        w = bool(re.search(r'\.\s*(?:Add|AddRange|AddAsync|Update|UpdateRange|Remove|RemoveRange|Attach)\s*\(', st))
        if not w and save:
            vm = re.search(r'(?:\bvar|[\w<>\[\]?.]+)\s+(\w+)\s*=\s*(?:await\s+)?$', body[max(0, m.start() - 80):m.start()])
            w = bool(vm and 'AsNoTracking' not in st and re.search(rf'\b{vm.group(1)}\s*\.\s*\w+\s*=(?!=)', body[e:]))
        k = (ent or prop, w)
        if k in seen: continue
        seen.add(k); out.append(('mmef', ent or prop, 'e' if ent else 'p', 'w' if w else 'r', m.start()))
    return out

def mm_facts(rel, text, masked, line):
    """MM C# facts beside the method parse: EF entity -> table (mapping classes, [Table]), columns, keys, relations (mapping classes
    and OnModelCreating), DbSet properties, entity navigation property types, route constants (XOperations), proc name constants."""
    defs, proj = [], project_of(rel)
    live = CS_TOK.sub(lambda m: blank(m.group(0)) if m.group(0)[0] == '/' else m.group(0), text)     # comments out, strings kept
    classes = [(m.start(), m.group(1)) for m in re.finditer(r'\bclass\s+(\w+)', masked)]
    cls_at = lambda p: next((c for s, c in reversed(classes) if s <= p), '')
    def rel_of(ent, st, ln):
        hr = re.search(r'\.Has(One|Many|Required|Optional)\s*(?:<\s*\w+\s*>)?\(\s*(\w+)\s*=>\s*\2\.(\w+)\s*\)', st)
        if not hr: return
        fk = re.search(r'\.HasForeignKey(?:<\s*(?:\w+\.)*(\w+)\s*>)?\(\s*(\w+)\s*=>\s*(?:\2\.(\w+)|new\s*\{([^}]*)\})', st)
        mk = re.search(r'MapKey\(\s*"(\w+)"', st)
        pk = re.search(r'\.HasPrincipalKey(?:<\w+>)?\(\s*(\w+)\s*=>\s*\1\.(\w+)', st)
        f = (fk.group(3) or ','.join(re.findall(r'\.(\w+)', fk.group(4) or ''))) if fk else ('=' + mk.group(1) if mk else '')
        kd = 'many' if hr.group(1) == 'Many' else 'one'
        if kd == 'one' and fk and fk.group(1) and fk.group(1) != ent: kd = 'onefk'      # WithOne().HasForeignKey<Other>(..): the FK is on the other side
        defs.append(('mmrel', proj, ent, hr.group(3), ln, f'{kd}|{f}|{pk.group(2) if pk else ""}'))
    for m in re.finditer(r'\bclass\s+(\w+)\s*:\s*I?EntityTypeConfiguration\s*<\s*(?:\w+\.)*(\w+)\s*>', masked):
        nx = re.compile(r'\bclass\s+\w+').search(masked, m.end())
        end = nx.start() if nx else len(text)
        body = live[m.start():end]
        tm = re.search(r'\bToTable\(\s*"([\w$#]+)"(?:\s*,\s*"(\w+)")?\s*\)', body)
        if tm:
            t = tm.group(1) if tm.group(2) else tm.group(1).split('.')[-1]
            s = tm.group(2) or (tm.group(1).split('.')[0] if '.' in tm.group(1) else '')
            defs.append(('mmtable', proj, m.group(1), m.group(2), line(m.start() + tm.start()), mm_name(s, t) if s else '?.' + t.upper()))
        off = 0
        for st in body.split(';'):
            ln = line(m.start() + off); off += len(st) + 1
            if tm and st.find('ToTable') > 0 and off - len(st) - 1 > tm.end(): break        # a second ToTable: an owned / nested builder
            pc = re.search(r'\.Property\(\s*(\w+)\s*=>\s*\1\.(\w+)\s*\)[\s\S]*?\.HasColumnName\(\s*"(\w+)"', st)
            if pc: defs.append(('mmcol', proj, m.group(2), pc.group(2), ln, pc.group(3)))
            hk = re.search(r'\.HasKey\(\s*(\w+)\s*=>\s*(?:\1\.(\w+)|new\s*\{([^}]*)\})', st)
            if hk: defs.append(('mmkey', proj, m.group(2), ','.join(re.findall(r'\.(\w+)', hk.group(3) or '')) or hk.group(2), ln, ''))
            rel_of(m.group(2), st, ln)
    for m in re.finditer(r'\bmodelBuilder\s*\.\s*Entity\s*<\s*(?:\w+\.)*(\w+)\s*>\s*\(\s*\)([^;]*);', live):    # OnModelCreating
        rel_of(m.group(1), m.group(2), line(m.start()))
        tm = re.search(r'\.ToTable\(\s*"([\w$#]+)"(?:\s*,\s*"(\w+)")?', m.group(2))
        if tm: defs.append(('mmtable', proj, '', m.group(1), line(m.start()), mm_name(tm.group(2), tm.group(1)) if tm.group(2) else '?.' + tm.group(1).upper()))
    for m in re.finditer(r'\[\s*Table\s*\(\s*"([\w.$#]+)"(?:\s*,\s*Schema\s*=\s*"(\w+)")?\s*\)\s*\]\s*(?:\[[^\]]*\]\s*)*public\s+(?:partial\s+)?class\s+(\w+)', live):
        p = m.group(1).split('.')
        defs.append(('mmtable', proj, '', m.group(3), line(m.start()), mm_name(m.group(2) or p[0], p[-1]) if m.group(2) or len(p) > 1 else '?.' + p[-1].upper()))
    for m in re.finditer(r'\[\s*Column\s*\(\s*"(\w+)"[^\]]*\]\s*public\s+[\w<>?.\[\]]+\s+(\w+)', live):
        defs.append(('mmcol', proj, cls_at(m.start()), m.group(2), line(m.start()), m.group(1)))
    for m in re.finditer(r'\bI?DbSet\s*<\s*([\w.]+)\s*>\s+(\w+)', masked):
        defs.append(('mmdbset', proj, cls_at(m.start()), m.group(2), line(m.start()), m.group(1).split('.')[-1]))
    if proj.endswith('.Domain') or '/Model/' in rel or '/Domain/' in rel:       # navigation property types (HasOne(x => x.Item) -> Item)
        for m in re.finditer(r'\bpublic\s+(?:virtual\s+)?((?:\w+\.)*\w+(?:<\s*(?:\w+\.)*\w+\s*>)?\??)\s+(\w+)\s*\{\s*get', masked):
            defs.append(('mmprop', proj, cls_at(m.start()), m.group(2), 0, re.sub(r'^.*<\s*([\w.]+)\s*>$', r'\1', m.group(1)).split('.')[-1].rstrip('?')))
    for m in re.finditer(r'\bpublic\s+static\s+string\s+(\w+)\s*\([^)]*\)\s*(?:=>\s*|\{\s*return\s+)\$?@?"([^"]*)"', live):     # XOperations.CreateTransfer() => "api/transfer/CreateTransfer"
        if '/' in m.group(2): defs.append(('mmop', proj, cls_at(m.start()), m.group(1), line(m.start()), mm_route_key(m.group(2))))
    for m in re.finditer(r'\bconst\s+string\s+(\w+)\s*=\s*"((?:\w+\.){1,2}\w+)"', live):       # Procedures.PrepareUTSNEW = "PKG_DEPOPLUS_UTS.X"
        if re.search(r'(?i)PCK_|PKG_|^MM_', m.group(2)): defs.append(('mmconst', proj, cls_at(m.start()), m.group(1), line(m.start()), m.group(2).upper()))
    return defs

def parse_mm_sql(rel, text):
    """MM .sql scripts beside the code: CREATE TABLE (columns, FKs), ALTER TABLE ADD, CREATE VIEW, PACKAGE BODY procedures (tables they
    read / write, joins). Names are SCHEMA.OBJECT (old DepoPlus schema names folded into MM_*)."""
    defs, refs = [], []
    masked = SQL_TOK.sub(lambda m: blank(m.group(0)), text).upper()
    line = Lines(text)
    for m in re.finditer(r'CREATE\s+(?:GLOBAL\s+TEMPORARY\s+)?TABLE\s+"?(\w+)"?\s*\.\s*"?(\w+)"?\s*\(', masked):
        e = paren_end(masked, m.end())
        t = mm_name(m.group(1), m.group(2))
        cols = [c for c in re.findall(r'(?:^|,)\s*"?([A-Z_][\w$#]*)"?\s+[A-Z]', masked[m.end():e]) if c not in ('CONSTRAINT', 'PRIMARY', 'UNIQUE', 'FOREIGN', 'CHECK')]
        defs.append(('mmddl', '', 'table', t, line(m.start()), ','.join(cols)))
        for f in FK_RE.finditer(masked, m.end(), e if e > 0 else len(masked)):
            refs.append(('table', '', '', t, 'mmfk', f'{t}.{cols_of(f.group(1))}', f'{mm_name(f.group(2) or m.group(1), f.group(3))}.{cols_of(f.group(4))}', '', line(f.start())))
    for m in re.finditer(r'ALTER\s+TABLE\s+"?(\w+)"?\s*\.\s*"?(\w+)"?\s+ADD\s*\(?', masked):
        t, st = mm_name(m.group(1), m.group(2)), masked[m.end():masked.find(';', m.end())]
        f = FK_RE.search(st)
        if f: refs.append(('table', '', '', t, 'mmfk', f'{t}.{cols_of(f.group(1))}', f'{mm_name(f.group(2) or m.group(1), f.group(3))}.{cols_of(f.group(4))}', '', line(m.start())))
        else: defs.append(('mmddl', '', 'cols', t, line(m.start()), ','.join(re.findall(r'(?:^|,)\s*"?([A-Z_][\w$#]*)"?\s+[A-Z]', st))))
    for m in re.finditer(r'CREATE\s+(?:OR\s+REPLACE\s+)?(?:FORCE\s+)?VIEW\s+"?(\w+)"?\s*\.\s*"?(\w+)"?', masked):
        defs.append(('mmddl', '', 'table', mm_name(m.group(1), m.group(2)), line(m.start()), ''))
    pb = re.search(r'PACKAGE\s+BODY\s+"?(\w+)"?\s*\.\s*"?(\w+)"?', masked)
    if pb:
        decls = [(m.start(), m.group(2)) for m in DECL_RE.finditer(masked, pb.end())]
        for i, (p, n) in enumerate(decls):
            name, body = mm_name(pb.group(1), pb.group(2), n), masked[p:decls[i + 1][0] if i + 1 < len(decls) else len(masked)]
            defs.append(('mmproc', '', '', name, line(p), ''))
            seen = set()
            for k, a, b, o in mm_sql_scan(body):
                rt = {'tab': 'mmsqlt', 'bare': 'mmtab', 'proc': 'mmproc', 'join': 'mmjoin'}[k]
                if (rt, a, b) in seen or rt == 'mmproc' and a == name: continue
                seen.add((rt, a, b)); refs.append(('proc', '', '', name, rt, a, b, '', line(p + o)))
    return defs, refs
