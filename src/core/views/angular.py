"""UI map of an Angular front end (menu -> pages -> dialogs) with its display conditions; E-Nabız uses it as is, CM Admin
extends it (domains/medical/cmadmin/code/nav.py)."""
import json, os, re
from collections import defaultdict, deque

from core.db import meta
from core.parsers.angular import NG_UI_RT
from core.text import cut_txt, humanize, read_text
from core.views.nav import NAV_TYPES, NOISE_LAB, NOISE_PROCS, Nav


# menu (NbMenuItem) -> route component -> what its buttons open: dialogs / windows (popup), router.navigate (ekran), window.open of an
# app route (yeni sekme); embedded child components (<dhg-x>) are "sekme-bölüm" holders like Razor partials
NG_GUARD_TXT = [(r'isAuthenticated', 'oturum açık olmalı (NbAuthService.isAuthenticated); değilse giriş ekranına yönlendirir'),
                (r'username|facilityCode', 'adreste ?username ve ?facilityCode olmalı; bunlarla Auth/GenerateToken çağrılıp oturum açılır'),
                (r'token', 'adreste geçerli bir ?token= olmalı; token CORE API (user/UserDetail) ile doğrulanır')]

class NgApp:
    """Angular facts of one front-end repo, read back from the graph db: components, templates, method facts, routes, menu, datasets."""
    def __init__(self, db, proj, titles=None):
        self.db, self.proj, self.cache, self.titles = db, proj, {}, titles or {}
        base = meta(db, 'base')
        fp = {i: os.path.relpath(os.path.join(r, p), base).replace('\\', '/') for i, r, p in db.execute('SELECT id, repo, path FROM files')}
        self.comps, self.svcm = {}, {}
        for fid, kind, cls, name, ln, extra in db.execute("SELECT fid, kind, cls, name, line, extra FROM defs WHERE kind IN ('ng','ngsvc') AND proj=?", (proj,)):
            if kind == 'ng':
                sel, _, tpl = extra.partition('\x1f')
                self.comps[name] = {'f': fp[fid], 'ln': ln, 'sel': sel, 'tpl': tpl}
            else: self.svcm[(cls, name)] = f'{fp[fid]}:{ln}'
        self.sel = {c['sel']: n for n, c in self.comps.items() if c['sel']}
        self.tpl, self.mf, self.smf, self.di, ff = defaultdict(list), defaultdict(lambda: defaultdict(list)), defaultdict(lambda: defaultdict(list)), defaultdict(set), []
        rts = sorted(NG_UI_RT | {'ngcall', 'ngapi'})
        for fid, sk, scls, sname, rt, a, b, c, ln in db.execute(f"SELECT fid, skind, scls, sname, rtype, a, b, c, line FROM refs WHERE sproj=? AND rtype IN ({','.join('?' * len(rts))})", (proj, *rts)):
            x = (rt, a, b, c, ln, fp[fid])
            fn = c.split(' ', 1)[-1] if rt == 'ngapi' else a if rt == 'ngfn' else c      # ngapi c = "VERB method"
            if sk == 'nghtml': self.tpl[sname].append(x)
            elif sk == 'ng':
                if rt in ('ngui', 'ngchild', 'nghead'): self.tpl['@' + sname].append(x)
                elif rt == 'ngdi': self.di[sname].add(a)
                else: self.mf[sname][fn].append(x)
            elif sk == 'ngsvc': self.smf[scls][fn].append(x)
            elif sk == 'ngfile': ff.append(x)
        rmod = {x[1]: (x[5], x[2] == 'root') for x in ff if x[0] == 'ngrmod'}
        mods = {x[1]: x[2] for x in ff if x[0] == 'ngmod'}
        byfile = defaultdict(list)
        for x in ff:
            if x[0] == 'ngroute': byfile[x[5]].append(x)
        self.routes = []
        def walk(f, prefix, guards, layout, d):
            for _, path, comp, info, ln, f2 in byfile.get(f, ()):
                info = json.loads(info)
                full = '/'.join(x for x in (prefix, path) if x)
                g = list(dict.fromkeys(guards + info['guard']))
                if info['lazy'] and d < 6 and mods.get(info['lazy']) in rmod: walk(rmod[mods[info['lazy']]][0], full, g, comp or info['parent'] or layout, d + 1)
                if comp and not info['lazy']: self.routes.append({'path': full, 'comp': comp, 'guard': g, 'layout': info['parent'] or layout, 'at': f'{f2}:{ln}', 'perm': info['perm']})
        for f, root in rmod.values():
            if root: walk(f, '', [], '', 0)
        self.menu = [(x[1], x[2], x[3], f'{x[5]}:{x[4]}') for x in sorted(ff, key=lambda x: (x[5], x[4])) if x[0] == 'ngmenu' and x[2]]
        self.mtitle = {}
        for t, link, _, _ in self.menu:
            r = self.route_of(link)
            if r: self.mtitle.setdefault(r['comp'], t)
        self.ds = {x[1]: (x[2], json.loads(x[3]), f'{x[5]}:{x[4]}') for x in ff if x[0] == 'ngds'}
        self.enum = {x[1]: x[2] for x in ff if x[0] == 'ngenum'}                       # DatasetType name -> number
        self.plist = next((x[2].split(',') for x in ff if x[0] == 'ngdsl'), [])        # datasets drawn on the patient detail screen

    def route_of(self, link):
        segs = [s for s in (link or '').split('?')[0].strip('/').split('/') if s]
        if not segs or all(s == '{x}' for s in segs): return None      # a url built entirely at runtime (generateXmlUrl(..)): not a route
        best, bs = None, -1
        for r in self.routes:
            rs = [s for s in r['path'].split('/') if s]
            if len(rs) != len(segs) or not all(a == b or a.startswith(':') or b == '{x}' for a, b in zip(rs, segs)): continue
            sc = sum(a == b for a, b in zip(rs, segs))
            if sc >= bs: best, bs = r, sc          # a tie: the child route (declared after its wrapper)
        return best

    def ui(self, comp):
        c = self.comps.get(comp) or {}
        return self.tpl.get(c.get('tpl') or '@' + comp, [])

    def title(self, comp):
        if comp in self.titles: return self.titles[comp]
        if comp in self.mtitle: return self.mtitle[comp]
        h = next((x[1] for x in self.ui(comp) if x[0] == 'nghead' and not re.search(r'[{}]', x[1])), '')
        return h or humanize(comp[:-9] if comp.endswith('Component') else comp)

    def scope(self, comp):
        """comp + the components embedded in its template (recursively): [(comp, parent, section, placement condition, template line)]."""
        out, seen, q = [(comp, None, '', '', '')], {comp}, deque([(comp, 0)])
        while q:
            c, d = q.popleft()
            for rt, tag, _, meta_, ln, f in self.ui(c):
                k = self.sel.get(tag)
                if rt != 'ngchild' or not k or k in seen or d >= 4: continue
                sec, cond, _ = (meta_.split('\x1f') + ['', '', ''])[:3]
                seen.add(k); out.append((k, c, sec, cond, f'{f}:{ln}')); q.append((k, d + 1))
        return out

    def opens(self, cls, fn, d=1, seen=None, svc=False):
        """what calling cls.fn() opens -> [(kind, component, title, file:line, steps, via fn, url, note, row button label)]; follows
        this.other() and service methods a few steps (steps = 1 for the clicked method itself)."""
        seen = set() if seen is None else seen
        if (cls, fn) in seen or d > 4: return []
        seen.add((cls, fn))
        out = []
        for rt, a, b, c, ln, f in (self.smf if svc else self.mf).get(cls, {}).get(fn, []):
            at = f'{f}:{ln}'
            if rt == 'ngopen' and a in self.comps:
                how, ttl, rl = (b.split('\x1f') + ['', ''])[:3]
                out.append(('popup', a, ttl, at, d, fn, '', 'pencere (NbWindow)' if how == 'window' else '', rl))
            elif rt == 'ngnav' and a:
                how, rl = (b.split('\x1f') + [''])[:2]
                r = self.route_of(a)
                if r: out.append(('ekran', r['comp'], '', at, d, fn, '/' + a, 'yeni sekme / pencere' if how == 'window' else '', rl))
            elif rt == 'ngself': out += self.opens(cls, a, d + 1, seen, svc)
            elif rt == 'ngcall' and a in self.smf: out += self.opens(a, b, d + 1, seen, True)
        return out

    def closure(self, comp, starts):
        got, todo = set(), list(starts)
        while todo:
            fn = todo.pop()
            if fn in got: continue
            got.add(fn); todo += [x[1] for x in self.mf.get(comp, {}).get(fn, []) if x[0] == 'ngself']
        return got

    def reach(self, names):
        """ngsvc nodes (Svc.method) -> (api actions, procs, tables) through ajax / calls / proc / reads / writes edges."""
        k = ('reach', tuple(names))
        if k in self.cache: return self.cache[k]
        ids = [i for n in names for i, in self.db.execute("SELECT id FROM nodes WHERE kind='ngsvc' AND name=?", (n,))]
        seen, q, api, ps, tb = set(ids), deque(ids), [], [], {}
        while q and len(seen) < 500:
            i = q.popleft()
            for d, t, kd, nm in self.db.execute('SELECT e.dst, e.type, n.kind, n.name FROM edges e JOIN nodes n ON n.id=e.dst WHERE e.src=?', (i,)):
                if t in ('reads', 'writes'):
                    if tb.get(nm) != 'W': tb[nm] = 'W' if t == 'writes' else 'R'
                    continue
                if d in seen or t not in ('ajax', 'calls', 'api', 'proc'): continue
                seen.add(d)
                if kd == 'api' and nm not in api: api.append(nm)
                if kd == 'proc': ps.append(nm)
                q.append(d)
        self.cache[k] = (api, sorted(set(ps) - NOISE_PROCS), sorted(tb, key=lambda t: (tb[t] != 'W', t)))
        return self.cache[k]

class NgNav:
    """arayüz haritası of an Angular preset: root -> menu items -> route components -> dialogs / routes / windows they open."""
    add, run = Nav.add, Nav.run
    def __init__(self, db, name, p, depth=5):
        self.db, self.p, self.depth, self.profile = db, p, depth, None
        self.app = NgApp(db, p.get('repo') or 'ENabizFrontend', p.get('titles') or {})
        self.nodes, self.owner, self.q = [], {}, deque()

    def screen(self, parent, comp, kind, title, depth, **kw):
        n = self.add(parent, kind, title, v=(self.app.comps.get(comp) or {}).get('f', ''), d=depth, comp=comp, **kw)
        if comp not in self.owner: self.owner[comp] = n['i']; self.q.append((n['i'], comp))
        else: n['r'] = self.owner[comp]
        return n

    def build(self):
        A = self.app
        self.add(None, 'kok', self.p.get('title') or 'Kullanıcı')
        lay = defaultdict(int)
        for t, link, grp, at in A.menu:
            r = A.route_of(link)
            if not r: self.add(0, 'dis', t, l=[t], u=link, f=at, d=1); continue
            self.screen(0, r['comp'], 'menu', t, 1, l=[t], u=link, f=at, g=r['guard'], pm=r['perm'], ra=r['at'])
            if r['layout']: lay[r['layout']] += 1
        self.run()
        for lc in sorted(lay, key=lambda x: -lay[x])[:1]:      # the frame most menu pages sit in (header: search box, facility, vaccine requests)
            self.screen(0, lc, 'bolum', f'Sayfa çerçevesi: {A.title(lc)}', 1, tab=True, o='menünün bulunduğu çerçeve; üst bardaki butonlar')
        self.run()
        layouts = {r['layout'] for r in A.routes}
        rest = [r for r in A.routes if r['comp'] not in self.owner and r['comp'] not in layouts]
        for title, rs in (('Menüde olmayan sayfalar (adresle açılır)', [r for r in rest if any(r['path'].startswith(m[1].strip('/').split('/')[0] + '/') for m in A.menu)]),
                          ('Dış girişler (başka uygulamadan adresle)', [r for r in rest if not any(r['path'].startswith(m[1].strip('/').split('/')[0] + '/') for m in A.menu)])):
            if not rs: continue
            h = self.add(0, 'bolum', title, d=1, tab=True, o='kodda bu sayfayı açan buton bulunamadı' if title.startswith('Menüde') else 'oturum başka uygulamadan gelen adresle açılır')['i']
            for r in rs: self.screen(h, r['comp'], 'ekran', A.title(r['comp']), 2, u='/' + r['path'], f=r['at'], g=r['guard'], pm=r['perm'], ra=r['at'])
        self.run()
        return self

    def expand(self, ni, comp):
        n, A = self.nodes[ni], self.app
        scope = A.scope(comp)
        par = {c: (pc, sec, cond, at) for c, pc, sec, cond, at in scope}
        own = [x for x in A.ui(comp) if x[0] == 'ngui']          # a condition on (nearly) every element: the screen content's condition
        cnt = defaultdict(int)
        for x in own:
            for p in set(filter(None, (x[3].split('\x1f') + ['', ''])[1].split(' && '))): cnt[p] += 1
        n['pc'] = ' && '.join(p for p, k in cnt.items() if len(own) >= 2 and k >= 0.7 * len(own))
        holders = {comp: ni}
        def holder(c):
            if c not in holders:
                pc, sec, cond, at = par[c]
                holders[c] = self.add(holder(pc), 'bolum', sec or A.title(c), v=A.comps[c]['f'], f=at, c=cond, d=n['d'], comp=c, cc=pc, tab=True)['i']
            return holders[c]
        edges = {}
        def edge(hc, kind, tc, lab, cond, b, at, note, direct, u='', ttl=''):
            h = holder(hc)
            good = direct and lab and not NOISE_LAB.fullmatch(lab) and len(lab) >= 3 and not lab.startswith('(ikon)')
            if (h, tc) in edges:
                e = edges[(h, tc)]
                if lab and direct and lab not in e['l']: e['l'].append(lab)
                return
            edges[(h, tc)] = self.screen(h, tc, kind, lab if good else ttl or A.title(tc), n['d'] + 1, l=[lab] if lab and direct else [], f=at, b=b,
                                         c='' if n['pc'] and cond == n['pc'] else cond, o=note, u=u, cc=hc)
        for c, *_ in scope:
            started, done = set(), set()
            for rt, lab, tg, meta_, ln, f in A.ui(c):
                if rt != 'ngui': continue
                sec, cond, _ = (meta_.split('\x1f') + ['', '', ''])[:3]
                b = f'{f}:{ln}'
                for t in tg.split():
                    k, v = t[0], t[2:]
                    if k == 'r' and (r := A.route_of(v)): edge(c, 'ekran', r['comp'], lab, cond, b, b, '', True, '/' + v)
                    elif k == 'f':
                        started.add(v)
                        for kind, tc, ttl, at, d, via, url, nt, rl in A.opens(c, v):
                            edge(c, kind, tc, lab, cond, b, at, ' · '.join(x for x in (nt, f'ara adım: {via}()' if d >= 2 else '') if x), d <= 1, url, ttl)
            # code no template element starts: ngOnInit / constructor / subscriptions and table column buttons (settings), and the
            # column buttons an injected service configures (DatasetInfoService) for a component that draws a table (ng2-smart-table)
            reached = A.closure(c, started)
            for fn in [m for m in A.mf.get(c, {}) if m not in reached]:
                for kind, tc, ttl, at, d, via, url, nt, rl in A.opens(c, fn):
                    edge(c, kind, tc, rl, '', '', at, ' · '.join(x for x in (nt, 'tablo satırındaki buton' if rl else f'kod içinden: {fn or "sınıf tanımı"}()') if x), bool(rl), url, ttl)
            if not any(x[0] == 'ngchild' and x[1] == 'ng2-smart-table' for x in A.ui(c)): continue
            for sv in sorted(A.di.get(c, ())):
                for kind, tc, ttl, at, d, via, url, nt, rl in A.opens(sv, '', svc=True):
                    edge(c, kind, tc, rl, '', '', at, ' · '.join(x for x in (nt, f'tablo satırındaki buton ({sv} sütun ayarı)') if x), bool(rl), url, ttl)

    def conds(self):
        """per node: own atoms (ca: route guards, the opening element's *ngIf chain) and screen-content atoms (cp); returns the atom table."""
        table, ix = [], {}
        def put(a):
            k = (a['k'], a['v'], a['s'], a.get('at', ''), a['t'])
            if k not in ix: ix[k] = len(table); table.append(a)
            return ix[k]
        for n in self.nodes:
            own = [self.guard(g, n.get('ra') or n['f']) for g in n.get('g') or ()]
            if n.get('pm'): own.append(self.perm(n['pm'], False, n.get('ra') or n['f'], ''))
            if n['c'] and n.get('cc'): own += self.atoms(n['cc'], n['c'])
            n['ca'] = list(dict.fromkeys(put(a) for a in own if a))
            n['cp'] = list(dict.fromkeys(put(a) for a in (self.atoms(n['comp'], n['pc']) if n.get('pc') and n.get('comp') else [])))
            n['y'] = list(dict.fromkeys(table[j]['v'] for j in n['ca'] if table[j]['k'] == 'yetki' and table[j]['s'].startswith('Yetki')))
        return table

    def guard(self, g, at):
        df = self.app.svcm.get((g, 'canActivate'), '')
        body = ''
        if df:
            rel, _, ln = df.rpartition(':')
            try: body = '\n'.join(read_text(os.path.join(meta(self.db, 'base'), rel)).splitlines()[int(ln) - 1:int(ln) + 25])
            except OSError: pass
        txt = next((t for rx, t in NG_GUARD_TXT if re.search(rx, body)), 'rota koruması (canActivate)')
        return {'k': 'yetki', 'v': g, 'e': f'canActivate: [{g}]', 's': f'Giriş: {g}', 'at': at, 'df': df, 'm': '', 'ch': [], 'p': [], 'tb': [],
                't': f'Rota koruması {g}: {txt}.'}

    def perm(self, code, neg, at, var):
        A = self.app
        api, ps, tb = A.reach(['PermService.load'])
        return {'k': 'yetki', 'v': code, 'e': f'{"!" if neg else ""}{var or "perm"} ({code})', 's': ('Yetki yok: ' if neg else 'Yetki: ') + code, 'at': at,
                'df': A.svcm.get(('PermService', 'has'), ''), 'm': 'PermService.load', 'ch': api[:2], 'p': ps, 'tb': tb[:5],
                't': f'Kullanıcının yetki listesinde {code} {"yoksa" if neg else "varsa"} (PermService.has). Liste girişte Auth/Permissions ile yüklenir; '
                     'kaynağı CORE Gateway (account/GetUserDetail, AuthList.PROPERTY_KOD).'}

    def atoms(self, comp, cond):
        out, seen = [], set()
        for part in [p.strip() for p in re.split(r'&&|\|\|', cond or '') if p.strip()]:
            neg = part.startswith('!')
            e = re.sub(r'^[!(\s]+|[)\s]+$', '', part)
            a = self.atom(comp, e, neg, part)
            if a and (a['k'], a['v']) not in seen: seen.add((a['k'], a['v'])); out.append(a)
        return out

    def atom(self, comp, e, neg, raw):
        A, blank_src = self.app, {'at': '', 'df': '', 'm': '', 'ch': [], 'p': [], 'tb': []}
        facts = [x for fs in A.mf.get(comp, {}).values() for x in fs]
        cf = (A.comps.get(comp) or {}).get('f', '')
        m = re.match(r'nbIsGranted\((.*)\)$', e)
        if m: return dict(blank_src, k='yetki', v=f'ACL {m.group(1)}', e=raw, s=f'ACL: {cut_txt(m.group(1), 40)}', t=f'Nebular ACL izni {m.group(1)}: kullanıcının rolüne göre (NbAclService, istemcide tanımlı).')
        m = re.match(r'''hasPerm\(\s*['"]?(\w+)''', e)
        if m: return self.perm(m.group(1), neg, '', 'hasPerm')
        root = (re.match(r'[A-Za-z_$][\w$]*', e) or [None])[0]
        if not root: return None
        pv = [x for x in facts if x[0] == 'ngperm' and x[2] == root]
        if pv: return self.perm(pv[0][1], neg, f'{pv[0][5]}:{pv[0][4]}', root)
        fm = re.match(r'datasetInfo\??\.(\w+)', e)
        if fm and any(fm.group(1) in v[1]['flags'] for v in A.ds.values()):
            on = [k for k, v in sorted(A.ds.items(), key=lambda x: int(x[0])) if v[1]['flags'].get(fm.group(1))]
            at = next((v[2] for k, v in A.ds.items() if k in on), '')
            return dict(blank_src, k='config', v=f'datasetInfo.{fm.group(1)}', e=raw, at=at, s=f'Ayar: veri paketi {fm.group(1)}' + (' kapalı' if neg else ''),
                        t=f'Veri paketi ayarı {fm.group(1)} {"kapalıysa" if neg else "açıksa"}: açık paketler {", ".join(on) or "yok"}.')
        sets = [x for x in facts if x[0] == 'ngset' and x[1] == root]
        if not sets:
            return dict(blank_src, k='veri', v=root, e=raw, df=cf, s=f'Veri: {cut_txt(raw, 50)}',
                        t=f'{raw}: bileşenin girdisi (@Input), şablon değişkeni ya da liste satırı ({comp}); değeri bu bileşende atanmıyor.')
        x = next((s for s in sets if s[3]), sets[0])
        fn = x[3]
        calls = list(dict.fromkeys(f'{c[1]}.{c[2]}' for c in A.mf.get(comp, {}).get(fn, []) if c[0] == 'ngcall'))
        api, ps, tb = A.reach(calls) if calls else ([], [], [])
        return dict(blank_src, k='veri', v=f'{root}', e=raw, at=f'{x[5]}:{x[4]}', m=f'{comp}.{fn or "sınıf"}', ch=(calls + api)[:4], p=ps[:8], tb=tb[:5],
                    s=f'Veri: {cut_txt(raw, 50)}', t=f'{raw} ise. Değeri {comp}.{fn or "sınıf tanımı"}() atar' + (f'; veri {", ".join(calls[:2])} çağrısından gelir' if calls else '') + '.')

NAV_TYPES['angular'] = NgNav
