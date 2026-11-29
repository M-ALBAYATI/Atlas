"""The graph data (D) of the built map as the page has it once every data file is in: the page keeps a small D, each atlas-<group>.js beside
it starts with its group's part (var DG_<group>=JSON.parse('...'), core/views/export.py graph_js); merged here the way core.js dataGraph does."""
import glob, json, os, re

from core.config import MAP_OUT

_HEAD = re.compile(r"\Avar DG_\w+=JSON\.parse\('((?:[^'\\]|\\.)*)'\);")


def data_files(page=MAP_OUT): return sorted(glob.glob(os.path.join(os.path.dirname(page), 'atlas-*.js')))


def built_graph(page=MAP_OUT):
    """D with every group's graph part ({} when the page is not built)"""
    try: h = open(page, encoding='utf-8').read()
    except FileNotFoundError: return {}
    i = h.find('const D={')
    if i < 0: return {}
    D = json.JSONDecoder().raw_decode(h, i + 8)[0]
    for f in data_files(page):
        with open(f, encoding='utf-8') as fh: line = fh.readline()
        m = _HEAD.match(line)
        if not m: continue
        for k, v in json.loads(re.sub(r'\\(.)', r'\1', m.group(1))).items():
            if k[0] == '+': D.setdefault(k[1:], {}).update(v)
            else: D[k] = v
    return D
