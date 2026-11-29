"""CM Admin C# files: the shared C# parser plus CM Admin's own facts, layers and the CMAdmin. project prefix."""

from domains.medical.cmadmin.code.facts import AD_LAYER
from core.config import AD_PRE
from core.parsers.csharp import parse_cs


def ad_parse_cs(rel, text):
    """CM Admin C#: parse_cs plus its own facts, the layer of Application / Repositories and the CMAdmin. project prefix."""
    defs, refs = parse_cs(rel, text, ad=True)
    lay = lambda k, p: AD_LAYER.get(p, 'cs') if k == 'cs' else k
    code = ('api', 'util', 'dal', 'cs', 'web')
    defs = [(lay(d[0], d[1]), AD_PRE + d[1]) + tuple(d[2:]) if d[0] in code else d for d in defs]
    refs = [(lay(r[0], r[1]), AD_PRE + r[1]) + tuple(r[2:]) if r[0] in code else r for r in refs]
    return defs, refs
