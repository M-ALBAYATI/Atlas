"""CM Admin resolution: its own family, so its class names (NurseController ...) never match CM's."""
import re
from collections import defaultdict

from core.config import EXT
from core.parsers.angular import NG_UI_RT
from core.parsers.razor_js import UI_RT


def ad_table(full, nid, cmtab):
    """CM Admin table node: a table KLN_DB defines in that schema is CM's (bare-named) node, anything else is SCHEMA.TABLE (MM / E-Nabız
    nodes of the same name are shared)."""
    s, _, t = full.partition('.')
    k = ('table', '', '', t)
    return k if k in nid and s in cmtab.get(t, ()) else ('table', '', '', full)

def ad_resolve(db, addefs, adrefs, node, edge, nid, S, procs, schemas):
    """CM Admin facts -> nodes / edges, inside its own family (its class names repeat CM's: NurseController, DrugRepository): Angular
    component -> service (ngcall / ngnew) -> API action (environment.apiUrl + '/Ctrl/Action' against [Route("api/[controller]")] +
    [HttpPost("Action")]) -> Application -> Repository (IX -> X by name) -> EF entity -> table, raw SQL tables, BEGIN X(..) procs."""
    methods, mnames, croute, apis, ent_tab, dbset = defaultdict(set), {}, {}, [], {}, {}
    cmtab = defaultdict(set)
    for n_, s_ in db.execute("SELECT name, proj FROM defs WHERE kind='table'"): cmtab[n_].add(s_)
    for fid, kind, proj, cls, name, line, extra in addefs:
        if kind == 'adroute': croute[cls] = extra
        elif kind == 'adtable': ent_tab.setdefault(name, extra.split('|')[0])
        elif kind == 'addbset': dbset[name] = extra
        elif kind in ('api', 'util', 'dal', 'cs', 'ng', 'ngsvc'):
            key = (kind, proj, cls, name); node(key, fid, line)
            methods[(kind, cls.lower())].add(name.lower()); mnames[(kind, cls.lower(), name.lower())] = key
            if kind == 'api' and extra: apis.append((cls, extra, key))
    routes = defaultdict(list)          # 'api/nurse/getallnursediagnosis' -> [(verb, api key)]
    for cls, extra, key in apis:
        verb, _, tpl = extra.partition(' ')
        pre = croute.get(cls, 'api/[controller]').replace('[controller]', re.sub(r'Controller$', '', cls))
        routes[re.sub(r'\{[^}]*\}', '{x}', f'{pre}/{tpl}'.strip('/')).lower()].append((verb, key))
    def find(kinds, cls, meth):
        for k in kinds:
            for c in [cls] + ([cls[1:]] if re.match(r'I[A-Z]', cls) else []):       # IXApplicationService -> XApplicationService
                t = mnames.get((k, c.lower(), meth.lower()))
                if t: return t
        return None
    for fid, sk, sp, sc, sn, rt, a, b, c, line in adrefs:
        if rt in UI_RT or rt in NG_UI_RT: continue
        if rt == 'ngapi':
            S['ad_api_total'] += 1
            vb = c.split(' ')[0]
            hits = routes.get(f'api/{a}/{b}'.lower().rstrip('/'), [])
            hits = [k for v, k in hits if not vb or v == vb] or [k for v, k in hits]
            if hits: S['ad_api_ok'] += 1
            for t in hits: edge(node((sk, sp, sc, sn)), node(t), 'ajax', int(len(hits) == 1), fid, line)
            continue
        src = (sk, sp, sc, sn)
        if rt == 'ngcall':
            t = find(('ngsvc',), a, b)
            if t: edge(node(src), node(t), 'calls', 1, fid, line)
        elif rt == 'ngnew':
            for k, t in mnames.items():
                if k[0] == 'ngsvc' and k[1] == a.lower(): edge(node(src), node(t), 'calls', 0, fid, line)
        elif rt == 'call':
            t = find(('util', 'dal', 'api', 'cs'), re.sub(r'<.*', '', a.split('.')[-1]), b)
            if t and t != src: edge(node(src), node(t), 'calls', 1, fid, line)
        elif rt == 'self':
            t = find((sk,), sc, a) if sk in ('api', 'util', 'dal', 'cs') else None
            if t and t != src: edge(node(src), node(t), 'calls', 1, fid, line)
        elif rt in ('adef', 'adset'):
            S['ad_ef_total'] += 1
            tb = ent_tab.get(a if rt == 'adef' else dbset.get(a, ''))
            if tb: S['ad_ef_ok'] += 1; edge(node(src), node(ad_table(tb, nid, cmtab)), 'writes' if b == 'w' else 'reads', 0, fid, line)
        elif rt == 'adsql':
            S['ad_sql'] += 1; edge(node(src), node(ad_table(a, nid, cmtab)), 'writes' if b == 'w' else 'reads', 1, fid, line)
        elif rt == 'adproc':
            p = a.split('.')
            if len(p) > 1 and p[0] in schemas: p = p[1:]
            n_ = '.'.join(p)
            S['ad_proc'] += 1; edge(node(src), node(procs.get(n_, ('proc', '', '', n_ + EXT))), 'proc', 1, fid, line)
