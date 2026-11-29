"""The visual map: collects every tab's data and writes one offline HTML file (web/shell.html + web/**/*.js + data)."""
import hashlib, importlib, json, os, re, sys
from collections import defaultdict, deque

from domains.medical.cmadmin.code.export import ad_code, ad_export, ad_nodes
from domains.medical.enabiz.code.export import en_entities, en_entity_form
from domains.medical.mm.code.export import mm_export, mm_nodes
from core.config import FORMS, REPOS, SHELL_HTML, page_file
from core.db import meta
from core.text import read_text
from core.views.conditions import Cond, cond_export, nav_export
from core.views.screen import Screen, build_screen, load_presets, screen_stats
from core.views.flowmap import FLOW_APPS, flow_export, layer_chains, razor_screens


# a project's data tables (<app>/data/*.js of web/shell.html) are not put into the page: `map` writes them to atlas-<group>.js beside it and the
# page loads the file when one of that project's tabs is first opened; the group is the project's key in the page (body[data-app])
DATA_GRP = {'cm': 'cm', 'enabiz': 'en', 'mm': 'mm', 'cmadmin': 'ad', 'jira': 'jr', 'genel': 'gn'}
WEB_MARK = re.compile(r'/\*@web:([\w./-]+)\*/')
# an open page loads a group's data file again when a newer one is published (core.js dataReload): a top-level const cannot be declared twice,
# so the data file declares its tables with var
DATA_DECL = re.compile(r'^(?:const|let) (?=[A-Za-z_$])', re.M)


def data_part(name):
    """the text a /*@web:<app>/data/...*/ file adds to its group's data file"""
    txt = open(page_file(name), encoding='utf-8').read()
    return f'// {name}\n{DATA_DECL.sub("var ", txt.rstrip())}\n'


def data_url(g, s): return f'atlas-{g}.js?v={hashlib.md5(s.encode("utf-8")).hexdigest()[:8]}'   # the content's hash: a browser never pairs a page with an old file


# the graph data (D) is split the same way: the page keeps the names and counts every tab may show (PAGE_KEYS) and each group's data file
# starts with its part, var DG_<group>={key: value, '+key': {sub: value}} (core.js dataGraph: '+key' fills that object of D). GRAPH_GRP: key ->
# group; a dict names the group of each sub key ('': any other). 'nv' (the UI map) is the file every project waits for (core.js DATA_BASE).
# SC (the old Ekran haritası) has no reader and is not written.
PAGE_KEYS = ('built', 'hub', 'hubPct', 'layers', 'layersEN', 'T')
GRAPH_GRP = {'NAV': 'nv', 'A': 'cm', 'L': 'cm', 'P': 'cm', 'pt': 'cm', 'S': 'cm', 'SCR': 'cm', 'XS': 'cm', 'EN': 'en', 'MM': 'mm', 'AD': 'ad',
             'FL': {'cm': 'cm', 'en': 'en', 'mm': 'mm', 'ad': 'ad'}, 'BR': {'cm': 'cm', 'en': 'en', 'mm': 'mm', 'ad': 'ad'},
             'FORMS': {'enabiz': 'en', '': 'cm'}}
GRAPH_DROP = ('SC',)
GRAPH_HEAD = re.compile(r"\Avar DG_\w+=JSON\.parse\('(?:[^'\\]|\\.)*'\);\n")


def graph_split(data):
    """(the page's D, {group: graph part}): the page keeps PAGE_KEYS, SCRT (CM view -> screen title: Jira names screens before CM's file is
    in) and empty FL / BR / FORMS that the files fill in place"""
    page = {k: data[k] for k in PAGE_KEYS if k in data}
    page['SCRT'] = {x[1]: x[0][0] for x in (data.get('SCR') or {}).get('s', []) if x[0]}
    page.update(FL={}, BR={'cm': [], 'en': [], 'mm': [], 'ad': []}, FORMS={})
    parts = {}
    for k, v in data.items():
        if k in PAGE_KEYS or k in GRAPH_DROP: continue
        g = GRAPH_GRP.get(k)
        if g is None: raise ValueError(f'grubu olmayan alan: {k} (core/views/export.py GRAPH_GRP)')
        if isinstance(g, str): parts.setdefault(g, {})[k] = v; continue
        for sk, sv in v.items(): parts.setdefault(g.get(sk, g.get('')), {}).setdefault('+' + k, {})[sk] = sv
    return page, parts


def graph_js(g, part):
    """the first line of a group's data file: its graph part as a JSON string (a browser parses it faster than an object literal)"""
    j = json.dumps(part, separators=(',', ':')).replace('\\', '\\\\').replace("'", "\\'")
    return f"var DG_{g}=JSON.parse('{j}');\n"


def write_data_files(od, side):
    """atlas-<group>.js beside the page, each written beside its target and moved over it in one step"""
    tmps = []
    try:
        for g, s in side.items():
            t = os.path.join(od, f'atlas-{g}.js.tmp'); tmps.append(t)
            with open(t, 'w', encoding='utf-8', newline='\n') as f: f.write(s)
        for t in tmps: os.replace(t, t[:-4])
    finally:
        for t in tmps:
            if os.path.exists(t): os.remove(t)


def write_version(out, ver, files):
    """surum.json beside the page: the page's code version (kod) and each group's data file; an open page reads it (the API's event stream,
    or the file itself) and loads a newer data file, or offers the new page when the code changed"""
    p = os.path.join(os.path.dirname(out), 'surum.json')
    with open(p + '.tmp', 'w', encoding='utf-8', newline='\n') as f: json.dump({'kod': ver, 'veri': files}, f, separators=(',', ':'))
    os.replace(p + '.tmp', p)


def export_data(out, groups):
    """`map --only jr`: only these groups' data files are written again (a Jira round, a test record); the page keeps its code and graph data,
    its DATA_FILES entry and surum.json take the new file's address, so an open page loads it without a reload"""
    if not os.path.exists(out): print(f'map --only: {out} yok; önce tam map', file=sys.stderr); return 1
    parts = {}
    for m in WEB_MARK.finditer(open(SHELL_HTML, encoding='utf-8').read()):
        app, _, rest = m.group(1).partition('/')
        if rest.startswith('data/') and DATA_GRP.get(app) in groups: parts.setdefault(DATA_GRP[app], []).append(data_part(m.group(1)))
    page = open(out, encoding='utf-8').read()
    fm, vm = re.search(r'const DATA_FILES=(\{[^}\n]*\});', page), re.search(r'<meta name="atlas-ver" content="([0-9a-f]*)">', page)
    files = json.loads(fm.group(1)) if fm else {}
    bad = [g for g in groups if g not in parts or g not in files]
    if bad: print(f'map --only: veri dosyası olmayan grup: {", ".join(bad)}', file=sys.stderr); return 1
    def head(g):        # the group's graph line stays as it is (it changes only with a full map)
        f = os.path.join(os.path.dirname(out), f'atlas-{g}.js')
        m = GRAPH_HEAD.match(open(f, encoding='utf-8').read()) if os.path.exists(f) else None
        return m.group(0) if m else ''
    side = {g: head(g) + ''.join(parts[g]) for g in groups}
    new = {**files, **{g: data_url(g, s) for g, s in side.items()}}
    write_data_files(os.path.dirname(out), side)
    if new != files:
        page = page[:fm.start(1)] + json.dumps(new, separators=(',', ':')) + page[fm.end(1):]
        with open(out + '.tmp', 'w', encoding='utf-8') as f: f.write(page)
        os.replace(out + '.tmp', out)
    write_version(out, vm.group(1) if vm else '', new)
    print(f'map --only {",".join(groups)}: {", ".join(new[g] for g in groups)}')


def export_map(db, out, hub_pct):
    # visual map: main CM web actions -> procs they reach -> CM tables (R/W); one self-contained offline HTML file
    kind = {i: (k, n) for i, k, n in db.execute('SELECT id, kind, name FROM nodes')}
    down, ptab, src = defaultdict(list), defaultdict(dict), defaultdict(set)
    for s, d, t in db.execute('SELECT src, dst, type FROM edges'):
        if t in ('api', 'calls', 'proc'): down[s].append(d)
        elif t in ('reads', 'writes') and kind[s][0] == 'proc':
            if ptab[s].get(d) != 'W': ptab[s][d] = 'W' if t == 'writes' else 'R'
        elif t in ('ajax', 'action') and kind[s][0] in ('view', 'js'): src[d].add(kind[s][1])
    T, P, ti, pi, A, aid = [], [], {}, {}, [], []
    def idx(lst, m, k):
        if k not in m: m[k] = len(lst); lst.append(kind[k][1])
        return m[k]
    nf = {i: f for i, f in db.execute('SELECT id, file FROM nodes')}
    mmset = mm_nodes(db, kind, nf)          # MM is its own screen: none of its nodes count in CM's lists and header
    for p in [p for p in ptab if p in mmset]: del ptab[p]
    for a, (k, n) in sorted(kind.items(), key=lambda x: x[1][1]):
        if k != 'web' or ':' in n: continue
        seen, q, procs = {a}, deque([a]), set()
        while q:
            for d in down[q.popleft()]:
                if d in seen: continue
                seen.add(d)
                if kind[d][0] == 'proc':
                    if ptab.get(d): procs.add(d)
                elif kind[d][0] == 'table': continue
                q.append(d)
        if procs: A.append([n, sorted(src[a])[:8], sorted(idx(P, pi, p) for p in procs)]); aid.append(a)
    for p in sorted(ptab, key=lambda p: kind[p][1]): idx(P, pi, p)      # also procs no screen reaches (WPF services, DB-only)
    pt = {pi[p]: [[idx(T, ti, t), m] for t, m in tabs.items()] for p, tabs in ptab.items()}
    L = layer_chains(kind, down, ptab, pi, aid)
    reach = defaultdict(int)
    for _, _, ps in A:
        for t in {t for p in ps for t, _ in pt.get(p, ())}: reach[t] += 1
    hubs = sorted(t for t, c in reach.items() if c > len(A) * hub_pct / 100)
    # header counts are CM's: leave out E-Nabız nodes (its files, Angular kinds, ENabiz names) and the procs / tables only they reach
    en = {i for i, (k, n) in kind.items() if k in ('ng', 'ngsvc') or (nf[i] or '').startswith(tuple(os.path.basename(r) + '/' for r in REPOS[2:4]))}
    srcs = defaultdict(set)
    for s, d in db.execute("SELECT src, dst FROM edges WHERE type IN ('proc','reads','writes','calls')"): srcs[d].add(s)
    adc, adset = ad_code(nf), ad_nodes(db, kind, nf)      # CM Admin is its own screen too: its callers never decide whose a table is
    en |= {i for i, (k, n) in kind.items() if k in ('proc', 'table') and not nf[i] and srcs.get(i, set()) - adc and srcs[i] - adc <= en}
    layers, layers_en = defaultdict(int), defaultdict(int)
    for i, (k, n) in kind.items():
        if i in mmset or i in adset: continue
        if i not in en: layers[k] += 1
        else: layers_en[k] += 1
    # schema view: every CM table with its schema and columns, plus FK / join relations between them
    sch = {}
    for n, f in db.execute("SELECT name, file FROM nodes WHERE kind='table'"):
        if '.' in n or '@' in n: continue          # E-Nabız EF tables (SCHEMA.TABLE), remote db-link tables: no DDL in KLN_DB
        m = re.search(r'KLN_DB/([A-Z_]+)/(?:TABLE|VIEW|MATERIALIZED_GORUNUM)/', f or '')
        sch[n] = m.group(1) if m else ''
    cols = dict(db.execute('SELECT t, cols FROM tcols'))
    ST = sorted(set(sch) | {r[0] for r in db.execute('SELECT t1 FROM rels UNION SELECT t2 FROM rels')})
    si = {t: i for i, t in enumerate(ST)}
    S = {'t': ST, 's': [sch.get(t, '') for t in ST], 'c': [cols.get(t, '') for t in ST],
         'r': [[si[t1], c1, si[t2], c2, k, n] for t1, c1, t2, c2, k, n in db.execute('SELECT t1, c1, t2, c2, kind, n FROM rels')]}
    cd = Cond(Screen(db))       # display-condition resolver shared by the screen and nav tabs
    data = {'A': A, 'L': L, 'P': P, 'T': T, 'pt': pt, 'hub': hubs, 'hubPct': hub_pct, 'layers': layers, 'built': meta(db, 'built'), 'S': S,
            'SC': screen_export(db, kind, cd), 'NAV': nav_export(db, cd)}
    data['SCR'] = razor_screens(db, kind, data['NAV'], aid, [k for k, p in data['NAV']['presets'].items() if not p.get('app')], 'cm')
    # Ekran ⇄ Tablo for MM, E-Nabız, CM Admin: the same picture from each project's own code (core/views/flowmap.py)
    codes = {'mm': {i for i in mmset if nf[i]}, 'en': {i for i in en if (nf[i] or '').startswith(tuple(os.path.basename(r) + '/' for r in REPOS[2:4]))}, 'ad': adc}
    data['FL'] = {}
    fails = []      # a part that raised (a project's flow, an app's outside links, the outside screens): the page is not written, the command exits 1
    def fail(what, e): fails.append(what); print(f'{what}: {type(e).__name__}: {e}', file=sys.stderr)
    for key in FLOW_APPS:
        try:
            fx = flow_export(db, kind, codes[key], data['NAV'], key)
            if fx: data['FL'][key] = fx
        except Exception as e: fail(f'flow {key}', e)
    fp = FORMS
    if os.path.exists(fp): data['FORMS'] = json.load(open(fp, encoding='utf-8'))
    ef = en_entity_form(db)        # E-Nabız veri paketleri: generated from the code, same panel format
    if ef: data.setdefault('FORMS', {})['enabiz'] = ef
    ent = en_entities(db, next((p.get('titles') for p in load_presets().values() if isinstance(p, dict) and p.get('app') == 'angular'), None))
    if ent: data['EN'], data['layersEN'] = ent, dict(layers_en)        # the "E-Nabız: Entity" tab
    mmx = mm_export(db, kind, mmset)
    if mmx: data['MM'] = mmx                                             # the MM tabs: header, "MM: Entity / Tablo", "MM: Şema ilişkileri"
    adx = ad_export(db, kind, adset)
    if adx: data['AD'] = adx                                             # the CM Admin tabs: header, "Entity / Tablo", "Şema ilişkileri", "Risk"
    # outside links (map tab "Dış bağlantılar"): each app's side lives in its own module (<app>/code/bridge.py), so the chats never
    # edit the same file. Each exports rows(db, ctx) -> list of [key, kind, name, 'file:line', mode, extra[]]; a failing one stops the page (fails).
    data['BR'] = {'cm': [], 'en': [], 'mm': [], 'ad': []}
    for side, app in (('cm', 'cm'), ('en', 'enabiz'), ('mm', 'mm'), ('ad', 'cmadmin')):
        try:
            mod = importlib.import_module(f'domains.medical.{app}.code.bridge')
            data['BR'][side] = mod.rows(db, {'read_text': read_text, 'REPOS': REPOS, 'meta': meta})
        except Exception as e: fail(f'{app}/code/bridge.py', e)
    # screens CM opens that are not its own (CM "Dış bağlantılar" → "Açılan dış ekranlar"): domains/medical/cm/code/extscreens.py; a failing one stops the page (fails)
    try:
        from domains.medical.cm.code.extscreens import rows as xs_rows
        data['XS'] = xs_rows({'read_text': read_text, 'REPOS': REPOS, 'presets': load_presets})
    except Exception as e: fail('cm/code/extscreens.py', e)
    tpl = open(SHELL_HTML, encoding='utf-8').read()
    # the page's API base for its own calls (Jira "Testi başlat"): the server sets it (settings.json PageApi); empty: the button is not drawn
    tpl = tpl.replace('/*API*/', re.sub(r'[^A-Za-z0-9/._:-]', '', os.environ.get('CODEMAP_PAGE_API', '')))
    # /*@web:PATH*/ -> <app>/web/..., shared/jira/... or the shared web/PATH (config.page_file), as is (a missing file is an error)
    parts = {}       # group -> the text of its data file
    def inc(m):
        app, _, rest = m.group(1).partition('/')
        if not (rest.startswith('data/') and app in DATA_GRP): return open(page_file(m.group(1)), encoding='utf-8').read()
        parts.setdefault(DATA_GRP[app], []).append(data_part(m.group(1))); return ''
    tpl = WEB_MARK.sub(inc, tpl)
    try: dpage, gparts = graph_split(data)
    except ValueError as e: fail('graf verisi', e); dpage, gparts = data, {}
    gjs = {g: graph_js(g, p) for g, p in gparts.items()}
    side = {g: gjs.get(g, '') + ''.join(parts.get(g, [])) for g in [*parts, *(g for g in gjs if g not in parts)]}
    files = {g: data_url(g, s) for g, s in side.items()}
    djs = json.dumps(dpage, separators=(',', ':')).replace('</', '<\\/')
    # the page's code version: the page's code only, without the data file names (a new Jira file alone is not a new page; a new graph
    # is not either (26.11.2026): the graph follows the watched repos, so every CM / MM commit showed "Yeni sürüm"; the graph comes with the
    # group's data file, which an open page reloads without a reload. Only the page's own code makes a new version. surum.json carries it
    ver = hashlib.md5(tpl.encode('utf-8')).hexdigest()[:10]
    tpl = tpl.replace('/*VER*/', ver)
    if '/*FILES*/{}' not in tpl:       # a shell without the mark keeps everything in the page
        side, files, djs = {}, {}, json.dumps(data, separators=(',', ':')).replace('</', '<\\/')
    else: tpl = tpl.replace('/*FILES*/{}', json.dumps(files, separators=(',', ':')))
    if '/*DATA*/null' not in tpl: fails.append('web/shell.html: /*DATA*/null yok')
    if fails:       # the page on disk stays as it was: a page with an empty tab is never published
        print(f'map: sayfa yazılmadı, {len(fails)} bölüm üretilemedi: {", ".join(fails)}', file=sys.stderr)
        return 1
    os.makedirs(os.path.dirname(out), exist_ok=True)
    # written beside the target and moved over it in one step: a reader (the preview, the server's publish copy) never sees a half page;
    # the data files first, the page last, so the page on disk never names a file that is not there
    write_data_files(os.path.dirname(out), side)
    tmp = out + '.tmp'
    try:
        with open(tmp, 'w', encoding='utf-8') as f: f.write(tpl.replace('/*DATA*/null', djs))
        os.replace(tmp, out)
    finally:
        if os.path.exists(tmp): os.remove(tmp)
    write_version(out, ver, files)
    print(f'map: {out}  (+ {len(side)} data files; {len(A)} web actions, {len(P)} procs, {len(T)} tables, {len(hubs)} common tables hidden by default; '
          f'screen presets: {", ".join(data["SC"]) or "none (screens.json missing)"})')

def screen_export(db, kind, cd=None):
    # "Ekran haritası" tab: per preset, roots -> items (section, label, chain), with action/proc/table lists by index; item[12] = display condition atoms
    sc, out = Screen(db), {}
    cd = cd or Cond(sc)
    for name, p in load_presets().items():
        if not isinstance(p, dict) or p.get('app'): continue      # Angular / MM presets: their own screens (arayüz haritası), not CM's Ekran haritası
        sd = build_screen(sc, name, p)
        A, P, T, ai, pi, ti, C, ci = [], [], [], {}, {}, {}, [], {}
        def conds(it, ro):
            ctx = {'view': it['f'], 'root': ro['id'], 'qs': '', 'scope': cd.scope_of(ro['id'])}
            if it.get('db'): aa = cd.db_atoms(it.get('src', ''), it['c'])
            else: aa = (cd.atoms(it['c'], ctx) if it['c'] else []) + (cd.toggles(f"{it['f']}:{it['ln']}", ctx) if it['f'] and it['ln'] and it['k'] != 'load' else [])
            out = []
            for a in aa:
                k = (a['k'], a['v'], a['s'], a.get('at', ''), a['t'])
                if k not in ci: ci[k] = len(C); C.append(a)
                out.append(ci[k])
            return out
        def ix(lst, m, k, v):
            if k not in m: m[k] = len(lst); lst.append(v())
            return m[k]
        def act(a):
            x = sd['acts'][a]
            return [x['n'], [ix(P, pi, q, lambda: kind[q][1]) for q in x['p']],
                    [[ix(T, ti, t, lambda: kind[t][1]), m] for t, m in sorted(x['t'].items(), key=lambda t: (t[1] != 'W', kind[t[0]][1]))], x['v']]
        roots = [{'v': ro['view'], 'f': ro['file'], 'pc': ro['page_cond'],
                  'it': [[it['s'], it['l'], it['k'], it['f'], it['ln'], it['c'], it['fn'], it['h'], it.get('db', 0), it.get('src', ''), it.get('url', ''),
                          [[ix(A, ai, a, lambda: act(a)), d, how] for a, d, how in it['a']], conds(it, ro)] for it in ro['items']]} for ro in sd['roots']]
        out[name] = {'roots': roots, 'A': A, 'P': P, 'T': T, 'profile': sd['profile'], 'st': screen_stats(sd), 'missing': sd['missing'], 'C': cond_export(C)}
    return out
