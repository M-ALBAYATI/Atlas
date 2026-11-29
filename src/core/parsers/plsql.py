"""PL/SQL parser (KLN_DB): procedures, functions, triggers, the calls between them and the tables / columns they use."""
import os, re

from core.text import Lines, blank


SQL_TOK =re.compile(r'--[^\n]*|/\*.*?\*/|q\'\[.*?\]\'|\'(?:[^\']|\'\')*\'', re.S)
DECL_RE = re.compile(r'(?im)^[ \t]*(PROCEDURE|FUNCTION)\s+"?(\w+)"?')
DOT_RE = re.compile(r'(?:\b\w+\s*\.\s*)?\b(\w+)\s*\.\s*"?(\w+)"?')
WORD_RE = re.compile(r'\b[A-Z_][A-Z0-9_$#]*\b')
# text before a table name (comments/hints already blanked): write / read (FROM, JOIN, USING, FROM-list comma) / trigger header ON
WRITE_RE = re.compile(r'\b(?:INSERT\s+INTO|(?<!FOR\s)UPDATE|DELETE(?:\s+FROM)?|MERGE\s+INTO|TRUNCATE\s+TABLE)\s+$')
READ_RE = re.compile(r'(?:\b(?:FROM|JOIN|USING)\s+|\bFROM\s+[\w.@$#]+(?:\s+\w+)?(?:\s*,\s*[\w.@$#]+(?:\s+\w+)?)*\s*,\s*)$')
PREFIX_RE = re.compile(r'\b(\w+)\s*\.\s*$')
REMOTE_RE = re.compile(r'(?<![\w.$#])(?:([A-Z_][A-Z0-9_$#]*)\s*\.\s*)?([A-Z_][A-Z0-9_$#]*)\s*@\s*([A-Z_][A-Z0-9_$#]*)(?:\.[A-Z_]\w*)*')
# table relations: declared foreign keys, and join predicates alias1.COL = alias2.COL inside one SQL statement
FK_RE = re.compile(r'FOREIGN\s+KEY\s*\(([^)]*)\)\s*REFERENCES\s+(?:"?(\w+)"?\s*\.\s*)?"?(\w+)"?\s*\(([^)]*)\)')
ALTER_RE = re.compile(r'ALTER\s+TABLE\s+(?:"?\w+"?\s*\.\s*)?"?(\w+)"?')
ALIAS_RE = re.compile(r'\s+(?:AS\s+)?([A-Z_]\w*)')
NOT_ALIAS = frozenset('WHERE ON JOIN INNER LEFT RIGHT FULL CROSS OUTER NATURAL SET VALUES GROUP ORDER UNION AND OR USING START CONNECT '
                      'FOR WHEN THEN INTO PARTITION SELECT MINUS INTERSECT HAVING FETCH OFFSET RETURNING LOG WITH SAMPLE'.split())
EQ_RE = re.compile(r'\b([A-Z_]\w*)\s*\.\s*([A-Z_]\w*)\s*(?:\(\+\)\s*)?=\s*(?:\(\+\)\s*)?([A-Z_]\w*)\s*\.\s*([A-Z_]\w*)\b(?:\s*\(\+\))?(?!\s*\()')
cols_of = lambda s: ','.join(c.strip().strip('"') for c in s.split(','))

def joins_in(stmt, tables, schemas):
    # alias -> table for the known CM tables in one statement; an alias bound to two tables is dropped (subquery reuse)
    amap = {}
    for m in WORD_RE.finditer(stmt):
        w = m.group(0)
        if w not in tables or stmt[m.end():m.end() + 1] == '@': continue
        pm = PREFIX_RE.search(stmt[max(0, m.start() - 40):m.start()])
        if pm and pm.group(1) not in schemas: continue
        if not READ_RE.search(stmt[max(0, m.start() - 3000):m.start() - (len(pm.group(0)) if pm else 0)]) and \
           not WRITE_RE.search(stmt[max(0, m.start() - 60):m.start() - (len(pm.group(0)) if pm else 0)]): continue
        names = [w]
        am = ALIAS_RE.match(stmt, m.end())
        if am and am.group(1) not in NOT_ALIAS and am.group(1) not in tables: names.append(am.group(1))
        for n in names: amap[n] = w if amap.get(n, w) == w else None
    out = set()
    for m in EQ_RE.finditer(stmt):
        a, ca, b, cb = m.groups()
        ta, tb = amap.get(a), amap.get(b)
        if ta and tb and ta != tb:
            out.add(((ta, ca, tb, cb) if (ta, ca) < (tb, cb) else (tb, cb, ta, ca), m.start()))
    return out

def parse_sql(rel, text, known):
    pkgs, standalone, tables, schemas = known
    base = os.path.basename(rel)
    parts = base.split('.')
    schema, obj, ext = parts[0].upper(), parts[1].upper(), parts[-1].lower()
    masked = SQL_TOK.sub(lambda m: blank(m.group(0)), text).upper()
    line = Lines(text)
    if ext in ('tbl', 'cst'):
        fks = []
        for m in FK_RE.finditer(masked):
            alt = [a.group(1) for a in ALTER_RE.finditer(masked, 0, m.start())]
            child = obj if ext == 'tbl' else (alt[-1] if alt else None)
            if child and m.group(3) in tables and (not m.group(2) or m.group(2) in schemas):
                fks.append(('table', schema, '', child, 'fk', f'{child}.{cols_of(m.group(1))}', f'{m.group(3)}.{cols_of(m.group(4))}', '1', line(m.start())))
        cols = []
        cm = re.search(r'CREATE\s+(?:GLOBAL\s+TEMPORARY\s+)?TABLE[^(]*\((.*?)\n\s*\)', masked, re.S)
        if cm: cols = [c for c in re.findall(r'(?m)^\s*"?([A-Z_][\w$#]*)"?\s+[A-Z]', cm.group(1))
                       if c not in ('CONSTRAINT', 'PRIMARY', 'UNIQUE', 'FOREIGN', 'CHECK', 'SUPPLEMENTAL')]
        return ([('table', schema, '', obj, 1, ext), ('cols', schema, '', obj, 1, ','.join(cols))] if ext == 'tbl' else []), fks
    if ext in ('vw', 'mvw'): return [('table', schema, '', obj, 1, ext)], []
    defs, refs = [], []
    if ext == 'pkb':
        decls = [(m.start(), m.group(2)) for m in DECL_RE.finditer(masked)]
        own = {n for _, n in decls}
        spans = [(p, decls[i + 1][0] if i + 1 < len(decls) else len(masked), f'{obj}.{n}', n)
                 for i, (p, n) in enumerate(decls)]
    else:
        spans = [(0, len(masked), obj, obj)]
        own = set()
    kind = 'trigger' if ext == 'trg' else 'proc'
    hm = re.search(r'\b(?:DECLARE|BEGIN|COMPOUND)\b', masked) if kind == 'trigger' else None
    head = hm.start() if hm else 0       # trigger header: "... ON <table>" is the firing table, not a read
    def table_use(body, s, e, off):
        if body[e:e + 1] == '@': return None                     # remote table over a db link
        pre = body[max(0, s - 3000):s].replace('"', ' ')
        if pre.rstrip().endswith(','):                            # FROM a x, (subquery) y, <table>: fold (...) groups
            while (p2 := re.sub(r'\([^()]*\)', ' X ', pre)) != pre: pre = p2
        pm = PREFIX_RE.search(pre)
        if pm:
            if pm.group(1) not in schemas: return None           # other schema (SNAP., STK_KALEM.) or alias.column
            pre = pre[:pm.start()]
        if WRITE_RE.search(pre[-60:]): return 'w'
        if READ_RE.search(pre): return 'r'
        if off + s < head and re.search(r'\bON\s+$', pre): return 't'
        return None                                              # column / %TYPE / qualifier: not a table access
    for start, end, name, short in spans:
        defs.append((kind, schema, '', name, line(start), ''))
        src = (kind, schema, '', name)
        body, seen = masked[start:end], set()
        def add(rt, a, b, pos, exact):
            if (rt, a, b) not in seen:
                seen.add((rt, a, b)); refs.append(src + (rt, a, b, exact, line(start + pos)))
        for m in DOT_RE.finditer(body):
            if m.group(1) in pkgs and f'{m.group(1)}.{m.group(2)}' != name: add('dbcall', m.group(1), m.group(2), m.start(), '1')
        # a table in another database over a db link ([SCHEMA.]TABLE@LINK[.WORLD]): its own node "SCHEMA.TABLE@LINK", never the
        # local CM table of the same name (HISDB, RAPORDB = E-Nabız, OBJDB ... are other databases). A remote call (PKG.PROC@LINK(...)
        # or a sequence) is not a table: only a name right after FROM / JOIN / INTO / UPDATE ... counts
        for m in REMOTE_RE.finditer(body):
            if body[m.end():m.end() + 40].lstrip()[:1] == '(': continue
            pre = body[max(0, m.start() - 3000):m.start()].replace('"', ' ')
            u = 'w' if WRITE_RE.search(pre[-60:]) else 'r' if READ_RE.search(pre) else None
            if u: add('table', f'{m.group(1) + "." if m.group(1) else ""}{m.group(2)}@{m.group(3)}', u, m.start(), '1')
        for m in WORD_RE.finditer(body):
            w = m.group(0)
            if w in tables and w != obj:
                u = table_use(body, m.start(), m.end(), start)
                if u: add('table', w, u, m.start(), '1')
                continue
            if body[max(0, m.start() - 1)] == '.' or body[m.end():m.end() + 40].lstrip()[:1] not in ('(', ';'): continue
            if w in own and w != short: add('dbcall', obj, w, m.start(), '0')       # same-package call, by name only
            elif w in standalone and w != obj: add('dbcall', '', w, m.start(), '1')
        pos = 0
        for stmt in body.split(';'):
            for (t1, c1, t2, c2), p in joins_in(stmt, tables, schemas): add('join', f'{t1}.{c1}', f'{t2}.{c2}', pos + p, '0')
            pos += len(stmt) + 1
    return defs, refs
