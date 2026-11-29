"""Settings and paths: the active domain, the repos it reads, where the graph database, data files and web sources live, file kinds.

Every path the tool uses is defined here; other modules never build paths from __file__.

Layout (repo root):
  codemap.py               command line
  core/                    shared code: parsers, graph, queries, views, tools (jira, guides)
  web/                     shared page: shell.html, web/core (style, tree, forms, bridges)
  domains/<domain>/        one business area (medical; finance later):
    settings.py            its repos, its projects (APPS) and per-project repo groups
    <app>/                 one project, nothing of another project inside:
      code/                its Python (parsing, export, data tools)
      web/                 its page code; web/data its generated data files
      data/                its inputs (screens.json presets; CM also forms.json, cond_plain.json)
      screenshots/ guides/ example screenshots and screen guides (guides/source), not in git
    shared/jira/           the release scope tab (all projects' items), attachments/ (not in git)
    CodeMap.html           the built map (not in git): one page for all projects
The domain is CODEMAP_DOMAIN (codemap.py --domain sets it), default medical."""
import importlib, json, os, re, sys


ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))   # repo root: codemap.py, core/, web/, domains/
DOMAIN = os.environ.get('CODEMAP_DOMAIN') or 'medical'
DOMAIN_DIR = os.path.join(ROOT_DIR, 'domains', DOMAIN)
if not os.path.isdir(DOMAIN_DIR): raise SystemExit(f'unknown domain {DOMAIN!r}: no folder {DOMAIN_DIR}')
_D = importlib.import_module(f'domains.{DOMAIN}.settings')
APPS = tuple(_D.APPS)                                       # the domain's projects, each in DOMAIN_DIR/<app>
APP_TITLES = dict(_D.APP_TITLES)
SHARED_DIR = os.path.join(DOMAIN_DIR, 'shared')             # what belongs to no single project (jira)
CORE_WEB_DIR = os.path.join(ROOT_DIR, 'web')                # shared page sources: shell.html, web/core
def app_dir(app, *p): return os.path.join(DOMAIN_DIR, app, *p) if app in APPS else os.path.join(SHARED_DIR, app, *p)
def data_file(app, *p): return app_dir(app, 'data', *p)    # a project's inputs
def web_file(app, *p): return app_dir(app, 'web', *p) if app in APPS else app_dir(app, *p)   # page code (shared/jira has no web/ level)
SHELL_HTML = os.path.join(CORE_WEB_DIR, 'shell.html')
FORMS = data_file('cm', 'forms.json')                       # CM form questions (UAT snapshot, read-only)
COND_PLAIN_FILE = data_file('cm', 'cond_plain.json')        # analyst wording per display condition (CM)
MAP_OUT = os.path.join(DOMAIN_DIR, 'CodeMap.html')          # the built map
ATTACH_DIR = app_dir('jira', 'attachments')                 # read copies of the Jira item PDFs, linked from the map
TESTS_DIR = app_dir('jira', 'tests')                        # Merkez's test runs per item (<KEY>.json, server/codemap_api.py); pdf/ not in git
TESTS_JS = web_file('jira', 'data', 'jira_tests.js')        # those records as page data (written by the API)
def shots_dir(app): return app_dir(app, 'screenshots')      # example screenshots (UAT test patient), linked from the map
def guides_dir(app): return app_dir(app, 'guides')          # screen guides (PDF / Word) and their sources (guides/source)
def page_file(path):
    """a /*@web:PATH*/ include of shell.html: <app>/... -> that project's web/, jira/... -> shared/jira, else the shared web/"""
    app, _, rest = path.partition('/')
    if app in APPS or os.path.isdir(os.path.join(SHARED_DIR, app)): return web_file(app, *rest.split('/'))
    return os.path.join(CORE_WEB_DIR, *path.split('/'))
SCREENS = [data_file(a, 'screens.json') for a in APPS]      # screen presets per project (Doktor, Hemşire, E-Nabız, MM, CM Admin)
def load_screens():
    """every project's presets in one dict, in APPS order; a missing file is skipped, a broken one is reported and skipped alone"""
    out = {}
    for f in SCREENS:
        if not os.path.exists(f): continue
        try:
            with open(f, encoding='utf-8-sig') as fh: d = json.load(fh)
        except (ValueError, OSError) as e:
            print(f'{f} unreadable ({e}); its presets ignored', file=sys.stderr); continue
        if isinstance(d, dict): out.update(d)
    return out
REPOS_ROOT = os.environ.get('CODEMAP_REPOS_ROOT') or (r'C:\Users\ornek\source\repos' if os.name == 'nt' else '/opt/codemap/repos')   # server: CODEMAP_REPOS_ROOT
REPOS = [os.path.join(REPOS_ROOT, r) for r in _D.REPOS]
MM_REPOS = _D.MM_REPOS
AD_REPOS = _D.AD_REPOS
AD_PRE = _D.AD_PRE
DB_PATH = os.environ.get('CODEMAP_DB') or os.path.join(os.environ.get('CODEMAP_DB_DIR') or os.path.join(os.environ.get('LOCALAPPDATA') or os.path.expanduser('~'), 'codemap'), DOMAIN + '.db')
PARSER_VERSION = '28'   # 28: PL/SQL remote tables over db links (TABLE@LINK)
EXT = ' (not in DB repo)'          # procs the DAL calls that are not in KLN_DB (outside the CM schemas)

SKIP_RE = re.compile(r'(?i)(^|/)(packages|DLL|ExternalReferences|bin|obj|node_modules|bower_components|Service References|'
                     r'Connected Services|Migrations|\.claude|\.vs|\.git)/|\.min\.js$|\.designer\.cs$|-vsdoc\.js$|\.debug\.js$|'
                     r'(^|/)[^/]*(UnitTest|\.Test)[^/]*/|(^|/)AtlasPlus\.(WPF|Localization)/|'
                     r'/(plugins?|vendor|libs?|echarts|amcharts|ckeditor|globalize|charts|kendo|i18n|locales?)/|'
                     r'(^|/)(jquery|bootstrap|modernizr|knockout|angular|moment|select2|datatables?|respond|_references)[^/]*\.js$')
CODE_EXT = {'.cs', '.cshtml', '.js'}
DB_EXT = {'.pkb', '.prc', '.fnc', '.trg', '.tbl', '.vw', '.mvw', '.cst'}
MAX_JS = 600_000
