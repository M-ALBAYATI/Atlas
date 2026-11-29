"""MM resolution: MM classes are matched only among MM projects."""
from collections import defaultdict

from core.text import MM_SCHEMAS, MM_SCHEMA_ALIAS, mm_name


def mm_resolve(mmdefs, mmrefs, mmroutes, mmp, node, edge, nid, S, fpath):
    """MM facts -> edges: web action -> API action (route constants), EF DbSet / entity -> table, SQL tables, procs (ADO, SQL text,
    Procedures.X constants, package bodies); returns MM table relations {(t1, c1, t2, c2, kind): [n, file, line]}."""
    D = mmdefs
    ops = defaultdict(set)                          # (operations class, method) -> routes
    for fid, pj, cls, name, ln, route in D['mmop']: ops[(cls.lower(), name.lower())].add(route)
    tabent, tabany = {}, defaultdict(set)           # (data project, entity) -> table; entity -> tables (any project)
    for fid, pj, cls, ent, ln, t in D['mmtable']:
        tabent.setdefault((pj, ent), t); tabany[ent].add(t)
        if ('table', '', '', t) not in nid: node(('table', '', '', t), fid, ln)     # a table E-Nabız code made keeps its (empty) file
    for fid, pj, kd, t, ln, cols in D['mmddl']:
        if kd == 'table' and ('table', '', '', t) not in nid: node(('table', '', '', t), fid, ln)
    dbset = {(pj, prop): ent for fid, pj, cls, prop, ln, ent in D['mmdbset']}
    consts = defaultdict(dict)
    for fid, pj, cls, name, ln, v in D['mmconst']: consts[cls.lower()].setdefault(name, v)
    known = {k[3] for k in nid if k[0] == 'table' and k[3][:1] != '?' and '.' in k[3] and k[3].split('.')[0] in MM_SCHEMAS | set(MM_SCHEMA_ALIAS.values())}
    bare = defaultdict(set)
    for t in known: bare[t.split('.', 1)[1]].add(t)
    rels = {}
    def api_of(route):
        hits = mmroutes.get(route) or []
        if not hits and route.count('/') >= 2:      # api/ctrl/Action/{x} or a host-less "Action" route
            hits = [h for r, hs in mmroutes.items() if r.startswith(route + '/') for h in hs]
        return hits
    for fid, sk, sp, sc, sn, rt, a, b, c, line in mmrefs:
        src = node((sk, sp, sc if sk not in ('view', 'js', 'table', 'proc') else '', sn)) if sk != 'table' else None
        if rt in ('mmop', 'mmroute'):
            S['mm_api_total'] += 1
            routes = ops.get((a.lower(), b.lower()), ()) if rt == 'mmop' else {a}
            hits = [h for r in routes for h in api_of(r)]
            if hits: S['mm_api_ok'] += 1
            elif routes: S['mm_api_extern'] += 1        # a route no MM API action serves (CM external API, PAC, Core gateway)
            for t in hits: edge(src, node(t), 'api', int(len(hits) == 1), fid, line)
        elif rt == 'mmef':
            S['mm_ef_total'] += 1
            ent = dbset.get((sp, a)) if b == 'p' else a
            t = tabent.get((sp, ent)) if ent else None
            if not t and ent and len(tabany.get(ent, ())) == 1: t = next(iter(tabany[ent]))
            if t: S['mm_ef_ok'] += 1; edge(src, node(('table', '', '', t)), 'writes' if c == 'w' else 'reads', 0, fid, line)
        elif rt == 'mmsqlt':
            S['mm_sql_tab'] += 1; edge(src, node(('table', '', '', a)), 'writes' if b == 'w' else 'reads', 1, fid, line)
        elif rt == 'mmtab':                         # FROM T_X with no schema: the one known MM table of that name
            S['mm_sql_bare'] += 1
            ts = bare.get(a, ())
            if len(ts) == 1: S['mm_sql_bare_ok'] += 1; edge(src, node(('table', '', '', next(iter(ts)))), 'writes' if b == 'w' else 'reads', 0, fid, line)
        elif rt in ('mmproc', 'mmcref'):
            v = a if rt == 'mmproc' else consts.get(a.lower(), {}).get(b)
            if not v: continue
            S['mm_proc'] += 1
            edge(src, node(('proc', '', '', mm_name(*v.split('.')))), 'proc' if sk != 'proc' else 'calls', 1, fid, line)
        elif rt in ('mmjoin', 'mmfk'):
            t1, c1 = a.rsplit('.', 1); t2, c2 = b.rsplit('.', 1)
            if t1.startswith('?.'): t1 = next(iter(bare.get(t1[2:], ())), '') if len(bare.get(t1[2:], ())) == 1 else ''
            if t2.startswith('?.'): t2 = next(iter(bare.get(t2[2:], ())), '') if len(bare.get(t2[2:], ())) == 1 else ''
            if not t1 or not t2 or t1 == t2: continue
            k = ((t1, c1, t2, c2) if rt == 'mmfk' or (t1, c1) < (t2, c2) else (t2, c2, t1, c1)) + ('fk' if rt == 'mmfk' else 'join',)
            r = rels.setdefault(k, [0, fpath(fid), line]); r[0] += 1
    return rels
