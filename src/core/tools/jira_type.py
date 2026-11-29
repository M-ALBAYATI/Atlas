"""Item type per Jira item: Y yeni geliştirme, D değişiklik (an existing function changed or improved), H hata, Z yasal zorunluluk
(E-Nabız, SGK, Medula, ÜTS, İTS, Sağlık Bakanlığı and other regulations). Jira's issue type tells only a bug apart (Bug -> H in the page,
nothing stored); labels, components and category fields are empty, so the other items are classified by Claude from their text.

  python -I codemap.py jira-tur todo "Aralık 2026" bekleyen.jsonl   # items without a type (or whose title / description changed); Bug and Declined left out
  python -I codemap.py jira-tur merge turler.json                   # {"DEMO-8941": ["D", "short reason"], ...} -> jira_types.js

Each todo line: k key, t title, d description, ep the parent epic's summary, m module. Classify by what the item asks:
  Z when the work comes from a regulation or a state system (E-Nabız / SKRS gönderimi, SGK / Medula provizyon, ÜTS / İTS bildirimi, Bakanlık
    genelgesi, mevzuat, KVKK) — even when it also changes a screen;
  Y a new screen, report, form, module, integration or function that did not exist;
  D a change, addition or improvement to an existing screen or function (new field on an existing form, rule change, layout, performance);
  H the item reports something that does not work (hata, düzelmiyor, çalışmıyor, yanlış geliyor) although Jira calls it Task.
A classified item is classified again only when its title or description changes (hash).
"""
import hashlib, json, os, re, sys

from core.config import web_file
from core.tools.jira_difficulty import items, stages

OUT = web_file('jira', 'data', 'jira_types.js')
TIMES = web_file('jira', 'data', 'jira_times.js')
HEAD = ('// Jira item type: KEY: [Y yeni geliştirme | D değişiklik | H hata | Z yasal zorunluluk, reason, hash of title + description]. Written by\n'
        '// core/tools/jira_type.py (python -I codemap.py jira-tur todo | merge); Jira Bug items are H in the page without an entry here.\n')


def hsh(x): return hashlib.md5((x['t'] + '\n' + x['d']).encode('utf-8')).hexdigest()[:10]


def load():
    if not os.path.exists(OUT): return {}
    m = re.search(r'JIRA_TUR=(\{.*\});', open(OUT, encoding='utf-8').read(), re.S)
    return json.loads(m.group(1)) if m else {}


def times():
    m = re.search(r'JIRA_T=(\{.*\});$', open(TIMES, encoding='utf-8').read(), re.M) if os.path.exists(TIMES) else None
    return json.loads(m.group(1)) if m else {}


def todo(scope, out, st=None):
    z, T, n = load(), times(), 0
    with open(out, 'w', encoding='utf-8') as f:
        for x in items():
            if (scope and x['pub'] != scope) or x['st'] == 'Declined' or (T.get(x['k']) or {}).get('it') == 'Bug': continue
            if st and x['st'].lower() not in st: continue          # --st: only the items in these Jira stages
            if x['k'] in z and z[x['k']][2] == hsh(x): continue
            f.write(json.dumps({'k': x['k'], 't': x['t'][:200], 'd': re.sub(r'\s+', ' ', x['d'])[:400], 'ep': (T.get(x['k']) or {}).get('ep', ''), 'm': x['m']}, ensure_ascii=False) + '\n'); n += 1
    print(f'{n} madde sınıflanmayı bekliyor: {out}')


def merge(path):
    z, new, H = load(), json.load(open(path, encoding='utf-8')), {x['k']: hsh(x) for x in items()}
    bad = [k for k, v in new.items() if k not in H or not (isinstance(v, list) and v and v[0] in ('Y', 'D', 'H', 'Z'))]
    if bad: sys.exit(f'geçersiz: {bad[:10]}')
    for k, v in new.items(): z[k] = [v[0], (v[1] if len(v) > 1 else '')[:160], H[k]]
    open(OUT, 'w', encoding='utf-8', newline='\n').write(HEAD + 'const JIRA_TUR=' + json.dumps(dict(sorted(z.items())), ensure_ascii=False, separators=(',', ':')) + ';\n')
    print(f'{len(new)} tür yazıldı, toplam {len(z)}')


def main(argv):
    if hasattr(sys.stdout, 'reconfigure'): sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    st = stages(argv)
    if argv[:1] == ['todo'] and len(argv) >= 3: return todo(argv[1], argv[2], st)
    if argv[:1] == ['merge'] and len(argv) >= 2: return merge(argv[1])
    print(__doc__)
