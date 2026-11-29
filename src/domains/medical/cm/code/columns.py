"""CM column dictionary for the map tab "Kolon anlamları" (CM).

base:  reads the table DDL in KLN_DB (<SCHEMA>/TABLE/*.TBL: CREATE TABLE, PRIMARY KEY, COMMENT ON) and writes
       data/cm/cm_columns_base.json: every table with its columns, type, nullable, pk, DDL comment and how often the
       table name appears in code (CM .cs/.cshtml/.js and KLN_DB PL/SQL outside TABLE/). No DB connection.
batches N: splits the used tables into N-table batches (data/cm/cm_columns_batches/<i>.json) for the meaning agents.
build: merges data/cm/cm_columns_base.json with the agents' meanings (data/cm/cm_columns_mean/*.json) and the hand-kept value lists
       (data/cm/cm_columns_vals.json) into domains/medical/cm/web/data/cm_columns.js.
Meanings never carry the values a column takes; those are the value lists: type / status / flag columns counted on PREPROD (largest branch,
last 3 months, code columns only, at most 15 values), each value with its meaning and evidence, in MM's format {v: [[value, label, detail, evidence]], n: note}.
"""
import json, os, re, subprocess, sys, glob

from core.config import REPOS_ROOT as REPOS, data_file, web_file
DB = os.path.join(REPOS, 'KLN_DB', 'KLN_DB')
BASE = data_file('cm', 'cm_columns_base.json')


def parse_tbl(path):
    s = open(path, encoding='utf-8', errors='replace').read()
    m = re.search(r'CREATE\s+(?:GLOBAL\s+TEMPORARY\s+)?TABLE\s+([A-Z0-9_$#]+)\.([A-Z0-9_$#]+)\s*\((.*?)\n\)', s, re.S | re.I)
    if not m: return None
    sch, tab, body = m.group(1).upper(), m.group(2).upper(), m.group(3)
    cols = []
    for ln in body.split('\n'):
        c = re.match(r'\s*"?([A-Z0-9_$#]+)"?\s+([A-Z0-9_]+(?:\s*\([^)]*\))?(?:\s+(?:BYTE|CHAR))?)(.*)$', ln, re.I)
        if not c or c.group(1).upper() in ('CONSTRAINT', 'PRIMARY', 'UNIQUE', 'FOREIGN', 'CHECK'): continue
        typ = re.sub(r'\s+', ' ', c.group(2)).replace(' BYTE)', ')').upper()
        cols.append([c.group(1).upper(), typ, 'N' if re.search(r'NOT\s+NULL', c.group(3), re.I) else 'Y', 0, ''])
    pk = set()
    for p in re.finditer(r'PRIMARY\s+KEY\s*\(([^)]*)\)', s, re.I):
        pk |= {x.strip().strip('"').upper() for x in p.group(1).split(',')}
    com = {}
    for c in re.finditer(r"COMMENT\s+ON\s+COLUMN\s+[A-Z0-9_$#]+\.[A-Z0-9_$#]+\.([A-Z0-9_$#]+)\s+IS\s+'((?:[^']|'')*)'", s, re.I):
        com[c.group(1).upper()] = c.group(2).replace("''", "'").strip()
    tc = re.search(r"COMMENT\s+ON\s+TABLE\s+[A-Z0-9_$#.]+\s+IS\s+'((?:[^']|'')*)'", s, re.I)
    for c in cols:
        c[3] = 1 if c[0] in pk else 0
        c[4] = com.get(c[0], '')
    return sch, tab, (tc.group(1).replace("''", "'").strip() if tc else ''), cols


def usage(names):
    """how many code files use each table, CM + KLN_DB outside TABLE/; only in a table position (FROM / JOIN / INTO / UPDATE /
    TABLE / schema prefix / EF ToTable / %ROWTYPE / %TYPE), so a table named like a word (SIL, LOG ...) is not counted for every 'sil'"""
    cnt = dict.fromkeys(names, 0)
    alt = '|'.join(sorted(map(re.escape, names), key=len, reverse=True))
    pat = re.compile(r'(?:\b(?:FROM|JOIN|INTO|UPDATE|TABLE)\s+(?:[A-Z0-9_$#]+\.)?|\bCM_[A-Z]+\.|ToTable\(\s*"|\[Table\(\s*")(' + alt + r')\b|\b(' + alt + r')(?:\.[A-Z0-9_$#]+)?%(?:ROW)?TYPE', re.I | re.A)
    for repo, exts in ((os.path.join(REPOS, 'CM'), ('.cs', '.cshtml', '.js')), (DB, ('.sql', '.pks', '.pkb', '.prc', '.fnc', '.trg', '.vw', '.pck', '.typ', '.tps', '.tpb', '.mv'))):
        files = subprocess.run(['git', '-C', repo, 'ls-files'], capture_output=True, text=True, encoding='utf-8').stdout.split('\n')
        for f in files:
            if not f.lower().endswith(exts) or '/TABLE/' in f or f.lower().endswith('.min.js'): continue
            p = os.path.join(repo, f)
            try:
                if os.path.getsize(p) > 2_000_000: continue
                seen = {(m.group(1) or m.group(2)).upper() for m in pat.finditer(open(p, encoding='utf-8', errors='replace').read())}
            except OSError: continue
            for n in seen:
                if n in cnt: cnt[n] += 1
    return cnt


def base():
    T = []
    for f in sorted(glob.glob(os.path.join(DB, '*', 'TABLE', '*.TBL'))):
        r = parse_tbl(f)
        if r: T.append([r[0] + '.' + r[1], r[2], r[3], os.path.relpath(f, REPOS).replace('\\', '/')])
    u = usage({t[0].split('.')[1] for t in T})
    for t in T: t.append(u.get(t[0].split('.')[1], 0))
    json.dump(T, open(BASE, 'w', encoding='utf-8'), ensure_ascii=False)
    print(f'{len(T)} tables, {sum(len(t[2]) for t in T)} columns, used {sum(1 for t in T if t[4])}')


def batches(n):
    T = json.load(open(BASE, encoding='utf-8'))
    d = data_file('cm', 'cm_columns_batches'); os.makedirs(d, exist_ok=True)
    for f in glob.glob(os.path.join(d, '*.json')): os.remove(f)
    used = [t for t in T if t[4]]
    out, cur, size = [], [], 0
    for t in used:          # batches of about n columns, a table never split
        cur.append(t); size += len(t[2])
        if size >= n: out.append(cur); cur, size = [], 0
    if cur: out.append(cur)
    for i, b in enumerate(out):
        json.dump([[t[0], t[1], [c[:4] + [c[4]] for c in t[2]], t[3]] for t in b], open(os.path.join(d, f'{i:02d}.json'), 'w', encoding='utf-8'), ensure_ascii=False)
    print(f'{len(out)} batches, {len(used)} used tables')


def build():
    T = json.load(open(BASE, encoding='utf-8'))
    M = {}
    for f in glob.glob(data_file('cm', 'cm_columns_mean', '*.json')):
        for k, v in json.load(open(f, encoding='utf-8')).items(): M[k] = v      # "SCHEMA.TABLE.COLUMN": [meaning, source, ref]
    VC, VD = {}, set()      # value lists: data/cm/cm_columns_vals.json (pilot) + data/cm/cm_columns_vals/*.json (one file per batch)
    for f in [data_file('cm', 'cm_columns_vals.json')] + sorted(glob.glob(data_file('cm', 'cm_columns_vals', '*.json'))):
        if not os.path.exists(f): continue
        V = json.load(open(f, encoding='utf-8'))
        for k, v in V.get('cols', {}).items():
            if v.get('v'): VC[k] = {'v': v['v'], 'n': v.get('n', '')}; VD.add(V['date'])
    V = {'date': max(VD, key=lambda d: d.split('.')[::-1]) if VD else ''}
    out, ad = [], []
    for name, tcom, cols, file, used in T:
        rows = []
        for c, typ, nul, pk, com in cols:
            m = M.get(f'{name}.{c}')
            # agents wrote DB refs as KLN_DB/<SCHEMA>/...; the real path under repos has the repo folder twice
            if m and m[2]: m = [m[0], m[1], re.sub(r'^KLN_DB/(?!KLN_DB/)', 'KLN_DB/KLN_DB/', m[2])]
            if m and m[0]: rows.append([c, typ, nul, pk, m[0], m[1], m[2]])
            elif com: rows.append([c, typ, nul, pk, com, 'yorum', file])
            else: rows.append([c, typ, nul, pk, '', 'yok', '' if used else 'tablo kodda kullanılmıyor'])
            if f'{name}.{c}' in VC: rows[-1].append(VC[f'{name}.{c}'])
        if not used:      # read only through a synonym (SS_* snapshots): count the files its column evidence sits in
            used = len({r[6].rsplit(':', 1)[0] for r in rows if r[5] in ('kod', 'etiket', 'enabiz') and r[6]})
        # KLINIK_ADM belongs to the CM Admin map: its tables go to a hand-over file for that chat, not to CM's tab
        (ad if name.startswith('KLINIK_ADM.') else out).append([name, tcom, rows, file, used])
    out.sort(key=lambda t: (-t[4], t[0]))     # most used tables first (code files mentioning the table)
    ad.sort(key=lambda t: (-t[4], t[0]))
    json.dump({'src': 'CM sohbeti: KLN_DB DDL + CM / KLN_DB kodundan kanıtlı anlamlar (31.10.2026)',
               'T': ad}, open(data_file('cmadmin', 'klinik_adm_columns_from_cm.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=0)
    js = ('// domains/medical/cm/web/data/cm_columns.js: generated by domains/medical/cm/code/columns.py build (do not edit). CM column meanings for the "Kolon anlamları" tab.\n'
          '// T [table, table comment, [[column, type, nullable, pk, meaning, source (yorum|kod|etiket|enabiz|yok), reference, values?]], DDL file, code files using it]\n'
          '// values (only on columns with a list, data/cm/cm_columns_vals.json): {v: [[value, label, detail, evidence]], n: note}\n'
          'const CMCOL=' + json.dumps({'src': 'KLN_DB tablo DDL\'i + CM / KLN_DB kodu' + (f'; değer listeleri PREPROD {V["date"]}' if VC else ''), 'T': out}, ensure_ascii=False, separators=(',', ':')) + ';\n')
    open(web_file('cm', 'data', 'cm_columns.js'), 'w', encoding='utf-8', newline='\n').write(js)
    n = [r for t in out for r in t[2]]
    from collections import Counter
    print(len(out), 'tables', len(n), 'columns', dict(Counter(r[5] for r in n)))


def main(argv):
    if argv[0] == 'batches': batches(int(argv[1]))
    else: {'base': base, 'build': build}[argv[0]]()
