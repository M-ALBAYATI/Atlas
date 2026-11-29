"""Text helpers shared by every parser and view: reading files, line numbers, masking comments / strings, literals, project and
layer names of a path, MM schema names, short labels."""
import bisect, os, re


def read_text(path):
    b = open(path, 'rb').read()
    for enc in ('utf-8-sig', 'cp1254'):
        try: return b.decode(enc)
        except UnicodeDecodeError: pass
    return b.decode('latin-1')

class Lines:
    def __init__(self, text): self.nl = [m.start() for m in re.finditer('\n', text)]
    def __call__(self, pos): return bisect.bisect_right(self.nl, pos - 1) + 1

def blank(s): return re.sub(r'[^\n]', ' ', s)

CS_TOK = re.compile(r'//[^\n]*|/\*.*?\*/|(?:\$@|@\$|@)"(?:[^"]|"")*"|\$?"(?:\\.|[^"\\\n])*"|\'(?:\\.|[^\'\\\n]){1,8}\'', re.S)
def mask_cs(text):
    """Blank comments and string contents (keeping offsets/newlines) so braces/parens can be counted."""
    def rep(m):
        s = m.group(0)
        if s[0] in '/': return blank(s)
        if s[0] == "'": return "'" + ' ' * (len(s) - 2) + "'"
        q = s.index('"')
        return s[:q + 1] + blank(s[q + 1:-1]) + '"'
    return CS_TOK.sub(rep, text)

def call_args(masked, orig, i, limit=4000):
    """i = index of '('. Returns list of (start,end) of top-level args and the end index."""
    depth, start, args, n = 0, i + 1, [], min(len(masked), i + limit)
    for j in range(i, n):
        c = masked[j]
        if c in '([{': depth += 1
        elif c in ')]}':
            depth -= 1
            if depth == 0:
                if orig[start:j].strip(): args.append((start, j))
                return args, j
        elif c == ',' and depth == 1:
            args.append((start, j)); start = j + 1
    return args, n

LIT_RE = re.compile(r'^\s*@?"([^"]*)"\s*$')
def lit(orig, span):
    m = LIT_RE.match(orig[span[0]:span[1]]) if span else None
    return m.group(1) if m else None

MM_TOP = ('demo.mm', 'demo.mm.web')       # MM repos keep their projects one folder down (Demo.MM/Demo.MM.Item.Data/..)
def project_of(rel):
    p = rel.split('/')
    if len(p) > 2 and p[0].lower() in MM_TOP: return p[1]
    return p[0] if len(p) > 1 else ''
def proj_path(rel):
    """path inside its project (Views/X/Y.cshtml)."""
    p = rel.split('/')
    return '/'.join(p[2:] if len(p) > 2 and p[0].lower() in MM_TOP else p[1:])
def mm_rel(rel): return rel.split('/', 1)[0].lower() in MM_TOP
# MM: client / tool projects and stale copies that are not part of the web -> API -> DB chain
MM_SKIP = re.compile(r'(?i)(^|/)(?:Demo\.MM\.(?:Wpf|AutoUpdater|Launcher|SerialPort|Yongatek|LoginDevice|SetAccessRight)[^/]*|MigrationBackup|asd|[^/]*Tests?)/|/bin/|\.rar$')
# old DepoPlus schema names (web EF6, some EF Core mappings) are the MM_* schemas of today's database
MM_SCHEMA_ALIAS = {'WAREHOUSE': 'STK_DEPO', 'ITEM': 'STK_KALEM', 'PURCHASE': 'STK_SATINALMA', 'VENDOR': 'STK_TEDARIK', 'DEPOPLUS': 'STK_MAGAZA'}
MM_SCHEMAS = frozenset('STK_DEPO STK_KALEM STK_MAGAZA STK_SATINALMA STK_TEDARIK STK_ERP MIRTH CORE CEKIRDEK_YAZICI CEKIRDEK_PROFIL CEKIRDEK_KULLANICI PM PAK_ADM '
                       'KISISEL KLINIK KLINIK_ADM WAREHOUSE ITEM PURCHASE VENDOR DEPOPLUS'.split())
def mm_name(*parts): return '.'.join([MM_SCHEMA_ALIAS.get(parts[0].upper(), parts[0].upper())] + [p.upper() for p in parts[1:]])

def cs_layer(rel, cls):
    proj = project_of(rel)
    if mm_rel(rel):      # MM: DepoPlus.Web MVC -> Demo.MM.Service.* API (or WCF ServiceImplementations) -> AppService -> Data (EF / Dapper / ADO)
        if '/Controllers/' in rel and cls.endswith('Controller'):
            return 'web' if proj == 'DepoPlus.Web' else 'api' if proj.startswith('Demo.MM.Service.') or proj == 'DepoPlus.Api.Web' else 'cs'
        if proj == 'DepoPlus.Service.ServiceImplementations': return 'api'
        if proj.endswith(('.AppService', '.ApplicationService')) or proj == 'TraceyIntegration' and '/AppService/' in rel: return 'util'
        return 'dal' if proj.endswith('.Data') and proj != 'Demo.MM.Data' or proj in ('TraceyIntegration', 'OBJDB') else 'cs'      # Demo.MM.Data: only PredicateBuilder
    if proj.startswith('ENabizWeb'):     # E-Nabız (ASP.NET Core): controllers -> api, Application -> util, Database (EF repositories) -> dal
        if '/Controllers/' in rel and cls.endswith('Controller'): return 'api'
        return {'ENabizWeb.Application': 'util', 'ENabizWeb.Database': 'dal'}.get(proj, 'cs')
    if '/Controllers/' in rel and cls.endswith('Controller'):
        return 'api' if ('api' in proj.lower() or cls.endswith('APIController')) else 'web'
    if proj == 'AtlasPlus.Layer.Utility': return 'util'
    if proj == 'AtlasPlus.Layer.DAL': return 'dal'
    return 'cs'

def ng_text(s):
    s = re.sub(r'\{\{.*?\}\}|<(?:[^>"\']|"[^"]*"|\'[^\']*\')*>|&nbsp;|&\w+;', ' ', s or '', flags=re.S)
    s = re.sub(r'\s+', ' ', s).strip(' -:|•()"')[:80]
    return s if re.search(r'[A-Za-zÇĞİÖŞÜçğıöşü]{2}', s) else ''

def humanize(n):
    n = os.path.basename(n).replace('.cshtml', '').lstrip('_')
    n = re.sub(r'(?<=[a-z0-9])(?=[A-Z])|_', ' ', n).strip()
    return n[:1].upper() + n[1:]

def cut_txt(s, n): s = re.sub(r'\s+', ' ', s or '').strip(); return s if len(s) <= n else s[:n - 1] + '…'
