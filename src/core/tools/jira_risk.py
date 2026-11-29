"""Patient-safety critical Jira items and CM screens: if this work is wrong, can it cost a life or directly harm the patient's health? (not how
hard the code is). H Çok kritik (only the sure ones): the error reaches the patient by itself (wrong drug / dose / day, duplicate or lost order, blood group, wrong
surgical side, allergy mapping, a skipped double check); K Kritik: harm is possible but a check step stands in between (pharmacy, interaction screen,
blood bank, wrong encounter, dispensing station); both with a reason and test checks. '-' not critical, kept with no reason only so the item is not
scored again. The page shows only H and K.
Claude scores; this tool only prepares the input, links items to screens (the item's commits touch a file of the screen) and stores the answers
in domains/medical/shared/jira/data/jira_risk.js (JRISK items, SRISK screens, SRISK_L screen -> item keys; read by jira/jira_risk_tab.js).

python -I codemap.py jira-risk todo ["Aralık 2026"|""] [out.jsonl]   items of the scope ("" = all; Declined left out) with no score yet or changed since (hash of title, description, commits)
python -I codemap.py jira-risk scr-todo [scope] [out.jsonl]  CM screens the scope's items touch (D.SCR of the built map; "" = all) with no score yet or whose tables / procs changed
python -I codemap.py jira-risk merge scores.json     {"DEMO-8941": ["K", "reason", ["check", ...], 7 (severity 1-10)], "DEMO-2426": ["-"], "Views/x.cshtml": [...]} -> stored with the hash
python -I codemap.py jira-risk link                  rebuild SRISK_L from the built map and the item commits
See domains/medical/shared/jira/risk.md.
"""
import hashlib, json, re, sys
from collections import Counter

from core.built import built_graph
from core.config import web_file
from core.tools import jira_difficulty as jd

OUT = web_file('jira', 'data', 'jira_risk.js')
HEAD = ('// Patient-safety critical: KEY or screen view: ["H" Çok kritik | "K" Kritik, reason, [test checks], hash] or ["-", "", [], hash] (not critical), hash when scored.\n'
        '// Written by core/tools/jira_risk.py (python -I codemap.py jira-risk todo | scr-todo | merge | link); scored once, again only when the input changes.\n')
LV = ('H', 'K', '-', 'Y', 'O', 'D')      # H Çok kritik, K Kritik; Y / O / D (the first four-level scale) are stored as '-'
_D = None


def mapdata():
    global _D
    if _D is None:
        _D = built_graph()
        if 'SCR' not in _D: sys.exit('Ekran verisi yok: önce python -I codemap.py map')
    return _D


def screens():
    """[{v, t, fs, w, r, p}] per D.SCR screen; w / r tables (r without the written ones), p procs"""
    D, L = mapdata(), []
    for ts, v, fs, e, *_ in D['SCR']['s']:
        W, R, P = set(), set(), set()
        for k in range(0, len(e), 3):
            if e[k + 1] >= len(D['A']): continue
            for p in D['A'][e[k + 1]][2]:
                P.add(D['P'][p].split(' ')[0])
                for t, m in D['pt'].get(str(p), []):
                    (W if m == 'W' else R).add(D['T'][t])
        L.append({'v': v, 't': ts, 'fs': fs, 'w': sorted(W), 'r': sorted(R - W), 'p': sorted(P)})
    return L


def load():
    try: txt = open(OUT, encoding='utf-8').read()
    except FileNotFoundError: return {}, {}, {}
    def blk(name):
        m = re.search(r'const ' + name + r'=\{\n(.*?)\n?\};', txt, re.S)
        return {k: v for k, v in (json.loads('{' + m.group(1) + '}') if m and m.group(1).strip() else {}).items()}
    return blk('JRISK'), blk('SRISK'), blk('SRISK_L')


def save(J, S, L):
    kn = lambda k: int(re.sub(r'\D', '', k) or 0)
    row = lambda d, keys: ',\n'.join(f'{json.dumps(k, ensure_ascii=False)}:{json.dumps(d[k], ensure_ascii=False)}' for k in keys)
    open(OUT, 'w', encoding='utf-8', newline='\n').write(
        HEAD + 'const JRISK={\n' + row(J, sorted(J, key=kn)) + '\n};\nconst SRISK={\n' + row(S, sorted(S)) + '\n};\nconst SRISK_L={\n' + row(L, sorted(L)) + '\n};\n')


def links():
    """screen view -> item keys whose commits changed one of the screen's files (view, partials, its JS)"""
    by = {}
    for s in screens():
        for f in s['fs']: by.setdefault(f.replace('\\', '/').lower(), set()).add(s['v'])
    by = {f: vs for f, vs in by.items() if len(vs) <= 3}      # shared form elements / common scripts would tie an item to many screens
    L = {}
    for k, o in jd.code().items():
        for rf in o['f']:
            if not rf.startswith('CM:'): continue
            p = rf[3:].replace('\\', '/').lower()
            for f, vs in by.items():
                if p.endswith(f) or f.endswith(p):
                    for v in vs: L.setdefault(v, set()).add(k)
    return {v: sorted(ks, key=lambda k: int(k.split('-')[1])) for v, ks in L.items()}


def shash(s): return hashlib.md5(('|'.join(s['w']) + '\n' + '|'.join(s['p'])).encode('utf-8')).hexdigest()[:10]


def todo(scope=None, out=None, st=None):
    scope = jd.cur_scope() if scope is None else scope
    J, _, L = load()
    rev = {}
    for v, ks in L.items():
        for k in ks: rev.setdefault(k, []).append(v)
    titles = {s['v']: s['t'][0] for s in screens()}
    R = []
    for x in jd.items():
        if not x['k'] or x['st'] == 'Declined' or (scope and x['pub'] != scope) or (st and x['st'].lower() not in st): continue
        if x['k'] in J and J[x['k']][3] == jd.hsh(x): continue
        n = '' if x['n'].startswith('Haritası henüz') else x['n']
        R.append(json.dumps({'k': x['k'], 'a': x['a'], 'm': x['m'], 't': jd.cut(x['t'], 200), 'd': jd.cut(x['d'], 500), 'c': jd.cut(x['c'], 300),
                             'n': jd.cut(n, 350), 'ekran': [titles.get(v, v) for v in rev.get(x['k'], [])][:6], 'kod': jd.code_txt(x['k'])}, ensure_ascii=False))
    _write(R, out, 'madde')


def scr_todo(scope=None, out=None, st=None):
    scope = jd.cur_scope() if scope is None else scope
    _, S, L = load()
    ss = screens()
    common = lambda key: {t for t, n in Counter(t for s in ss for t in s[key]).items() if n > len(ss) * 0.3}
    cr, cp = common('r'), common('p')
    T = {x['k']: x['t'] for x in jd.items()}
    inS = {x['k'] for x in jd.items() if x['st'] != 'Declined' and (not scope or x['pub'] == scope) and (not st or x['st'].lower() in st)}
    R = []
    for s in ss:
        if scope and not inS & set(L.get(s['v'], [])): continue      # only the screens the scope's items touch
        if s['v'] in S and S[s['v']][3] == shash(s): continue
        R.append(json.dumps({'v': s['v'], 't': s['t'], 'yazar': s['w'][:40], 'okur': [t for t in s['r'] if t not in cr][:40],
                             'prosedur': [p for p in s['p'] if p not in cp][:40],
                             'madde': [f"{k} {jd.cut(T[k], 90)}" for k in L.get(s['v'], []) if T.get(k)][-8:]}, ensure_ascii=False))
    _write(R, out, 'ekran')


def _write(R, out, what):
    if out: open(out, 'w', encoding='utf-8').write('\n'.join(R))
    else: print('\n'.join(R))
    print(f'{len(R)} {what} puan bekliyor', file=sys.stderr)


def merge(path):
    J, S, L = load()
    H = {x['k']: jd.hsh(x) for x in jd.items() if x['k']}
    SH = {s['v']: shash(s) for s in screens()}
    new, bad, ten = json.load(open(path, encoding='utf-8')), [], []
    for k, v in new.items():
        if isinstance(v, list) and len(v) > 3 and v[3] == 10: ten.append(k); continue     # risk.md: 10 is never given
        ok = isinstance(v, list) and len(v) >= 1 and v[0] in LV and (v[0] not in ('H', 'K') or len(v) >= 2)
        chk = [str(c) for c in (v[2] if len(v) > 2 and isinstance(v[2], list) else [])][:4] if ok else []
        row = ([v[0], str(v[1]), chk] if v[0] in ('H', 'K') else ['-', '', []]) if ok else None
        sc = [v[3]] if ok and v[0] in ('H', 'K') and len(v) > 3 and isinstance(v[3], int) and 1 <= v[3] <= 9 else []     # severity 1-9
        if ok and k in H: J[k] = row + [H[k]] + sc
        elif ok and k in SH: S[k] = row + [SH[k]] + sc
        else: bad.append(k)
    save(J, S, links())
    print(f'{len(new) - len(bad) - len(ten)} puan yazıldı; madde {len(J)}, ekran {len(S)}' + (f'; atlanan: {", ".join(bad)}' if bad else '')
          + (f'; 10 verilmez, yazılmayan: {", ".join(ten)}' if ten else ''))


def main(argv):
    sys.stdout.reconfigure(encoding='utf-8'); sys.stderr.reconfigure(encoding='utf-8')
    a, st = argv[:1], jd.stages(argv)          # --st UAT,PRELIVE,Done: only the items in these Jira stages (and the screens they touch)
    if a == ['merge'] and len(argv) > 1: merge(argv[1])
    elif a == ['todo']: todo(*argv[1:3], st=st)
    elif a == ['scr-todo']: scr_todo(*argv[1:3], st=st)
    elif a == ['link']:
        J, S, _ = load(); L = links(); save(J, S, L); print(f'{len(L)} ekrana madde bağlandı')
    else: print(__doc__)
