"""Merkez client: the team's read-only database gateway (MCP over HTTP), used by the UAT data tools (uat-src, cm-logs).

Only two Merkez tools are called: db_sorgu (one SELECT, at most 500 rows) and db_kaynak (object source). Both are read-only on the
Merkez side; KVKK checks run there too. Address and token: MERKEZ_URL / MERKEZ_TOKEN (server: /etc/codemap/codemap.env), else the
"merkez" MCP server already configured for Claude Code in ~/.claude.json (read only, the token is never printed or written)."""
import json, os, urllib.request


class Merkez:
    def __init__(self, env='uat'):
        self.env, self.sid, self.n = env, None, 0
        url, tok = os.environ.get('MERKEZ_URL'), os.environ.get('MERKEZ_TOKEN')
        if not url:
            k = _claude_cfg()
            if not k: raise SystemExit('Merkez address not found: set MERKEZ_URL / MERKEZ_TOKEN or add the "merkez" MCP server to Claude Code')
            url, hdr = k['url'], dict(k.get('headers') or {})
        else: hdr = {'Authorization': tok if tok.lower().startswith('bearer ') else 'Bearer ' + tok} if tok else {}
        self.url, self.hdr = url, hdr
        self._rpc('initialize', {'protocolVersion': '2025-03-26', 'capabilities': {}, 'clientInfo': {'name': 'atlas', 'version': '1'}})
        self._rpc('notifications/initialized', None, notify=True)

    def _rpc(self, method, params, notify=False):
        self.n += 1
        h = {'Content-Type': 'application/json', 'Accept': 'application/json, text/event-stream', **self.hdr}
        if self.sid: h['Mcp-Session-Id'] = self.sid
        body = {'jsonrpc': '2.0', 'method': method}
        if params is not None: body['params'] = params
        if not notify: body['id'] = self.n
        with urllib.request.urlopen(urllib.request.Request(self.url, json.dumps(body).encode(), h), timeout=900) as r:
            self.sid = r.headers.get('Mcp-Session-Id') or self.sid
            raw = r.read().decode('utf-8')
        if notify: return None
        if raw.lstrip().startswith('{'): return json.loads(raw)
        for line in raw.splitlines():
            if line.startswith('data:'):
                d = json.loads(line[5:])
                if d.get('id') == self.n: return d
        raise RuntimeError(f'Merkez: no answer to {method}')

    def call(self, tool, args):
        r = self._rpc('tools/call', {'name': tool, 'arguments': {'ortam': self.env, **args}})
        res = r.get('result') or {}
        txt = ''.join(c.get('text', '') for c in res.get('content', []))
        if r.get('error') or res.get('isError'): raise RuntimeError((r.get('error') or {}).get('message') or txt[:400])
        return txt

    def sql(self, q, limit=500):
        """rows of one SELECT as lists of strings (Merkez's 'A | B' text table)"""
        return parse_table(self.call('db_sorgu', {'sql': q, 'limit': limit}))

    def source(self, owner, name, typ):
        """full source text of one object, following Merkez's 400k character pages"""
        out, start = [], None
        while True:
            a = {'nesne': name, 'sema': owner, 'tur': typ}
            if start: a['satir_bas'] = start
            t = self.call('db_kaynak', a)
            body, nxt = split_source(t)
            out.append(body)
            if not nxt: return ''.join(out)
            start = nxt


def parse_table(txt):
    ls, hdr, out = txt.splitlines(), None, []
    for j, l in enumerate(ls):
        if hdr is None:
            if l.strip() and j + 1 < len(ls) and ls[j + 1].strip() and set(ls[j + 1].strip()) <= {'-'}: hdr = [c.strip() for c in l.split(' | ')]
            continue
        if not l.strip() or (set(l.strip()) <= {'-'}) or (l.startswith('(') and l.rstrip().endswith(')') and 'row' in l): continue
        out.append(['' if c.strip() == 'NULL' else c.strip() for c in l.split(' | ')])     # Merkez writes SQL NULL as the word NULL
    return out


def split_source(t):
    """Merkez db_kaynak text -> (source, next start line or None). The header / notes are lines outside the code block."""
    import re
    if t.startswith('-- '): t = t.split('\n', 1)[1] if '\n' in t else ''          # "-- OWNER.ADI (TYPE) satır a-b / n"
    m = re.search(r'\n+…\s*\(kaynak bölündü:.*?(\d+)\. satır ve sonrası.*\)\s*$', t, re.S)
    if not m: return (t if t.endswith('\n') else t + '\n'), None
    return t[:m.start()] + '\n', int(m.group(1))


def _claude_cfg():
    p = os.path.expanduser('~/.claude.json')
    if not os.path.isfile(p): return None
    def find(o):
        if isinstance(o, dict):
            k = o.get('merkez')
            if isinstance(k, dict) and k.get('url'): return k
            for v in o.values():
                r = find(v)
                if r: return r
        return None
    with open(p, encoding='utf-8') as f: return find(json.load(f))
