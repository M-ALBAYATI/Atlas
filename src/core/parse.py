"""Picks the parser for a file by its repo and extension and returns its facts (defs, refs)."""
import os

from domains.medical.cmadmin.code.parse import ad_parse_cs
from domains.medical.mm.code.facts import parse_mm_sql
from core.config import AD_REPOS
from core.parsers.angular import parse_ng
from core.parsers.csharp import parse_cs
from core.parsers.plsql import parse_sql
from core.parsers.razor_js import parse_web
from core.text import read_text


def parse_file(job):
    repo, rel, known = job
    try:
        text = read_text(os.path.join(repo, rel))
        ext = os.path.splitext(rel)[1].lower()
        if ext == '.cs': return rel, (ad_parse_cs(rel, text) if os.path.basename(os.path.normpath(repo)) in AD_REPOS else parse_cs(rel, text))
        if ext in ('.cshtml', '.js'): return rel, parse_web(rel, text)
        if ext in ('.ts', '.html'): return rel, parse_ng(repo, rel, text)
        if ext == '.sql': return rel, parse_mm_sql(rel, text)
        return rel, parse_sql(rel, text, known)
    except Exception as e:  # never stop a build on one odd file
        return rel, ([('error', '', '', str(e)[:200], 0, '')], [])
