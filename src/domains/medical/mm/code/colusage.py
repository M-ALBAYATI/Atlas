"""MM column usage: for every column in domains/medical/mm/web/data/mm_columns.js, the places in the MM code (DEMO.MM.CP.2.0, DEMO.MM.CP.2.0.WEB) that use it.
SQL (C# string literals of one member, repo .sql scripts): alias.COLUMN with the alias resolved to a table of the statement, or a bare
COLUMN that only one table of its own (sub)query has. EF: v.Property where v is typed as the entity mapped to the table in the same
bounded context (declaration, new / Factory, DbSet query, foreach over / lambda on a typed collection, AutoMapper CreateMap<E, ..> source,
v.Navigation.Property, this.Property inside the entity); a DTO with the same property name is not counted. m: the HasColumnName / [Column]
line and the entity property declaration. Writes c[8] = [[file index, line, kind]] (s SQL, e EF, m mapping) and MMCOL.UF (files).
Standard library only. Usage: python -I codemap.py mm-colusage"""
import bisect, json, os, re, sys
from collections import defaultdict

from core import config, text as txt     # "text" is a file's text in the loops below
from domains.medical.mm.code import facts
from core.parsers import plsql

JS = config.web_file('mm', 'data', 'mm_columns.js')
ROOT = os.path.dirname(config.REPOS[4])
SQLKW = re.compile(r'\b(?:SELECT|INSERT|UPDATE|DELETE|MERGE)\b')
TREF = re.compile(r'(?<![\w.$#])(?:([A-Z_][A-Z0-9_]*)\s*\.\s*)?([A-Z_][A-Z0-9_$#]*)\b')
QCOL = re.compile(r'(?<![\w.$#])([A-Z_][A-Z0-9_$#]*)\s*\.\s*([A-Z_][A-Z0-9_$#]*)\b(?!\s*\.)(?!\s*\()')
BCOL = re.compile(r'(?<![\w.$#:@])([A-Z_][A-Z0-9_$#]*)\b(?!\s*\.)(?!\s*\()')
MB_RE = re.compile(r'\bmodelBuilder\s*\.\s*Entity\s*<\s*(?:\w+\.)*(\w+)\s*>\s*\(\s*\)[^;]*;')
LINQ = r'(?:And|Or|Where|Select|SelectMany|Any|All|First|FirstOrDefault|Single|SingleOrDefault|Last|LastOrDefault|OrderBy|OrderByDescending|ThenBy|' \
       r'ThenByDescending|GroupBy|Count|Sum|Max|Min|Average|ForEach|Find|FindAll|FindIndex|Exists|RemoveAll|TrueForAll|DistinctBy|ToDictionary|ToLookup)(?:Async)?'
COLL = r'(?:List|IList|IEnumerable|ICollection|IQueryable|HashSet|IReadOnlyList|IReadOnlyCollection|Task|ObservableCollection|DbSet|IDbSet)'
RET_RE = re.compile(r'(?m)^[ \t]*(?:(?:public|private|protected|internal|static|async|virtual|override|abstract|new)\s+)*(?!return\b|await\b|var\b|new\b)'
                    r'(?:Task\s*<\s*)?(?:' + COLL + r'\s*<\s*)?((?:\w+\.)*\w+)(?:\s*>){0,2}\s+(\w+)\s*(?:<[^>()\n]*>)?\s*\(')
PROP_RE = re.compile(r'\bpublic\s+(?:virtual\s+|override\s+)?([\w<>?.,\[\] ]+?)\s+(\w+)\s*\{\s*get')
CHAIN = re.compile(r'(?<![\w.])(\w+)((?:\s*\[[^\]\n]*\])?(?:\s*\??\.\s*\w+(?:\s*\(\s*\))?)+)')

def load():
    s = open(JS, encoding='utf-8').read()
    i = s.index('const MMCOL=')
    return s[:i], json.loads(s[i + 12:s.rindex(';')])

def files():
    for repo in config.MM_REPOS:
        base = os.path.join(ROOT, repo)
        for dp, dn, fn in os.walk(base):
            dn.sort(); fn.sort()   # same order on Windows and Linux
            dn[:] = [d for d in dn if d not in ('.git', '.vs', 'bin', 'obj', 'node_modules', 'packages')]
            for f in fn:
                ext = os.path.splitext(f)[1].lower()
                if ext not in ('.cs', '.sql'): continue
                rel = os.path.relpath(os.path.join(dp, f), base).replace('\\', '/')
                if config.SKIP_RE.search(rel) or txt.MM_SKIP.search(rel) or ext == '.cs' and rel.lower().endswith('.designer.cs'): continue
                yield repo, rel, os.path.join(dp, f), ext

def ctx_of(rel):
    """bounded context of a file: Demo.MM.Warehouse.{Data,Domain,AppService} / Demo.MM.Service.Warehouse -> Demo.MM.Warehouse; web
    WarehouseManagementBoundedContext.{Data,Domain,ApplicationService} -> WarehouseManagementBoundedContext."""
    p = txt.project_of(rel).split('.')
    if p[:2] == ['Demo', 'MM'] and len(p) > 2: return 'Demo.MM.' + (p[3] if p[2] == 'Service' and len(p) > 3 else p[2])
    return p[0]

HDR = re.compile(r'(?m)^[ \t]*(?:(?:public|private|protected|internal|static|async|override|virtual|sealed|new|partial|readonly|const|abstract)\s+)+'
                 r'(?:[\w<>\[\],.?]+(?:\s*<[^>\n]*>)?\s+)?\w+\s*(?:<[^>\n]*>)?\s*(?:\(|=|\{|;)|^[ \t]*(?:\w+\s+)*(?:class|struct|interface|record)\s+\w+')
def members(masked):
    """(start, end) of every C# member: from one member header (method, property, field, class) to the next. Headers, not braces:
    an interpolated string with quotes in a hole ($"..{(a ? "x" : "y")}..") would unbalance a brace walk."""
    hs = [m.start() for m in HDR.finditer(masked)] + [len(masked)]
    return [(a, b) for a, b in zip([0] + hs[:-1], hs) if b > a]

class Cols:
    def __init__(self, d):
        self.cols = {t[0]: {c[0] for c in t[2]} for t in d['T']}
        self.bare = defaultdict(list)
        for t in self.cols: self.bare[t.split('.')[1]].append(t)
    def table(self, schema, name):
        if schema:
            t = txt.mm_name(schema, name)
            return t if t in self.cols else None
        b = self.bare.get(name, [])
        return b[0] if len(b) == 1 else None

def scopes(stmt):
    """innermost (SELECT ..) subquery around each offset: list of (start, end, parent index), -1 = the statement."""
    out, st = [], []
    for i, ch in enumerate(stmt):
        if ch == '(': st.append((i, re.match(r'\s*SELECT\b', stmt[i + 1:i + 30]) is not None))
        elif ch == ')' and st:
            s, sel = st.pop()
            if sel: out.append((s, i))
    out.sort()
    def at(p):
        best = -1
        for k, (s, e) in enumerate(out):
            if s < p < e: best = k            # sorted by start: the last containing one is the innermost
        return best
    return at, [at(s) for s, e in out]

def sql_hits(C, sql):
    """[(offset, table, column)] in one SQL text (uppercased, comments / literals blanked), statement by statement."""
    out, pos = [], 0
    for stmt in sql.split(';'):
        amap, tabs = {}, []
        at = par = None
        for m in TREF.finditer(stmt):
            sch, nm = m.group(1), m.group(2)
            if sch and sch not in txt.MM_SCHEMAS: continue
            t = C.table(sch, nm)
            if not t: continue
            pre = stmt[max(0, m.start() - 3000):m.start()]
            if not (plsql.READ_RE.search(pre) or plsql.WRITE_RE.search(pre[-60:])): continue
            if at is None: at, par = scopes(stmt)
            tabs.append((t, at(m.start())))
            names = [nm]
            am = plsql.ALIAS_RE.match(stmt, m.end())
            if am and am.group(1) not in plsql.NOT_ALIAS and am.group(1) not in C.bare: names.append(am.group(1))
            for n in names: amap[n] = t if amap.get(n, t) == t else None
        if tabs:
            used = set()
            for m in QCOL.finditer(stmt):
                t = amap.get(m.group(1))
                if t and m.group(2) in C.cols[t]: out.append((pos + m.start(2), t, m.group(2))); used.add(m.start(2))
            for m in BCOL.finditer(stmt):
                c = m.group(1)
                if m.start(1) in used or stmt[max(0, m.start() - 1)] == '.' or c in amap or re.search(r'\bAS\s*$', stmt[max(0, m.start(1) - 12):m.start(1)]): continue     # X AS KALEM_KOD: an output name
                k = at(m.start(1))
                while True:                  # its own (sub)query first, then the outer ones (a correlated column)
                    own = {t for t, sk in tabs if sk == k and c in C.cols[t]}
                    if own or k < 0: break
                    k = par[k]
                if len(own) == 1: out.append((pos + m.start(1), own.pop(), c))
        pos += len(stmt) + 1
    return out

def main(argv=None):
    head, d = load()
    C = Cols(d)
    src = []
    for repo, rel, path, ext in files():
        try: src.append((repo, rel, ext, txt.read_text(path)))
        except OSError: pass
    # EF facts per bounded context: entity -> table, entity property -> column (mapping line), DbSet property -> entity
    ent_t, ent_p, dbset, maps = defaultdict(dict), defaultdict(dict), defaultdict(dict), []
    for repo, rel, ext, text in src:
        if ext != '.cs': continue
        masked, line, cx = txt.mask_cs(text), txt.Lines(text), ctx_of(rel)
        lines = text.split('\n')
        def real(ln, c):            # the statement's first line is the line after the previous ';': move to the HasColumnName line
            for k in range(ln - 1, min(len(lines), ln + 8)):
                if re.search(rf'(?i)HasColumnName\(\s*"{c}"|Column\(\s*"{c}"', lines[k]): return k + 1
            return ln
        for kd, proj, cls, a, ln, b in facts.mm_facts(rel, text, masked, line):
            if kd == 'mmtable':
                if b in C.cols: ent_t[cx].setdefault(a, b)
                else: ent_t[cx].setdefault(a, None)          # a view / another table: this entity is not one of ours
            elif kd == 'mmcol': maps.append((cx, cls, a, b.upper(), repo, rel, real(ln, b)))
            elif kd == 'mmdbset': dbset[cx].setdefault(a, b)
        for m in MB_RE.finditer(masked):          # OnModelCreating: modelBuilder.Entity<E>().Property(x => x.P).HasColumnName("C")
            pc = re.search(r'\.Property\(\s*(\w+)\s*=>\s*\1\.(\w+)\s*\)[\s\S]*?\.HasColumnName\(\s*"(\w+)"', text[m.start():m.end()])
            if pc: maps.append((cx, m.group(1), pc.group(2), pc.group(3).upper(), repo, rel, line(m.start() + pc.start(3))))
    for cx, e, p, c, *_ in maps: ent_p[(cx, e)].setdefault(p, c)
    glob = defaultdict(set)
    for cx in ent_t:
        for e, t in ent_t[cx].items(): glob[e].add(t)
    def ents_of(cx):
        """entity -> table usable in a context: its own mappings, else an entity every context maps to the same table."""
        own = {e: t for e, t in ent_t.get(cx, {}).items() if t}
        for e, ts in glob.items():
            if e not in ent_t.get(cx, {}) and len(ts) == 1 and None not in ts: own[e] = next(iter(ts))
        return own
    CM = {}
    def colmap(cx, en, t):
        """entity property -> column of its table: the mapping, else the same name (KALEM_KOD / ItemCode)."""
        k = (cx, en)
        if k in CM: return CM[k]
        mp = ent_p.get(k) or next((ent_p[(c2, en)] for c2 in ent_t if ent_t[c2].get(en) == t and (c2, en) in ent_p), {})
        pm = {p: c for p, c in mp.items() if c in C.cols[t]}
        for c in C.cols[t] - set(pm.values()):
            for p in (''.join(w.title() for w in c.split('_')), c): pm.setdefault(p, c)
        CM[k] = pm; return pm
    hits, F, fix = defaultdict(set), [], {}
    def put(t, c, repo, rel, ln, k):
        f = f'{repo}/{rel}'
        if f not in fix: fix[f] = len(F); F.append(f)
        hits[(t, c)].add((fix[f], ln, k))
    for cx, e, p, c, repo, rel, ln in maps:
        t = ent_t.get(cx, {}).get(e)
        if t and c in C.cols[t]: put(t, c, repo, rel, ln, 'm')
    # pre-pass: entity classes and their navigation properties (Entity.Nav -> entity), method return types (GetItem(..) -> Item)
    ENTS, ERE, NAV, RET, CLS, MASK, FEN = {}, {}, defaultdict(dict), defaultdict(dict), {}, {}, {}
    retall = defaultdict(set)
    for repo, rel, ext, text in src:
        if ext != '.cs': continue
        cx = ctx_of(rel)
        if cx not in ENTS:
            ENTS[cx] = ents_of(cx)
            if ENTS[cx]: ERE[cx] = r'(?:\w+\.)*(' + '|'.join(sorted(map(re.escape, ENTS[cx]), key=len, reverse=True)) + r')\b'
        masked = MASK[(repo, rel)] = txt.mask_cs(text)
        CLS[(repo, rel)] = cl = [(m.start(), m.group(1)) for m in re.finditer(r'\bclass\s+(\w+)', masked)]
        for i, (p0, en) in enumerate(cl):
            if en not in ENTS[cx]: continue
            for m in PROP_RE.finditer(masked[p0:cl[i + 1][0] if i + 1 < len(cl) else len(masked)]):
                tn = re.sub(r'^.*<\s*(?:\w+\.)*(\w+)\s*>$', r'\1', m.group(1).strip()).split('.')[-1].rstrip('?')
                if tn in ENTS[cx]: NAV[cx][(en, m.group(2))] = tn
        for m in RET_RE.finditer(masked):
            tn = m.group(1).split('.')[-1]
            RET[cx][m.group(2)] = tn if RET[cx].get(m.group(2), tn) == tn else None
            retall[m.group(2)].add(tn)
    RETG = {k: next(iter(v)) for k, v in retall.items() if len(v) == 1}
    for repo, rel, ext, text in src:
        line = txt.Lines(text)
        if ext == '.sql':
            sql = plsql.SQL_TOK.sub(lambda m: txt.blank(m.group(0)), text).upper()
            for o, t, c in sql_hits(C, sql): put(t, c, repo, rel, line(o), 's')
            continue
        cx = ctx_of(rel)
        uses = tuple(u for u in dict.fromkeys('Demo.MM.' + m.group(1) for m in re.finditer(r'\busing\s+Demo\.MM\.(\w+)\.Domain\b', text)) if u != cx and ENTS.get(u))
        if (cx, uses) not in FEN:       # a file that brings another context's entities in (using Demo.MM.Warehouse.Domain) can use them too
            en = {}
            for u in reversed(uses): en.update(ENTS[u])
            en.update(ENTS[cx])
            FEN[(cx, uses)] = (en, r'(?:\w+\.)*(' + '|'.join(sorted(map(re.escape, en), key=len, reverse=True)) + r')\b' if en else '')
        (EN, ere), masked = FEN[(cx, uses)], MASK[(repo, rel)]
        nav = lambda en, w: next((NAV[u][(en, w)] for u in (cx,) + uses if (en, w) in NAV.get(u, {})), None)
        for i, (p0, en) in enumerate(CLS.get((repo, rel), [])):     # the entity class: property declarations (m), this.P / P = x (e)
            if en not in EN: continue
            pm, body = colmap(cx, en, EN[en]), masked[p0:CLS[(repo, rel)][i + 1][0] if i + 1 < len(CLS[(repo, rel)]) else len(masked)]
            decl = set()
            for m in PROP_RE.finditer(body):
                decl.add(m.start(2))
                if m.group(2) in pm: put(EN[en], pm[m.group(2)], repo, rel, line(p0 + m.start(2)), 'm')
            for m in re.finditer(r'\bthis\s*\.\s*(\w+)\b|(?<![\w.])(\w+)\s*=(?![=>])', body):
                g = 1 if m.group(1) else 2
                if m.group(g) in pm and m.start(g) not in decl: put(EN[en], pm[m.group(g)], repo, rel, line(p0 + m.start(g)), 'e')
        for s, e in members(masked):
            ob, body = text[s:e], masked[s:e]
            sql, pos = facts.mm_sql_text(ob)
            if SQLKW.search(sql):
                starts = [p[0] for p in pos]
                for o, t, c in sql_hits(C, sql):
                    k = bisect.bisect_right(starts, o) - 1
                    if k >= 0: put(t, c, repo, rel, line(s + pos[k][1]) + sql.count('\n', pos[k][0], o), 's')     # verbatim @"..": the line inside it
            if not EN or re.search(r'\.HasColumnName\(|\bToTable\(', body): continue
            ty = {}                                   # variable -> entity (the whole member)
            for m in re.finditer(rf'\b{COLL}\s*<\s*(?:{COLL}\s*<\s*)?{ere}(?:\s*>)+\s*(\w+)\b', body): ty[m.group(2)] = m.group(1)
            for m in re.finditer(rf'(?<![\w.<]){ere}(?:\[\])?\??\s+(\w+)\b(?!\s*[(<])', body):
                if m.group(2) not in ('in', 'is', 'as', 'where'): ty[m.group(2)] = m.group(1)
            for m in re.finditer(rf'\b(?:var\s+)?(\w+)\s*=\s*(?:await\s+)?(?:new\s+{ere}\b|{ere}\s*\.\s*Factory\b|\({ere}\)|PredicateBuilder\s*\.\s*(?:True|False)\s*<\s*{ere}\s*>)', body):
                ty[m.group(1)] = m.group(2) or m.group(3) or m.group(4) or m.group(5)
            for m in re.finditer(r'\b(?:var\s+)?(\w+)\s*=\s*(?:await\s+)?(?:[\w.]+\s*\.\s*)?(\w+)\s*(?:<[^>()]*>)?\s*\(', body):     # var x = _data.GetItem(..): its return type
                rt = RET.get(cx, {}).get(m.group(2)) or RETG.get(m.group(2))
                if rt in EN: ty.setdefault(m.group(1), rt)
            for m in re.finditer(r'\b\w*(?:[cC]ontext|Ctx)\s*\.\s*(?:Set\s*<\s*(?:\w+\.)*(\w+)\s*>\s*\(\s*\)|(\w+)\b(?!\s*\())', body):     # var x = _context.Items...
                en = m.group(1) or dbset.get(cx, {}).get(m.group(2)) or next((dbset[c2][m.group(2)] for c2 in dbset if m.group(2) in dbset[c2]), None)
                vm = en in EN and re.search(r'\b(?:var\s+)?(\w+)\s*=\s*(?:await\s+)?$', body[max(0, m.start() - 80):m.start()])
                if vm: ty[vm.group(1)] = en
            for _ in range(2):
                for m in re.finditer(r'\b(?:foreach\s*\(\s*(?:var|[\w.]+)|from)\s+(\w+)\s+in\s+(\w+)\b', body):      # foreach / from x in typed
                    if m.group(2) in ty: ty.setdefault(m.group(1), ty[m.group(2)])
                for m in re.finditer(r'\bfrom\s+(\w+)\s+in\s+\w*(?:[cC]ontext|Ctx)\s*\.\s*(\w+)', body):            # from x in _dbContext.Items
                    en = dbset.get(cx, {}).get(m.group(2)) or next((dbset[c2][m.group(2)] for c2 in dbset if m.group(2) in dbset[c2]), None)
                    if en in EN: ty.setdefault(m.group(1), en)
                for m in re.finditer(r'\bvar\s+(\w+)\s*=\s*(?:await\s+)?(\w+)\s*(?:\.\s*Result\s*)?\??\.\s*(?:Where|First|FirstOrDefault|Single|SingleOrDefault|Last|LastOrDefault|OrderBy\w*|ToList|Find|Distinct)\b', body):
                    if m.group(2) in ty: ty.setdefault(m.group(1), ty[m.group(2)])
            off = 0
            for st in body.split(';'):                # lambda parameters are typed per statement: x in one query is not x in the next
                lt = dict(ty)
                for m in re.finditer(r'\b\w*(?:[cC]ontext|Ctx)\s*\.\s*(?:Set\s*<\s*(?:\w+\.)*(\w+)\s*>\s*\(\s*\)|(\w+)\b(?!\s*\())', st):
                    en = m.group(1) or dbset.get(cx, {}).get(m.group(2)) or next((dbset[c2][m.group(2)] for c2 in dbset if m.group(2) in dbset[c2]), None)
                    if en in EN:
                        for lm in re.finditer(rf'\.\s*(?:{LINQ}|Include|ThenInclude)\s*\(\s*(\w+)\s*=>', st[m.end():]): lt[lm.group(1)] = en
                for m in re.finditer(rf'\bCreateMap\s*<\s*{ere}\s*,', st):        # AutoMapper: the MapFrom source is the entity
                    for lm in re.finditer(r'MapFrom\(\s*(\w+)\s*=>', st[m.end():]): lt[lm.group(1)] = m.group(1)
                for m in re.finditer(rf'\b(\w+)(?:\s*\[[^\]]*\])?(?:\s*\.\s*Result)?\s*\??\.\s*(?:{LINQ})\s*\(\s*(\w+)\s*=>', st):
                    if m.group(1) in lt: lt.setdefault(m.group(2), lt[m.group(1)])
                for m in re.finditer(rf'\bnew\s+{ere}\s*(?:\(\s*\))?\s*\{{', st):    # new Entity { Prop = .. }
                    en, k, dep = m.group(1), m.end(), 1
                    pm = colmap(cx, en, EN[en])
                    while k < len(st) and dep:
                        if st[k] in '{(': dep += 1
                        elif st[k] in '})': dep -= 1
                        elif dep == 1 and (am := re.match(r'(\w+)\s*=(?!=)', st[k:])) and (k == 0 or not re.match(r'[\w.]', st[k - 1])):
                            if am.group(1) in pm: put(EN[en], pm[am.group(1)], repo, rel, line(s + off + k), 'e')
                            k += len(am.group(1)); continue
                        k += 1
                if len(lt) > 0:
                    for m in CHAIN.finditer(st):
                        en = lt.get(m.group(1))
                        if not en: continue
                        for nm in re.finditer(r'\.\s*(\w+)(\s*\(\s*\))?', m.group(2)):     # v.Nav.Nav2.Prop: walk the navigation properties
                            w = nm.group(1)
                            if w in ('Result', 'Value') or nm.group(2): continue          # .Result / .FirstOrDefault(): the same entity
                            pm = colmap(cx, en, EN[en])
                            if w in pm: put(EN[en], pm[w], repo, rel, line(s + off + m.start(2) + nm.start(1)), 'e'); break
                            en = nav(en, w)
                            if en not in EN: break
                off += len(st) + 1
    n = 0
    for t in d['T']:
        for c in t[2]:
            del c[8:]
            h = hits.get((t[0], c[0]), set())
            ms = {(f, l) for f, l, k in h if k == 'm'}
            h = sorted(x for x in h if x[2] == 'm' or (x[0], x[1]) not in ms)
            while len(c) < 8: c.append(None)
            c.append([list(x) for x in h])
            n += bool(h)
    d['UF'] = F
    open(JS, 'w', encoding='utf-8', newline='\n').write(head + 'const MMCOL=' + json.dumps(d, ensure_ascii=False, separators=(',', ':')).replace('</', '<\\/') + ';\n')
    tot = sum(len(c[8]) for t in d['T'] for c in t[2])
    print(f'columns with use {n} / {sum(len(t[2]) for t in d["T"])}, places {tot}, files {len(F)}')
    cols = {(t[0], c[0]): c for t in d['T'] for c in t[2]}
    for k in (('STK_DEPO.T_STOK_ISLEM', 'ISLEM_TIP_ID'), ('STK_KALEM.T_KALEM', 'KALEM_KOD'), ('STK_DEPO.T_STOK_KART', 'MIN_MIKTAR'),
              ('STK_DEPO.T_ISTEM', 'ISTEM_DURUM_ID'), ('STK_KALEM.T_KALEM_PROPERTY', 'IS_STOK_KALEM'), ('STK_DEPO.T_ADET', 'ADET_DURUM_ID')):
        h = cols[k][8]
        print(k[1], len(h), {x: sum(1 for y in h if y[2] == x) for x in 'sem'})

