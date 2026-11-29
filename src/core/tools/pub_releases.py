"""DevOps releases that took a project live, read from Azure DevOps Server (Release API), for the Publish calendar and the publish days of
Jira > Genel Bakış. The page joins them to the hand-kept list (PUB in shared/jira/jira_pubdata.js); a release written there stays as written.

  python -I codemap.py pub-rel [since=2026-01-01]   ->  shared/jira/data/jira_releases.js
       JIRA_REL  = {app: [[number, day, who, pipeline, HH:MM]]}                   the releases (pipeline: '' for an app's first one)
       JIRA_RELC = {app: {'pipeline#number': {k: [item keys], m: [titles of the commits that name no item], f: {key: {screen file: its holders}}}}}   what each release deployed

A release counts once one of its stages was deployed (succeeded / partly succeeded); a release that was only created does not. Its day is the
day that first deployment was queued, in Turkish time; before 06:00 it is the day before (the same rule as pub-days). Who: the person who
started that deployment. Releases read earlier stay in the file (the API returns the newest ones only).

What a release deployed (user's decision, 13.11.2026: per pipeline, not per project; one MM service going live does not take the other
services' work live): DevOps names the commit each release was built from. The commits that are in it and not in the commit of the same
pipeline's release before it are what it brought; the item keys in their messages and, for a web / front-end repo, the screen files they
changed are written per release. A service built from the shared development branch brings only the commits that touch its own folders.

The DevOps PAT is read from the environment (CODEMAP_GIT_PAT; it needs Release (Read)): the server's morning job has it. Without it, or when
a request fails, nothing is written and the command ends with 1.
"""
import base64, datetime, json, os, re, subprocess, sys, urllib.error, urllib.parse, urllib.request

from core.config import REPOS_ROOT, web_file
from core.tools.jira import mask
from core.tools.pub_days import day6, is_screen, screen_holders

OUT = web_file('jira', 'data', 'jira_releases.js')
BASE = os.environ.get('CODEMAP_DEVOPS_URL') or 'https://ornek.com/DefaultCollection'
# app -> the release pipelines that take it live: (DevOps project, release definition id, label). The first pipeline of an app is the one the
# hand-kept list counts (no label: its numbers are the list's numbers); a further pipeline carries a label, since every pipeline numbers its own releases
PIPES = {'cm': [('Atlas Plus 1.0 TR', 12, '')],                                   # 2.0 Master
         'en': [('ENabizV3', 3, ''), ('ENabizV3', 4, 'Frontend')],                    # E-Nabız Backend Production, E-Nabız Frontend Production
         'ad': [('CMCore2.0Admin', 7, ''), ('CMCore2.0Admin', 6, 'Api')],             # Prod - Cm Admin Frontend Production, Prod Cm Admin Api Publish (the back end)
         # MM: every pipeline whose name starts with this (user's decision, 13.11.2026): the web and each service have a pipeline of their own.
         # A name in place of an id is such a start; the label is then taken from the pipeline's name (label_of)
         'mm': [('Atlas Plus 2.0 Git', 'INV - PROD - ', None)]}
# what a pipeline deploys: app -> label -> (repo, its files are screens, (shared branch, the service's folders there)); None: any other label.
# CM is not here: its days are read from master_2.0 by pub-days. A service built from the shared branch (not from a publish branch of its
# own) carries every service's commits, so only the ones under its own folders count ({0} = the label)
SRC = {'mm': {'DepoPlus': ('DEMO.MM.CP.2.0.WEB', True, None),
              None: ('DEMO.MM.CP.2.0', False, ('development_core', ('Demo.MM/Demo.MM.{0}/**', 'Demo.MM/Demo.MM.{0}.*/**', 'Demo.MM/Demo.MM.Service.{0}/**')))},
       'en': {'': ('ENabizV3', False, None), 'Frontend': ('ENabizFrontend', True, None)},
       'ad': {'': ('CmWebAdminPresentation', True, None), 'Api': ('WebApi', False, None)}}
OK = ('succeeded', 'partiallySucceeded')
TR = datetime.timedelta(hours=3)                                                     # Turkish time: UTC+3 all year


def label_of(name, start):
    """'INV - PROD - Demo.MM.Service.Core - CD' -> 'Core': the part of a pipeline's name that tells it from the app's other pipelines"""
    s = re.sub(r'\s*-\s*CD[\s-]*$', '', name[len(start):]).strip()
    return s.split('.')[-1] or name


def deployed(V):
    """releases as the API returns them (with their stages and artifacts) -> [[number, day, who, commit, branch, HH:MM]] for the ones that were
    deployed; commit / branch: what the release was built from ('' when DevOps does not say); HH:MM: when its first deployment was queued
    (Turkish time; before 06:00 it is the night after the day it counts for)"""
    out = []
    for r in V:
        st = [s for e in r.get('environments') or [] if e.get('status') in OK
              for s in e.get('deploySteps') or [] if s.get('status') in OK and s.get('queuedOn')]
        if not st: continue
        s = min(st, key=lambda s: s['queuedOn'])
        t = datetime.datetime.strptime(s['queuedOn'][:16], '%Y-%m-%dT%H:%M') + TR
        m = re.search(r'(\d+)\s*$', r.get('name') or '')
        who = ((s.get('requestedFor') or {}).get('displayName') or (r.get('createdBy') or {}).get('displayName') or '').strip()
        ref = next((a.get('definitionReference') or {} for a in r.get('artifacts') or [] if ((a.get('definitionReference') or {}).get('sourceVersion') or {}).get('id')), {})
        sha, br = (ref.get('sourceVersion') or {}).get('id') or '', (ref.get('branch') or {}).get('name') or (ref.get('branch') or {}).get('id') or ''
        out.append([m.group(1) if m else str(r.get('id')), day6(t.strftime('%Y-%m-%d %H')), who, sha if re.fullmatch(r'[0-9a-f]{7,40}', sha) else '', br.replace('refs/heads/', ''), t.strftime('%H:%M')])
    return out


def rows(V): return [x[:3] for x in deployed(V)]


def merge(old, new, label):
    """old: {(label, number): row}; the rows just read ([number, day, who] or with the time after them) replace the same release, the others stay"""
    for n, d, w, *t in new: old[(label, n)] = [n, d, w] + ([label] if label or t else []) + t[:1]
    return old


def parse_log(out, repo, holders):
    """git log --format=@@%s%n%b --name-only of a release's own commits -> {k: item keys, m: titles of the commits that name no item (masked
    as Jira text is; the page writes them where a release has no item), f: {key: {screen file: its holders}}} (f only for a repo whose files
    are screens: holders given)"""
    K, F, M = set(), {}, []
    for blk in out.split('@@')[1:]:              # a block: the message (it may hold empty lines), then the changed files, one per line
        ks = sorted({k.upper() for k in re.findall(r'DEMO-\d+', blk, re.I)})
        K.update(ks)
        if not ks:
            s = mask(blk.split('\n', 1)[0].strip())
            if s and s not in M and len(M) < 20: M.append(s)
            continue
        if not holders: continue
        for f in (x.strip() for x in blk.splitlines()):
            if not f or not is_screen(f): continue
            L = holders(f'{repo}/{f}')
            if L:
                for k in ks: F.setdefault(k, {})[L[0]] = L
    return {'k': sorted(K), **({'m': M} if M else {}), **({'f': F} if F else {})}


def git(repo, *a, auth=False):
    """stdout, or None when git failed; auth: with the PAT as a header in git's environment (as server/codemap_server.py: never in a URL or the process list)"""
    env = dict(os.environ); pat = env.pop('CODEMAP_GIT_PAT', None)
    if auth and pat: env.update(GIT_CONFIG_COUNT='1', GIT_CONFIG_KEY_0='http.extraHeader', GIT_CONFIG_VALUE_0='Authorization: Basic ' + base64.b64encode(b':' + pat.encode()).decode())
    r = subprocess.run(['git', '-C', repo, *a], env=env, capture_output=True, text=True, encoding='utf-8', errors='replace')
    return r.stdout if r.returncode == 0 else None


def have(repo, sha): return git(repo, 'cat-file', '-e', sha + '^{commit}') is not None


def fetch(repo, sha, branch):
    """the commit is in this copy; one on a publish branch the copy does not follow is fetched (by the branch's name, else by the commit)"""
    if have(repo, sha): return True
    if branch: git(repo, 'fetch', '--quiet', 'origin', f'+refs/heads/{branch}:refs/remotes/origin/{branch}', auth=True)
    if not have(repo, sha): git(repo, 'fetch', '--quiet', 'origin', sha, auth=True)
    return have(repo, sha)


def contents(app, label, D, holders, old):
    """D: one pipeline's deployed releases; -> {'label#number': content} for each release whose commit and the commit of the release before it
    are known. A release that cannot be worked out now keeps what was written for it before"""
    src = (SRC.get(app) or {})
    if label not in src and None not in src: return {}
    repo, scr, shared = src[label] if label in src else src[None]
    path = os.path.join(REPOS_ROOT, repo)
    if not os.path.isdir(path): return {}
    D = sorted((x for x in D if x[3]), key=lambda x: int(x[0]) if x[0].isdigit() else 0)
    C = {}
    for prev, x in zip(D, D[1:]):
        k = f'{label}#{x[0]}'
        if not (fetch(path, prev[3], prev[4]) and fetch(path, x[3], x[4])):
            if k in old: C[k] = old[k]
            continue
        spec = ['--'] + [':(glob)' + p.format(label) for p in shared[1]] if shared and x[4] == shared[0] else []
        out = git(path, 'log', '--no-merges', '--format=@@%s%n%b', '--name-only', f'{prev[3]}..{x[3]}', *spec)
        if out is None:
            if k in old: C[k] = old[k]
            continue
        C[k] = parse_log(out, repo, holders if scr else None)
    return C


def load():
    """-> (JIRA_REL, JIRA_RELC) as the file has them"""
    try: t = open(OUT, encoding='utf-8').read()
    except OSError: return {}, {}
    def one(name):
        m = re.search(r'^const ' + name + r'=(\{.*\});\s*$', t, re.M)
        try: return json.loads(m.group(1)) if m else {}
        except ValueError: return {}
    return one('JIRA_REL'), one('JIRA_RELC')


def main(argv):
    if hasattr(sys.stdout, 'reconfigure'): sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    since = argv[0] if argv else '2026-01-01'
    pat = os.environ.get('CODEMAP_GIT_PAT')
    if not pat: print('DevOps anahtarı ortamda yok (CODEMAP_GIT_PAT); release listesi okunmadı, dosya değişmedi.'); return 1
    head = {'Authorization': 'Basic ' + base64.b64encode((':' + pat).encode()).decode(), 'Accept': 'application/json'}
    get = lambda prj, what, **q: json.loads(urllib.request.urlopen(urllib.request.Request(
        f'{BASE}/{urllib.parse.quote(prj)}/_apis/release/{what}?' + urllib.parse.urlencode({**q, 'api-version': '5.0'}), headers=head), timeout=90).read()).get('value', [])
    (old, oldc), J, C = load(), {}, {}
    holders = screen_holders()
    for app, pipes in PIPES.items():
        L = {((x[3] if len(x) > 3 else ''), x[0]): x for x in old.get(app, [])}
        C[app] = dict(oldc.get(app) or {})
        try:
            P = []
            for prj, did, label in pipes:
                if not isinstance(did, str): P.append((prj, did, label)); continue
                D = [(prj, d['id'], label_of(d['name'], did)) for d in get(prj, 'definitions') if str(d.get('name', '')).startswith(did)]
                if not D: print(f'DevOps\'ta adı "{did}" ile başlayan pipeline bulunamadı ({prj}); dosya değişmedi.'); return 1
                P += sorted(D, key=lambda x: x[2])
            for prj, did, label in P:
                V = get(prj, 'releases', **{'definitionId': did, 'minCreatedTime': since + 'T00:00:00Z', '$top': 100, '$expand': 'environments,artifacts'})
                D = deployed(V); merge(L, [x[:3] + x[5:6] for x in D], label)
                c = contents(app, label, D, holders, C[app]); C[app].update(c)
                print(f'  {app}{" " + label if label else ""}: {len(V)} release okundu, {len(D)} tanesi çıkılmış' + (f', {len(c)} tanesinin içeriği bulundu' if app in SRC else ''))
        except (urllib.error.URLError, OSError, ValueError, KeyError) as e:
            print(f'DevOps release listesi okunamadı ({app}): {type(e).__name__} {getattr(e, "code", "")}; dosya değişmedi.'); return 1
        J[app] = sorted(L.values(), key=lambda x: (x[1], int(x[0]) if x[0].isdigit() else 0), reverse=True)
        if not C[app]: del C[app]
    for app in old:                                              # an app whose pipelines are no longer listed keeps what was read
        if app not in J: J[app] = old[app]
    dump = lambda o: json.dumps(o, ensure_ascii=False, separators=(',', ':'), sort_keys=True)
    open(OUT, 'w', encoding='utf-8', newline='\n').write(
        '// DevOps releases that were deployed (core/tools/pub_releases.py, since ' + since + '): app -> [[release number, day (Turkish time; before 06:00 counts\n'
        '// for the day before), who started the deployment, pipeline label (\'\' for an app\'s first pipeline), HH:MM of that deployment]], newest first. Generated; not edited by hand.\n'
        'const JIRA_REL=' + json.dumps(J, ensure_ascii=False, separators=(',', ':')) + ';\n'
        '// what each release deployed: app -> \'pipeline label#release number\' -> {k: item keys in the commits it brought (the commits in its build and not\n'
        '// in the build of the same pipeline\'s release before it), m: titles of its commits that name no item, f: {item key: {screen file: the files that hold it}}}. A release missing here: not known.\n'
        'const JIRA_RELC=' + dump(C) + ';\n')
    print(f'{sum(len(v) for v in J.values())} release, {len({x[1] for v in J.values() for x in v})} gün, {sum(len(v) for v in C.values())} release içeriği: {OUT}')
