"""Screen map: a screen's clickable elements -> JS function -> web action -> API -> procedures -> tables (screens.json presets)."""
import json, os, re, sqlite3, sys
from collections import defaultdict, deque

from core.config import MM_REPOS, SCREENS, load_screens
from core.db import meta
from core.parsers.razor_js import neg_cond
from core.queries import lookup, node_row
from core.text import humanize


def load_presets():
    try: return load_screens()
    except (ValueError, OSError) as e: print(f'screens.json unreadable ({e}); presets ignored', file=sys.stderr); return {}

class Screen:
    """Builds the screen tree for root views (+ their partials and included js) on top of the graph; caches per db."""
    def __init__(self, db, app=None):
        self.db, base = db, meta(db, 'base')
        self.app = app if app == 'mm' else None      # MM: DepoPlus.Web actions, /Inv/ urls, STK_MAGAZA.T_DICTIONARY labels
        self.fid = {os.path.relpath(os.path.join(r, p), base).replace('\\', '/'): i for i, r, p in db.execute('SELECT id, repo, path FROM files')}
        self.fpath = {i: p for p, i in self.fid.items()}
        self.mmfid = {i for i, r in db.execute('SELECT id, repo FROM files') if os.path.basename(r) in MM_REPOS}
        self.dict = {k: v for p in load_presets().values() if isinstance(p, dict) and p.get('app') == 'mm' for k, v in (p.get('dict') or {}).items()} if self.app else {}
        self.dict.update({k.lower(): v for k, v in list(self.dict.items()) if k.lower() not in self.dict})     # keys are case-sensitive (DepoPlus.Transfer / Depoplus.Transfer)
        try: self.res = dict(db.execute('SELECT k, v FROM res'))
        except sqlite3.Error: self.res = {}
        self.kind = {i: (k, n) for i, k, n in db.execute('SELECT id, kind, name FROM nodes')}
        self.down, self.tabs, self.rend = defaultdict(list), defaultdict(dict), defaultdict(list)
        for s, d, t in db.execute("SELECT src, dst, type FROM edges WHERE type IN ('api','calls','proc','reads','writes','renders','partial','includes')"):
            if t in ('reads', 'writes'):
                if self.tabs[s].get(d) != 'W': self.tabs[s][d] = 'W' if t == 'writes' else 'R'
            elif t == 'renders': self.rend[s].append(d)
            else: self.down[s].append((d, t))
        self.web, self.byact = {}, defaultdict(list)
        for i, (k, n) in self.kind.items():
            if self.app == 'mm':
                if k != 'web' or not n.startswith('DepoPlus.Web:'): continue
                n = n[len('DepoPlus.Web:'):]
            elif k != 'web' or '.' not in n or ':' in n: continue        # main web project only (Web.Admin etc. are other apps)
            c, a = n.rsplit('.', 1)
            self.web[(c[:-10].lower() if c.endswith('Controller') else c.lower(), a.lower())] = i
            self.byact[a.lower()].append(i)
        self.acts, self.facts = {}, {}

    def text(self, s):
        s = re.sub(r'\{R:(\w+)\}', lambda m: self.res.get(m.group(1).lower(), m.group(1)), s or '')
        if self.app: s = re.sub(r'\{D:([^{}]+)\}', lambda m: self.dict.get(m.group(1)) or self.dict.get(m.group(1).lower(), humanize(m.group(1).rsplit('.', 1)[-1])), s)
        return s.strip()

    def file_facts(self, fid):
        if fid not in self.facts:
            f = {'fn': {}, 'url': defaultdict(list), 'call': defaultdict(set), 'ui': [], 'part': {}}
            for rt, a, b, c, l in self.db.execute('SELECT rtype, a, b, c, line FROM refs WHERE fid=? AND rtype IN '
                                                  "('ui','uipart','fn','fnurl','fncall') ORDER BY line", (fid,)):
                if rt == 'fn': f['fn'].setdefault(a, l)
                elif rt == 'fnurl': f['url'][a].append((b, l))
                elif rt == 'fncall': f['call'][a].add(b)
                elif rt == 'ui': f['ui'].append((a, b, c, l))
                else: f['part'].setdefault(os.path.basename(a).lower().replace('.cshtml', ''), (c.split('\x1f') + [''])[:2])
            self.facts[fid] = f
        return self.facts[fid]

    def action(self, a):
        """web action -> procs reached (API/Utility/DAL/proc calls) and their tables."""
        if a not in self.acts:
            seen, q, procs = {a}, deque([(a, 0)]), []
            while q:
                i, d = q.popleft()
                for j, t in self.down[i]:
                    if j in seen or d > 14: continue
                    seen.add(j)
                    k = self.kind[j][0]
                    if k == 'proc': procs.append(j)
                    if k in ('table', 'view', 'js'): continue
                    if k == 'web' and t == 'calls' and self.kind[i][0] != 'web': continue
                    q.append((j, d + 1))
            tabs = {}
            for p in procs + ([j for j in seen if self.kind[j][0] in ('dal', 'util', 'cs')] if self.app else []):     # MM: EF / SQL tables of the Data methods too
                for t, m in self.tabs[p].items():
                    if tabs.get(t) != 'W': tabs[t] = m
            self.acts[a] = {'n': self.kind[a][1], 'p': sorted(procs, key=lambda p: self.kind[p][1]), 't': tabs,
                            'v': [self.kind[v][1] for v in self.rend[a]][:3]}
        return self.acts[a]

    def web_of(self, url, folder=''):
        c, _, a = url.strip('/').partition('/')
        if c == '..' and self.app: c, _, a = a.partition('/')
        if c.lower() == ('inv' if self.app else 'cm') and '/' in a: c, _, a = a.partition('/')
        return self.web.get((c.lower(), a.split('?')[0].lower()))

    def scope(self, root):
        """root view -> [(view node id, fid, parent section, parent cond)] in placement order, plus included js fids."""
        views, js, seen = [], [], {root}
        def walk(v, sec, cond, d):
            fid = self.fid.get(self.db.execute('SELECT file FROM nodes WHERE id=?', (v,)).fetchone()[0])
            if fid is None: return
            views.append((v, fid, sec, cond))
            part = self.file_facts(fid)['part']
            for j, t in self.down[v]:
                if t == 'includes' and j not in seen:
                    seen.add(j); f = self.fid.get(self.db.execute('SELECT file FROM nodes WHERE id=?', (j,)).fetchone()[0])
                    if f is not None: js.append(f)
            kids = [(j, part.get(os.path.basename(self.kind[j][1]).lower().replace('.cshtml', ''), ('', ''))) for j, t in self.down[v] if t == 'partial']
            for j, (s2, c2) in kids:
                if j in seen or d > 4: continue
                seen.add(j); walk(j, self.text(s2) or sec, ' && '.join(x for x in (cond, c2) if x), d + 1)
        walk(root, '', '', 0)
        return views, js

    def build(self, root_names, db_items=(), hide=(), profile=None, deep=True, host=None):     # deep=False: no proc/table walk (nav map)
        """host: the view that loads these roots into itself by ajax (_patientList in SearchInPatient); its JS helpers are theirs too."""
        hfn, hurl, hcall = {}, defaultdict(list), defaultdict(set)
        if host is not None:
            hviews, hjs = self.scope(host)
            for fid in [f for _, f, _, _ in hviews] + hjs:
                f = self.file_facts(fid)
                for k, l in f['fn'].items(): hfn.setdefault(k.lower(), (k, fid, l))
                for k, x in f['url'].items():
                    if k: hurl[k.lower()] += [(u, fid, l) for u, l in x]
                for k, x in f['call'].items(): hcall[k.lower()] |= x
        out = {'roots': [], 'acts': {}, 'missing': [], 'profile': profile}
        def shown(cond):      # Razor GetProfileTypeId() == N / != N conditions against the preset profile (1 hekim, 2 hemşire)
            if not profile: return True
            for alt in cond.split(' | '):
                ok = True
                for p in alt.split(' && '):
                    m = re.fullmatch(r'\(?GetProfileTypeId\(\) ([=!])= (\d+)\)?', p.strip())
                    if m and (m.group(1) == '=') != (int(m.group(2)) == profile): ok = False
                if ok: return True
            return False
        for rn in root_names:
            rows = [node_row(self.db, rn)] if isinstance(rn, int) else [r for r in lookup(self.db, 'view:' + rn) if r[1] == 'view']
            if not rows: out['missing'].append(rn); continue
            r = min(rows, key=lambda r: len(r[2]))
            views, js = self.scope(r[0])
            vids = {v for v, *_ in views}
            fn, url, call = {}, defaultdict(list), defaultdict(set)
            for v, fid, _, _ in views:
                f = self.file_facts(fid)
                for k, l in f['fn'].items(): fn.setdefault(k, (fid, l))
                for k, x in f['url'].items(): url[k] += [(u, fid, l) for u, l in x]
                for k, x in f['call'].items(): call[k] |= x
            for fid in js:
                f = self.file_facts(fid)
                for k, l in f['fn'].items(): fn.setdefault(k, (fid, l))
                for k, x in f['url'].items():
                    if k: url[k] += [(u, fid, l) for u, l in x]
                for k, x in f['call'].items(): call[k] |= x
            def ensure(name):        # onclick name not defined in the screen's files: take it from the one file that defines it
                if name in fn: return True
                if name.lower() in hfn:       # the host page's own helper (SearchInPatient.openMedicalCard), not a same-named one elsewhere
                    k, fid, l = hfn[name.lower()]; fn[name] = (fid, l); url[name] += hurl.get(name.lower(), []); call[name] |= hcall.get(name.lower(), set())
                    return True
                c = {f for f, in self.db.execute('SELECT DISTINCT fid FROM jsfn WHERE lname=?', (name.lower(),)) if (f in self.mmfid) == bool(self.app)}
                if len(c) > 1:       # an ajax-loaded list (_patientList) calls its host page's helper, defined alike on each host (SearchInPatient, SearchPatient): same urls -> any one
                    def urls(fid): return frozenset(self.web_of(u) or u.lower() for k, x in self.file_facts(fid)['url'].items() if k.lower() == name.lower() for u, _ in x if u[0] != '?')
                    us = {urls(f) for f in c}
                    if len(us) == 1 and next(iter(us)): c = {min(c, key=lambda f: self.fpath.get(f, ''))}
                if len(c) != 1: return False
                fid = c.pop(); f = self.file_facts(fid)
                for k, l in f['fn'].items():
                    if k.lower() == name.lower(): fn[name] = (fid, l); url[name] += [(u, fid, ll) for u, ll in f['url'].get(k, ())]; call[name] |= f['call'].get(k, set())
                return name in fn
            fm = re.match(r'(?i)(?:\w+/)?Views/([^/]+)/', r[2]); folder = fm.group(1) if fm else ''
            def chain(tokens):
                acts, fns = {}, []
                def add(a, d, how):     # a helper that reloads this same screen is noise
                    if a and (a not in acts or acts[a][0] > d) and not (d > 1 and vids & set(self.rend[a])): acts[a] = (d, how)
                def walk(name, d, seen):
                    if name in seen or d > 3: return
                    seen.add(name)
                    us = [u for u, _, _ in url.get(name, ())]
                    if d < 2 or not any(u[0] == '?' for u in us):     # a url-var dispatcher (GetList) helper: its literal urls are not the caller's
                        for u in us: add(u[0] != '?' and self.web_of(u), d, name)
                    for c in call.get(name, ()):
                        if c in fn or c in url: walk(c, d + 1, seen)
                for t in tokens.split():
                    k, v = t[0], t[2:]
                    if k == 'u': add(self.web_of(v), 0, '')
                    elif k == 'f':
                        name, _, arg = v.partition('(')
                        arg = arg.rstrip(')')
                        if ensure(name) or name in url: fns.append(name); walk(name, 1, set())
                        if arg:     # dispatcher: UpdateLink(this, 'DailyVisit') -> an action with that name (heuristic)
                            g = self.web.get((folder.lower(), arg.lower()))
                            if not g and len(arg) > 5 and len(self.byact.get(arg.lower(), ())) == 1: g = self.byact[arg.lower()][0]
                            if g: add(g, 1, '~' + name)
                    elif k == 'h' and '$' + v in fn: fns.append('$' + v); walk('$' + v, 1, set())
                return acts, fns
            items = []
            for v, fid, psec, pcond in views:
                vname = self.kind[v][1]
                for lab, tg, c, l in self.file_facts(fid)['ui']:
                    sec, cond, ek = (c.split('\x1f') + ['', '', ''])[:3]
                    acts, fns = chain(tg)
                    if ek in ('toggle', 'tab') and not acts and not fns: continue
                    cond = ' && '.join(x for x in (pcond, cond) if x)
                    hid = any(any(h in p and not p.startswith('!') for p in cond.split(' && ')) for h in hide) or not shown(cond)
                    lab = self.text(lab) or '(ikon) ' + ((re.search(r'[uf]:(\S+)', tg) or re.search(r'(\S+)', tg or '?')).group(1))
                    if re.fullmatch(r'Yazdır|Kapat|Kaydet|İptal|Sil|Tamam|Ara|\+|-|#.*', lab) and (m := re.search(r'h:#([\w-]+)', tg)): lab += f' (#{m.group(1)})'
                    items.append({'v': vname, 's': self.text(sec) or psec or ('(' + os.path.basename(vname)[:-7] + ')' if v != r[0] else '(Genel)'),
                                  'l': lab, 'k': ek, 'f': self.fpath[fid], 'ln': l, 'c': cond, 'fn': fns, 'h': int(hid),
                                  'a': sorted([[a, d, how] for a, (d, how) in acts.items()], key=lambda x: (x[1], self.kind[x[0]][1]))})
                if v == r[0] and '' in url:     # inline script code outside named functions: page load and anonymous handlers
                    acts = {}
                    for u, _, _ in url['']:
                        a = u[0] != '?' and self.web_of(u)
                        if a: acts.setdefault(a, (1, ''))
                    if acts: items.append({'v': vname, 's': '(Sayfa açılışı / adsız JS)', 'l': 'Sayfa yüklenirken ve adsız olaylarda çağrılanlar',
                                           'k': 'load', 'f': self.fpath[fid], 'ln': url[''][0][2], 'c': '', 'fn': [], 'h': 0,
                                           'a': sorted([[a, d, how] for a, (d, how) in acts.items()], key=lambda x: self.kind[x[0]][1])})
            secs = {it['s'] for it in items}
            def db_sec(s):       # "Alt butonlar - Poliklinik" / "PROM (Anketler)" -> the section name the view parser gave
                for c in (s, s.replace(' - ', ' › ')):
                    if c in secs: return c
                    m = [x for x in secs if x.endswith(' › ' + c)]
                    if len(m) == 1: return m[0]
                return s
            for it in db_items:
                if not isinstance(it, dict) or not it.get('url') and not it.get('label'): continue
                ro = (it.get('root') or '').replace('\\', '/').lower()
                if ro and not (r[2].lower().endswith(ro) or ro.endswith(r[2].lower())): continue
                a = self.web_of(it.get('url') or '')
                items.append({'v': r[2], 's': db_sec(it.get('section') or '(DB menü)'), 'l': it.get('label') or it.get('url'), 'k': 'db', 'f': '', 'ln': 0,
                              'c': it.get('note') or '', 'fn': [], 'h': 0, 'db': 1, 'src': it.get('source') or '', 'url': it.get('url') or '',
                              'a': [[a, 0, '']] if a else []})
            merged, idx = [], {}
            for it in items:       # if/else twins of the same button: one row, conditions joined
                k = (it['v'], it['s'], it['l'], tuple(x[0] for x in it['a']), tuple(it['fn']), it.get('db', 0))
                if k in idx:
                    o = merged[idx[k]]
                    if not it['c']: o['c'] = ''       # an unconditional twin
                    elif o['c'] and it['c'] not in o['c']: o['c'] += ' | ' + it['c']
                    o['h'] = o['h'] and it['h']
                    continue
                idx[k] = len(merged); merged.append(it)
            for it in merged if deep else ():
                for a in it['a']: self.action(a[0])
            # a condition on (nearly) every element of the page is a page condition: say it once, not on every row
            ui = [it for it in merged if it['k'] not in ('db', 'load')]
            cnt = defaultdict(int)
            for it in ui:
                for p in dict.fromkeys(it['c'].split(' && ')) if ' | ' not in it['c'] else (): cnt[p] += 1     # in order: a set made the page condition's order (and the page version) change on every build
            page = [p for p, n in cnt.items() if p and n >= 0.7 * len(ui)]
            for it in ui:
                alts = [' && '.join(p for p in alt.split(' && ') if p not in page) for alt in it['c'].split(' | ')]
                if len(alts) == 2:      # P && X | P && !X -> P
                    x, y = (s.split(' && ') for s in alts)
                    dx, dy = [p for p in x if p not in y], [p for p in y if p not in x]
                    if len(dx) == len(dy) == 1 and neg_cond(dx[0]) == dy[0]: alts = [' && '.join(p for p in x if p in y)]
                it['c'] = '' if '' in alts else ' | '.join(alts)
            out['roots'].append({'view': r[2], 'file': r[3], 'items': merged, 'page_cond': ' && '.join(page), 'id': r[0], 'url': url, 'scope': views})
        out['acts'] = {a: self.acts[a] for a in {x[0] for ro in out['roots'] for it in ro['items'] for x in it['a']}} if deep else {}
        return out

def screen_stats(sd, show_hidden=False):
    its = [it for ro in sd['roots'] for it in ro['items'] if show_hidden or not it['h']]
    el = [it for it in its if it['k'] not in ('db', 'load')]
    reach = lambda it: any(sd['acts'][a[0]]['p'] for a in it['a'])
    acts = {a[0] for it in its for a in it['a']}
    procs = {p for a in acts for p in sd['acts'][a]['p']}
    tabs = {}
    for a in acts:
        for t, m in sd['acts'][a]['t'].items():
            if tabs.get(t) != 'W': tabs[t] = m
    pct = lambda n: f'{100 * n / len(el):.0f}%' if el else '-'
    return {'elements': len(el), 'labelled': pct(sum(1 for it in el if it['l'] and not it['l'].startswith(('#', '(ikon)')))),
            'to_action': pct(sum(1 for it in el if it['a'])), 'to_proc': pct(sum(1 for it in el if reach(it))),
            'db_items': sum(1 for it in its if it['k'] == 'db'), 'sections': sum(len({it['s'] for it in ro['items'] if show_hidden or not it['h']}) for ro in sd['roots']),   # as printed: per root
            'actions': len(acts), 'procs': len(procs), 'tables': len(tabs), 'tables_written': sum(1 for m in tabs.values() if m == 'W'),
            'hidden': sum(1 for ro in sd['roots'] for it in ro['items'] if it['h'])}

def build_screen(sc, name, p, profile=None):
    # preset "profile": 1 hekim / 2 hemşire hides elements behind GetProfileTypeId() conditions; a Doktor/Hekim preset defaults to 1
    if profile is None: profile = p.get('profile') or (1 if re.search(r'(?i)doktor|hekim', name) else None)
    return sc.build(p.get('roots', []), p.get('db_items', []), p.get('hide_cond', []), profile or None)

def screen_report(db, target, cap, show_hidden, grep, profile=None):
    pre = load_presets()
    if target in ('--list', 'list', ''):
        print(f'presets ({", ".join(SCREENS)}{"" if pre else ": not found"}):')
        for k, v in pre.items(): print(f'  {k}: {", ".join(v.get("roots", []))}  ({len(v.get("db_items", []))} DB menu items)')
        print('or give a view: screen Views/Ehr/MedicalCard.cshtml'); return 0
    key = next((k for k in pre if k.lower() == target.lower()), None)
    if key and isinstance(pre[key], dict) and pre[key].get('app') == 'angular':
        print(f'{key} is an Angular preset: use  nav {key}  (and nav {key} --cond); the screen map covers Razor views only'); return 0
    p = pre[key] if key else {'roots': [target]}
    app = p.get('app') or ('mm' if re.match(r'(?i)(?:DepoPlus\.Web/)?Views/', target) and any(r[2].startswith('DepoPlus.Web/') for r in lookup(db, 'view:' + target)) else None)
    sd = build_screen(Screen(db, app), key or '', p, profile)
    for m in sd['missing']: print(f'view not found: {m}')
    st = screen_stats(sd, show_hidden)
    print(f'screen {key or target}: {st["elements"]} elements in {st["sections"]} sections (label {st["labelled"]}, to web action '
          f'{st["to_action"]}, to procs {st["to_proc"]}) · {st["db_items"]} DB menu items · {st["actions"]} actions, {st["procs"]} procs, '
          f'{st["tables"]} tables ({st["tables_written"]} written)' + (f' · {st["hidden"]} hidden (profile {sd["profile"]} / hide_cond; --all shows)' if st['hidden'] and not show_hidden else ''))
    lines, g = [0], (grep or '').lower()
    def emit(s):
        lines[0] += 1
        if lines[0] <= cap: print(s)
    name = lambda i: db.execute('SELECT name FROM nodes WHERE id=?', (i,)).fetchone()[0]
    for ro in sd['roots']:
        its = [it for it in ro['items'] if (show_hidden or not it['h']) and (not g or g in (it['l'] + ' ' + it['s']).lower())]
        emit(f'== {ro["view"]}  ({len(its)})' + (f'  page condition: {ro["page_cond"]}' if ro['page_cond'] else ''))
        bysec = defaultdict(list)
        for it in its: bysec[it['s']].append(it)
        for s, xs in bysec.items():
            emit(f'  [{s}] ({len(xs)})')
            for it in xs:
                tag = ' (DB menü' + (f': {it["src"]}' if it.get('src') else '') + ')' if it.get('db') else ''
                emit(f'    • {it["l"] or "?"}{tag}' + (f'  fn {", ".join(it["fn"][:3])}' if it['fn'] else '') +
                     (f'  {it["f"]}:{it["ln"]}' if it['f'] else f'  {it.get("url", "")}') + (f'  [{it["c"][:80]}]' if it['c'] else ''))
                for a, d, how in it['a'][:4]:
                    x = sd['acts'][a]
                    ps = [name(p) for p in x['p']]
                    ts = sorted(x['t'].items(), key=lambda t: (t[1] != 'W', name(t[0])))
                    emit(f'        -> {x["n"]}{" ~" if how.startswith("~") else ""}{f" (via {how})" if how and d > 1 and not how.startswith("~") else ""}'
                         + (f'  procs({len(ps)}): {", ".join(ps[:4])}{f" +{len(ps) - 4}" if len(ps) > 4 else ""}' if ps else '  (no proc)')
                         + (f'  tables: {" ".join(f"{name(t)}[{m}]" for t, m in ts[:6])}{f" +{len(ts) - 6}" if len(ts) > 6 else ""}' if ts else ''))
                if len(it['a']) > 4: emit(f'        ... {len(it["a"]) - 4} more actions')
    if lines[0] > cap: print(f'... {lines[0] - cap} more lines (use --cap N or --grep TEXT)')
