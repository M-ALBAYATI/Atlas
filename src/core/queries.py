"""Read-only questions on the graph: find a node by name, walk up / down, table and relation reports, shortest path."""
import re
from collections import defaultdict, deque

from core.config import EXT


KIND_ALIAS = {'web_action': 'web', 'api_action': 'api', 'utility_method': 'util', 'utility': 'util', 'dal_method': 'dal',
              'db_proc': 'proc', 'db_table': 'table', 'js_url': 'js', 'controller': 'web'}

def lookup(db, text, allow_many=False):
    t = text.strip()
    kind = None
    m = re.match(r'^(\w+):(?!/)(.+)$', t)
    if m and (m.group(1).lower() in KIND_ALIAS or m.group(1).lower() in
              ('web', 'api', 'util', 'dal', 'cs', 'view', 'js', 'proc', 'table', 'trigger', 'ng', 'ngsvc')):
        kind, t = KIND_ALIAS.get(m.group(1).lower(), m.group(1).lower()), m.group(2)
    t = t.lower().replace('\\', '/')
    um = re.fullmatch(r'/?(?:cm/)?(\w+)/(\w+)', t)
    variants = [t] + ([f'{um.group(1)}controller.{um.group(2)}'] if um else [])
    if re.fullmatch(r'cm_\w+\.\w+\.\w+', t): variants.append(t.split('.', 1)[1])
    kq = ' AND kind=?' if kind else ''
    kp = (kind,) if kind else ()
    for v in variants:
        rows = db.execute('SELECT id, kind, name, file, line FROM nodes WHERE lname=?' + kq, (v,) + kp).fetchall()
        if rows: return rows
    for v in variants:
        rows = db.execute("SELECT id, kind, name, file, line FROM nodes WHERE (lname LIKE ? OR lname LIKE ? OR lname LIKE ? "
                          "OR lname LIKE ? OR lname LIKE ?)" + kq + ' ORDER BY length(name) LIMIT 50',
                          ('%.' + v, '%/' + v, '%:' + v, v + ' (%', '%.' + v + ' (%') + kp).fetchall()
        if rows: return rows
    return []

def loc(f, l): return f'{f}:{l}' if f else '-'

def pick(db, text, many):
    rows = lookup(db, text)
    if not rows:
        sug = db.execute("SELECT kind, name FROM nodes WHERE lname LIKE ? ORDER BY length(name) LIMIT 10", (f'%{text.lower()}%',)).fetchall()
        print(f'no node matches "{text}"' + ('; similar: ' + ', '.join(f'{k}:{n}' for k, n in sug) if sug else ''))
        return []
    if len(rows) > 1 and not many:
        print(f'"{text}" is ambiguous ({len(rows)} matches); use a longer name, kind:name, or --all')
        for r in rows[:15]: print(f'  {r[1]}:{r[2]}  {loc(r[3], r[4])}')
        if len(rows) > 15: print(f'  ... {len(rows) - 15} more')
        return []
    return rows

def node_row(db, i): return db.execute('SELECT id, kind, name, file, line FROM nodes WHERE id=?', (i,)).fetchone()

def renders(db, i):
    return [r[0] for r in db.execute("SELECT n.name FROM edges e JOIN nodes n ON n.id=e.dst WHERE e.src=? AND e.type='renders'", (i,))]

TABLE_EDGES = {'reads': 'R', 'writes': 'W', 'fires_on': 'ON'}   # proc/trigger -> table

def tree(db, roots, up, depth, cap, tables, cm_only=False):
    out, seen, reached = [], set(), defaultdict(set)
    lines = [0]
    def emit(s):
        lines[0] += 1
        if lines[0] <= cap: out.append(s)
    def walk(i, d, prefix):
        q = ('SELECT e.src, e.type, e.exact, e.file, e.line FROM edges e WHERE e.dst=?' if up else
             'SELECT e.dst, e.type, e.exact, e.file, e.line FROM edges e WHERE e.src=?')
        rows = db.execute(q, (i,)).fetchall()
        rows = [r for r in rows if r[1] != 'renders' and (tables or up or r[1] not in TABLE_EDGES)]
        order = {'web': 0, 'api': 1, 'util': 2, 'dal': 3, 'proc': 4, 'trigger': 5, 'view': 6, 'js': 7, 'cs': 8, 'table': 9, 'ngsvc': 10, 'ng': 11}
        uniq = {}
        for r in rows:
            if r[0] in uniq and r[1] == 'writes': uniq[r[0]] = r[:1] + ('writes',) + r[2:]   # read+write -> show write
            uniq.setdefault(r[0], r)
        rows = sorted(((node_row(db, r[0]), r) for r in uniq.values()), key=lambda x: (order.get(x[0][1], 9), x[0][2]))
        rows = [x for x in rows if not (cm_only and x[0][2].endswith(EXT))]
        for n, (_, typ, exact, f, l) in rows:
            reached[n[1]].add(n[2])
            if typ in TABLE_EDGES: n = n[:2] + (f'{n[2]} [{TABLE_EDGES[typ]}]',) + n[3:]
            where = loc(f, l) if up else loc(n[3], n[4])
            extra = ''
            if n[1] == 'web':
                rv = renders(db, n[0])
                if rv: extra = '  renders ' + ', '.join(rv[:3]) + (f' +{len(rv) - 3}' if len(rv) > 3 else '')
            rep = n[0] in seen and n[1] != 'table'
            emit(f'{prefix}{"<-" if up else "->"} {n[1]} {n[2]}  {where}{"" if exact else " ~"}{"  (seen)" if rep else ""}{extra}')
            if not rep and d < depth:
                seen.add(n[0]); walk(n[0], d + 1, prefix + '  ')
    for r in roots:
        seen.add(r[0])
        extra = ''
        if r[1] == 'web':
            rv = renders(db, r[0]); extra = ('  renders ' + ', '.join(rv[:3])) if rv else ''
        emit(f'{r[1]} {r[2]}  {loc(r[3], r[4])}{extra}')
        walk(r[0], 1, '  ')
    for s in out: print(s)
    if lines[0] > cap: print(f'... {lines[0] - cap} more lines (use --cap N or --depth N)')
    if up:
        summ = [f'{k}={len(v)}' for k, v in sorted(reached.items())]
        print('reached: ' + ', '.join(summ))
        for k in ('view', 'js', 'web', 'ng'):
            v = sorted(reached.get(k, ()))
            if v: print(f'{k} ({len(v)}): ' + ', '.join(v[:25]) + (f' ... {len(v) - 25} more' if len(v) > 25 else ''))
    else:
        v = sorted(reached.get('proc', ()))
        if v: print(f'procs ({len(v)}): ' + ', '.join(v[:40]) + (f' ... {len(v) - 40} more' if len(v) > 40 else ''))

def screens_of(db, start, maxd=12):
    # walk up the call chain only (proc <- DAL <- Utility <- API <- web action, calls/api/proc edges), then take the views/js
    # that call those actions directly (ajax/action); never further up through renders/partial/includes (layout/common-js hubs)
    seen, q, hit = {start}, deque([(start, 0)]), defaultdict(set)
    while q:
        i, d = q.popleft()
        for s, k, n in db.execute("SELECT e.src, n.kind, n.name FROM edges e JOIN nodes n ON n.id=e.src WHERE e.dst=? "
                                  "AND e.type IN ('calls','api','proc','ajax','action')", (i,)):
            if s in seen: continue
            seen.add(s)
            if k in ('web', 'view', 'js', 'cs', 'ng'): hit[k].add(n)
            if k not in ('view', 'js', 'ng') and d + 1 < maxd: q.append((s, d + 1))
    return hit

def table_users(db, tid, typ, cap):
    """the procs / triggers that write (typ 'writes') or read ('reads') table tid: (how many, the first cap of them as
    (id, kind, name, file, line, screens_of hit, tables a trigger fires on)); used by table_report and server/codemap_api.py"""
    res = db.execute('SELECT n.id, n.kind, n.name, e.file, e.line FROM edges e JOIN nodes n ON n.id=e.src '
                     'WHERE e.dst=? AND e.type=? ORDER BY n.name', (tid, typ)).fetchall()
    return len(res), [(i, k, n, f, l, screens_of(db, i), [r[0] for r in db.execute(
        "SELECT n.name FROM edges e JOIN nodes n ON n.id=e.dst WHERE e.src=? AND e.type='fires_on'", (i,))]) for i, k, n, f, l in res[:cap]]

def table_triggers(db, tid):
    return [r[0] for r in db.execute("SELECT n.name FROM edges e JOIN nodes n ON n.id=e.src WHERE e.dst=? AND e.type='fires_on' ORDER BY 1", (tid,))]

def table_report(db, rows, which, cap):
    for t in rows:
        if t[1] != 'table': print(f'{t[1]}:{t[2]} is not a table; use  down {t[2]} --tables'); continue
        print(f'table {t[2]}  {loc(t[3], t[4])}')
        for typ in ('writes', 'reads'):
            if which and which != typ: continue
            total, res = table_users(db, t[0], typ, cap)
            print(f'{"WRITTEN" if typ == "writes" else "READ"} by {total} proc/trigger:')
            all_web = set()
            for i, k, n, f, l, hit, on in res:
                all_web |= hit.get('web', set())
                parts = [f'{kk}={len(hit[kk])}' for kk in ('web', 'view', 'js', 'ng') if hit.get(kk)]
                cs = sorted(hit.get('cs', ()))     # no web action: show other entry points (WCF Service, jobs)
                none = f'   <- (no screen; only {", ".join(cs[:3])}{f" +{len(cs) - 3}" if len(cs) > 3 else ""})' if cs else '   <- (no screen found)'
                print(f'  {k} {n}  {loc(f, l)}' + (f'   <- {", ".join(parts)}' if parts else f'   (fires on {", ".join(on)})' if on else none))
                w = sorted(hit.get('web', ()))
                if w: print('      web: ' + ', '.join(w[:6]) + (f' +{len(w) - 6}' if len(w) > 6 else ''))
                g = sorted(hit.get('ng', ()))
                if g: print('      ng: ' + ', '.join(g[:6]) + (f' +{len(g) - 6}' if len(g) > 6 else ''))
            if total > cap: print(f'  ... {total - cap} more (use --cap N)')
            if all_web: print(f'  web actions reaching these {"writers" if typ == "writes" else "readers"}: {len(all_web)}')
        trg = table_triggers(db, t[0])
        if trg: print(f'TRIGGERS on it ({len(trg)}): ' + ', '.join(trg))

def rel_report(db, name, cap):
    t = name.strip().upper().split('.')[-1]
    rows = db.execute('SELECT t1, c1, t2, c2, kind, n, file, line FROM rels WHERE t1=? OR t2=? ORDER BY kind, n DESC', (t, t)).fetchall()
    if not rows: print(f'no relations for {t} (no FK and no join predicate found in KLN_DB)'); return 1
    by = defaultdict(list)
    for t1, c1, t2, c2, k, n, f, l in rows:
        other, mine, theirs = (t2, c1, c2) if t1 == t else (t1, c2, c1)
        arrow = ('-> ' if t1 == t else '<- ') if k == 'fk' else '== '
        by[other].append((k, n, f'{arrow}{t}.{mine} = {other}.{theirs}', loc(f, l)))
    order = sorted(by.items(), key=lambda x: (-any(r[0] == 'fk' for r in x[1]), -sum(r[1] for r in x[1])))
    print(f'table {t}: {len(order)} related tables  (FK = declared foreign key; join = "a.COL = b.COL" seen in N procs)')
    for other, rs in order[:cap]:
        print(f'  {other}  [{", ".join(sorted({r[0] for r in rs}))}, {sum(r[1] for r in rs)} uses]')
        for k, n, s, w in rs[:6]: print(f'      {s}  ({k}{"" if k == "fk" else f" x{n}"})  e.g. {w}')
        if len(rs) > 6: print(f'      ... {len(rs) - 6} more column pairs')
    if len(order) > cap: print(f'... {len(order) - cap} more tables (use --cap N)')

def neighbours(db, rows, up, cap):
    for r in rows:
        print(f'{r[1]} {r[2]}  {loc(r[3], r[4])}')
        q = ('SELECT n.kind, n.name, e.type, e.exact, e.file, e.line, n.file, n.line FROM edges e JOIN nodes n ON n.id=e.src WHERE e.dst=?'
             if up else 'SELECT n.kind, n.name, e.type, e.exact, e.file, e.line, n.file, n.line FROM edges e JOIN nodes n ON n.id=e.dst WHERE e.src=?')
        res = db.execute(q + ' ORDER BY n.kind, n.name', (r[0],)).fetchall()
        for k, n, t, ex, f, l, nf, nl in res[:cap]:
            print(f'  {"<-" if up else "->"} [{t}] {k} {n}  {loc(f, l) if up else loc(nf, nl)}{"" if ex else " ~"}')
        if len(res) > cap: print(f'  ... {len(res) - cap} more')
        if not res: print('  (none)')

def find_path(db, a, b, maxd=14):
    for direction in (0, 1):
        s, t = (a, b) if direction == 0 else (b, a)
        prev, q = {s: None}, deque([s])
        while q:
            i = q.popleft()
            if i == t: break
            for d, typ in db.execute('SELECT dst, type FROM edges WHERE src=?', (i,)):
                if d not in prev: prev[d] = (i, typ); q.append(d)
        if t in prev:
            chain, i = [], t
            while prev[i]: chain.append((i, prev[i][1])); i = prev[i][0]
            r = node_row(db, s); print(f'{r[1]} {r[2]}  {loc(r[3], r[4])}')
            for i, typ in reversed(chain):
                r = node_row(db, i); print(f'  -[{typ}]-> {r[1]} {r[2]}  {loc(r[3], r[4])}')
            return
    print('no path between them (either direction)')
