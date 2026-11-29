"""Resolution: turns the parsed facts of every file into graph nodes (web / api / util / dal / proc / table ...) and edges.

MM and CM Admin resolve in their own modules (domains/medical/mm/code/resolve.py, domains/medical/cmadmin/code/resolve.py) so their names never mix with CM's."""
import os, re
from collections import defaultdict

from domains.medical.cmadmin.code.resolve import ad_resolve
from domains.medical.mm.code.resolve import mm_resolve
from core.config import AD_PRE, AD_REPOS, EXT, MM_REPOS
from core.db import meta
from core.parsers.angular import NG_UI_RT
from core.parsers.razor_js import UI_RT
from core.queries import pick


def short_proj(p): return p.replace('AtlasPlus.', '')
MAIN = {'web': 'AtlasPlus.Web', 'api': 'AtlasPlus.WebAPI', 'view': 'AtlasPlus.Web', 'js': 'AtlasPlus.Web'}
def display(kind, proj, cls, name):
    if kind == 'ngsvc': return f'{cls}.{name}'
    if proj.startswith(AD_PRE): return f'{proj}:{cls}.{name}'          # CM Admin: CMAdmin.WebApi:NurseController.X (CM has NurseController too)
    if kind in ('util', 'dal', 'cs') and (proj.startswith(('Demo.MM', 'Demo.Mm', 'DepoPlus', 'DepoplusPlus', 'TraceyIntegration', 'OBJDB')) or 'BoundedContext' in proj):
        return f'{proj}:{cls}.{name}'        # MM: class names repeat across modules (ItemData in Item / Production / Report)
    if proj.startswith('ENabizWeb.') and kind in ('util', 'dal', 'cs'): return f'{proj.replace("ENabizWeb.", "ENabiz.")}:{cls}.{name}'
    if kind in ('web', 'api'): return (f'{short_proj(proj)}:' if proj != MAIN[kind] else '') + f'{cls}.{name}'
    if kind == 'util': return f'Utility.{cls}.{name}'
    if kind == 'dal': return f'DAL.{cls}.{name}'
    if kind == 'cs': return f'{short_proj(proj)}:{cls}.{name}'
    if kind in ('view', 'js'): return (f'{short_proj(proj)}/' if proj != MAIN[kind] else '') + name
    return name   # proc / table / trigger

def api_proj(web_proj):
    p = web_proj.split('.')
    return '.'.join(x + 'API' if x == 'Web' else x for x in p) if 'Web' in p else web_proj

def resolve(db):
    files = {i: (r, p) for i, r, p in db.execute('SELECT id, repo, path FROM files')}
    roots = sorted({r for r, _ in files.values()})
    base = os.path.commonpath(roots) if len(roots) > 1 else os.path.dirname(roots[0]) if roots else ''
    def fpath(fid):
        r, p = files[fid]
        return os.path.relpath(os.path.join(r, p), base).replace('\\', '/')
    meta(db, 'base', base)
    nodes, nid = {}, {}
    def node(key, fid=None, line=0):
        if key not in nid:
            nid[key] = len(nid) + 1
            nodes[key] = [nid[key], key[0], display(*key), fpath(fid) if fid else None, line]
        elif fid and nodes[key][3] is None: nodes[key][3:5] = [fpath(fid), line]
        return nid[key]
    methods = defaultdict(set)      # (kind, proj, cls_lower) -> {name_lower: name}
    mnames = {}
    classes = defaultdict(set)      # (kind, cls_lower) -> {proj}
    pconst, views, js_by_base, procs, schemas, ctrls = {}, {}, defaultdict(list), {}, set(), defaultdict(set)
    tcols = {}                      # table -> columns from its CREATE TABLE (to drop joins on non-columns)
    bases, eftab, dstab, routes = defaultdict(list), {}, {}, defaultdict(list)     # E-Nabız: base classes, EF entity -> table, ASP.NET Core routes
    kids, genp = defaultdict(list), {}                                              # E-Nabız: derived classes with their generic args, generic params
    mmfids = {i for i, (r, p) in files.items() if os.path.basename(r) in MM_REPOS}  # MM files: their classes are only matched among MM projects
    mmp, mmdefs, mmrefs, mmroutes = set(), defaultdict(list), [], defaultdict(list)
    adfids = {i for i, (r, p) in files.items() if os.path.basename(r) in AD_REPOS}  # CM Admin files: its own family, resolved in ad_resolve
    addefs, adrefs = [], []
    for fid, kind, proj, cls, name, line, extra in db.execute('SELECT * FROM defs'):
        if fid in adfids: addefs.append((fid, kind, proj, cls, name, line, extra)); continue
        if fid in mmfids:
            if kind.startswith('mm'):
                mmdefs[kind].append((fid, proj, cls, name, line, extra))
                if kind == 'mmproc': node(('proc', '', '', name), fid, line)
                continue
            if proj: mmp.add(proj)
            if kind == 'api' and extra: mmroutes[extra].append((kind, proj, cls, name))
        if kind == 'pconst': pconst[('=', cls, name)] = extra; pconst[(cls.lower(), name.lower())] = extra; pconst.setdefault(('*', name.lower()), extra); continue
        if kind == 'error': continue
        if kind == 'inherit':
            bases[(proj, cls.lower())].append(name); kids[(proj, name.lower())].append((cls, extra.split(',') if extra else [])); continue
        if kind == 'genparams': genp[(proj, cls.lower())] = extra.split(','); continue
        if kind in ('efcol', 'efkey', 'efrel', 'efprop'): continue       # E-Nabız entity details: read by the map (en_entities)
        if kind == 'eftable': eftab[cls] = (name, extra); continue
        if kind == 'dstable': dstab[name] = extra; continue
        if kind == 'api' and extra and proj.startswith('ENabizWeb'):
            v, _, tpl = extra.partition(' ')
            routes[cls[:-10].lower()].append((v, re.sub(r'\{[^}]*\}', '{x}', tpl.strip('/')).lower(), (kind, proj, cls, name)))
        if kind == 'cols': tcols[name] = set(extra.split(',')) if extra else set(); continue
        if kind in ('proc', 'trigger', 'table'):
            schemas.add(proj); key = (kind, '', '', name)
            if kind == 'proc': procs[name] = key
            if kind == 'table': key = ('table', '', '', name)
            node(key, fid, line); continue
        if kind in ('view', 'js'):
            key = (kind, proj, '', name); node(key, fid, line)
            if kind == 'view': views[(proj, name.lower())] = key
            else: js_by_base[(proj, os.path.basename(name).lower())].append(key)
            continue
        key = (kind, proj, cls, name); node(key, fid, line)
        methods[(kind, proj, cls.lower())].add(name.lower()); mnames[(kind, proj, cls.lower(), name.lower())] = key
        classes[(kind, cls.lower())].add(proj)
        if kind == 'web': ctrls[proj].add(cls[:-10].lower())
    edges = {}
    S = defaultdict(int)
    def edge(s, d, typ, exact, fid, line):
        k = (s, d, typ)
        if k not in edges: edges[k] = [exact, fpath(fid), line]
        elif exact > edges[k][0]: edges[k][0] = exact
    def find_method(kind, cls, name, proj=None, d=0, mm=False):
        # classes are matched inside one family only: MM projects for MM callers, CM / E-Nabız projects for the rest
        cl, nl = cls.lower(), name.lower()
        ps = [proj] if proj and proj in classes.get((kind, cl), ()) else sorted(p for p in classes.get((kind, cl), ()) if (p in mmp) == mm)
        for p in ps:
            if nl in methods[(kind, p, cl)]: return mnames[(kind, p, cl, nl)]
        for p in ps if d < 4 else ():           # E-Nabız / MM: a method inherited from a (generic) base class of the same project
            for b in bases.get((p, cl), ()):
                t = find_method(kind, b, name, p, d + 1, mm) if p in classes.get((kind, b.lower()), ()) else None
                if t: return t
        return None
    mmmod = lambda p: re.sub(r'^(?:Demo\.MM\.(?:Service\.)?|DepoPlus\.)', '', p).split('.')[0].lower()
    def mm_find(cands, meth, sp):
        """MM call target: IXAppService -> XAppService; same project first, then same module (Charge.AppService -> Charge.Data),
        else the only one; several equal candidates -> all, heuristic."""
        hits = []
        for k in ('dal', 'util', 'cs', 'api', 'web'):
            for c in cands:
                for p in sorted(x for x in classes.get((k, c.lower()), ()) if x in mmp):
                    t = find_method(k, c, meth, p, mm=True)
                    if t and t not in hits: hits.append(t)
        side = lambda x: x.startswith(('Demo.MM', 'Demo.Mm', 'TraceyIntegration', 'OBJDB', 'Translate'))     # back-end repo / web repo
        for pick in (lambda t: t[1] == sp, lambda t: mmmod(t[1]) == mmmod(sp), lambda t: side(t[1]) == side(sp)):
            sel = [t for t in hits if pick(t)]
            if sel: return [(sel[0], int(len(sel) == 1))]
        return [(t, int(len(hits) == 1)) for t in hits[:4]]
    def en_table(ent):                # EF entity -> table node: CM schema tables join the CM node, others are SCHEMA.TABLE
        if ent not in eftab: return None
        t, s = eftab[ent]
        t = dstab.get(t[1:], '') if t.startswith('@') else t
        s = pconst.get(('=', 'Constant', s), s) if s else pconst.get(('=', 'Constant', 'Scheme'), 'ENABIZ')
        if not t: return None
        return ('table', '', '', t) if s in schemas and ('table', '', '', t) in nid else ('table', '', '', f'{s}.{t}')
    dsends = sorted({b for b, in db.execute("SELECT b FROM refs WHERE rtype='ngds' AND b != ''")})    # dataset endpoints (dynamic api controller)
    dsalt = '(?:' + '|'.join(re.escape(e.lower()) for e in dsends) + ')' if dsends else None
    def seg_ok(p, t, dyn):    # a dynamic call's {x} may also be a dataset endpoint name (parent/{id}/{subEndpoint})
        return p == t or dyn and dsalt and '{x}' in p and t != '{x}' and re.fullmatch(re.escape(p).replace(re.escape('{x}'), dsalt), t)
    def en_routes(ctrl, path, verb):
        hits, ps = [], path.lower().split('/')
        for c in (dsends if ctrl == '*' else [ctrl]):
            rs = [r for r in routes.get(c.lower(), ()) if r[1] == path.lower() or ctrl == '*' and len(r[1].split('/')) == len(ps) and all(seg_ok(p, t, True) for p, t in zip(ps, r[1].split('/')))]
            hits += [r[2] for r in rs if not verb or r[0] == verb] or [r[2] for r in rs]
        return hits
    def concretes(p, c, param, d=0):      # generic param of base class c (TRepository) -> the concrete types its derived classes pass
        ps_ = genp.get((p, c.lower()), [])
        if param not in ps_ or d > 5: return []
        i, out = ps_.index(param), []
        for ch, args in kids.get((p, c.lower()), ()):
            if i < len(args): out += concretes(p, ch, args[i], d + 1) if args[i] in genp.get((p, ch.lower()), []) else [args[i]]
        return out
    def proc_key(s):
        p = s.strip().strip('"').upper().split('.')
        if len(p) == 3 or (len(p) == 2 and p[0] in schemas): p = p[1:]
        n = '.'.join(p)
        if n in procs: return procs[n], 1
        return ('proc', '', '', n + EXT), 0
    rels = {}     # (t1, c1, t2, c2, kind) -> [count, file, line]; fk is child -> parent, join is unordered
    jsfn = []     # JS function definitions (screen map: onclick name -> defining file when it is not in the screen's own files)
    for fid, sk, sp, sc, sn, rt, a, b, c, line in db.execute('SELECT * FROM refs'):
        if fid in adfids: adrefs.append((fid, sk, sp, sc, sn, rt, a, b, c, line)); continue
        if rt in UI_RT or rt in NG_UI_RT:
            if rt == 'fn' and a: jsfn.append((a.lower(), fid, line))
            continue
        if rt in ('fk', 'join'):
            t1, c1 = a.split('.', 1); t2, c2 = b.split('.', 1)
            if rt == 'join' and ((tcols.get(t1) and c1 not in tcols[t1]) or (tcols.get(t2) and c2 not in tcols[t2])): continue
            r = rels.setdefault((t1, c1, t2, c2, rt), [0, fpath(fid), line]); r[0] += 1
            continue
        if fid in mmfids and rt.startswith('mm'): mmrefs.append((fid, sk, sp, sc, sn, rt, a, b, c, line)); continue
        if sk in ('proc', 'trigger'): src = node((sk, '', '', sn))
        else: src = node((sk, sp, sc if sk not in ('view', 'js') else '', sn))
        if rt == 'call' and fid in mmfids:
            cls = re.sub(r'<.*', '', a.split('.')[-1])
            for t, ex in mm_find([cls] + ([cls[1:]] if re.match(r'I[A-Z]', cls) else []), b, sp):
                if t != (sk, sp, sc, sn): edge(src, node(t), 'calls', ex, fid, line)
        elif rt == 'call' and sp.startswith('ENabizWeb'):      # E-Nabız: IXService -> XService (convention DI), inherited methods
            cls = re.sub(r'<.*', '', a.split('.')[-1])
            cands = [cls] + ([cls[1:]] if re.match(r'I[A-Z]', cls) else [])
            t = next((t for k in ('util', 'dal', 'cs', 'api') for c_ in cands if (k, c_.lower()) in classes for t in [find_method(k, c_, b)] if t), None)
            if t and t != (sk, sp, sc, sn): edge(src, node(t), 'calls', 1, fid, line)
            elif not t:                   # Repository.X() in a generic base (TRepository): every concrete repository its derived services pass
                for cc in dict.fromkeys(concretes(sp, sc, cls)):
                    cc = cc[1:] if re.match(r'I[A-Z]', cc) else cc
                    t = next((t for k in ('dal', 'util', 'cs') if (k, cc.lower()) in classes for t in [find_method(k, cc, b)] if t), None)
                    if t: edge(src, node(t), 'calls', 0, fid, line)
        elif rt == 'ngcall':
            t = find_method('ngsvc', a, b)
            if t: edge(src, node(t), 'calls', 1, fid, line)
        elif rt == 'ngnew':
            for p_ in classes.get(('ngsvc', a.lower()), ()):
                for m_ in methods[('ngsvc', p_, a.lower())]: edge(src, node(mnames[('ngsvc', p_, a.lower(), m_)]), 'calls', 0, fid, line)
        elif rt == 'ngapi':
            S['ng_api_total'] += 1
            hits = en_routes(a, b, c.split(' ')[0])
            if hits: S['ng_api_ok'] += 1
            for t in hits: edge(src, node(t), 'ajax', int(a != '*' and len(hits) == 1), fid, line)
        elif rt == 'ef':
            t = en_table(a)
            if t: edge(src, node(t), 'writes' if b == 'w' else 'reads', 0, fid, line)
        elif rt == 'call':
            parts = a.split('.'); cls = re.sub(r'<.*', '', parts[-1]); quals = parts[:-1]
            order = ['dal'] if 'DAL' in quals else ['util'] if 'Utility' in quals else \
                ['dal', 'util'] if (sk == 'dal' or 'dal' in c.lower()) else ['util', 'dal']
            if sk == 'cs': order += ['cs']
            for i, k in enumerate(order):
                if (k, cls.lower()) in classes:
                    t = find_method(k, cls, b, sp if k == 'cs' else None)
                    if t:
                        ex = 1 if (quals or i == 0 or not (order[0], cls.lower()) in classes) else 0
                        edge(src, node(t), 'calls', ex, fid, line); break
        elif rt == 'self':
            t = find_method(sk, sc, a, sp) if sk in ('web', 'api', 'util', 'dal', 'cs') else None
            if t and t != (sk, sp, sc, sn): edge(src, node(t), 'calls', 1, fid, line)
        elif rt == 'api':
            S['api_total'] += 1
            if b == '?': continue
            ctrl = (a or sc[:-10]) + 'APIController'
            t = find_method('api', ctrl, b, api_proj(sp))
            if t: S['api_ok'] += 1; edge(src, node(t), 'api', 1 if t[1] == api_proj(sp) else 0, fid, line)
        elif rt in ('proc', 'pconst'):
            # proc: a=name ('?' if unresolved), b=mode;  pconst: a=class, b=constant, c=mode
            mode = b if rt == 'proc' else c
            if mode == 'exec': S['exec_total'] += 1
            name = (a if a != '?' else None) if rt == 'proc' else \
                pconst.get(('=', a, b)) or pconst.get((a.lower(), b.lower())) or pconst.get(('*', b.lower()))   # C# names are case-sensitive
            if not name: continue
            key, found = proc_key(name)
            if mode == 'exec': S['exec_named'] += 1; S['exec_in_db'] += found
            edge(src, node(key), 'proc', 1 if mode in ('exec', 'sql') else 0, fid, line)
        elif rt == 'view':
            S['view_total'] += 1
            t = find_view(views, sp, a, b)
            if t: S['view_ok'] += 1; edge(src, node(t), 'renders', 1, fid, line)
        elif rt in ('url', 'urlact'):
            proj = sp if sp in ctrls else MAIN['web']
            if a.lower() not in ctrls[proj]: continue
            S['url_total'] += 1
            t = find_method('web', a + 'Controller', b, proj)
            if t: S['url_ok'] += 1; edge(src, node(t), 'ajax' if sk == 'js' or rt == 'url' else 'action', 1, fid, line)
        elif rt == 'partial':
            t = find_view(views, sp, a, b)
            if t: edge(src, node(t), 'partial', 1, fid, line)
        elif rt == 'script':
            al = a.lower(); b_ = al.split('/')[-1]
            c_ = js_by_base.get((sp, b_)) or js_by_base.get((MAIN['js'], b_)) or []
            exact = [t for t in c_ if t[3].lower() == al or t[3].lower().endswith('/' + al)]
            for t in (exact[:1] or c_[:3]): edge(src, node(t), 'includes', 1 if exact or len(c_) == 1 else 0, fid, line)
        elif rt == 'dbcall':
            n = f'{a}.{b}' if a else b
            if n in procs: edge(src, node(procs[n]), 'calls', int(c), fid, line)
        elif rt == 'table':
            edge(src, node(('table', '', '', a)), {'w': 'writes', 't': 'fires_on'}.get(b, 'reads'), 1, fid, line)
    mmrels = mm_resolve(mmdefs, mmrefs, mmroutes, mmp, node, edge, nid, S, fpath)
    if addefs: ad_resolve(db, addefs, adrefs, node, edge, nid, S, procs, schemas)
    db.execute('DELETE FROM nodes'); db.execute('DELETE FROM edges')
    db.execute('DROP INDEX IF EXISTS ix_es'); db.execute('DROP INDEX IF EXISTS ix_ed'); db.execute('DROP INDEX IF EXISTS ix_nl')
    db.executemany('INSERT INTO nodes VALUES(?,?,?,?,?,?)', [(i, k, n, n.lower(), f, l) for i, k, n, f, l in nodes.values()])
    db.executemany('INSERT INTO edges VALUES(?,?,?,?,?,?)', [(s, d, t, e, f, l) for (s, d, t), (e, f, l) in edges.items()])
    db.executescript('CREATE INDEX ix_es ON edges(src); CREATE INDEX ix_ed ON edges(dst); CREATE INDEX ix_nl ON nodes(lname);')
    db.execute('DROP TABLE IF EXISTS rels')
    db.execute('CREATE TABLE rels(t1 TEXT, c1 TEXT, t2 TEXT, c2 TEXT, kind TEXT, n INT, file TEXT, line INT)')
    db.execute('DROP TABLE IF EXISTS tcols'); db.execute('CREATE TABLE tcols(t TEXT PRIMARY KEY, cols TEXT)')
    db.executemany('INSERT INTO tcols VALUES(?,?)', [(t, ','.join(sorted(c))) for t, c in tcols.items()])
    db.executemany('INSERT INTO rels VALUES(?,?,?,?,?,?,?,?)', [k + tuple(v) for k, v in rels.items()])
    db.execute('DROP TABLE IF EXISTS jsfn'); db.execute('CREATE TABLE jsfn(lname TEXT, fid INT, line INT)')
    db.executemany('INSERT INTO jsfn VALUES(?,?,?)', jsfn); db.execute('CREATE INDEX ix_jsfn ON jsfn(lname)')
    S['rel_fk'] = sum(1 for k in rels if k[4] == 'fk'); S['rel_join'] = sum(1 for k in rels if k[4] == 'join')
    db.execute('DROP TABLE IF EXISTS mmrels')       # MM table relations (EF / DDL FK, SQL joins): the "MM: Şema ilişkileri" tab
    db.execute('CREATE TABLE mmrels(t1 TEXT, c1 TEXT, t2 TEXT, c2 TEXT, kind TEXT, n INT, file TEXT, line INT)')
    db.executemany('INSERT INTO mmrels VALUES(?,?,?,?,?,?,?,?)', [k + tuple(v) for k, v in mmrels.items()])
    return dict(S)

def find_view(views, proj, name, ctrl):
    n = name.replace('\\', '/').lstrip('~').lstrip('/')
    if not n.lower().endswith('.cshtml'): n += '.cshtml'
    if n.startswith('../'): n, name = 'Views/' + n[3:], '/'          # PartialView("../Nurse/_X") from Views/Kitchen
    cands = [n] if name.startswith(('~', '/')) else ([f'Views/{ctrl}/{n}'] if ctrl else []) + [f'Views/Shared/{n}', f'Views/{n}']
    for p in (proj, MAIN['view']):
        for c in cands:
            if (p, c.lower()) in views: return views[(p, c.lower())]
    return None
