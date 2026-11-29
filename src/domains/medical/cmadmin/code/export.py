"""CM Admin tabs of the map: header, Entity / Tablo, Şema ilişkileri, Risk."""
import json
from collections import defaultdict, deque

from domains.medical.cmadmin.code.nav import AdApp
from core.config import AD_REPOS


def ad_code(nf):
    """CM Admin code node ids: everything in its two repos (node files are relative to the repos folder)."""
    pre = tuple(r + '/' for r in AD_REPOS)
    return {i for i, f in nf.items() if (f or '').startswith(pre)}

def ad_nodes(db, kind, nf):
    """CM Admin node ids: its code, plus procs / tables with no file that only CM Admin code reaches."""
    ad, srcs = ad_code(nf), defaultdict(set)
    for s, d in db.execute("SELECT src, dst FROM edges WHERE type IN ('proc','reads','writes','calls')"): srcs[d].add(s)
    return ad | {i for i, (k, n) in kind.items() if k in ('proc', 'table') and not nf[i] and srcs.get(i) and srcs[i] <= ad}

def ad_export(db, kind, adset):
    """CM Admin data for the map: Angular component -> service -> API action -> Application -> Repository -> procs / tables (the "Entity /
    Tablo" and "Risk" tabs), each table with its EF entity, mapping, columns and relations, and the schema relation set (EF FKs, the
    references RecordRepository checks before a delete, CM's PL/SQL joins between the same tables) in the CM schema format."""
    if not any(kind[i][0] == 'api' for i in adset): return None
    down, tabs = defaultdict(list), defaultdict(dict)
    for s, d, t in db.execute('SELECT src, dst, type FROM edges'):
        if t in ('reads', 'writes') and (s in adset or kind[s][0] == 'proc'):     # a CM proc CM Admin calls: its tables come from the CM graph
            if tabs[s].get(d) != 'W': tabs[s][d] = 'W' if t == 'writes' else 'R'
        elif s in adset: down[s].append((d, t))
    defs = defaultdict(list)
    for kd, cls, name, ln, extra, path in db.execute("SELECT d.kind, d.cls, d.name, d.line, d.extra, f.path FROM defs d JOIN files f ON f.id=d.fid "
                                                     "WHERE d.kind IN ('adtable','adcol','adkey','adrel','adprop','adcfg','adlref') AND f.repo LIKE '%WebApi'"):
        defs[kd].append((cls, name, ln, extra, f'{AD_REPOS[1]}/{path}:{ln}'))
    cmtab = defaultdict(set)
    for n_, s_ in db.execute("SELECT name, proj FROM defs WHERE kind='table'"): cmtab[n_].add(s_)
    ent_tab, mapat, cols, keys, props, cfgb = {}, {}, defaultdict(dict), defaultdict(list), defaultdict(dict), {}
    for cls, ent, ln, ex, at in defs['adcfg']: cfgb[ent] = ex
    for cls, ent, ln, ex, at in defs['adtable']: ent_tab.setdefault(ent, ex.split('|')[0]); mapat.setdefault(ent, at)
    views = {ent for cls, ent, ln, ex, at in defs['adtable'] if ex.endswith('|V')}       # ToView: read-only lookups (CORE, KLINIK, KLINIK_ILAC_REHBER)
    for cls, ent, ln, ex, at in defs['adcol']:
        p_, _, c_ = ex.partition('|'); cols[ent].setdefault(p_, c_)
    for cls, ent, ln, ex, at in defs['adkey']: keys[ent] = [x for x in ex.split(',') if x]
    for cls, prop, ln, typ, at in defs['adprop']: props[cls].setdefault(prop, typ)
    for ent, b in cfgb.items():           # BaseAuditableEntityConfiguration<T>: ID, CREATED, SON_MODIFIED, IS_DELETED ...
        if b and ent != 'T':
            for p_, c_ in cols.get('T', {}).items(): cols[ent].setdefault(p_, c_)
            if not keys.get(ent): keys[ent] = list(keys.get('T', []))
    tid = {n: i for i, (k, n) in kind.items() if k == 'table'}
    tfull = {}                            # table node -> SCHEMA.TABLE as CM Admin names it
    def tnode(full):
        s, _, t = full.partition('.')
        return tid.get(t) if t in tid and s in cmtab.get(t, ()) else tid.get(full)
    for ent, full in ent_tab.items():
        i = tnode(full)
        if i is not None: tfull.setdefault(i, full)
    fullname = lambda i: tfull.get(i) or (kind[i][1] if '.' in kind[i][1] else f'{"KLINIK" if "KLINIK" in cmtab.get(kind[i][1], ()) else min(cmtab.get(kind[i][1], {"KLINIK"}))}.{kind[i][1]}')
    tab_ent = {full: ent for ent, full in ent_tab.items()}
    titles = AdApp(db).titles_all()
    L = {k: [] for k in 'CSAUDP'}; ix = {k: {} for k in L}
    def put(k, i):
        if i not in ix[k]:
            ix[k][i] = len(L[k]); L[k].append([kind[i][1], titles.get(kind[i][1], '')] if k == 'C' else kind[i][1])
        return ix[k][i]
    CS, SA, AU, AR, UD, XP = (defaultdict(set) for _ in range(6))
    XT, PT, tlist, tix = defaultdict(dict), defaultdict(dict), [], {}
    def tput(i):
        if i not in tix: tix[i] = len(tlist); tlist.append(i)
        return tix[i]
    def reach(start, kinds, stop, maxd):     # through calls of the given kinds to the first nodes of the stop kinds
        seen, q, hits = {start}, deque([(start, 0)]), []
        while q:
            i, d = q.popleft()
            for j, t in down[i]:
                if j in seen or t != 'calls': continue
                seen.add(j)
                if kind[j][0] in stop: hits.append(j)
                elif kind[j][0] in kinds and d + 1 < maxd: q.append((j, d + 1))
        return hits
    ajax = lambda s: [j for j, t in down[s] if t == 'ajax' and kind[j][0] == 'api']
    for c in sorted((i for i in adset if kind[i][0] == 'ng'), key=lambda i: kind[i][1]):
        seen, q, svs = {c}, deque([(c, 0)]), set()
        while q:                               # component -> its services (and the services they call) that call an API
            i, d = q.popleft()
            for j, t in down[i]:
                if j in seen or t != 'calls' or kind[j][0] != 'ngsvc': continue
                seen.add(j)
                if ajax(j): svs.add(j)
                if d < 3: q.append((j, d + 1))
        if svs: CS[put('C', c)] = {put('S', s) for s in svs}
    for s, si in list(ix['S'].items()): SA[si] = {put('A', a) for a in ajax(s)}
    def own(k, i, ki):                         # tables / procs a method reaches itself and through the repository / helper methods it calls
        seen, q = {i}, deque([(i, 0)])
        while q:
            x, d = q.popleft()
            for t, m in tabs.get(x, {}).items():
                j = tput(t)
                if XT[k + str(ki)].get(j) != 'W': XT[k + str(ki)][j] = m
            for j, t in down[x]:
                if j in seen: continue
                if t == 'proc' or kind[j][0] == 'proc':
                    seen.add(j); XP[k + str(ki)].add(put('P', j)); continue
                if t == 'calls' and kind[j][0] in (('dal', 'cs') if k == 'd' else ('cs',)) and d < 3: seen.add(j); q.append((j, d + 1))
    for a, ai in list(ix['A'].items()):
        for u in reach(a, ('cs',), ('util',), 3): AU[ai].add(put('U', u))
        for r in reach(a, ('cs',), ('dal',), 3): AR[ai].add(put('D', r))
        own('a', a, ai)
    for u, ui in list(ix['U'].items()):
        for r in reach(u, ('util', 'cs'), ('dal',), 4): UD[ui].add(put('D', r))
        own('u', u, ui)
    for r, ri in list(ix['D'].items()): own('d', r, ri)
    for p, pi in list(ix['P'].items()):
        for t, m in tabs.get(p, {}).items(): PT[pi][tput(t)] = m
    # tables: [SCHEMA.TABLE, schema, entity, mapping file:line, [[property, column, key]], [[navigation, one|many, FK, target table, at]], view]
    T, tn = [], {}
    def col(e, p_): return cols.get(e, {}).get(p_, p_.upper())
    def key(e): return ','.join(col(e, k) for k in keys.get(e, [])) or 'ID'
    for i in tlist:
        full = fullname(i); ent = tab_ent.get(full, '')
        cl = [[p_, c_, int(p_ in keys.get(ent, []))] for p_, c_ in sorted(cols.get(ent, {}).items(), key=lambda x: x[1])] if ent else []
        if not cl:             # raw SQL / CM proc tables: the KLN_DB DDL columns
            cl = [['', c_, 0] for c_ in (db.execute('SELECT cols FROM tcols WHERE t=?', (kind[i][1],)).fetchone() or [''])[0].split(',') if c_]
        tn[full] = len(T); T.append([full, full.split('.')[0], ent, mapat.get(ent, ''), cl, [], int(ent in views)])
    SR = {}
    for cls, ent, ln, ex, at in defs['adrel']:
        j = json.loads(ex)
        tgt = j['t'] or props.get(ent, {}).get(j['nav'], '')
        child = j['on'] or (ent if j['k'] == 'one' else tgt)
        par = tgt if child == ent else ent
        if ent_tab.get(ent) in tn: T[tn[ent_tab[ent]]][5].append([j['nav'] or f'({tgt})', j['k'], j['fk'], ent_tab.get(tgt, tgt), at])
        if not j['fk'] or child == par or ent_tab.get(child) not in tn or ent_tab.get(par) not in tn: continue
        k_ = (ent_tab[child], ','.join(col(child, f) for f in j['fk'].split(',')), ent_tab[par], col(par, j['pk']) if j['pk'] else key(par), 'fk')
        SR[k_] = 1
    for cls, _, ln, ex, at in defs['adlref']:      # RecordRepository's references (a delete first counts the rows pointing to the record)
        (e1, p1), (e2, p2) = [x.split('.', 1) for x in ex.split('|')]
        if ent_tab.get(e1) in tn and ent_tab.get(e2) in tn: SR[(ent_tab[e1], col(e1, p1), ent_tab[e2], col(e2, p2), 'join')] = 1
    bare = {f.split('.', 1)[1]: f for f in tn}
    for t1, c1, t2, c2, kd, n in db.execute('SELECT t1, c1, t2, c2, kind, n FROM rels'):     # CM's PL/SQL joins / DDL FKs between CM Admin's tables
        if t1 in bare and t2 in bare and bare[t1] != bare[t2]: SR.setdefault((bare[t1], c1, bare[t2], c2, kd), n)
    SG = {'t': [x[0] for x in T], 's': [x[1] for x in T], 'c': [','.join(c for _, c, _ in x[4]) for x in T],
          'r': [[tn[a], ca, tn[b], cb, kd, n] for (a, ca, b, cb, kd), n in SR.items()]}
    tl = {j: tn[fullname(i)] for i, j in tix.items()}
    js = lambda m: {k: sorted(v) for k, v in m.items() if v}
    layers = defaultdict(int)
    for i in adset: layers[kind[i][0]] += 1
    layers.update(proc=len(L['P']), table=len(T))
    S = dict(db.execute("SELECT substr(k, 6), v FROM meta WHERE k LIKE 'stat_ad%'"))
    return {**L, 'T': T, 'CS': js(CS), 'SA': js(SA), 'AU': js(AU), 'AR': js(AR), 'UD': js(UD), 'XP': js(XP),
            'XT': {k: sorted([tl[t], m] for t, m in v.items()) for k, v in XT.items() if v}, 'PT': {k: sorted([tl[t], m] for t, m in v.items()) for k, v in PT.items() if v},
            'SG': SG, 'layers': dict(layers), 'st': S,
            'ly': [['ng', 'Angular bileşen'], ['ngsvc', 'Angular servis'], ['api', 'API aksiyonu'], ['util', 'Application'], ['dal', 'Repository'], ['proc', 'Prosedür'], ['table', 'Tablo/View']],
            'sub': 'CmWebAdminPresentation (Angular) → WebApi (ASP.NET Core) → Application → Repositories (EF Core) → KLINIK_ADM / KLINIK tabloları',
            'note': 'Akış: ekran (Angular bileşeni) → Angular servisi (environment.apiUrl + "/Ctrl/Aksiyon") → API aksiyonu (WebApi, [Route("api/[controller]")] + [HttpPost("Aksiyon")]) '
                    '→ Application servisi → Repository → tablo (EF eşlemesi ToTable("TABLO", "ŞEMA"); HekimKarne\'de elle yazılmış SQL ve prosedür). Kırmızı yazma, mavi okuma. '
                    'EF okuma / yazma ayrımı metodun gövdesine bakan bir tahmindir (Add / Update / Remove, BaseRepository Create / Update ya da kaydedilen takipli değişiklik yazma sayılır).'}
