"""Screens CM opens that are not CM's own (map tab "Dış ekranlar", D.XS): PAS, PAC, PM, MM, E-Nabız, ministry pages, PACS, Vademecum ...

Python stdlib only, read-only. Two sources:
  - domains/medical/cm/data/ext_screens.json: hand-written from the CM code (which screen, which button, how it opens, where the address
    comes from, what goes to it). Every place has a regex 'a'; it is looked up in the file at map time, so the line stays current and a
    place the code no longer has shows as "kodda bulunamadı".
  - screens.json main-menu items (CEKIRDEK_PROFIL.SC_MODUL) whose address is another application (/pas, /pac, /pm, /Inv, /coreadmin, /Monitor):
    the same "CM dışı" entries the Arayüz haritası shows under the root.
No secret value is written: only key / parameter names (the JSON is reviewed for that; addresses with an embedded login are cut).
"""
import json, os, re

SPEC = os.path.join(os.path.dirname(__file__), '..', 'data', 'ext_screens.json')
WEB = 'AtlasPlus.Web'
MENU_SYS = [('/admin/pas/', 'PAS'), ('/pas/', 'PAS'), ('/pac/', 'PAC'), ('/pm/', 'PM'), ('/inv/', 'MM / DepoPlus'), ('/coreadmin', 'Core'), ('/monitor', 'Core')]


def _cm_repo(ctx):
    return next(r for r in ctx['REPOS'] if os.path.basename(r) == 'CM')


def _places(spec, ctx):
    repo, cache = _cm_repo(ctx), {}
    def lines(rel):
        if rel not in cache:
            p = os.path.normpath(os.path.join(repo, WEB, rel))
            try: cache[rel] = ctx['read_text'](p).split('\n')
            except OSError: cache[rel] = None
        return cache[rel]
    for s in spec['S']:
        for at in s['at']:
            rel = at.get('view') or at.get('file')
            ls, rx = lines(rel), re.compile(at['a'])
            ln = next((i for i, t in enumerate(ls or [], 1) if rx.search(t)), 0)
            path = os.path.normpath(os.path.join(WEB, rel)).replace('\\', '/')
            at['f'] = f'CM/{path}:{ln}' if ln else f'CM/{path}'
            at['ok'] = 1 if ln else 0
            del at['a']
    return spec['S']


def _menu(ctx):
    try: pre = ctx['presets']()
    except Exception: return []
    out = {}
    for prof, p in pre.items():
        if not isinstance(p, dict) or p.get('app'): continue
        for it in p.get('db_items', []):
            if not isinstance(it, dict) or not (it.get('section') or '').startswith('Ana Menü'): continue
            u = (it.get('url') or '').lower()
            sys_ = next((s for k, s in MENU_SYS if u.startswith(k)), None)
            if not sys_: continue
            m = out.setdefault(it['url'], {'sys': sys_, 'label': it.get('label', ''), 'url': it['url'], 'src': it.get('source', ''), 'prof': [], 'note': ''})
            m['prof'].append(prof)
            n = re.sub(r"(?i)^CM dışı modül \(PAS/PAC/Core\); codemap karşılığı yok;\s*", '', it.get('note') or '')
            if n and n not in m['note']: m['note'] = (m['note'] + ' · ' if m['note'] else '') + f'{prof}: {n}'
    return sorted(out.values(), key=lambda m: (m['sys'], m['label']))


def rows(ctx):
    spec = json.load(open(SPEC, encoding='utf-8'))
    return {'src': spec.get('src', ''), 'sys': spec['sys'], 'S': _places(spec, ctx), 'M': _menu(ctx)}


def main(argv=None):                # quick look: python -I codemap.py ext-screens
    import sys
    from core.config import REPOS
    from core.text import read_text
    from core.views.screen import load_presets
    sys.stdout.reconfigure(encoding='utf-8')
    r = rows({'read_text': read_text, 'REPOS': REPOS, 'presets': load_presets})
    places = [a for s in r['S'] for a in s['at']]
    print(f"{len(r['S'])} dış ekran, {len(places)} açılış yeri ({sum(1 for a in places if not a['ok'])} kodda bulunamadı), {len(r['M'])} ana menü modülü")
    for s in r['S']:
        for a in s['at']:
            if not a['ok']: print('  bulunamadı:', s['id'], a['f'], a['label'])
