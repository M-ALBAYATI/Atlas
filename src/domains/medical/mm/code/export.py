"""MM tabs of the map: header, Entity / Tablo, Şema ilişkileri, Risk."""
from collections import defaultdict, deque

from domains.medical.cmadmin.code.export import ad_code
from core.config import MM_REPOS


def mm_nodes(db, kind, nf):
    """MM node ids: everything in the two MM repos, plus procs / tables with no file that only MM code reaches."""
    pre = tuple(r + '/' for r in MM_REPOS)
    mm = {i for i, f in nf.items() if (f or '').startswith(pre)}
    srcs, adc = defaultdict(set), ad_code(nf)            # CM Admin callers do not count (a table both read stays MM's)
    for s, d in db.execute("SELECT src, dst FROM edges WHERE type IN ('proc','reads','writes','calls')"): srcs[d].add(s)
    return mm | {i for i, (k, n) in kind.items() if k in ('proc', 'table') and not nf[i] and srcs.get(i, set()) - adc and srcs[i] - adc <= mm}

def mm_export(db, kind, mmset):
    """MM data for the map: views -> web actions -> API actions -> Data methods (AppService between) -> procs / tables, the tables with
    their EF entity, mapping, columns and relations, and the schema relation set (EF / DDL FKs, SQL joins) in the CM schema format."""
    if not any(kind[i][0] == 'web' for i in mmset): return None
    down, tabs, rev = defaultdict(list), defaultdict(dict), defaultdict(list)
    for s, d, t in db.execute('SELECT src, dst, type FROM edges'):
        if s not in mmset: continue
        if t in ('reads', 'writes'):
            if tabs[s].get(d) != 'W': tabs[s][d] = 'W' if t == 'writes' else 'R'
        else: down[s].append((d, t)); rev[d].append((s, t))
    L = {k: [] for k in 'VWADP'}; ix = {k: {} for k in L}
    def put(k, i):
        if i not in ix[k]: ix[k][i] = len(L[k]); L[k].append(kind[i][1])
        return ix[k][i]
    VW, WA, AD, DP, DT, PT, DU = (defaultdict(set) for _ in range(7))
    tlist, tix = [], {}
    def tput(i):
        if i not in tix: tix[i] = len(tlist); tlist.append(i)
        return tix[i]
    def bfs(start, types, kinds, stop, maxd=4):
        seen, q, hits = {start}, deque([(start, 0)]), []
        while q:
            i, d = q.popleft()
            for j, t in down[i]:
                if j in seen or t not in types: continue
                seen.add(j)
                if kind[j][0] in stop: hits.append(j); continue
                if kind[j][0] in kinds and d + 1 < maxd: q.append((j, d + 1))
        return hits
    for v in sorted((i for i in mmset if kind[i][0] == 'view'), key=lambda i: kind[i][1]):
        ws = set(bfs(v, ('includes', 'partial', 'ajax', 'action'), ('view', 'js'), ('web',), 4))
        if ws: VW[put('V', v)] = {put('W', w) for w in ws}
    for w, wi in list(ix['W'].items()):
        for a in bfs(w, ('api', 'calls'), ('cs', 'web'), ('api',), 3): WA[wi].add(put('A', a))
    for a, ai in list(ix['A'].items()):
        seen, q = {a}, deque([(a, 0)])
        while q:               # API -> AppService (util / cs) -> first Data method; a util with its own SQL / EF counts as one too
            i, d = q.popleft()
            for j, t in down[i]:
                if j in seen or t != 'calls' or kind[j][0] not in ('util', 'dal', 'cs'): continue
                seen.add(j)
                if kind[j][0] == 'dal' or tabs.get(j) or any(t2 == 'proc' for _, t2 in down[j]):
                    AD[ai].add(put('D', j))
                    for s, t2 in rev[j]:
                        if t2 == 'calls' and kind[s][0] == 'util': DU[ix['D'][j]].add(kind[s][1])
                elif d < 5: q.append((j, d + 1))
    for dn, di in list(ix['D'].items()):
        seen, q = {dn}, deque([(dn, 0)])
        while q:               # Data method -> Dapper query class / DbContext proc methods -> tables, procs
            i, d = q.popleft()
            for t, m in tabs.get(i, {}).items():
                k = tput(t); cur = dict(DT[di]).get(k)
                if cur != 'W': DT[di] = {x for x in DT[di] if x[0] != k} | {(k, m)}
            for j, t in down[i]:
                if j in seen: continue
                if t == 'proc' or kind[j][0] == 'proc': seen.add(j); DP[di].add(put('P', j)); continue
                if t == 'calls' and kind[j][0] in ('dal', 'cs') and d < 4: seen.add(j); q.append((j, d + 1))
    for p, pi in list(ix['P'].items()):
        for t, m in tabs.get(p, {}).items(): PT[pi].add((tput(t), m))
    # tables: EF entity / mapping / columns / relations (defs), DDL columns of the .sql scripts
    defs = defaultdict(list)
    for kd, pj, cls, name, ln, extra, path in db.execute("SELECT d.kind, d.proj, d.cls, d.name, d.line, d.extra, f.path FROM defs d JOIN files f ON f.id=d.fid "
                                                         "WHERE d.kind IN ('mmtable','mmcol','mmkey','mmrel','mmprop','mmddl') AND f.repo LIKE '%DEMO.MM.CP.2.0%'"):
        defs[kd].append((pj, cls, name, ln, extra, path))
    top = lambda path: ('DEMO.MM.CP.2.0.WEB/' if path.lower().startswith('demo.mm.web/') else 'DEMO.MM.CP.2.0/') + path
    tabent, ent_t, mapat = {}, defaultdict(list), {}
    for pj, cls, ent, ln, t, path in defs['mmtable']:
        tabent.setdefault((pj, ent), t); ent_t[t].append((pj, ent)); mapat.setdefault(t, f'{top(path)}:{ln}')
    cols, keys, props = defaultdict(dict), defaultdict(set), defaultdict(dict)
    for pj, ent, prop, ln, col, path in defs['mmcol']: cols[(pj, ent)].setdefault(prop, col)
    for pj, ent, _, ln, k, path in defs['mmkey']:
        for x in (k or '').split(','): keys[(pj, ent)].add(x)
    for pj, cls, prop, ln, typ, path in defs['mmprop']: props[(pj, cls)].setdefault(prop, typ)
    ddl = defaultdict(list)
    for pj, kd, t, ln, cs, path in defs['mmddl']:
        ddl[t] += [c for c in cs.split(',') if c]; mapat.setdefault(t, f'{top(path)}:{ln}')
    byname = {n: i for i, (k, n) in kind.items() if k == 'table' and i in mmset}
    for t in sorted(set(mapat) | set(byname)):
        if t in byname: tput(byname[t])
    tnames = [kind[i][1] for i in tlist]
    tn_ix = {n: j for j, n in enumerate(tnames)}
    def ptype(pj, ent, nav):       # navigation property type: entity class in the module's Domain project (or anywhere)
        dom = pj.replace('.Data', '.Domain') if pj.endswith('.Data') else pj
        for p_ in (dom, pj):
            if nav in props.get((p_, ent), {}): return props[(p_, ent)][nav]
        hits = {v[nav] for (p_, c_), v in props.items() if c_ == ent and nav in v}
        return next(iter(hits)) if len(hits) == 1 else ''
    T, SR = [], {}
    for t in tnames:
        es = ent_t.get(t, [])
        cl, kk, rl = {}, set(), []
        for pj, ent in es:
            for p_, c_ in cols.get((pj, ent), {}).items(): cl.setdefault(c_, p_)
            kk |= {cols.get((pj, ent), {}).get(k, k.upper()) for k in keys.get((pj, ent), ())}
        for c_ in ddl.get(t, []): cl.setdefault(c_, '')
        for pj, ent, nav, ln, ex, path in defs['mmrel']:
            if (pj, ent) not in es: continue
            kd, fk, pk = (ex.split('|') + ['', '', ''])[:3]
            tgt = ptype(pj, ent, nav) or (nav if (pj, nav) in tabent else '')
            cand = {x for (p_, e_), x in tabent.items() if e_ == tgt}
            tt = tabent.get((pj, tgt)) or (next(iter(cand)) if len(cand) == 1 else '')
            rl.append([nav, 'one' if kd == 'onefk' else kd, fk.lstrip('='), tgt, f'{top(path)}:{ln}'])
            if not tt or tt == t or not fk: continue
            tk = (pj, tgt) if (pj, tgt) in tabent else next((x for x in ent_t.get(tt, []) if x[1] == tgt), None)
            col = lambda e_, p_: cols.get(e_, {}).get(p_, p_.upper()) if e_ else p_.upper()
            key = lambda e_: ','.join(col(e_, k) for k in sorted(keys.get(e_, ()))) or 'ID'
            if fk.startswith('='): fc = fk[1:]                          # EF6 Map(m => m.MapKey("COL"))
            elif kd == 'one': fc = ','.join(col((pj, ent), f) for f in fk.split(','))
            else: fc = ','.join(col(tk, f) for f in fk.split(','))
            k_ = (t, fc, tt, col(tk, pk) if pk else key(tk)) if kd == 'one' else (tt, fc, t, col((pj, ent), pk) if pk else key((pj, ent)))   # child.FK -> parent key
            SR[k_ + ('fk',)] = SR.get(k_ + ('fk',), 0) + 1
        sch = t.split('.')[0] if '.' in t else ''
        T.append([t, sch, es[0][1] if es else '', mapat.get(t, ''), [[p_, c_, int(c_ in kk)] for c_, p_ in sorted(cl.items())], rl])
    for t1, c1, t2, c2, kd, n in db.execute('SELECT t1, c1, t2, c2, kind, n FROM mmrels'):
        if kd == 'join':
            for x in (t1, t2):
                if x not in tn_ix: tn_ix[x] = len(T); T.append([x, x.split('.')[0], '', '', [], []]); tnames.append(x)
        k_ = (t1, c1, t2, c2, kd)
        SR[k_] = SR.get(k_, 0) + n
    for (t1, c1, t2, c2, kd) in list(SR):
        for x in (t1, t2):
            if x not in tn_ix: tn_ix[x] = len(T); T.append([x, x.split('.')[0] if '.' in x else '', '', '', [], []]); tnames.append(x)
    SG = {'t': [x[0] for x in T], 's': [x[1] for x in T], 'c': [','.join(c for _, c, _ in x[4]) for x in T],
          'r': [[tn_ix[a], ca, tn_ix[b], cb, kd, n] for (a, ca, b, cb, kd), n in SR.items()]}
    tl = {i: tn_ix[kind[i][1]] for i in tlist}
    js = lambda m: {k: sorted(v) for k, v in m.items() if v}
    layers = defaultdict(int)
    for i in mmset: layers[kind[i][0]] += 1
    S = dict(db.execute("SELECT substr(k, 6), v FROM meta WHERE k LIKE 'stat_mm%'"))
    return {'T': T, **L, 'VW': js(VW), 'WA': js(WA), 'AD': js(AD), 'DP': js(DP), 'DU': {k: sorted(v)[:6] for k, v in DU.items()},
            'DT': {k: sorted([tl[tlist[t]], m] for t, m in v) for k, v in DT.items() if v}, 'PT': {k: sorted([tl[tlist[t]], m] for t, m in v) for k, v in PT.items() if v},
            'SG': SG, 'layers': dict(layers), 'st': S,
            'ly': [['view', 'View'], ['js', 'JS'], ['web', 'Web aksiyonu'], ['api', 'API aksiyonu'], ['util', 'AppService'], ['dal', 'Data'], ['proc', 'Prosedür'], ['table', 'Tablo/View']],
            'sub': 'DepoPlus.Web (MVC, Razor) → Demo.MM.Service.* API (eski ekranlarda WCF) → AppService → Data (EF, Dapper SQL, ADO) → MM_* tabloları ve prosedürler',
            'note': 'Akış: ekran (view ve eklediği JS) → web aksiyonu (DepoPlus.Web) → PostMethod ile çağrılan API aksiyonu (Demo.MM.Service.*; rota sabiti XOperations.Metot() → "api/ctrl/Aksiyon") '
                    '→ AppService → Data metodu → prosedür / tablo. Kırmızı yazma, mavi okuma. EF okuma/yazma ayrımı (DbSet kullanılan satır Add/Update/Remove ise ya da sorgulanan kayıt değiştirilip kaydediliyorsa yazma) '
                    've şemasız SQL tablo adları sezgiseldir.'}
