"""E-Nabız tabs of the map: Entity and the veri paketleri form panel."""
import os, re
from collections import defaultdict, deque

from domains.medical.cmadmin.code.export import ad_code
from domains.medical.mm.code.export import mm_nodes
from core.config import EXT
from core.db import meta
from core.views.angular import NgApp
from core.views.nav import NOISE_PROCS


def en_entity_form(db, proj='ENabizFrontend'):
    """E-Nabız veri paketleri (entities) as a form-panel entry in the forms.json "tree" format, built from the code at map time: one
    section per dataset (dataset-info.service.ts), its table columns as items (editable ones with their rule) and the dataset card's
    buttons with the dataset flags that show them; the section note names the API controller, the ENABIZ table and the procs."""
    A = NgApp(db, proj)
    if not A.ds: return None
    num2name = {v: k for k, v in A.enum.items()}
    dstab = dict(db.execute("SELECT name, extra FROM defs WHERE kind='dstable'"))
    card = 'DatasetCardComponent'
    cf = (A.comps.get(card) or {}).get('f', '')
    btns = [(x[1], (x[3].split('\x1f') + ['', ''])[1], x[2], f'{x[5]}:{x[4]}') for x in A.ui(card) if x[0] == 'ngui' and x[1] and not x[1].startswith('(ikon)')]
    dsapi = {}                    # DatasetService method -> "VERB {endpoint}/path" it calls
    for fn, fs in A.smf.get('DatasetService', {}).items():
        for rt, a, b, c, ln, f in fs:
            if rt == 'ngapi': dsapi.setdefault(fn, []).append(f'{c.split(" ")[0] or "?"} api/{{endpoint}}/{b}'.replace('/{x}', '/{id}').rstrip('/'))
    def ctl(ep):                  # API controller of a dataset -> (action count, procs, tables) through the graph
        ids = [i for i, in db.execute("SELECT id FROM nodes WHERE kind='api' AND name LIKE ?", (f'ENabizWeb:{ep}Controller.%',))]
        seen, q, ps, tb = set(ids), deque(ids), set(), {}
        while q and len(seen) < 800:
            for d, t, kd, nm in db.execute('SELECT e.dst, e.type, n.kind, n.name FROM edges e JOIN nodes n ON n.id=e.dst WHERE e.src=?', (q.popleft(),)):
                if t in ('reads', 'writes'):
                    if tb.get(nm) != 'W': tb[nm] = 'W' if t == 'writes' else 'R'
                elif d not in seen and t in ('calls', 'proc'):
                    seen.add(d); q.append(d)
                    if kd == 'proc': ps.add(nm.replace(EXT, ''))
        return len(ids), sorted(ps - NOISE_PROCS), sorted(tb, key=lambda t: (tb[t] != 'W', t))
    parent = {A.enum.get(s): n for n, v in A.ds.items() for s in v[1]['sub']}
    Q, O, T, nb, nf = [], {}, [], 0, 0
    for num in sorted(A.ds, key=int):
        ep, info, at = A.ds[num]
        name, fl = num2name.get(num, ''), info['flags']
        nact, ps, tbs = ctl(ep) if ep else (0, [], [])
        tab = dstab.get(name)
        where = (f'Ana paket {parent[num]} kartında sekme ({A.ds[parent[num]][1]["subTitle"] or "alt paket"})' if num in parent else
                 'Hasta detayında kart' if name in A.plist else 'Kendi sayfasında / Anasayfa kartında')
        cond = ' · '.join(x for x in (where, f'API: {ep}Controller ({nact} aksiyon)' if ep else '',
                                      f'tablo: ENABIZ.{tab}' if tab else (f'tablolar: {", ".join(tbs[:3])}' if tbs else ''),
                                      f'prosedür: {", ".join(ps[:3])}' if ps else '', f'ayarlar: {", ".join(k for k, v in fl.items() if v) or "hepsi kapalı"}') if x)
        items = []
        for key, title, typ, ed, ft, ln in info['cols']:
            qid, edit = f'{num}.{key}', ed or typ == 'editable'
            Q.append([qid, title or key, 'düzenlenebilir alan' if edit else 'sütun', 0, key, [int(num)]])
            O[qid] = [['sütun', key], ['tür', typ or 'metin']] + ([['alan tipi', ft]] if ft else []) + ([['düzenleme', 'tablo satırında düzenlenir, kaydedilince yeniden gönderilir']] if edit else [])
            it = {'q': qid, 'e': 'görünür', 'at': f'dataset-info.service.ts:{ln}', 'lbl': key}
            if edit: it['c'] = [{'if': 'satır düzenlemeye açılınca (kalem / Düzenle)', 'at': f'dataset-info.service.ts:{ln}', 'c': [{'eff': 'düzenlenebilir'}]}]
            items.append(it); nf += 1
        for lab, bc, tg, bat in btns if num not in parent else ():
            flags = re.findall(r'datasetInfo\??\.(\w+)', bc)
            other = [p.strip() for p in bc.split(' && ') if p.strip() and 'datasetInfo' not in p and p.strip() != 'anyData']
            on = all(fl.get(f, False) for f in flags)
            qid, fn = f'k:{num}:{lab}', (re.search(r'f:(\w+)', tg) or [None, ''])[1]
            Q.append([qid, lab, 'buton', 0, f'{fn}()' if fn else '', []])
            calls = list(dict.fromkeys(f'{c[1]}.{c[2]}' for c in A.mf.get(card, {}).get(fn, []) if c[0] == 'ngcall'))
            apis = [s.replace('{endpoint}', ep or '?') for c in calls if c.startswith('DatasetService.') for s in dsapi.get(c.split('.', 1)[1], [])]
            O[qid] = [['koşul', ' && '.join(p.strip() for p in bc.split(' && ') if p.strip() != 'anyData') or 'her zaman (kart görünürken)']] + [['tıklayınca', x] for x in (calls[:2] + apis[:2]) or [f'{fn}()']]
            rules = [{'if': f'veri paketi ayarı {f} {"açık" if fl.get(f) else "kapalı"} (bu pakette)', 'at': at.rsplit('/', 1)[-1], 'c': [{'eff': 'görünür' if fl.get(f) else 'gizli'}]} for f in flags]
            rules += [{'if': o, 'at': bat.rsplit('/', 1)[-1], 'c': [{'eff': 'görünür'}]} for o in other]
            items.append({'q': qid, 'e': 'görünür' if on else 'çizilmiyor (bu pakette kapalı)', 'at': bat.rsplit('/', 1)[-1], 'c': rules}); nb += 1
        T.append({'sec': f'{info["title"] or num}' + ('' if info['title'].startswith(num) else f' ({num})'), 'cond': cond, 'c': items})
    pd = next((c['f'] for n, c in A.comps.items() if n == 'PatientDetailComponent'), '')
    return {'name': 'dataset-info.service.ts', 'menu': 'Veri paketleri', 'title': 'E-Nabız veri paketleri', 'forms': sorted(int(n) for n in A.ds),
            'labels': {'key': 'alan', 'form': 'Paket', 'q': 'alan', 'code': 'buton', 'search': 'Alan / buton ara (metin, sütun adı)…'},
            'root': 'Hasta detayı açılır; her veri paketi bir kart, alt paketler kartın sekmesi', 'views': [pd.split('/', 1)[-1]] if pd else [],
            'popup_cond': 'Kart yalnız tabloda kayıt varsa görünür; "Veri Paketleri" seçimiyle daraltılır.',
            'opened_by': 'Hasta detayı (pages/patient/:id): Anasayfadaki hatalı kayıt listesinde Detay, üst bardaki hasta aramasında İşlem butonu.',
            'form_cond': 'Paketler, sütunlar ve buton ayarları dataset-info.service.ts içinde.',
            'load': 'Kart verisi DatasetService.get → POST api/{endpoint}/{kayıt id}; endpoint paketin ayarından gelir (aynı servis tüm paketler için çalışır).',
            'rules_at': f'{cf.rsplit("/", 1)[-1]} (butonlar, *ngIf) ve dataset-info.service.ts (paket ayarları, sütunlar)',
            'save': 'Gönder: POST api/{endpoint}/{id}/Send · Yenile: PUT api/{endpoint}/{id}/Prepare (PREPARE_* prosedürü) · E-Nabız\'dan Sil: DELETE api/{endpoint}/{id}/DeleteFromENabiz · Gönderilmedi yap: PUT …/UpdateStatus.',
            'counts': f'{len(A.ds)} paket, {nf} sütun, {nb} paket × buton satırı (alt paketlerde buton yok).',
            'generic': 'E-Nabız ekranları kullanıcıya göre değil varlığa (veri paketi) göre kurulu: her paket bir E_NABIZ_<AD>_<no> tablosu, bir API controller ve kartta bir tablo. Butonların görünmesi paket ayarına (preparable, editing, updateStatus, resend, deletable, deleteAll) bağlıdır.',
            'source': 'dataset-info.service.ts, dataset-card.component.html',
            'q': Q, 'options': O, 'tree': T, 'notes': []}

def en_entities(db, titles=None):
    """E-Nabız entity map (the "E-Nabız: Entity" tab): every EF entity with its table, columns, key, relations and the datasets that use
    it; the repository methods reading / writing each table and, up the graph, the API actions, Angular services and components."""
    base = meta(db, 'base')
    fp = {i: os.path.relpath(os.path.join(r, p), base).replace('\\', '/') for i, r, p in db.execute('SELECT id, repo, path FROM files')}
    rows = db.execute("SELECT fid, kind, proj, cls, name, line, extra FROM defs WHERE kind IN ('eftable','efcol','efkey','efrel','efprop','inherit','dstable','pconst') "
                      "AND fid IN (SELECT id FROM files WHERE repo LIKE '%ENabizV3')").fetchall()
    if not any(r[1] == 'eftable' for r in rows): return None
    cols, keys, rels, props, cbase, dstab, pc, ebase = defaultdict(list), defaultdict(list), defaultdict(list), defaultdict(dict), {}, {}, {}, {}
    for fid, k, pj, c, n, ln, ex in rows:
        if k == 'efcol': cols[pj].append([c, n])
        elif k == 'efkey': keys[pj] += n.split(',')
        elif k == 'efrel': rels[pj].append([c, n, ex, f'{fp[fid]}:{ln}'])
        elif k == 'efprop': props[c][n] = ex
        elif k == 'inherit' and 'Configur' in c: cbase.setdefault(c, n)
        elif k == 'inherit': ebase.setdefault(c, n)
        elif k == 'dstable': dstab[n] = ex
        elif k == 'pconst' and c == 'Constant': pc[n] = ex
    tnames = {n for n, in db.execute("SELECT name FROM nodes WHERE kind='table'")}
    cms = {r[0] for r in db.execute("SELECT DISTINCT proj FROM defs WHERE kind='table'")}
    A = NgApp(db, 'ENabizFrontend', titles)
    ds_of = defaultdict(list)
    for num, (ep, info, at) in A.ds.items():
        t = dstab.get({v: k for k, v in A.enum.items()}.get(num, ''))
        if t: ds_of[t].append(f'{num} {info["title"]}'.strip())
    def chain(c, f, seen=()):           # a configuration's columns / keys / relations + its base configuration's (base.Configure)
        out = list(f.get(c, []))
        b = cbase.get(c)
        return out + (chain(b, f, seen + (c,)) if b and b not in seen else [])
    E, ents = [], {}
    for fid, k, cfg, ent, t, ln, sch in rows:
        if k != 'eftable': continue
        raw = dstab.get(t[1:], '') if t.startswith('@') else t
        s = pc.get(sch, sch) if sch else pc.get('Scheme', 'ENABIZ')
        name = raw if s in cms and raw in tnames else f'{s}.{raw}'
        ents[ent] = len(E)
        E.append([ent, name, f'{fp[fid]}:{ln}', [[p, c, int(p in chain(cfg, keys))] for p, c in chain(cfg, cols)], chain(cfg, rels), ds_of.get(raw, []), cfg])
    def ptype(c, nav, d=0):           # navigation property type on the entity or its base entity classes
        return props.get(c, {}).get(nav) or (ptype(ebase[c], nav, d + 1) if c in ebase and d < 5 else '')
    for e in E:      # relation target: the navigation property's type (ICollection<X> -> X); else an entity named like the property
        e[4] = [[nav, kd, fk, ptype(e[0], nav) or (nav if nav in ents else re.sub(r'(?:ies)$', 'y', re.sub(r'(?<!s)s$', '', nav)) if kd == 'many' else ''), at] for nav, kd, fk, at in e[4]]
        e[6] = [ents[r[3]] for r in e[4] if r[3] in ents]
    kind = {i: (k, n) for i, k, n in db.execute('SELECT id, kind, name FROM nodes')}
    mmset = mm_nodes(db, kind, dict(db.execute('SELECT id, file FROM nodes')))      # a table MM code also reads (CORE.X) keeps only E-Nabız callers here
    adc = ad_code(dict(db.execute('SELECT id, file FROM nodes')))                    # so does a table CM Admin code reads (KLINIK.X)
    up, exact = defaultdict(list), {}
    for s, d, t, x in db.execute("SELECT src, dst, type, exact FROM edges WHERE type IN ('calls','ajax','reads','writes')"):
        if s not in mmset and s not in adc: up[d].append((s, t)); exact[(s, d)] = x
    stem = lambda n: re.sub(r'(?:Controller|ApplicationService|Repository)$', '', n.split(':', 1)[-1].split('.')[0])
    L = {'D': [], 'A': [], 'S': [], 'C': []}; ix = {k: {} for k in L}
    def put(k, i):
        if i not in ix[k]: ix[k][i] = len(L[k]); L[k].append(kind[i][1] if k != 'C' else [kind[i][1], A.title(kind[i][1])])
        return ix[k][i]
    T, DA, AS, SC = {}, defaultdict(set), defaultdict(set), defaultdict(set)
    byname = {n: i for i, (k, n) in kind.items() if k == 'table'}
    for e in E:
        i = byname.get(e[1])
        if i is None or i in mmset and not up[i] or e[1] in T: continue      # a table only MM code reaches
        T[e[1]] = sorted({(put('D', s), 'W' if t == 'writes' else 'R') for s, t in up[i] if kind[s][0] == 'dal' and t in ('reads', 'writes')})
    for di, d in list(ix['D'].items()):        # repository method -> API actions (through Application / other repositories)
        seen, q, hits, rs = {di}, deque([(di, False)]), [], stem(kind[di][1])
        while q and len(seen) < 300:
            i, h = q.popleft()
            for s, t in up[i]:
                if s in seen or t != 'calls': continue
                seen.add(s)
                hh = h or not exact.get((s, i), 1)      # crossed a generic-dispatch edge (base service -> every repository)
                if kind[s][0] == 'api': hits.append((s, hh))
                elif kind[s][0] in ('util', 'dal', 'cs'): q.append((s, hh))
        ok = [s for s, hh in hits if not hh or stem(kind[s][1]) == rs]     # via the generic base: only the controller of the same name
        for s in ok or [s for s, _ in hits]: DA[d].add(put('A', s))
    for ai, a in list(ix['A'].items()):
        for s, t in up[ai]:
            if t == 'ajax' and kind[s][0] == 'ngsvc': AS[a].add(put('S', s))
    for si, sv in list(ix['S'].items()):       # Angular service -> components (through other services)
        seen, q = {si}, deque([si])
        while q and len(seen) < 300:
            for s, t in up[q.popleft()]:
                if s in seen or t != 'calls': continue
                seen.add(s)
                if kind[s][0] == 'ng': SC[sv].add(put('C', s))
                elif kind[s][0] == 'ngsvc': q.append(s)
    # table relations for the "E-Nabız: Şema" tab, in the CM schema-view format (D.S): EF HasOne/HasMany + HasForeignKey ->
    # child table.FK column -> parent table.key column (HasOne: the FK is on this entity, HasMany: on the related one)
    tsch = dict(db.execute("SELECT name, proj FROM defs WHERE kind='table'"))
    St = sorted({e[1] for e in E}); si = {t: i for i, t in enumerate(St)}
    ccols = defaultdict(dict)
    for e in E:
        for p, c, k in e[3]: ccols[e[1]].setdefault(c, k)
    colof = lambda e, p: next((c for p2, c, k in e[3] if p2 == p), p.upper())
    keyof = lambda e: ','.join(c for p, c, k in e[3] if k) or 'ID'
    Sr = {}
    for i, e in enumerate(E):
        for nav, kd, fk, tgt, at in e[4]:
            j = ents.get(tgt)
            if j is None or not fk: continue
            fks = fk.split(',')
            child, par = (i, j) if kd == 'one' and (any(p == f for p, c, k in e[3] for f in fks) or not any(p == f for p, c, k in E[j][3] for f in fks)) else (j, i)
            if kd == 'many': child, par = j, i
            k = (si[E[child][1]], ','.join(colof(E[child], f) for f in fks), si[E[par][1]], keyof(E[par]))
            if k[0] != k[2]: Sr[k] = 1
    S = {'t': St, 's': [t.split('.')[0] if '.' in t else tsch.get(t, '') for t in St], 'c': [','.join(ccols[t]) for t in St],
         'r': [[a, ca, b, cb, 'fk', 1] for a, ca, b, cb in Sr]}
    gen = {c for c, in db.execute("SELECT cls FROM defs WHERE kind='genparams' AND proj='ENabizWeb.Database'")}
    Dg = [i for i, n in enumerate(L['D']) if n.split(':', 1)[-1].split('.')[0] in gen]      # generic base repositories (every dataset)
    return {'E': E, 'T': T, 'SG': S, **L, 'Dg': Dg, 'DA': {k: sorted(v) for k, v in DA.items()}, 'AS': {k: sorted(v) for k, v in AS.items()}, 'SC': {k: sorted(v) for k, v in SC.items()}}
