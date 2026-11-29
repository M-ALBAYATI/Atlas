"""Local preview of Atlas (user's decision, 17.11.2026: the local page's Jira data is always the server's). Serves domains/medical as nginx does,
with two differences from a plain file server:
  - atlas-jr.js (the Jira data file: items, times, tests, the item maps) comes from the page published on the server, at most 30 s old;
    surum.json says the server's Jira data version, so an open page without the API takes a new one by itself (canli.js). The server's
    address is settings.json YerelJira (the folder the page is published in); without it, or when the server cannot be reached, the local
    file is served. The code, the other projects' data and the graph stay local.
  - /api/ goes to the local API (settings.json ApiPort; started here when it is not running) with Content-Type, Authorization,
    X-Atlas-Claude and X-Atlas-Test-Anahtari; after an accepted test-iste / dok-iste the queue runner is started as codemap-test.path does
    on the server.
python -I server/yerel.py [port]   (default 8777)"""
import http.server, json, os, subprocess, sys, threading, time, urllib.error, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
WEB = os.path.join(ROOT, 'domains', 'medical')
try: S = json.load(open(os.path.join(HERE, 'settings.json'), encoding='utf-8'))
except (OSError, ValueError): S = {}
PORT = int(sys.argv[1]) if len(sys.argv) > 1 else 8777
API = f"http://127.0.0.1:{S.get('ApiPort', 8770)}"
SRC = (S.get('YerelJira') or '').rstrip('/') + '/' if S.get('YerelJira') else ''
NET = urllib.request.build_opener(urllib.request.ProxyHandler({}))   # the server and the API are on the inner network: no proxy
PASS = ('content-type', 'authorization', 'x-atlas-claude', 'x-atlas-test-anahtari')
CACHE, LOCK, AGE = {}, threading.Lock(), 30
RUNNER = None


def remote(name):
    """the server's published file (bytes), at most AGE seconds old; None when there is no address or the server cannot be reached"""
    if not SRC: return None
    with LOCK:
        hit = CACHE.get(name)
        if hit and time.time() - hit[0] < AGE: return hit[1]
    try:
        with NET.open(SRC + name, timeout=20) as r: data = r.read()
    except (urllib.error.URLError, OSError) as e:
        print(f'yerel: sunucudan {name} alınamadı ({type(e).__name__}); yereldeki kullanılıyor', flush=True)
        return hit[1] if hit else None
    with LOCK: CACHE[name] = (time.time(), data)
    return data


class H(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *a, **k): super().__init__(*a, directory=WEB, **k)

    def log_message(self, *a): pass

    def send_bytes(self, data, ctype):
        self.send_response(200); self.send_header('Content-Type', ctype); self.send_header('Content-Length', str(len(data)))
        self.send_header('Cache-Control', 'no-store'); self.end_headers(); self.wfile.write(data)

    def proxy(self, method):
        global RUNNER
        n = int(self.headers.get('Content-Length') or 0)
        body = self.rfile.read(n) if n else None
        hd = {k: v for k, v in self.headers.items() if k.lower() in PASS}
        q = urllib.request.Request(API + self.path, body, hd, method=method)
        try:
            with NET.open(q, timeout=120) as r: code, data, ct = r.status, r.read(), r.headers.get('Content-Type')
        except urllib.error.HTTPError as e: code, data, ct = e.code, e.read(), e.headers.get('Content-Type')
        except (urllib.error.URLError, OSError): code, data, ct = 502, json.dumps({'hata': 'Yerel API çalışmıyor.'}).encode(), 'application/json'
        self.send_response(code); self.send_header('Content-Type', ct or 'application/json'); self.send_header('Content-Length', str(len(data))); self.end_headers()
        self.wfile.write(data)
        if method == 'POST' and code == 200 and ('/test-iste/' in self.path or '/dok-iste/' in self.path or '/test-pdf/' in self.path) and (RUNNER is None or RUNNER.poll() is not None):
            RUNNER = subprocess.Popen([sys.executable, '-I', os.path.join(HERE, 'codemap_server.py'), 'test-queue'], cwd=ROOT, env=ENV)

    def do_GET(self):
        p = self.path.split('?')[0]
        if p.startswith('/api/'): return self.proxy('GET')
        if p.endswith('/atlas-jr.js'):
            d = remote('atlas-jr.js')
            if d: return self.send_bytes(d, 'application/javascript; charset=utf-8')
        if p.endswith('/surum.json'):                              # the server's Jira data version, for an open page to take it
            d, s = remote('surum.json'), None
            try: s = json.load(open(os.path.join(WEB, 'surum.json'), encoding='utf-8'))
            except (OSError, ValueError): pass
            if d and s:
                try: s.setdefault('veri', {})['jr'] = json.loads(d)['veri']['jr']; return self.send_bytes(json.dumps(s).encode(), 'application/json')
                except (ValueError, KeyError, TypeError): pass
        return super().do_GET()

    def do_POST(self):
        if self.path.startswith('/api/'): return self.proxy('POST')
        self.send_error(405)


def api_up():
    import socket
    with socket.socket() as s:
        s.settimeout(1)
        return s.connect_ex(('127.0.0.1', int(S.get('ApiPort', 8770)))) == 0


ENV = dict(os.environ)


def api_start():
    """the local API when it is not running: started with this server and ended with it. Its Bearer key (only for the runner's calls) is
    this machine's CODEMAP_API_KEY, or one made for this run"""
    import atexit, secrets
    if api_up(): print('yerel: API zaten çalışıyor', flush=True); return
    if len(ENV.get('CODEMAP_API_KEY', '')) < 24: ENV['CODEMAP_API_KEY'] = secrets.token_urlsafe(32)
    p = subprocess.Popen([sys.executable, '-I', os.path.join(HERE, 'codemap_api.py')], cwd=ROOT, env=ENV)
    atexit.register(p.terminate)
    for _ in range(40):
        if api_up(): print('yerel: API başlatıldı', flush=True); return
        time.sleep(0.25)
    print('yerel: API başlamadı; sayfanın API düğmeleri çalışmaz', flush=True)


if __name__ == '__main__':
    api_start()
    print(f'yerel: http://127.0.0.1:{PORT}/CodeMap.html · Jira verisi: {SRC + "atlas-jr.js" if SRC else "yerel (settings.json YerelJira yok)"}', flush=True)
    srv = http.server.ThreadingHTTPServer(('127.0.0.1', PORT), H); srv.daemon_threads = True
    srv.serve_forever()
