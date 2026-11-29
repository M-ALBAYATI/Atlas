"""CodeMap server jobs: setup, watch (every WatchMinutes), daily (end of the working day), publish.

Runs on the Linux server (systemd timers call it) and, for a try-out, on Windows too. Standard library only.

  python3 -I server/codemap_server.py setup [--no-units]   once, as root: checks, clones, environment, skill, first maps, systemd units
  python3 -I server/codemap_server.py watch                 when a watched branch or the Atlas repo moved: rebuild + publish
  python3 -I server/codemap_server.py jira                  (every JiraMinutes) Jira only: when it changed, only the Jira data file is written and published
  python3 -I server/codemap_server.py daily [--no-claude]   Jira items, Claude's end-of-day jobs (ClaudeTasks), push, rebuild + publish
  python3 -I server/codemap_server.py claude-prompt         prints what Claude would be told tonight (the jobs with work); starts nothing
  python3 -I server/codemap_server.py morning               DevOps releases and the publish / view days, commit, push, rebuild + publish
  python3 -I server/codemap_server.py guide <key> [--app cm]   Claude writes that screen's guide again from the code (rules: server/kilavuz.md)
  python3 -I server/codemap_server.py preprod             which CM log triggers are on in PREPROD, the Geçişler and Genel counts (through Merkez), commit, push, rebuild + publish
  python3 -I server/codemap_server.py units                 (root) write the systemd units again and turn the timers on: after a new timer
  python3 -I server/codemap_server.py publish               copy the built maps to Publish
  python3 -I server/codemap_server.py map-publish           only the Jira data file written again (map --only jr) and published: the API runs it after a test record

Settings: server/settings.json (copy settings.example.json). Secrets never go there: they come from the environment file
(EnvFile, default /etc/codemap/codemap.env, root-only): JIRA_USER, JIRA_TOKEN, CODEMAP_GIT_PAT, ANTHROPIC_API_KEY, MERKEZ_URL, MERKEZ_TOKEN.
"""
import argparse, base64, calendar, contextlib, datetime, glob, hashlib, json, os, re, shutil, signal, socket, subprocess, sys, threading, time

HERE = os.path.dirname(os.path.abspath(__file__))
TOOL = os.path.dirname(HERE)                                     # the server's clone of the Atlas repo
CODEMAP = os.path.join(TOOL, 'codemap.py')
SETTINGS = os.path.join(HERE, 'settings.json')
if not os.path.exists(SETTINGS): raise SystemExit(f'settings.json missing: copy settings.example.json to settings.json and edit it ({HERE})')
S = json.load(open(SETTINGS, encoding='utf-8-sig'))


def load_env_file(p):
    """KEY=VALUE lines (systemd EnvironmentFile format) into os.environ, without overriding what is already set"""
    if not p or not os.access(p, os.R_OK): return     # root-only file: under systemd the unit has already loaded it (EnvironmentFile)
    for line in open(p, encoding='utf-8'):
        line = line.strip()
        if not line or line.startswith('#') or '=' not in line: continue
        k, v = line.split('=', 1)
        os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


load_env_file(S.get('EnvFile', '/etc/codemap/codemap.env'))
ROOT = os.path.realpath(S['Root']) if os.name == 'nt' else S['Root']   # a local try-out on Windows: the long path (Claude's write permission does not match an 8.3 short name)
if S.get('PageApi'): os.environ.setdefault('CODEMAP_PAGE_API', S['PageApi'])      # the page's own API calls (Jira "Testi başlat")
PY = S.get('Python') or sys.executable
DOMAINS = S.get('Domains') or ['medical']
REPOS_ROOT = os.path.join(ROOT, 'repos')
DB_DIR = os.path.join(ROOT, 'db')                                # one graph database per domain: db/<domain>.db
STATE = os.path.join(ROOT, 'state')
LOG_DIR = os.path.join(ROOT, 'log')
os.environ.update(CODEMAP_REPOS_ROOT=REPOS_ROOT, CODEMAP_DB_DIR=DB_DIR, PYTHONIOENCODING='utf-8')
for d in (REPOS_ROOT, DB_DIR, STATE, LOG_DIR): os.makedirs(d, exist_ok=True)
TODAY = datetime.date.today().isoformat()
LOG_FILE = os.path.join(LOG_DIR, TODAY + '.log')
COMMITS_FILE = os.path.join(STATE, f'commits-{TODAY}.txt')       # commits that came in today: repo|hash|author|time|message
PENDING = os.path.join(STATE, 'commits-pending.txt')             # every commit since the last daily review (evenings, weekends included)
SECRETS = ('CODEMAP_GIT_PAT', 'JIRA_TOKEN', 'JIRA_USER', 'MERKEZ_TOKEN', 'MERKEZ_URL', 'CODEMAP_API_KEY', 'BILDIR_SMTP_USER', 'BILDIR_SMTP_PASS')   # never handed to the unattended Claude run
REPORT = os.path.join(STATE, f'report-{TODAY}.md')
LOCK = os.path.join(STATE, 'running.lock')
MAP_FLAG = os.path.join(STATE, 'map-requested')                  # set by server/codemap_api.py when a test record changed
JIRA_SEEN = os.path.join(STATE, 'jira-seen')                     # hash of the Jira data the published page was built with
BATCH = os.path.join(STATE, f'commits-review-{TODAY}.txt')       # the commits handed to Claude today
# the end-of-day jobs Claude can do; settings.json ClaudeTasks picks among them (left out = all). ekran = screens the commits touch,
# kilavuz = guides, zor = difficulty score, tur = item type, risk = patient safety score
TASKS = ('ekran', 'kilavuz', 'zor', 'tur', 'risk')
TODO = (('zor', 'jira-zor', 'todo', 'zor-todo'), ('tur', 'jira-tur', 'todo', 'tur-todo'), ('risk', 'jira-risk', 'todo', 'risk-todo'), ('risk', 'jira-risk', 'scr-todo', 'risk-scr'))
JOB = 'common'


def map_of(domain): return os.path.join(TOOL, 'domains', domain, 'CodeMap.html')


def due_commits(dry=False):
    """The pending commits Claude reviews tonight (dry = the pending file is left as it is). settings.json ClaudeStages (e.g. UAT, PRELIVE, Done) = only the commits of items that have reached one
    of these Jira stages: a commit of an item still before them waits in the pending file until the item gets there; a commit with no item key, or
    whose item is Declined or not in the Jira data, is left out. No ClaudeStages = every pending commit."""
    lines = [l for l in open(PENDING, encoding='utf-8').read().splitlines() if l.strip()]
    want = {s.lower() for s in S.get('ClaudeStages') or []}
    go, wait = lines, []
    if want:
        if TOOL not in sys.path: sys.path.insert(0, TOOL)
        from core.tools.jira_difficulty import items
        st = {x['k']: x['st'].lower() for x in items()}
        go = []
        for l in lines:
            ks = [st[k] for k in re.findall(r'[A-Z][A-Z0-9]+-\d+', l.split('|', 4)[-1]) if k in st]
            if any(s in want for s in ks): go.append(l)
            elif any(s != 'declined' for s in ks): wait.append(l)
        log(f"commits for Claude: {len(go)} (items in {', '.join(sorted(want))}); {len(wait)} wait for their item, {len(lines) - len(go) - len(wait)} left out")
    if dry: return go
    if wait: open(PENDING, 'w', encoding='utf-8').write('\n'.join(wait) + '\n')
    else: os.remove(PENDING)
    return go


def log(m):
    s = f'{datetime.datetime.now():%H:%M:%S} [{JOB}] {m}'
    with open(LOG_FILE, 'a', encoding='utf-8') as f: f.write(s + '\n')
    print(s, flush=True)


def git(*a, cwd=None):
    """git with the DevOps PAT as a header, passed in git's environment (GIT_CONFIG_*, git 2.31+): never in a URL, on disk or in
    the process list; raises on a non-zero exit"""
    env = dict(os.environ)
    pat = env.pop('CODEMAP_GIT_PAT', None)
    if pat: env.update(GIT_CONFIG_COUNT='1', GIT_CONFIG_KEY_0='http.extraHeader',
                       GIT_CONFIG_VALUE_0='Authorization: Basic ' + base64.b64encode(b':' + pat.encode()).decode())
    r = subprocess.run(['git'] + (['-C', cwd] if cwd else []) + list(a), env=env, capture_output=True, text=True, encoding='utf-8', errors='replace')
    if r.returncode != 0: raise RuntimeError(f'git {" ".join(a)} -> {r.returncode}\n{(r.stderr or r.stdout).strip()}')
    return r.stdout.splitlines()


def py(*a):
    p = subprocess.Popen([PY, '-I'] + list(a), stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding='utf-8', errors='replace')
    for line in p.stdout: log('  ' + line.rstrip())
    if p.wait() != 0: raise RuntimeError(f'python {" ".join(a)} -> {p.returncode}')


def codemap(domain, *a): py(CODEMAP, '--domain', domain, *a)


def claude_work(dry=False):
    """What tonight's Claude run has to do: {job: how many commits / items wait}. Only the jobs in ClaudeTasks, and of those only the ones with
    something waiting: a closed or empty job is not in the prompt and costs nothing. The waiting lists are written here (the commits to
    commits-review-<date>.txt, the items to STATE/<job>-todo-<date>.jsonl); Claude reads them, it does not build them.
    dry (claude-prompt) = the pending commits are left as they are."""
    on = [t for t in TASKS if t in (S.get('ClaudeTasks') or TASKS)]
    W, st = {}, ','.join(S.get('ClaudeStages') or [])
    if 'ekran' in on or 'kilavuz' in on:
        due = due_commits(dry) if os.path.exists(PENDING) else []
        if due:
            if not dry:
                with open(BATCH, 'a', encoding='utf-8') as f: f.write('\n'.join(due) + '\n')
            W.update({t: len(due) for t in ('ekran', 'kilavuz') if t in on})
    elif os.path.exists(PENDING) and not dry:      # no job reads commits: they are not kept for a later day (a job turned on later starts from that day)
        os.remove(PENDING); log('commit jobs are off: the pending commits are dropped')
    for t, cmd, sub, name in TODO:
        if t not in on: continue
        f = os.path.join(STATE, f'{name}-{TODAY}.jsonl')
        try:
            py(CODEMAP, cmd, sub, S.get('JiraScope', ''), f, *(['--st', st] if st else []))
            n = sum(1 for l in open(f, encoding='utf-8') if l.strip())
            if n: W[t] = W.get(t, 0) + n
        except (RuntimeError, OSError) as e: log(f'ERROR {cmd} {sub}: {e}')
    return W


def claude_prompt(W):
    """daily-prompt.md for tonight: a block between <!--job[,job]--> and <!--/job[,job]--> stays only when one of its jobs has work"""
    t = open(os.path.join(HERE, 'daily-prompt.md'), encoding='utf-8').read()
    t = re.sub(r'<!--([a-z,]+)-->\n?(.*?)<!--/\1-->\n?', lambda m: m.group(2) if set(m.group(1).split(',')) & set(W) else '', t, flags=re.S)
    st = ', '.join(S.get('ClaudeStages') or [])
    only = f'Yalnız Jira aşaması {st} olan maddelere bakılır. Listeler buna göre süzülmüş gelir; listede olmayan maddeye bakma.' if st else ''
    V = {'ROOT': ROOT, 'TOOL': TOOL, 'REPOS': REPOS_ROOT, 'DATE': TODAY, 'COMMITS': BATCH, 'REPORT': REPORT, 'PY': PY, 'STATE': STATE, 'SCOPE': S.get('JiraScope', ''),
         'ONLY': only, 'N_COMMIT': str(W.get('ekran') or W.get('kilavuz') or 0), 'N_ZOR': str(W.get('zor', 0)), 'N_TUR': str(W.get('tur', 0)), 'N_RISK': str(W.get('risk', 0))}
    for k, v in V.items(): t = t.replace('{{' + k + '}}', v)
    return re.sub(r'\n{3,}', '\n\n', t)


def get_lock(wait=0):
    """one job at a time (watch and daily wait for each other). The lock holds its PID: a lock whose process is gone is free at once;
    one older than 5 hours (longer than any unit's TimeoutStartSec) counts as stuck. wait: seconds to wait for a lock another job holds
    (watch waits out a Jira round, about a minute and a half, instead of losing its turn)"""
    end = time.time() + wait
    while not take_lock():
        if time.time() >= end: return False
        time.sleep(5)
    return True


def take_lock():
    if os.path.exists(LOCK):
        try: pid = int(open(LOCK).read().strip() or 0)
        except (ValueError, OSError): pid = 0
        alive = pid > 0 and alive_pid(pid)
        if alive and time.time() - os.path.getmtime(LOCK) < 5 * 3600: return False
        os.remove(LOCK)
    try:
        fd = os.open(LOCK, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
    except FileExistsError: return False
    os.write(fd, str(os.getpid()).encode()); os.close(fd)
    return True


def alive_pid(pid):
    if os.name != 'posix': return True                 # Windows try-outs: the age rule alone
    try: os.kill(pid, 0); return True
    except ProcessLookupError: return False
    except PermissionError: return True


def release_lock():
    try:
        if open(LOCK).read().strip() == str(os.getpid()): os.remove(LOCK)   # only our own lock
    except FileNotFoundError: pass


def update_repos():
    """read-only copies: when the watched branch moved, its new commits go to the day's file and the copy is reset to it"""
    changed = []
    for r in S['Repos']:
        p = os.path.join(REPOS_ROOT, r['Name'])
        if not os.path.isdir(os.path.join(p, '.git')): log(f"{r['Name']} not cloned, run setup"); continue
        try:
            # the remote ref is named in full: the clone is single-branch, so after Branch changes in settings.json a plain fetch would not create it
            git('fetch', '--quiet', 'origin', f"+refs/heads/{r['Branch']}:refs/remotes/origin/{r['Branch']}", cwd=p)
            for b in r.get('ItemBranches', []):       # branches read only for the items' commits (jira-map): fetched, never checked out
                try: git('fetch', '--quiet', 'origin', f'+refs/heads/{b}:refs/remotes/origin/{b}', cwd=p)
                except RuntimeError as e: log(f"ERROR {r['Name']} ({b}): {e}")
            old, new = git('rev-parse', 'HEAD', cwd=p)[-1], git('rev-parse', f"origin/{r['Branch']}", cwd=p)[-1]
            if old == new: continue
            lines = git('log', '--no-merges', '--format=%h|%an|%ad|%s', '--date=format:%H:%M', f'{old}..{new}', cwd=p)
            for fp in (COMMITS_FILE, PENDING):
                with open(fp, 'a', encoding='utf-8') as f:
                    for l in lines: f.write(f"{r['Name']}|{l}\n")
            git('reset', '--hard', '--quiet', new, cwd=p); git('clean', '-fdq', cwd=p)
            changed.append(r['Name']); log(f"{r['Name']}: {len(lines)} new commits ({r['Branch']})")
        except RuntimeError as e: log(f"ERROR {r['Name']}: {e}")
    return changed


@contextlib.contextmanager
def tree_lock():
    """the Atlas clone's working tree: git pull / commit here and the API's record writes (codemap_api.tree_lock) take turns"""
    with open(os.path.join(STATE, 'tree.lock'), 'a') as f:
        if os.name == 'posix':
            import fcntl; fcntl.flock(f, fcntl.LOCK_EX)
        yield


def update_tool():
    """the Atlas repo itself takes the changes pushed from the developers' machines; returns whether it changed"""
    try:
        old = git('rev-parse', 'HEAD', cwd=TOOL)[-1]
        with tree_lock(): git('pull', '--rebase', '--autostash', '--quiet', 'origin', S.get('ToolBranch', 'main'), cwd=TOOL)
        new = git('rev-parse', 'HEAD', cwd=TOOL)[-1]
        if old != new: log(f'tool repo updated ({old[:7]} -> {new[:7]})'); return True
    except RuntimeError as e:
        log(f'ERROR tool repo pull failed: {e}')
        try: git('rebase', '--abort', cwd=TOOL)
        except RuntimeError: pass
    return False


def push_tool():
    if not S.get('ToolPush'): return
    b = S.get('ToolBranch', 'main')
    try:
        with tree_lock(): git('pull', '--rebase', '--autostash', '--quiet', 'origin', b, cwd=TOOL)
        ahead = int(git('rev-list', '--count', f'origin/{b}..HEAD', cwd=TOOL)[-1])
        if ahead: git('push', '--quiet', 'origin', f'HEAD:{b}', cwd=TOOL); log(f'tool repo pushed ({ahead} commits)')
    except RuntimeError as e:
        log(f'ERROR tool repo push failed: {e}')
        try: git('rebase', '--abort', cwd=TOOL)
        except RuntimeError: pass


def jira_files(d): return [f'domains/{d}/shared/jira/data/{f}' for f in ('jira_items.js', 'jira_times.js', 'jira_auto.js')]


def jira_reset():
    """the Jira data a watch round fetched is not committed (daily commits the day's state): it is dropped before a pull, so the pull
    always meets a clean tree, and fetched again right after"""
    for d in DOMAINS:
        try:
            with tree_lock():
                dirty = [l[3:] for l in git('status', '--porcelain', '--', *jira_files(d), cwd=TOOL) if not l.startswith('??')]
                if dirty: git('checkout', '--', *dirty, cwd=TOOL)
        except RuntimeError as e: log(f'ERROR Jira reset ({d}): {e}')


def jira_fetch():
    """the scope's items from Jira into each domain's data files; None = Jira off, False = the fetch failed"""
    if not os.environ.get('JIRA_TOKEN') or not S.get('JiraScope'): return None
    for d in DOMAINS:
        if not os.path.exists(os.path.join(TOOL, jira_files(d)[0])): continue
        try: codemap(d, 'jira', S['JiraScope'])
        except RuntimeError as e: log(f'ERROR Jira ({d}): {e}'); return False
    return True


def jira_map():
    """each item's map from its commits (codemap.py jira-map): reads only the commits it has not seen; needs the graph, so it runs after a build too"""
    for d in DOMAINS:
        if not os.path.exists(os.path.join(TOOL, jira_files(d)[0])) or not os.path.exists(os.path.join(DB_DIR, d + '.db')): continue
        try: codemap(d, 'jira-map')
        except RuntimeError as e: log(f'ERROR jira-map ({d}): {e}')


def jira_hash():
    h = hashlib.sha256()
    for d in DOMAINS:
        for f in jira_files(d):
            if os.path.exists(os.path.join(TOOL, f)): h.update(open(os.path.join(TOOL, f), 'rb').read())
    return h.hexdigest()


def jira_seen(v=None):
    """the hash of the Jira data the published page was built with: read, or stored after a build"""
    if v is None:
        try: return open(JIRA_SEEN).read().strip()
        except OSError: return ''
    open(JIRA_SEEN, 'w').write(v)


def build_maps():
    for d in DOMAINS: codemap(d, 'build')
    jira_map()                                   # with the new graph: a commit's new method is found
    for d in DOMAINS: codemap(d, 'map')
    guide_web()


def guide_web():
    """the interactive guide page of every project that has guide sources (guide-web: <app>/guides/kilavuz.html and veri/), written again
    from each guide's kilavuz.json. A project without sources is passed over; an error here does not stop the maps"""
    for d in DOMAINS:
        dd = os.path.join(TOOL, 'domains', d)
        for app in sorted(os.listdir(dd)):
            if os.path.isdir(os.path.join(dd, app, 'guides', 'source')):
                try: codemap(d, 'guide-web', '--app', app)
                except RuntimeError as e: log(f'ERROR guide-web ({app}): {e}')


def guide_publish(g, y):
    """the interactive guide of one project (g = <app>/guides) under y = Publish/<domain>/<app>/kilavuz/: the page as index.html, its data
    files and, of each guide that has a kilavuz.json, only the images that file names (nothing else of guides/source is published: the
    folder also holds working screenshots). Files of a guide that is gone are removed"""
    if not os.path.isfile(os.path.join(g, 'kilavuz.html')) or not os.path.isfile(os.path.join(g, 'veri', 'index.js')): return
    want = {'index.html': os.path.join(g, 'kilavuz.html'), os.path.join('veri', 'index.js'): os.path.join(g, 'veri', 'index.js')}
    src = os.path.join(g, 'source')
    for key in sorted(os.listdir(src)) if os.path.isdir(src) else []:
        js, data = os.path.join(src, key, 'kilavuz.json'), os.path.join(g, 'veri', key + '.js')
        if key.startswith('_') or not os.path.isfile(js) or not os.path.isfile(data): continue
        want[os.path.join('veri', key + '.js')] = data
        try: pages = json.load(open(js, encoding='utf-8'))['sayfalar']
        except (OSError, ValueError, KeyError) as e: log(f'guide {key}: kilavuz.json could not be read ({e}), its images are not published'); continue
        for f in {b.get('dosya') for p in pages for b in p['bloklar'] if b.get('t') == 'gorsel'}:
            if f and re.fullmatch(r'[\w.-]+\.(png|jpg)', f) and os.path.isfile(os.path.join(src, key, f)): want[os.path.join('source', key, f)] = os.path.join(src, key, f)
    for rel, s in want.items():
        t = os.path.join(y, rel)
        os.makedirs(os.path.dirname(t), exist_ok=True)
        if rel == 'index.html' or rel.startswith('veri'): put(s, t)
        elif not os.path.exists(t) or os.path.getmtime(t) < os.path.getmtime(s) or os.path.getsize(t) != os.path.getsize(s): shutil.copy2(s, t)
    for dp, _, fn in os.walk(y):
        for f in fn:
            if os.path.relpath(os.path.join(dp, f), y) not in want: os.remove(os.path.join(dp, f))


PUB_EXT = ('.pdf', '.docx', '.jpg', '.svg')


def mirror(src, dst):
    """dst = the published files of src (PUB_EXT, not guides/source): copies new / changed ones, removes the ones gone"""
    want = {}
    for dp, dn, fn in os.walk(src):
        dn[:] = [x for x in dn if x != 'source']
        for f in fn:
            if f.lower().endswith(PUB_EXT): want[os.path.relpath(os.path.join(dp, f), src)] = os.path.join(dp, f)
    for rel, s in want.items():
        t = os.path.join(dst, rel)
        if not os.path.exists(t) or os.path.getmtime(t) < os.path.getmtime(s) or os.path.getsize(t) != os.path.getsize(s):
            os.makedirs(os.path.dirname(t), exist_ok=True); shutil.copy2(s, t)
    if os.path.isdir(dst):
        for dp, _, fn in os.walk(dst):
            for f in fn:
                if os.path.relpath(os.path.join(dp, f), dst) not in want: os.remove(os.path.join(dp, f))


def put(src, dst):
    """dst = src, swapped in whole; nothing is written when it is already the same"""
    try:
        if os.path.getsize(src) == os.path.getsize(dst):
            with open(src, 'rb') as a, open(dst, 'rb') as b:
                if a.read() == b.read(): return
    except OSError: pass
    shutil.copyfile(src, dst + '.new'); os.replace(dst + '.new', dst)


def data_publish(groups=('jr',)):
    """only the data files of these groups are written again (map --only: no build, no graph export, under a second) and published:
    the open pages load them at once (the API's surum event). For the Jira rounds and the test records"""
    for d in DOMAINS:
        if not os.path.exists(map_of(d)): log(f'no map for {d}: the next watch builds it'); continue
        codemap(d, 'map', '--only', ','.join(groups))
    publish()


def publish():
    """each domain's map and the files it links to under Publish/<domain>/, at the same relative paths
    (<project>/screenshots, <project>/guides without source, shared/jira/attachments); the page is swapped in whole"""
    p = S.get('Publish')
    if not p: return
    for d in DOMAINS:
        y = os.path.join(p, d); os.makedirs(y, exist_ok=True)
        if not os.path.exists(map_of(d)): log(f'no map for {d}, not published'); continue
        dd = os.path.join(TOOL, 'domains', d)
        # the page's data files (atlas-<group>.js beside CodeMap.html) go first: the page names each by a hash of its content, so an open
        # page keeps working with the file it has and the new page finds the new ones; files of a group that is gone are removed
        # a file that did not change is not copied again (an open page asks only for the files surum.json names anew)
        side = sorted(f for f in os.listdir(dd) if f.startswith('atlas-') and f.endswith('.js'))
        for f in side: put(os.path.join(dd, f), os.path.join(y, f))
        put(map_of(d), os.path.join(y, 'index.html'))
        for f in os.listdir(y):
            if f.startswith('atlas-') and f.endswith('.js') and f not in side: os.remove(os.path.join(y, f))
        subs = [os.path.join(a, s) for a in sorted(os.listdir(dd)) if os.path.isdir(os.path.join(dd, a)) for s in ('screenshots', 'guides')]
        for sub in subs + [os.path.join('shared', 'jira', 'attachments'), os.path.join('shared', 'jira', 'tests', 'pdf')]:
            if os.path.isdir(os.path.join(dd, sub)): mirror(os.path.join(dd, sub), os.path.join(y, sub))
        for app in sorted(os.listdir(dd)):                       # the interactive guide: <app>/kilavuz/ (beside <app>/guides, which mirror() keeps to PDF / Word)
            if os.path.isdir(os.path.join(dd, app, 'guides')): guide_publish(os.path.join(dd, app, 'guides'), os.path.join(y, app, 'kilavuz'))
        # last: the open pages (the API's surum event) load what it names, and every file it names is there by now
        if os.path.exists(os.path.join(dd, 'surum.json')): put(os.path.join(dd, 'surum.json'), os.path.join(y, 'surum.json'))
    links = ''.join(f'<li><a href="{d}/">{d}</a></li>' for d in DOMAINS)
    open(os.path.join(p, 'index.html'), 'w', encoding='utf-8').write(
        f'<!doctype html><meta charset="utf-8"><title>CodeMap</title><h1>CodeMap</h1><ul>{links}</ul>')
    if os.path.exists(REPORT):
        os.makedirs(os.path.join(p, 'daily'), exist_ok=True); shutil.copy2(REPORT, os.path.join(p, 'daily'))
    log(f'published: {p} ({", ".join(DOMAINS)})')


# ---------- jobs

def watch(_):
    if not get_lock(wait=240): log('another job is running, this round skipped'); return 0
    try:
        jira_reset()
        changed, tool = update_repos(), update_tool()
        # Jira every round: the Jira tab follows Jira within one round. The fetched data stays in the working tree (no commit here)
        ok = jira_fetch() if S.get('JiraWatch', True) else None
        jira_map()
        jira = ok is not False and jira_hash() != jira_seen()   # the Jira data or an item's commits changed; a failed fetch keeps the page
        asked = os.path.exists(MAP_FLAG)
        full = changed or tool or any(not os.path.exists(map_of(d)) for d in DOMAINS)
        if full or asked or jira:
            if asked: os.remove(MAP_FLAG)
            # a pull that changed this script: this process still runs the old publish(), so the publish step runs in a fresh one.
            # Only Jira or a test record changed: only the Jira data file (data_publish)
            try:
                if not full: data_publish()
                else: build_maps(); (py(os.path.abspath(__file__), 'publish') if tool else publish())
            except BaseException:                # failed or stopped: the test records still wait for a rebuild
                if asked: open(MAP_FLAG, 'a').close()
                raise
            jira_seen('' if ok is False else jira_hash())   # '' after a failed fetch: the next good fetch rebuilds the page
            log(f'{"maps rebuilt" if full else "Jira data published"}: {", ".join(changed)}{" + tool" if tool else ""}{" + Jira" if jira else ""}{" + test records" if asked else ""}')
    finally: release_lock()
    return 0


def jira_round(_):
    """every JiraMinutes (codemap-jira.timer; user's decision, 16.11.2026: the page follows Jira within minutes): Jira only. When the items
    or their commits changed, only the Jira data file is written again and published (data_publish, a few seconds; no pull, no build); the
    open pages load it at once. Nothing is committed (daily does). A job that holds the lock (watch, daily) skips the round"""
    if not get_lock(): log('another job is running, this Jira round skipped'); return 0
    try:
        ok = jira_fetch()
        if not ok: return 0
        jira_map()
        if jira_hash() != jira_seen(): data_publish(); jira_seen(jira_hash()); log('Jira data published')
    finally: release_lock()
    return 0


CLAUDE_WHY = ''


def claude_use(out, what):
    """the run's token use from --output-format json (usage, num_turns, total_cost_usd): logged, and summed on the page job (PAGE_JOB.use),
    as input (fresh + cache write + cache read), output, turns, seconds"""
    try: j = json.loads(out.strip().splitlines()[-1])
    except (ValueError, IndexError): return
    u = j.get('usage') or {}
    d = {'girdi': sum(int(u.get(k) or 0) for k in ('input_tokens', 'cache_creation_input_tokens', 'cache_read_input_tokens')),
         'onbellek': int(u.get('cache_read_input_tokens') or 0), 'cikti': int(u.get('output_tokens') or 0), 'tur': int(j.get('num_turns') or 0),
         'sn': round((j.get('duration_ms') or 0) / 1000), 'usd': round(float(j.get('total_cost_usd') or 0), 2)}
    log(f"Claude kullanımı ({what}): girdi {d['girdi']:,} (önbellekten {d['onbellek']:,}), çıktı {d['cikti']:,}, tur {d['tur']}, {d['sn']} sn, ~${d['usd']}")
    s = getattr(PAGE_JOB, 'use', None)
    if s is None: return
    for k, v in d.items(): s[k] = round(s.get(k, 0) + v, 2)
PAGE_JOB = threading.local()                                         # .f: the page job this thread runs (test_queue), for "Durdur";
#                                                                    .claude: the person's own Claude key for it (memory only), .why: its account message
PROCS = {}                                                        # page job -> its running Claude process
TEST_STOP = os.path.join(STATE, 'test-durdur')                    # <KEY>[.dok]: the API's stop asks; test_queue ends the job and removes it
TREE_KW = {'start_new_session': True} if os.name == 'posix' else {'creationflags': subprocess.CREATE_NEW_PROCESS_GROUP}


class Stopped(Exception): pass


def stop_check():
    f = getattr(PAGE_JOB, 'f', None)
    if f and os.path.exists(os.path.join(TEST_STOP, f[:-5])): raise Stopped()


def kill_tree(p):
    """Claude and what it started (the browser tool servers): its process group on Linux, its process tree on Windows"""
    if p.poll() is not None: return
    if os.name == 'nt': subprocess.run(['taskkill', '/PID', str(p.pid), '/T', '/F'], capture_output=True); return
    import signal
    for sig, wait in ((signal.SIGTERM, 10), (signal.SIGKILL, 5)):
        try: os.killpg(p.pid, sig)
        except ProcessLookupError: return
        try: p.wait(wait); return
        except subprocess.TimeoutExpired: pass


def claude_stream(p, prompt, limit, izle, what):
    """a Claude run read event by event (--output-format stream-json, one JSON object per line): each event goes to izle (a page job's live
    progress: atlas_is.Akis.olay). Returns (the result event and every line that is not an event, stderr, whether the limit passed): what
    the log, the token count and the account check read. The other events are not kept: a tool result may hold a page's text or a screenshot"""
    keep, err, late, bad = [], [], [], []

    def feed():
        try: p.stdin.write(prompt); p.stdin.close()
        except (OSError, ValueError): pass

    def stop(): late.append(1); kill_tree(p)

    threading.Thread(target=feed, daemon=True).start()
    te = threading.Thread(target=lambda: err.append(p.stderr.read()), daemon=True); te.start()
    tm = threading.Timer(limit, stop) if limit else None
    if tm: tm.daemon = True; tm.start()
    try:
        for line in p.stdout:
            s = line.strip()
            if not s: continue
            try: ev = json.loads(s)
            except ValueError: keep.append(s[:2000]); continue
            if not isinstance(ev, dict): continue
            if ev.get('type') == 'result': keep.append(s)
            try: izle(ev)
            except Exception as e:                                # the live view never stops the job
                if not bad: bad.append(1); log(f'Claude {what}: canlı akış yazılamadı ({type(e).__name__}: {e})')
        p.wait()
    finally:
        if tm: tm.cancel()
    te.join(5)
    return '\n'.join(keep) + '\n', ''.join(x or '' for x in err), bool(late)


def run_claude(claude, prompt, what, mcp=None, tools=(), turns=None, pre='Claude', limit=None, deny=(), izle=None):
    """one unattended Claude run in the Atlas clone: a new session, told what to do by prompt. Model and effort come from settings.json
    (ClaudeModel: opus / sonnet / haiku or a full model name; ClaudeEffort: low … xhigh, max); left out, the CLI's own default is used.
    What Claude reads is other people's text: it gets no secrets (SECRETS) and only the commands its job needs.
    mcp: an MCP config file for this run only (the guide job's browser); tools: the MCP servers allowed from it;
    pre: the settings prefix of a job with its own model and effort (GuideModel, GuideEffort), falling back to ClaudeModel / ClaudeEffort;
    limit: seconds; past it Claude and its tools are ended and 124 is returned (what it wrote so far stays);
    izle: a page job's live progress (21.11.2026): the run is read event by event (claude_stream) and each event is handed to it"""
    pick = [x for k, f in (('ClaudeModel', '--model'), ('ClaudeEffort', '--effort')) if (v := S.get(pre + k[6:]) or S.get(k)) for x in (f, str(v))]
    if mcp: pick += ['--mcp-config', mcp, '--strict-mcp-config']
    own = getattr(PAGE_JOB, 'claude', None)                         # the person's own Claude account (test_queue: claude_key); never logged
    log(f'Claude started: {what}' + (f" ({' '.join(pick)})" if pick else '') + (' (kişinin Claude hesabı)' if own else ''))
    env = {k: v for k, v in os.environ.items() if k not in SECRETS and not k.startswith('ATLAS_SIFRE')}
    if own:                                                       # only the person's login: the server's own (API key, token) is left out, so a
        for v in ('ANTHROPIC_API_KEY', 'ANTHROPIC_AUTH_TOKEN', 'CLAUDE_CODE_OAUTH_TOKEN'): env.pop(v, None)   # refused key never falls back to it
        env['CLAUDE_CODE_OAUTH_TOKEN'] = own
    if mcp: env['ENABLE_TOOL_SEARCH'] = 'false'                     # the job's few MCP tools are loaded at start: no search turn for them
    stop_check()                                                  # a page job stopped before Claude began
    p = subprocess.Popen([claude, '-p', *(('--output-format', 'stream-json', '--verbose') if izle else ('--output-format', 'json')), '--permission-mode', 'acceptEdits', '--max-turns', str(turns or S.get('ClaudeMaxTurns', 150)), *pick,
                        '--allowedTools', 'Read', 'Edit', 'Write', 'Glob', 'Grep', *tools,
                        'Bash(git show *)', 'Bash(git -C * show *)', 'Bash(git log *)', 'Bash(git -C * log *)', 'Bash(git status*)',
                        'Bash(git diff *)', 'Bash(git add *)', 'Bash(git commit *)', f'Bash({PY} -I codemap.py *)',
                        *(['PowerShell(python -I codemap.py *)', f'PowerShell({PY} -I codemap.py *)', f'PowerShell(& {PY} -I codemap.py *)'] if os.name == 'nt' else []),   # a local try-out on Windows (only the bare "python …" form gets through: atlas_is.py gives the prompt that one)
                        '--disallowedTools', 'Bash(git push*)', 'Bash(git -C * push*)', 'Bash(git reset*)', 'Bash(git -c *)', 'WebFetch', 'WebSearch', *deny,
                        '--add-dir', REPOS_ROOT, STATE], cwd=TOOL, env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                         text=True, encoding='utf-8', errors='replace', **TREE_KW)
    job = getattr(PAGE_JOB, 'f', None)                                 # a page job: "Durdur" ends this process and the tools it started (test_queue)
    if job: PROCS[job] = p
    late = False
    try:
        if izle:
            out, err, late = claude_stream(p, prompt, limit, izle, what)
            if late: log(f'Claude {what}: {limit // 60} dakika sınırı doldu, durduruldu')
        else:
            try: out, err = p.communicate(prompt, timeout=limit)
            except subprocess.TimeoutExpired:
                late = True; log(f'Claude {what}: {limit // 60} dakika sınırı doldu, durduruldu'); kill_tree(p); out, err = p.communicate()
    finally: PROCS.pop(job, None)
    r = subprocess.CompletedProcess(p.args, 124 if late else p.returncode, out or '', err or '')
    with open(LOG_FILE, 'a', encoding='utf-8') as f:
        for line in (r.stdout + r.stderr).splitlines(): f.write('  claude: ' + line + '\n')
    log(f'Claude done (exit {r.returncode})')
    claude_use(r.stdout, what)
    global CLAUDE_WHY                                             # why a run ended at once, for the page: the account, not the job
    out = r.stdout + r.stderr
    auth = re.search(r'Failed to authenticate|authentication_error|Invalid API key|OAuth token|invalid x-api-key|Please run /login', out, re.I)
    lim = re.search(r'usage[ _]limit|rate[ _]limit|limit[ _]reached|(weekly|daily|session) limit|"api_error_status":\s*429', out, re.I)   # 24.11.2026: "weekly limit" was missed
    if own: why = ('Kişinin Claude anahtarı geçersiz ya da süresi dolmuş; "claude setup-token" ile yeni anahtar alınmalı' if auth else
                   sinir_metni(out, True) if lim else '')
    else: why = 'Sunucunun Claude hesabında oturum açık değil; Claude çalışmadı, iş yapılamadı' if auth else sinir_metni(out, False) if lim else ''
    CLAUDE_WHY = PAGE_JOB.why = why
    stop_check()                                                  # stopped while Claude ran: nothing after it is done
    return r.returncode


VT_YASAK = re.compile(r'\b(INSERT|UPDATE|DELETE|MERGE|UPSERT|DROP|ALTER|CREATE|TRUNCATE|RENAME|GRANT|REVOKE|EXEC|EXECUTE|CALL|BEGIN|DECLARE|COMMIT|'
                      r'ROLLBACK|SAVEPOINT|LOCK|NEXTVAL|DBMS_\w+|UTL_\w+|SYS_CONTEXT)\b|@', re.I)


def vt_sql(q):
    """the job Claude's one read-only query, or ValueError: one SELECT / WITH, no second statement, no write / PL/SQL / DB link word
    (string literals and comments are left out of the check). Merkez checks it again and refuses personal data (KVKK)"""
    q = str(q or '').strip().rstrip(';').strip()
    if not q or len(q) > 8000: raise ValueError('sorgu boş ya da çok uzun')
    bare = re.sub(r"'(?:[^']|'')*'", "''", re.sub(r'/\*.*?\*/|--[^\n]*', ' ', q, flags=re.S))
    if not re.match(r'\s*(SELECT|WITH)\b', bare, re.I): raise ValueError('yalnız tek bir SELECT ya da WITH sorgusu çalışır')
    if ';' in bare: raise ValueError('tek sorgu çalışır')
    if (m := VT_YASAK.search(bare)): raise ValueError(f'sorguda izin verilmeyen ifade: {m.group(0)}')
    return q


VT_YAZ_HEDEF = re.compile(r'^\s*(?:INSERT\s+INTO|UPDATE)\s+"?(MM_[A-Z0-9_]+)"?\s*\.\s*"?[A-Z0-9_$#]+"?', re.I)
VT_YAZ_YASAK = re.compile(r'\b(DELETE|MERGE|UPSERT|DROP|ALTER|CREATE|TRUNCATE|RENAME|GRANT|REVOKE|EXEC|EXECUTE|CALL|BEGIN|DECLARE|COMMIT|'
                          r'ROLLBACK|SAVEPOINT|LOCK|DBMS_\w+|UTL_\w+|SYS_CONTEXT)\b|@', re.I)


def vt_yaz_sql(q):
    """the MM job Claude's one test-data write, or ValueError: one INSERT INTO or UPDATE … WHERE on an MM_ schema's table (MM test data on
    UAT; user's decision, 16.11.2026), no second statement, DELETE, DDL, PL/SQL or DB link. Merkez checks it again (db_yaz: UAT only)"""
    q = str(q or '').strip().rstrip(';').strip()
    if not q or len(q) > 8000: raise ValueError('ifade boş ya da çok uzun')
    bare = re.sub(r"'(?:[^']|'')*'", "''", re.sub(r'/\*.*?\*/|--[^\n]*', ' ', q, flags=re.S))
    if not VT_YAZ_HEDEF.match(bare): raise ValueError('yalnız MM şemalarındaki (MM_…) bir tabloya tek INSERT INTO ya da UPDATE yazılır (şema adıyla)')
    if ';' in bare: raise ValueError('tek ifade çalışır')
    if re.match(r'\s*UPDATE\b', bare, re.I) and not re.search(r'\bWHERE\b', bare, re.I): raise ValueError("UPDATE WHERE'siz yazılmaz")
    if (m := VT_YAZ_YASAK.search(bare)): raise ValueError(f'ifadede izin verilmeyen söz: {m.group(0)}')
    return q


class MerkezAraci:
    """the job Claude's read-only UAT database (server/merkez_mcp.py; user's decision, 15.11.2026). This process holds Merkez's address and key
    (MERKEZ_URL / MERKEZ_TOKEN, else the local Claude Code "merkez" server: core/tools/merkez.py); Claude never sees them (SECRETS). It opens a small
    HTTP broker on 127.0.0.1 only, guarded by a token made for this job and dropped with it (close). Four Merkez tools, the environment fixed to
    UAT: db_ara, db_tablo, db_kaynak, db_sorgu (vt_sql; at most 200 rows; Merkez's KVKK check refuses personal data). No write, DDL or other
    environment. Every call is logged. opened() gives None when Merkez cannot be reached: the job then runs without the database tools"""

    @classmethod
    def opened(cls, what, yaz=None):
        try: return cls(what, yaz)
        except BaseException as e:                                 # SystemExit from Merkez(): no address on this machine
            log(f'veritabanı aracısı açılmadı ({what}): {str(e)[:200]}'); return None

    def __init__(self, what, yaz=None):
        import hmac, secrets
        self.yaz, self.yazilan = yaz, 0                          # yaz: the MM job's run folder (test data writes on; veri.sql / veri-geri.sql there)
        self.kayit = None                                        # a test with video: the folder its proving queries are kept in (vt.jsonl; atlas_is sets it)
        from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
        if TOOL not in sys.path: sys.path.insert(0, TOOL)
        from core.tools.merkez import Merkez
        self.Merkez, self.what, self.lock, self.jeton = Merkez, what, threading.Lock(), secrets.token_urlsafe(32)
        self.k, me = Merkez('uat'), self

        class H(BaseHTTPRequestHandler):
            def log_message(self, *a): pass

            def yaz(self, code, d):
                b = json.dumps(d, ensure_ascii=False).encode('utf-8')
                self.send_response(code); self.send_header('Content-Type', 'application/json; charset=utf-8')
                self.send_header('Content-Length', str(len(b))); self.end_headers(); self.wfile.write(b)

            def do_POST(self):
                if not hmac.compare_digest(self.headers.get('Authorization', ''), 'Bearer ' + me.jeton): return self.yaz(403, {'hata': 'yetkisiz'})
                n = int(self.headers.get('Content-Length') or 0)
                if n > 100_000: return self.yaz(413, {'hata': 'istek büyük'})
                try: a = json.loads(self.rfile.read(n) or b'{}')
                except ValueError: return self.yaz(400, {'hata': 'istek JSON değil'})
                try: self.yaz(200, {'metin': me.cagir(self.path.strip('/'), a if isinstance(a, dict) else {})})
                except Exception as e: self.yaz(200, {'hata': str(e)[:1500]})

        self.srv = ThreadingHTTPServer(('127.0.0.1', 0), H)
        self.port = self.srv.server_address[1]
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()
        log(f'veritabanı aracısı açık ({what}, UAT, 127.0.0.1:{self.port})')

    def cagir(self, ad, a):
        def s(n): return str(a.get(n) or '').strip()[:128]
        if ad == 'nesne_ara': t, x = 'db_ara', {'ara': s('ara')}
        elif ad == 'tablo_yapisi': t, x = 'db_tablo', {'tablo': s('tablo')}
        elif ad == 'kaynak':
            t, x = 'db_kaynak', {'nesne': s('nesne')}
            if s('tur'): x['tur'] = s('tur').upper()
            for n in ('satir_bas', 'satir_son'):
                if type(a.get(n)) is int and a[n] >= 1: x[n] = a[n]
        elif ad == 'sorgu':
            lim = a.get('limit') if type(a.get('limit')) is int else 100
            t, x = 'db_sorgu', {'sql': vt_sql(a.get('sql')), 'limit': min(max(lim, 1), 200)}
        elif ad == 'veri_yaz' and self.yaz:
            return self.veri_yaz(a)
        else: raise ValueError('araç yok')
        if not next(iter(x.values())): raise ValueError('ad boş')
        if ad != 'sorgu' and s('sema'): x['sema'] = s('sema').upper()
        log(f"vt {self.what} {ad}: {re.sub(r'\s+', ' ', json.dumps(x, ensure_ascii=False))[:200]}")
        with self.lock:
            try: txt = self.k.call(t, x)
            except OSError: self.k = self.Merkez('uat'); txt = self.k.call(t, x)      # Merkez's session ended in a long job: once more
        ne = re.sub(r'\s+', ' ', str(a.get('dogrulama') or '')).strip()[:120] if ad == 'sorgu' else ''
        if ne and self.kayit:                                    # the query that proves a save (28.11.2026): shown under the test's video with its answer
            try:
                os.makedirs(self.kayit, exist_ok=True)
                with open(os.path.join(self.kayit, 'vt.jsonl'), 'a', encoding='utf-8') as h:
                    h.write(json.dumps({'t': int(time.time() * 1000), 'ne': ne, 'sql': x['sql'][:1500], 'metin': txt[:6000]}, ensure_ascii=False) + '\n')
            except OSError: pass
        return txt if len(txt) <= 80000 else txt[:80000] + '\n… (yanıt 80 bin karakterde kesildi: satir_bas / satir_son ile bölüm iste)'

    def veri_yaz(self, a):
        """MM test data (user's decision, 16.11.2026): one checked INSERT / UPDATE through Merkez's db_yaz on UAT, at most VeriYazMax per job.
        The statement and Claude's undo SQL go to the run folder (veri.sql, veri-geri.sql) before it runs: what was tried stays on record"""
        q = vt_yaz_sql(a.get('sql'))
        geri = str(a.get('geri') or '').strip()
        amac = re.sub(r'\s+', ' ', str(a.get('amac') or '')).strip()[:200]
        if not amac: raise ValueError('amac yazılmalı')                # geri is optional (22.11.2026: nothing has to be undone)
        if self.yazilan >= int(S.get('VeriYazMax', 30)): raise ValueError('bu işin yazma sınırı doldu')
        self.yazilan += 1
        zaman = tr_now('%H:%M:%S')
        with open(os.path.join(self.yaz, 'veri.sql'), 'a', encoding='utf-8') as f: f.write(f'-- {zaman} {amac}\n{q};\n\n')
        if geri:
            with open(os.path.join(self.yaz, 'veri-geri.sql'), 'a', encoding='utf-8') as f: f.write(f'-- {zaman} {amac}\n{geri.rstrip(";")};\n\n')
        log(f"vt {self.what} veri_yaz: {re.sub(r'\s+', ' ', q)[:200]}")
        with self.lock:
            x = {'sql': q, 'ortam': 'uat', 'amac': f'Atlas MM test verisi ({self.what}): {amac}'[:300]}
            try: txt = self.k.call('db_yaz', x)
            except OSError: self.k = self.Merkez('uat'); txt = self.k.call('db_yaz', x)
        with open(os.path.join(self.yaz, 'veri.sql'), 'a', encoding='utf-8') as f: f.write(f'-- sonuç: {re.sub(r"\s+", " ", txt)[:300]}\n\n')
        return txt

    def mcp(self):
        """the job's MCP config entry: the token goes in the server's environment, not on its command line"""
        return {'veritabani': {'command': PY, 'args': ['-I', os.path.join(HERE, 'merkez_mcp.py'), '--port', str(self.port)],
                               'env': {'ATLAS_VT_JETON': self.jeton, **({'ATLAS_VT_YAZ': '1'} if self.yaz else {})}}}

    def close(self):
        self.srv.shutdown(); self.srv.server_close(); self.jeton = None
        log(f'veritabanı aracısı kapandı ({self.what})')


GORSEL = os.path.join(STATE, 'gorsel')                           # the browser container's output folder (mounted as /cikti)


def tr_now(fmt='%Y-%m-%d %H:%M', t=None):
    """a time in Turkey's time (UTC+3 all year) whatever the machine's zone is (the server runs in UTC): every time written to the test
    and documentation records and job states is Turkey's time"""
    return time.strftime(fmt, time.gmtime((time.time() if t is None else t) + 3 * 3600))


def tr_ts(s, fmt='%Y-%m-%d %H:%M'):
    """the moment (epoch seconds) of a time tr_now wrote"""
    return calendar.timegm(time.strptime(s, fmt)) - 3 * 3600


def port_open(port):
    """something answers HTTP on the port. A bare connect is not enough: Docker's published port takes the connection before the service
    in the container listens and then resets it (the first server test failed so, 15.11.2026)"""
    try:
        with socket.create_connection(('127.0.0.1', int(port)), timeout=3) as c:
            c.settimeout(5); c.sendall(b'GET / HTTP/1.0\r\nHost: 127.0.0.1\r\n\r\n')
            return c.recv(4).startswith(b'HTTP')
    except (OSError, TypeError, ValueError): return False


# ---------- the browser: one container per role, started by the job that needs it (user's decision, 16.11.2026: "direk o kullanıcı giriş
# yapsın, işi bittiğinde kapatsın"). atlas-tarayici@<rol>.service signs that one role in and opens its Playwright MCP; atlas-tarayici@pdf
# runs the PDF service. A job starts what it needs (BrowserUse) and the last job using a container stops it. Jobs side by side share a
# role's container (one sign-in, each job its own Playwright context: --isolated). On a local try-out the same launcher runs with node.

BROWSER_PORTS = {'pdf': 8930, 'doktor': 8931, 'hemsire': 8932, 'eczane': 8933, 'depo': 8934, 'admin': 8935, 'yetkili': 8936}   # host port of each container
BROWSER_PORTS.update(S.get('BrowserPorts') or {})
BROWSER_USE = os.path.join(STATE, 'tarayici-kullanim')          # <part>/<pid>-<thread>: the jobs using that container now
_BLOCK = threading.Lock()


def browser_parts(): return [x for x in BROWSER_PORTS if re.fullmatch(r'[a-z0-9_]{1,30}', x)]


def _local(): return bool(S.get('TarayiciYerel'))


def browser_since(x):
    """when part x's container last started (epoch seconds; None when not known, as on a local try-out): an older state file is the
    previous container's and says nothing of this one"""
    if os.name == 'nt' or _local(): return None
    try:
        v = subprocess.run(['systemctl', 'show', f'atlas-tarayici@{x}.service', '-p', 'ExecMainStartTimestamp', '--value', '--timestamp=unix'],
                           capture_output=True, text=True, timeout=10).stdout.strip().lstrip('@')
        return int(v) if v.isdigit() and int(v) > 0 else None
    except (OSError, subprocess.SubprocessError, ValueError): return None


def browser_state(parts=None, wait=0):
    """the state the containers of these parts wrote (server/tarayici/baslat.mjs: the addresses, the test patient, each role's sign-in and
    port), merged: {core, cm, hasta, pdf, roller}. pdf is set only once the PDF service answers; with wait, up to that many seconds for it.
    Only a container's own file counts (not one left by its previous start). The files hold no secret; the passwords stay in the container"""
    parts = parts or browser_parts()
    end = time.time() + wait
    while True:
        B = {'roller': {}}
        for x in parts:
            f = os.path.join(GORSEL, f'durum-{x}.json')
            try:
                since = browser_since(x)
                if since is not None and os.path.getmtime(f) < since - 2: continue
                d = json.load(open(f, encoding='utf-8'))
            except (OSError, ValueError): continue
            for k in ('core', 'cm', 'hasta'):
                if d.get(k) and not B.get(k): B[k] = d[k]
            B['roller'].update(d.get('roller') or {})
            if d.get('pdf') and port_open(d['pdf']): B['pdf'] = d['pdf']
        if not wait or 'pdf' not in parts or B.get('pdf') or time.time() > end: return B if (B['roller'] or B.get('pdf') or B.get('core')) else {}
        time.sleep(3)


def _pid_alive(pid):
    try:
        if os.name == 'nt':
            return str(pid) in subprocess.run(['tasklist', '/FI', f'PID eq {pid}', '/NH'], capture_output=True, text=True).stdout
        os.kill(pid, 0); return True
    except (OSError, ValueError): return False


@contextlib.contextmanager
def _browser_lock():
    """one job at a time decides to start or stop a container (the test runner's threads and a guide job are separate processes)"""
    with _BLOCK:
        os.makedirs(BROWSER_USE, exist_ok=True)
        if os.name == 'nt': yield; return
        import fcntl
        with open(os.path.join(BROWSER_USE, '.kilit'), 'w') as f:
            fcntl.flock(f, fcntl.LOCK_EX)
            try: yield
            finally: fcntl.flock(f, fcntl.LOCK_UN)


def _users(x):
    """the jobs using part x now; entries of a process that is gone are dropped"""
    d = os.path.join(BROWSER_USE, x)
    out = []
    for n in (os.listdir(d) if os.path.isdir(d) else []):
        try: alive = _pid_alive(int(n.split('-')[0]))
        except ValueError: alive = False
        if alive: out.append(n)
        else:
            try: os.remove(os.path.join(d, n))
            except OSError: pass
    return out


def _browser_up(x):
    if _local():
        try: return _pid_alive(int(open(os.path.join(STATE, f'tarayici-{x}.pid')).read().strip()))
        except (OSError, ValueError): return False
    return subprocess.run(['systemctl', 'is-active', '--quiet', f'atlas-tarayici@{x}.service']).returncode == 0


def _browser_start(x):
    try: os.remove(os.path.join(GORSEL, f'durum-{x}.json'))           # the last start's file: never read as this one's
    except OSError: pass
    if _local(): return _local_start(x)
    r = subprocess.run(['systemctl', 'start', '--no-block', '--no-ask-password', f'atlas-tarayici@{x}.service'], capture_output=True, text=True)
    if r.returncode: raise RuntimeError(f'{x} tarayıcısı başlatılamadı: ' + (r.stderr.strip().splitlines() or ['?'])[-1][:200])
    log(f'tarayıcı açılıyor: {x}')


def _browser_stop(x):
    if _local():
        try:
            pid = int(open(os.path.join(STATE, f'tarayici-{x}.pid')).read().strip())
            if os.name == 'nt': subprocess.run(['taskkill', '/PID', str(pid), '/T', '/F'], capture_output=True)
            else: os.kill(pid, 15)
            os.remove(os.path.join(STATE, f'tarayici-{x}.pid'))
        except (OSError, ValueError): pass
    else: subprocess.run(['systemctl', 'stop', '--no-block', '--no-ask-password', f'atlas-tarayici@{x}.service'], capture_output=True)
    log(f'tarayıcı kapatıldı: {x}')


class BrowserUse:
    """the containers one job uses: add() starts those not up yet, close() lets them go and stops each one no other job uses"""
    def __init__(self, what):
        self.what, self.parts, self.tag = what, [], f'{os.getpid()}-{threading.get_ident()}'

    def add(self, parts):
        new = [x for x in parts if x not in self.parts]
        for x in new:
            if x not in BROWSER_PORTS: raise RuntimeError(f'{x} rolünün tarayıcı portu tanımlı değil (settings.json BrowserPorts)')
        with _browser_lock():
            for x in new:
                os.makedirs(os.path.join(BROWSER_USE, x), exist_ok=True)
                open(os.path.join(BROWSER_USE, x, self.tag), 'w').close()
                self.parts.append(x)
                if not _browser_up(x): _browser_start(x)
        return self

    def close(self):
        with _browser_lock():
            for x in self.parts:
                try: os.remove(os.path.join(BROWSER_USE, x, self.tag))
                except OSError: pass
                if not _users(x) and _browser_up(x): _browser_stop(x)
        self.parts = []


def browser_gc():
    """containers no job uses (a job that was killed): stopped. Run when the test runner ends"""
    with _browser_lock():
        for x in browser_parts():
            if not _users(x) and _browser_up(x): _browser_stop(x)


def browser_run(a):
    """atlas-tarayici@<part>.service's ExecStart (root): the container of one role, or of the PDF service, with only its own port open.
    The test users' passwords are in the env file, read by docker itself; this process does not read it"""
    x = a.part
    if x.startswith('tara_'): return tara_run(x[5:])
    if x not in BROWSER_PORTS or not re.fullmatch(r'[a-z0-9_]{1,30}', x): log(f'unknown browser part: {x}'); return 2
    port, st = BROWSER_PORTS[x], os.stat(GORSEL)                    # the job's user owns the output folder (install_units)
    pdf = x == 'pdf'
    os.execv('/usr/bin/docker', ['docker', 'run', '--rm', '--name', f'atlas-tarayici-{x}', '--user', f'{st.st_uid}:{st.st_gid}', '-e', 'HOME=/tmp',
                                 '--env-file', S.get('BrowserEnv', '/etc/codemap/tarayici.env'),
                                 '-e', f"ATLAS_ROLLER={'' if pdf else x}", '-e', f'ATLAS_PORT={port}', '-e', f"ATLAS_PDF_PORT={port if pdf else 0}",
                                 '-e', f'ATLAS_DURUM=durum-{x}.json', '--read-only', '--tmpfs', f'/tmp:uid={st.st_uid},gid={st.st_gid},size=1g',
                                 '--cap-drop', 'ALL', '--security-opt', 'no-new-privileges', '--shm-size', '1g', '-p', f'127.0.0.1:{port}:{port}',
                                 '-v', f'{GORSEL}:/cikti', '-v', f'{TOOL}/domains:{TOOL}/domains:ro', S.get('BrowserImage', 'atlas-tarayici:1')])


TARA_JOB = os.path.join(GORSEL, 'tara-is.json')                  # the crawl the guide job asks for: {ekran, klasor, sn}


def tara_run(role):
    """atlas-tarayici@tara_<rol>.service's ExecStart (root): the guide crawl of one sign-in. The image's own /atlas/tara.mjs opens the screen
    with that role's test user, reads only (writes and other hosts are cut) and leaves tara.json and the clean images in its folder under
    GORSEL; no Claude, no open port. What to crawl comes from TARA_JOB, written by the guide job (the job's user) and checked here; the
    script is the image's, not the repo's, so nothing the job's user can change runs beside the passwords"""
    try: j = json.load(open(TARA_JOB, encoding='utf-8'))
    except (OSError, ValueError): log('no crawl job (tara-is.json)'); return 2
    scr, sub = str(j.get('ekran') or ''), str(j.get('klasor') or '')
    try: sn = min(max(int(j.get('sn') or 900), 120), 3000)
    except (TypeError, ValueError): sn = 900
    if role not in BROWSER_PORTS or role == 'pdf' or not re.fullmatch(r'[a-z0-9_]{1,30}', scr) \
            or not re.fullmatch(r'tara/[a-z0-9_]{1,80}/' + re.escape(role), sub): log(f'crawl job refused: {role} {scr!r} {sub!r}'); return 2
    st = os.stat(GORSEL)
    os.execv('/usr/bin/docker', ['docker', 'run', '--rm', '--name', f'atlas-tarayici-tara_{role}', '--user', f'{st.st_uid}:{st.st_gid}', '-e', 'HOME=/tmp',
                                 '--env-file', S.get('BrowserEnv', '/etc/codemap/tarayici.env'), '-e', f'ATLAS_TARA={sub}',
                                 '--read-only', '--tmpfs', f'/tmp:uid={st.st_uid},gid={st.st_gid},size=1g',
                                 '--cap-drop', 'ALL', '--security-opt', 'no-new-privileges', '--shm-size', '1g', '-v', f'{GORSEL}:/cikti',
                                 '--entrypoint', 'node', S.get('BrowserImage', 'atlas-tarayici:1'), '/atlas/tara.mjs',
                                 f'--ekran={scr}', f'--rol={role.upper()}', f'--sn={sn}'])


def guide_crawl(app, key, scr, roles, src, sn):
    """the crawl of each role, one after the other (tara_run in its own container), into <src>/tara/<rol>/. A role whose crawl leaves no
    tara.json stops the job: the guide is not written from half a crawl"""
    for r in roles:
        sub = f'tara/{app}_{key}/{r}'; out = os.path.join(GORSEL, *sub.split('/')); unit = f'atlas-tarayici@tara_{r}.service'
        shutil.rmtree(out, ignore_errors=True); os.makedirs(out)
        if os.path.isfile(os.path.join(src, 'ornek.json')): shutil.copyfile(os.path.join(src, 'ornek.json'), os.path.join(out, 'ornek.json'))
        json.dump({'ekran': scr, 'klasor': sub, 'sn': sn}, open(TARA_JOB, 'w', encoding='utf-8'))
        st = subprocess.run(['systemctl', 'start', '--no-block', '--no-ask-password', unit], capture_output=True, text=True)
        if st.returncode: log(f'ERROR crawl {r}: the container could not be started ({(st.stderr or st.stdout).strip()[:200]})'); return False
        log(f'crawl started: {key} ({scr}, {r}; up to {sn} s)')
        end, state = time.time() + sn + 400, lambda: subprocess.run(['systemctl', 'is-active', unit], capture_output=True, text=True).stdout.strip()
        time.sleep(8)
        while time.time() < end and state() in ('active', 'activating'): time.sleep(10)
        if state() in ('active', 'activating'):
            subprocess.run(['systemctl', 'stop', '--no-ask-password', unit], capture_output=True); log(f'ERROR crawl {r}: not finished in time, stopped'); return False
        try: d = json.load(open(os.path.join(out, 'tara.json'), encoding='utf-8'))
        except (OSError, ValueError): log(f'ERROR crawl {r}: no tara.json (see journalctl -u {unit})'); return False
        for line in (d.get('gunluk') or [])[-400:]: log('  ' + str(line)[:200])
        dst = os.path.join(src, 'tara', r)
        shutil.rmtree(dst, ignore_errors=True); shutil.copytree(out, dst, ignore=shutil.ignore_patterns('ornek.json'))
        log(f'crawl done: {r}, {len(d.get("ekranlar") or [])} screens')
    return True


def guide_keep(bak, src):
    """a crawl guide job that did not reach its end (a stage was cut, the texts did not convert, the check held it back) leaves the published guide
    as it was: the half-made kilavuz.json is set aside as kilavuz.yeni.json and the one kept at the start comes back, so the next watch round
    does not publish it. Nothing is lost: the next stage makes kilavuz.json again from the crawl and metin.json"""
    js, old = os.path.join(src, 'kilavuz.json'), os.path.join(bak, 'kilavuz.json')
    if os.path.isfile(js): os.replace(js, os.path.join(src, 'kilavuz.yeni.json'))
    if os.path.isfile(old): shutil.copyfile(old, js); log('guide not finished: the earlier kilavuz.json is back, the new one is kilavuz.yeni.json')
    else: log('guide not finished: no kilavuz.json is left to publish (the new one is kilavuz.yeni.json)')


def guide_tara(a, src, meta, only):
    """a guide written from a crawl (meta.json: "tara": {"ekran": the crawler's screen, "roller": [...], "sn": seconds}; rules in server/kilavuz.md).
    Three stages, each done once a day unless asked for by name (<key>.tarama.yazim.denetim):
      tarama   no Claude: the crawler takes the clean images and the element list of every sign-in (guide_crawl)
      yazim    Claude, no browser: reads the code and writes metin.json (what each element does, who sees it, under which condition)
      denetim  Claude, no browser: opens every image the guide names and checks it (another person's data, an empty window, a wrong text)
    After each stage core/tools/guide_tara.py turns crawl + texts into kilavuz.json; at the end the interactive page is built and published.
    Claude never gets a browser or a secret here; the test data a screen needs is not written by it (it lists what is missing)"""
    T = meta['tara'] if isinstance(meta.get('tara'), dict) else {}
    scr, roles = str(T.get('ekran') or ''), [r for r in (T.get('roller') or S.get('GuideRoles') or ['doktor', 'hemsire']) if r in BROWSER_PORTS and r != 'pdf']
    if not re.fullmatch(r'[a-z0-9_]{1,30}', scr) or not roles: log(f'guide {a.key}: meta.json "tara" needs "ekran" and a known role'); return 1
    t = open(os.path.join(HERE, 'guide-tara-prompt.md'), encoding='utf-8').read()
    head, stages = t.split('<!--asama:', 1)[0], dict(re.findall(r'<!--asama:(\w+)-->(.*?)<!--/asama-->', t, re.S))
    order = [s for s in ('tarama', 'yazim', 'denetim') if not only or s in only]
    claude = shutil.which('claude')
    if not claude and any(s != 'tarama' for s in order): log('ERROR claude command not found'); return 1
    for i in range(31):
        if get_lock(): break
        if i == 30: log('no lock in 30 minutes, exiting'); return 1
        time.sleep(60)
    bak, ok = '', False
    try:
        update_tool()
        bak = os.path.join(STATE, 'guides-backup', f'{a.app}-{a.key}-{TODAY}-{time.strftime("%H%M%S")}')
        shutil.copytree(src, bak, ignore=shutil.ignore_patterns('*.jpg', '*.png', 'tara')); log(f'guide source kept: {bak}')
        base = os.path.join(STATE, f'kilavuz-{a.app}-{a.key}-{TODAY}')
        fill = {'TOOL': TOOL, 'REPOS': REPOS_ROOT, 'PY': PY, 'APP': a.app, 'KEY': a.key, 'SRC': src, 'REPORT': base + '.md', 'NOT': base + '.not.md',
                'ROLLER': ', '.join(roles), 'EKRAN': scr}
        for k, v in fill.items(): head = head.replace('{{' + k + '}}', v); stages = {s: b.replace('{{' + k + '}}', v) for s, b in stages.items()}
        done = lambda s: f'{base}.{s}.ok'
        if only or all(os.path.exists(done(s)) for s in order):     # asked for by name, or the whole job again on the same day
            for s in order:
                if os.path.exists(done(s)): os.remove(done(s))
        ask = os.path.join(STATE, f'kilavuz-{a.app}-{a.key}.istek.md')   # what this run is asked for, written by hand; it goes to every Claude stage
        if os.path.isfile(ask):
            head += '\n## Bu koşunun özel isteği\n\nAşağıdaki istek bu koşuya özeldir ve aşamanın genel adımlarıyla çelişirse istek geçerlidir.\n\n' + open(ask, encoding='utf-8').read().strip() + '\n\n'
            log(f'run request: {ask}')
        stop = os.path.join(src, 'tara', 'yayinlama.txt')           # written by the denetim stage when an image must not go out
        for s in order:
            if os.path.exists(done(s)): log(f'guide stage {s}: done today, skipped'); continue
            if s == 'tarama':
                if not guide_crawl(a.app, a.key, scr, roles, src, int(T.get('sn') or 900)): return 1
                if os.path.exists(stop): os.remove(stop)            # new images: the last check's verdict no longer stands
            else:
                if not os.path.isdir(os.path.join(src, 'tara')): log(f'guide stage {s}: no crawl yet (run the tarama stage first)'); return 1
                rc = run_claude(claude, head + stages[s], f'kilavuz {a.app}/{a.key}: {s}', turns=S.get('GuideMaxTurns', 300), pre='Guide',
                                deny=('Agent', 'Task'))           # one session, in order: sub-agents each read the code again and the account limit went in 13 minutes
                if rc: log(f'ERROR guide stage {s} was cut (Claude exit {rc}; the reason is in the claude: lines above, e.g. the account limit): nothing is published; start the job again to go on'); return 1
            try: codemap(DOMAINS[0], 'guide-tara', '--app', a.app, a.key, '--liste')
            except RuntimeError as e: log(f'ERROR guide-tara after {s} ({a.key}): {e}; metin.json is not usable as it is, nothing is published'); return 1
            open(done(s), 'w').close()
        if os.path.isfile(ask): os.replace(ask, f'{base}.istek.md')
        if os.path.exists(stop): log(f'NOT published: the check stage held the guide back ({open(stop, encoding="utf-8").read().strip()[:300]})'); return 1
        ok = True; guide_web(); publish()
    finally:
        if bak and not ok: guide_keep(bak, src)
        release_lock()
    return 0


def read_passwords(f):
    """the user's own password list (Chrome's export format: name,url,username,password; ',' or ';'): {USER NAME: password}.
    Read only to hand the test users' passwords to the local browser launcher; nothing of it is logged or written"""
    if not os.path.isfile(f): raise RuntimeError('şifre listesi yok (settings.json TarayiciYerel.SifreCsv)')
    import csv
    text = open(f, encoding='utf-8-sig').read()
    rows = list(csv.reader(text.splitlines(), delimiter=';' if text.split('\n', 1)[0].count(';') > text.split('\n', 1)[0].count(',') else ','))
    if not rows: return {}
    head = [h.strip().lower() for h in rows[0]]
    if 'username' not in head or 'password' not in head: raise RuntimeError('şifre listesinde username / password sütunu yok')
    u, p = head.index('username'), head.index('password')
    return {r[u].strip().upper(): r[p] for r in rows[1:] if len(r) > max(u, p) and r[u].strip() and r[p]}


def _local_start(x):
    """a local try-out on Windows, no Docker: the container's own launcher (server/tarayici/baslat.mjs) runs here with node for one role
    (or the PDF service), signs in with the test user and opens the Playwright MCP. settings.json TarayiciYerel: {"Core", "Cm", "Kurum",
    "Hasta": the test environment and patient, "Kullanicilar": {role: user name}, "SifreCsv": the user's own password list
    (name,url,username,password; the one the cm-test sign-in tool reads), "Env": optional file of further ATLAS_* lines, "App": folder holding
    node_modules/playwright, "Cli": Playwright MCP's cli.js, "Kanal": chrome}. The passwords go to the launcher only: not into os.environ,
    so never to the Claude run (and never to the log)"""
    T = S['TarayiciYerel']
    env = {k: os.environ[k] for k in ('PATH', 'SystemRoot', 'windir', 'SystemDrive', 'ProgramFiles', 'ProgramFiles(x86)', 'ProgramW6432', 'LOCALAPPDATA', 'APPDATA',
                                      'USERPROFILE', 'TEMP', 'TMP', 'HOME') if k in os.environ}
    env.update({f'ATLAS_{k.upper()}': str(T[k]) for k in ('Core', 'Cm', 'Kurum', 'Hasta') if T.get(k)})
    if os.path.isfile(T.get('Env') or ''):
        for line in open(T['Env'], encoding='utf-8-sig'):
            line = line.strip()
            if line and not line.startswith('#') and '=' in line and line.startswith('ATLAS_'):
                k, v = line.split('=', 1)
                if v.strip(): env[k.strip()] = v.strip().strip('"').strip("'")
    pdf = x == 'pdf'
    if not pdf:
        u = (T.get('Kullanicilar') or {}).get(x)
        if not u: raise RuntimeError(f'{x} rolünün kullanıcısı tanımlı değil (TarayiciYerel.Kullanicilar)')
        pw = read_passwords(T.get('SifreCsv') or '')
        env[f'ATLAS_KULLANICI_{x.upper()}'] = u
        if pw.get(u.upper()): env[f'ATLAS_SIFRE_{x.upper()}'] = pw[u.upper()]
        elif not env.get(f'ATLAS_SIFRE_{x.upper()}') and not env.get('ATLAS_SIFRE'):   # a role without its own password signs in with another's (e.g. depo)
            env['ATLAS_SIFRE'] = next((pw[v.upper()] for v in (T.get('Kullanicilar') or {}).values() if pw.get(v.upper())), '')
        for r2, u2 in (T.get('Kullanicilar') or {}).items():     # the other roles' users too, as the container's settings file holds them: a form
            if r2 != x and re.fullmatch(r'[a-z0-9_]{1,30}', r2) and u2:   # that asks for another role's approval (tarayici/kimlik.cjs, 28.11.2026)
                env.setdefault(f'ATLAS_KULLANICI_{r2.upper()}', u2)
                if pw.get(u2.upper()): env.setdefault(f'ATLAS_SIFRE_{r2.upper()}', pw[u2.upper()])
    os.makedirs(GORSEL, exist_ok=True)
    env.update(ATLAS_ROLLER='' if pdf else x, ATLAS_PORT=str(BROWSER_PORTS[x]), ATLAS_PDF_PORT=str(BROWSER_PORTS[x] if pdf else 0), ATLAS_DURUM=f'durum-{x}.json',
               ATLAS_CIKTI=GORSEL, ATLAS_OTURUM=os.path.join(STATE, 'oturum'), ATLAS_APP=os.path.join(T['App'], ''), ATLAS_MCP_CLI=T['Cli'],
               ATLAS_HOST='127.0.0.1', ATLAS_KANAL=T.get('Kanal', 'chrome'))
    log(f'yerel tarayıcı açılıyor: {x}')
    flags = subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP if os.name == 'nt' else 0
    pr = subprocess.Popen(['node', os.path.join(HERE, 'tarayici', 'baslat.mjs')], env=env, cwd=HERE, creationflags=flags,
                          stdout=open(os.path.join(LOG_DIR, f'tarayici-{x}.log'), 'a'), stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL)
    with open(os.path.join(STATE, f'tarayici-{x}.pid'), 'w') as f: f.write(str(pr.pid))


def guide(a):
    """one screen's guide written again by Claude from the code and from the screen itself, to the rules in server/kilavuz.md (asked for by
    hand: `systemctl start codemap-guide@<key>`, which brings the browser container up first; not a timer). Claude opens the screen with the
    test users on the one test patient and takes the numbered screenshots through server/gorsel_mcp.py. A guide is not written without
    screenshots: no signed-in browser, no run. The sources are not in git: they change only here, and the copy before the run is kept in
    STATE/guides-backup/. The PDF is printed by the container (the server has no browser of its own)"""
    if ':' in a.key: a.app, a.key = a.key.split(':', 1)             # the unit's instance name: <key> or <app>:<key>
    a.key, *only = a.key.split('.')                                 # <key>.gorsel.yazim: only these stages, run again even if done today
    src = os.path.join(TOOL, 'domains', DOMAINS[0], a.app, 'guides', 'source', a.key)
    if not re.fullmatch(r'[a-z0-9_]+', a.key) or not os.path.isfile(os.path.join(src, 'meta.json')): log(f'no guide source: {src}'); return 1
    try: meta = json.load(open(os.path.join(src, 'meta.json'), encoding='utf-8'))
    except ValueError: meta = {}
    if meta.get('tara'): return guide_tara(a, src, meta, only)      # the guide is written from a crawl (clean images, texts in metin.json)
    claude = shutil.which('claude')
    if not claude: log('ERROR claude command not found'); return 1
    for i in range(31):
        if get_lock(): break
        if i == 30: log('no lock in 30 minutes, exiting'); return 1
        time.sleep(60)
    use = BrowserUse(f'kılavuz {a.key}')
    try:
        need = S.get('GuideRoles') or ['doktor', 'hemsire']
        use.add(['pdf'] + need)
        B, roles = IS.wait_roles('cm', use.parts, need)
        if not roles or not B.get('hasta'):
            log('the guide is not written without screenshots: ' + ('no test patient (ATLAS_HASTA)' if roles else IS.no_role('cm', B, need))
                + '; see atlas-tarayici@<rol>.service and its env file'); return 1
        update_tool()
        bak = os.path.join(STATE, 'guides-backup', f'{a.app}-{a.key}-{TODAY}-{time.strftime("%H%M%S")}')
        shutil.copytree(src, bak, ignore=shutil.ignore_patterns('*.jpg', '*.png')); log(f'guide source kept: {bak}')
        rep = os.path.join(STATE, f'kilavuz-{a.app}-{a.key}-{TODAY}.md')
        mcp = os.path.join(STATE, 'gorsel-mcp.json')
        json.dump({'mcpServers': {f'tarayici_{r}': {'command': PY, 'args': ['-I', os.path.join(HERE, 'gorsel_mcp.py'), '--url', f'http://127.0.0.1:{p}/mcp',
                                                                             '--dir', os.path.join(GORSEL, r), '--out', src]} for r, p in roles.items()}},
                  open(mcp, 'w', encoding='utf-8'))
        t = open(os.path.join(HERE, 'guide-prompt.md'), encoding='utf-8').read()
        base = os.path.join(STATE, f'kilavuz-{a.app}-{a.key}-{TODAY}')
        fill = {'TOOL': TOOL, 'REPOS': REPOS_ROOT, 'PY': PY, 'APP': a.app, 'KEY': a.key, 'SRC': src, 'REPORT': rep, 'NOT': base + '.not.md', 'CM': B.get('cm', ''),
                'HASTA': ', '.join(B['hasta']), 'KART': f"{B.get('cm', '')}/ehr/medicalcard?patientId={B['hasta'][0]}",
                'ROLLER': '\n'.join(f'- {r}: `mcp__tarayici_{r}__…` araçları' for r in roles)}
        for k, v in fill.items(): t = t.replace('{{' + k + '}}', v)
        # The job is three Claude sessions, each starting empty and handing its findings to the next in a notes file: one long session carried
        # every file and every page it had read to the end and used a 5-hour window up in 20 minutes. A stage that finished today is not run
        # again: when the account limit stops the job, the next start goes on from the stage that was cut
        head, stages = t.split('<!--asama:', 1)[0], re.findall(r'<!--asama:(\w+)-->(.*?)<!--/asama-->', t, re.S)
        done = lambda s: f'{base}.{s}.ok'
        if only:                                                    # e.g. new screenshots for a guide whose code notes are already there
            stages = [(s, b) for s, b in stages if s in only]
            for s, _ in stages:
                if os.path.exists(done(s)): os.remove(done(s))
            if not os.path.exists(fill['NOT']):                     # the notes of the last full run stand in for the stages left out
                old = sorted(f for f in os.listdir(STATE) if f.startswith(f'kilavuz-{a.app}-{a.key}-') and f.endswith('.not.md'))
                if old: shutil.copyfile(os.path.join(STATE, old[-1]), fill['NOT']); log(f'notes taken from {old[-1]}')
        elif all(os.path.exists(done(s)) for s, _ in stages):
            for s, _ in stages: os.remove(done(s))                 # asked for again on the same day: written from the start
        ask = os.path.join(STATE, f'kilavuz-{a.app}-{a.key}.istek.md')   # what this run is asked for, written by hand; it goes to every stage
        if os.path.isfile(ask):
            head += '\n## Bu koşunun özel isteği\n\nAşağıdaki istek bu koşuya özeldir ve aşamanın genel adımlarıyla çelişirse istek geçerlidir.\n\n' + open(ask, encoding='utf-8').read().strip() + '\n\n'
            log(f'run request: {ask}')
        for s, body in stages:
            if os.path.exists(done(s)): log(f'guide stage {s}: done today, skipped'); continue
            br = s == 'gorsel'                                      # only this stage gets the browser
            rc = run_claude(claude, head + body, f"kilavuz {a.app}/{a.key}: {s}" + (f" ({', '.join(roles)})" if br else ''), mcp=mcp if br else None,
                            tools=[f'mcp__tarayici_{r}' for r in roles] if br else (), turns=S.get('GuideMaxTurns', 300), pre='Guide')
            if rc: log(f'ERROR guide stage {s} was cut (Claude exit {rc}; the reason is in the claude: lines above, e.g. the account limit): nothing is published; start the job again to go on'); return 1
            open(done(s), 'w').close()
        if os.path.isfile(ask): os.replace(ask, f'{base}.istek.md')   # a request is for one run: kept beside that day's notes
        B = browser_state(use.parts, wait=90)
        if B.get('pdf'):
            os.environ['ATLAS_PDF_URL'] = f"http://127.0.0.1:{B['pdf']}/pdf"
            try:
                codemap(DOMAINS[0], 'guides', '--app', a.app, a.key, '--pdf')
                # the interactive page reads kilavuz.json, written once from user.html: the guide just written again is converted again
                codemap(DOMAINS[0], 'guide-web', '--app', a.app, a.key, '--convert'); publish()
            except RuntimeError as e: log(f'ERROR guides ({a.key}): {e}')
        else: log('the browser container is not up: the PDF is not built')
    finally: use.close(); release_lock()
    return 0


TEST_QUEUE = os.path.join(STATE, 'test-sira')                    # <KEY>.json per asked test (written by the API from the page's button)
TEST_STATE = os.path.join(STATE, 'test-durum')                   # <KEY>.json: sirada / calisiyor / bitti / hata (the page reads it)
TEST_RUNS = os.path.join(STATE, 'testler')                       # <KEY>/<run>/: the item file, Claude's result, report and screenshots
REPORT_CSS = ('body{font:13px/1.5 "Segoe UI",Arial,sans-serif;color:#111;margin:0}h1{font-size:20px;margin:0 0 6px}h2{font-size:16px;margin:18px 0 6px;'
              'break-after:avoid}h3{font-size:14px;margin:12px 0 4px;break-after:avoid}table{border-collapse:collapse;width:100%;margin:6px 0}'
              'td,th{border:1px solid #bbb;padding:4px 6px;vertical-align:top;text-align:left}th{background:#ede9fe}img{max-width:100%;border:1px solid #999;'
              'margin:4px 0}figure{margin:8px 0;break-inside:avoid}figcaption{font-size:12px;color:#444}.gecti{color:#1b5e20}.kaldi{color:#b71c1c}'
              '.kismi{color:#e65100}.edilemedi{color:#555}@page{size:A4;margin:14mm 12mm}')


TEST_CSS = REPORT_CSS + (      # the test report in the documentation's colours (user's wish, 15.11.2026): the title as a purple band, the date line
    # under it in a light box, section bars, a purple table head with striped rows, the results as coloured badges, framed figures
    'body{color:#1f2937}h1{background:linear-gradient(120deg,#4c1d95,#7c3aed 60%,#a855f7);color:#fff;font-size:17px;padding:6mm 7mm;margin:0 0 4mm;'
    'border-radius:3mm;-webkit-print-color-adjust:exact;print-color-adjust:exact}'
    'h1+p{background:#f5f3ff;border:1px solid #ddd6fe;border-radius:6px;padding:6px 12px;color:#4c1d95;font-size:12px;-webkit-print-color-adjust:exact;print-color-adjust:exact}'
    'h2{font-size:14px;color:#5b21b6;border-left:4px solid #7c3aed;padding-left:8px;margin:16px 0 6px;break-after:avoid}'
    'h3{font-size:13px;color:#4c1d95;margin:12px 0 4px;break-after:avoid}h2+*,h3+*{break-before:avoid}p,li{break-inside:avoid;orphans:3;widows:3}'
    'table{border-collapse:separate;border-spacing:0;border:1px solid #ddd6fe;border-radius:6px;overflow:hidden;break-inside:auto}'
    'td,th{border:0;border-bottom:1px solid #ede9fe;padding:6px 9px}tr{break-inside:avoid}'
    'th{background:#5b21b6;color:#fff;font-weight:600;-webkit-print-color-adjust:exact;print-color-adjust:exact}'
    'tr:nth-child(even) td{background:#faf8ff;-webkit-print-color-adjust:exact;print-color-adjust:exact}'
    'td.gecti,td.kaldi,td.kismi,td.edilemedi{font-weight:600;white-space:nowrap}'
    '.gecti{color:#166534}.kaldi{color:#b91c1c}.kismi{color:#c2410c}.edilemedi{color:#475569}'
    'td.gecti:before,td.kaldi:before,td.kismi:before,td.edilemedi:before{content:"";display:inline-block;width:8px;height:8px;border-radius:50%;margin-right:6px;'
    'background:currentColor;-webkit-print-color-adjust:exact;print-color-adjust:exact}'
    'figure{margin:8px 0 12px;border:1px solid #ddd6fe;border-radius:6px;overflow:hidden;break-inside:avoid}'
    'figure img{display:block;width:100%;max-height:170mm;object-fit:contain;border:0;margin:0}'
    'figcaption{background:#f5f3ff;padding:5px 9px;font-size:11px;color:#4c1d95;-webkit-print-color-adjust:exact;print-color-adjust:exact}'
    # the checks as cards (layout D): left edge in the result's colour, the first screenshot small on the right
    '.tc{display:grid;grid-template-columns:1fr 46mm;gap:4mm;border:1px solid #ddd6fe;border-left:4px solid #7c3aed;border-radius:6px;padding:3mm 3.5mm;'
    'margin:0 0 3mm;break-inside:avoid}.gecti-k{border-left-color:#166534}.kaldi-k{border-left-color:#b91c1c}.kismi-k{border-left-color:#c2410c}'
    '.edilemedi-k{border-left-color:#475569}.tc-m{min-width:0}.tc-h{display:flex;gap:7px;align-items:baseline}.tc-h b{flex:1}.tc p{margin:4px 0}'
    '.tc-b{flex:none;padding:1px 9px;border-radius:10px;font-size:11px;font-weight:700;border:1px solid currentColor;white-space:nowrap;'
    '-webkit-print-color-adjust:exact;print-color-adjust:exact}.tc-b.gecti{background:#dcfce7}.tc-b.kaldi{background:#fee2e2}.tc-b.kismi{background:#ffedd5}'
    '.tc-b.edilemedi{background:#e2e8f0}.tc-e{display:inline-block;margin-top:3px;padding:0 8px;border-radius:10px;font-size:11px;color:#5b21b6;background:#f5f3ff;'
    'border:1px solid #ddd6fe;-webkit-print-color-adjust:exact;print-color-adjust:exact}.tc-n{color:#64748b;font-size:11px;font-style:italic}'
    '.tc-g{display:inline-block;margin:2px 4px 0 0;padding:0 7px;border-radius:4px;background:#ede9fe;color:#4c1d95;font-size:11px;'
    '-webkit-print-color-adjust:exact;print-color-adjust:exact}.tc-i{width:46mm;border:1px solid #ddd6fe;border-radius:4px;margin:0;align-self:start}'
    '.tc-s{background:#f5f3ff;border:1px solid #ddd6fe;border-radius:6px;padding:6px 12px;margin:0 0 3mm;white-space:pre-wrap;color:#4c1d95;-webkit-print-color-adjust:exact;print-color-adjust:exact}'
    '.tc-x{width:46mm;height:24mm;border:1px dashed #cbd5e1;border-radius:4px;color:#94a3b8;font-size:11px;display:flex;align-items:center;justify-content:center}'
    # who started the test and who did it, in the documentation's facts box
    '.dk-is{display:grid;grid-template-columns:30mm 1fr;gap:3px 10px;background:#f5f3ff;border:1px solid #ddd6fe;border-radius:6px;padding:7px 12px;margin:0 0 5mm;'
    'font-size:12px;break-inside:avoid;-webkit-print-color-adjust:exact;print-color-adjust:exact}.dk-l{color:#5b21b6;font-weight:600}'
    # the neighbours' table (a small screenshot each, the whole screen: never cut) and the replay's first frame (21.11.2026)
    'table.km{width:100%}.km td{vertical-align:top}.km-i{display:block;width:38mm;border:1px solid #ddd6fe;border-radius:4px;margin:0}'
    '.tk figcaption b{color:#5b21b6}'
    '@page{size:A4;margin:14mm 12mm}')


sys.path.insert(0, HERE)
import atlas_is as IS                                                # the page jobs (test, documentation): server/atlas_is.py
IS.srv = sys.modules[__name__]


JOBS = {'test': '', 'dok': '.dok'}                                # the page's two jobs (as in codemap_api.py): file suffix
DOK_RUNS = os.path.join(STATE, 'dokumanlar')                      # <KEY>/<time>/: the documentation Claude wrote and its PDF


def job_minutes(k, kind='test'):
    """minutes since the job's start (its state's basla), for the page's Süre"""
    try:
        st = json.load(open(os.path.join(TEST_STATE, k + JOBS[kind] + '.json'), encoding='utf-8'))
        return max(0, int((time.time() - (st.get('bas_ts') or tr_ts(st['basla']))) // 60))
    except (OSError, ValueError, KeyError, TypeError): return None


STATUS_LOCK = threading.Lock()                                   # a test and its PDF job may write the same state from two threads


def test_status(k, kind='test', **v):
    p = os.path.join(TEST_STATE, k + JOBS[kind] + '.json')
    with STATUS_LOCK:
        try: st = json.load(open(p, encoding='utf-8'))
        except (OSError, ValueError): st = {'key': k}
        st.update(v)
        os.makedirs(TEST_STATE, exist_ok=True)
        with open(p + '.tmp', 'w', encoding='utf-8') as f: json.dump(st, f, ensure_ascii=False, indent=1)
        os.replace(p + '.tmp', p)
    return st


def claude_key(k, kind, jeton):
    """the person's own Claude key for this job (user's decision, 16.11.2026): taken once from the API's memory on this machine
    (codemap_api.py claude-anahtar, with the API key and the job's one-time reference); not written anywhere. Not there (the API restarted,
    10 minutes passed): the job ends with a plain message, the server's account is not used instead"""
    import urllib.request, urllib.error
    url = f"http://127.0.0.1:{os.environ.get('CODEMAP_API_PORT') or S.get('ApiPort', 8770)}/api/v1/claude-anahtar/{k}"
    req = urllib.request.Request(url, json.dumps({'is': kind, 'jeton': jeton or ''}).encode(), method='POST',
                                 headers={'Authorization': 'Bearer ' + os.environ.get('CODEMAP_API_KEY', ''), 'Content-Type': 'application/json'})
    try:
        with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(req, timeout=15) as r: v = json.loads(r.read()).get('anahtar')
    except (urllib.error.URLError, OSError, ValueError) as e: log(f'{kind} {k}: kişinin Claude anahtarı alınamadı ({type(e).__name__})'); v = None
    if not v: raise RuntimeError('Kişinin Claude anahtarı sunucuda bulunamadı (sunucu yeniden başlamış olabilir); iş yeniden başlatılmalı. Sunucunun Claude hesabı kullanılmadı.')
    return v


def sinir_metni(out, own):
    """the page's reason when the Claude account's usage limit stopped a job (user's decision, 24.11.2026: such a run says why it was not
    done): whose account, which limit, and when it opens in Turkey's time (Claude's "resets 12am (UTC)")"""
    tur = next((t for w, t in (('weekly', 'haftalık '), ('daily', 'günlük '), ('session', 'oturum '), ('5-hour', '5 saatlik ')) if re.search(w + r'[ _]limit', out, re.I)), '')
    acilis = ''
    m = re.search(r'resets\s+(?:at\s+)?(\d{1,2})(?::(\d{2}))?\s*(am|pm)\s*\(([^)]*)\)', out, re.I)
    if m:
        h, mm, ap, tz = int(m.group(1)) % 12 + (12 if m.group(3).lower() == 'pm' else 0), int(m.group(2) or 0), m.group(3), m.group(4).strip()
        if tz.upper() in ('UTC', 'GMT', 'ETC/UTC'): acilis = f'Sınır Türkiye saatiyle {(h + 3) % 24:02d}:{mm:02d}\'te açılır. '
        elif tz in ('Europe/Istanbul', 'Turkey'): acilis = f'Sınır {h:02d}:{mm:02d}\'te açılır. '
    kim = 'Kişinin kendi Claude hesabı' if own else 'Sunucunun Claude hesabı'
    sonra = 'İş sınır açılınca yeniden başlatılmalı.' if own else 'İş sınır açılınca yeniden başlatılmalı ya da kendi Claude girişinizle hemen başlatılabilir.'
    return f'{kim} {tur}kullanım sınırına ulaştı; Claude çalışmadı, iş yapılamadı. {acilis}{sonra}'


def claude_why():
    """why this job's Claude run ended at once (the account, not the job), for its own thread"""
    return getattr(PAGE_JOB, 'why', '') if getattr(PAGE_JOB, 'f', None) else CLAUDE_WHY    # a page job: its own run's, not another job's


def own_claude():
    return bool(getattr(PAGE_JOB, 'claude', None))


def test_queue(_):
    """codemap-test.service (started by codemap-test.path when state/test-sira is not empty): every asked job starts at once, each in its own
    thread; jobs run side by side (no queue: user's decision, 15.11.2026). The service stays while a job runs and picks up new asks.
    A test is Atlas's own: Claude on the server tests the item on the one test patient in the browser container and the run is stored as
    the item's test record (the same record and "Testler" list as Merkez's runs) with its PDF report; "dok" writes the work's document"""
    running = {}

    def pdf_job(f):
        """<KEY>.pdf.json: a finished test's PDF (the page's "PDF al"; no Claude). How it goes is in the test's own state (pdf_is: the
        run's record id, hazirlaniyor / bitti / hata), so the page's live list brings it"""
        k = f[:-9]
        PAGE_JOB.f, PAGE_JOB.claude, PAGE_JOB.why, PAGE_JOB.use = f, None, '', {}
        try: rid = json.load(open(os.path.join(TEST_QUEUE, f), encoding='utf-8')).get('id')
        except (OSError, ValueError, AttributeError): rid = None
        try:
            rid, pdf = IS.pdf_one(k, rid)
            st = test_status(k)
            test_status(k, pdf_is={'id': rid, 'durum': 'bitti', 'pdf': pdf}, **({'pdf': pdf} if st.get('id') == rid and st.get('durum') == 'bitti' else {}))
        except BaseException as e:
            test_status(k, pdf_is={'id': rid, 'durum': 'hata', 'hata': (str(e) if isinstance(e, RuntimeError) else f'{type(e).__name__}: {e}')[:300]})
            log(f'ERROR pdf {k}: {e}')
        finally:
            try: os.remove(os.path.join(TEST_QUEUE, f))
            except FileNotFoundError: pass

    def one(f):
        if f.endswith('.pdf.json'): return pdf_job(f)
        k, kind = (f[:-9], 'dok') if f.endswith('.dok.json') else (f[:-5], 'test')
        PAGE_JOB.f, PAGE_JOB.claude, PAGE_JOB.why, PAGE_JOB.use = f, None, '', {}
        test_status(k, kind, pid=os.getpid())                      # the API's "Durdur" sees that this runner holds the job
        try:
            try: q = json.load(open(os.path.join(TEST_QUEUE, f), encoding='utf-8'))
            except (OSError, ValueError): q = {}
            if q.get('hesap') == 'kisi': PAGE_JOB.claude = claude_key(k, kind, q.get('claude_jeton'))
            (IS.dok_one if kind == 'dok' else IS.test_one)(k)
        except Stopped:                                            # "Durdur" (the API wrote the stop ask and the state)
            test_status(k, kind, durum='durduruldu', bitis=tr_now(), hata=None, pid=None)
            log(f'{kind} {k} durduruldu')
        except BaseException as e:
            test_status(k, kind, durum='hata', bitis=tr_now(), hata=(str(e) if isinstance(e, RuntimeError) else f'{type(e).__name__}: {e}')[:300])
            log(f'ERROR {kind} {k}: {e}')
        finally:
            PAGE_JOB.claude = None                                 # the person's key ends with the job
            if PAGE_JOB.use:                                       # the job's Claude token use, all its runs together (claude_use)
                log(f'{kind} {k} Claude kullanımı toplam: {PAGE_JOB.use}'); test_status(k, kind, kullanim=PAGE_JOB.use)
            for p in (os.path.join(TEST_QUEUE, f), os.path.join(TEST_STOP, f[:-5])):
                try: os.remove(p)
                except FileNotFoundError: pass

    while True:
        for f in (os.listdir(TEST_QUEUE) if os.path.isdir(TEST_QUEUE) else []):
            if f.endswith('.json') and f not in running:
                running[f] = threading.Thread(target=one, args=(f,), daemon=False); running[f].start()
        for f in list(running):                                    # "Durdur": the job's Claude ends now; its thread then raises Stopped
            if os.path.exists(os.path.join(TEST_STOP, f[:-5])) and (p := PROCS.get(f)): kill_tree(p)
        for f in [f for f, th in running.items() if not th.is_alive()]: del running[f]
        if not running and not [f for f in (os.listdir(TEST_QUEUE) if os.path.isdir(TEST_QUEUE) else []) if f.endswith('.json')]:
            browser_gc()
            return 0                                                 # an ask that came while the last job was ending is still picked up
        time.sleep(3)


def html_pdf(html, img_dir, title, B, css):
    """Claude's report body (html: <img src="g/x.png"> relative to img_dir) as a PDF: the images inlined, printed by the browser container's
    PDF service (a local try-out without it: Edge). Returns the PDF's bytes"""
    if port_open(B.get('pdf')): os.environ['ATLAS_PDF_URL'] = f"http://127.0.0.1:{B['pdf']}/pdf"
    def img(m):
        f = os.path.join(img_dir, m.group(2))
        if not os.path.isfile(f): return m.group(0)
        mime = {'jpg': 'jpeg', 'jpeg': 'jpeg', 'gif': 'gif', 'webp': 'webp'}.get(f.rsplit('.', 1)[-1].lower(), 'png')
        return f'<img{m.group(1)}src="data:image/{mime};base64,' + base64.b64encode(open(f, 'rb').read()).decode() + '"'
    body = re.sub(r'<img([^>]*?)src="(g/[\w.-]+\.(?:png|jpe?g|gif|webp))"', img, open(html, encoding='utf-8').read(), flags=re.I)
    base = os.path.splitext(html)[0]
    with open(base + '-tam.html', 'w', encoding='utf-8') as f:
        f.write(f'<!doctype html><html lang="tr"><head><meta charset="utf-8"><title>{title}</title><style>{css}</style></head><body>{body}</body></html>')
    if TOOL not in sys.path: sys.path.insert(0, TOOL)
    from core.tools.guides import to_pdf
    to_pdf(base + '-tam.html', base + '.pdf')
    return open(base + '.pdf', 'rb').read()


def html_gif(kareler, B, tmp):
    """a test's replay (user's choice A, 21.11.2026): kareler [(screenshot path, step text)] as an animated GIF, made in a browser by gif.js
    (the browser container's /gif; a local try-out without it: Edge --dump-dom). Returns (gif bytes, first frame PNG bytes); RuntimeError if not"""
    import html, urllib.request
    def uri(f): return f'data:image/{"jpeg" if f.lower().endswith((".jpg", ".jpeg")) else "png"};base64,' + base64.b64encode(open(f, 'rb').read()).decode()
    data = json.dumps([{'src': uri(f), 'yazi': t} for f, t in kareler], ensure_ascii=False).replace('</', '<\\/')
    page = (f'<!doctype html><html lang="tr"><head><meta charset="utf-8"></head><body><pre id="out"></pre><script>window.KARELER={data};</script>'
            f'<script>{open(os.path.join(HERE, "gif.js"), encoding="utf-8").read()}</script></body></html>')
    os.makedirs(tmp, exist_ok=True)
    f = os.path.join(tmp, 'tekrar-sayfa.html')
    with open(f, 'w', encoding='utf-8') as h: h.write(page)
    try:
        if port_open(B.get('pdf')):
            q = urllib.request.Request(f"http://127.0.0.1:{B['pdf']}/gif", page.encode('utf-8'), {'Content-Type': 'text/html; charset=utf-8'})
            with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(q, timeout=180) as r: t = r.read().decode('utf-8')
        else:
            if TOOL not in sys.path: sys.path.insert(0, TOOL)
            from core.tools.guides import browser, uri as furi
            # Playwright's headless shell prints the page (Edge's --dump-dom prints nothing on Windows: its launcher detaches)
            sh = sorted(glob.glob(os.path.join(os.environ.get('LOCALAPPDATA') or os.path.expanduser('~/.cache'), 'ms-playwright', 'chromium_headless_shell-*', '*', 'chrome-headless-shell*')))
            exe = [sh[-1]] if sh else [browser(), '--headless=new']
            t = subprocess.run(exe + ['--disable-gpu', '--virtual-time-budget=60000', '--dump-dom', f'--user-data-dir={os.path.join(tmp, "b")}', furi(f)],
                               capture_output=True, timeout=180).stdout.decode('utf-8', 'replace')
            m = re.search(r'<pre id="out" data-bitti="1">(.*?)</pre>', t, re.S)
            t = html.unescape(m.group(1)) if m else ''
        o = json.loads(t or '{}')
    finally:
        try: os.remove(f)
        except OSError: pass
    if not o.get('gif'): raise RuntimeError('GIF üretilemedi' + (f": {o['hata']}" if o.get('hata') else ''))
    return base64.b64decode(o['gif']), base64.b64decode(o.get('ilk', '').split(',', 1)[-1] or '')


DOK_CSS = REPORT_CSS + (       # the work's document (design A, 15.11.2026): purple cover band, people as chips, coloured section bars, framed figures
    'body{color:#1f2937}.dk-head{background:linear-gradient(120deg,#4c1d95,#7c3aed 60%,#a855f7);color:#fff;padding:6mm 7mm 5mm;margin:0 0 6mm;border-radius:3mm;'
    '-webkit-print-color-adjust:exact;print-color-adjust:exact}.dk-head .k{font-size:10px;letter-spacing:2px;opacity:.85}'
    '.dk-head h1{font-size:16px;line-height:1.35;margin:4px 0 8px;color:#fff}.dk-head .chips span{display:inline-block;background:#ffffff26;'
    'border:1px solid #ffffff66;border-radius:12px;padding:1px 9px;margin:0 5px 4px 0;font-size:11px}.dk-head .yol{font-size:11px;opacity:.9;margin-top:4px}'
    'h2{font-size:14px;color:#5b21b6;border-left:4px solid #7c3aed;padding-left:8px;margin:16px 0 6px;break-after:avoid}'
    'h3{font-size:13px;color:#4c1d95;margin:12px 0 4px;break-after:avoid}h2+*,h3+*{break-before:avoid}'
    '.dk-box{background:#f5f3ff;border:1px solid #ddd6fe;border-radius:6px;padding:6px 12px;break-inside:avoid;-webkit-print-color-adjust:exact;print-color-adjust:exact}'
    'p,li{break-inside:avoid;orphans:3;widows:3}ul{margin:4px 0;padding-left:18px}'
    'figure{margin:8px 0 12px;border:1px solid #ddd6fe;border-radius:6px;overflow:hidden;break-inside:avoid}'
    'figure img{display:block;width:100%;max-height:170mm;object-fit:contain;border:0;margin:0}'
    'figcaption{background:#f5f3ff;padding:5px 9px;font-size:11px;color:#4c1d95;-webkit-print-color-adjust:exact;print-color-adjust:exact}'
    # the work's facts under the cover band (talep eden, maddeyi açan, log, tarihçe)
    '.dk-is{display:grid;grid-template-columns:30mm 1fr;gap:3px 10px;background:#f5f3ff;border:1px solid #ddd6fe;border-radius:6px;padding:7px 12px;margin:0 0 5mm;'
    'font-size:12px;break-inside:avoid;-webkit-print-color-adjust:exact;print-color-adjust:exact}.dk-l{color:#5b21b6;font-weight:600}'
    '.dk-st{display:inline-block;white-space:nowrap}.dk-st i{font-style:normal;color:#6b7280}.dk-ar{color:#a78bfa;margin:0 5px}'
    '@page{size:A4;margin:14mm 12mm}')


def jira_images(k, g, last=0):
    """an E-Nabız item's documentation images: its image attachments in Jira (jira_times.js a: [file, id, bytes]), at most 12 of up to 5 MB,
    downloaded for this run only (g/j01_<name>). The Jira user is the server's (JIRA_USER, JIRA_TOKEN; never given to Claude). Returns the names.
    last: only the newest `last` pictures (by attachment id, which grows with time), for a test: the picture of the comment the item came back
    from test with says what the defect is (DEMO-2141, DEMO-5577: the comment's text alone did not)"""
    import urllib.request
    sys.path.insert(0, HERE)
    import codemap_api as api
    from core.config import web_file
    from core.tools.jira import SITE
    if not os.environ.get('JIRA_USER') or not os.environ.get('JIRA_TOKEN'): log(f'jira images {k}: JIRA_USER / JIRA_TOKEN yok'); return []
    tok = base64.b64encode(f"{os.environ['JIRA_USER']}:{os.environ['JIRA_TOKEN']}".encode()).decode()
    att = ((api.js_const(web_file('jira', 'data', 'jira_times.js'), 'JIRA_T') or {}).get(k) or {}).get('a') or []
    if last:
        pic = lambda a: len(a) > 2 and str(a[1]).isdigit() and re.search(r'\.(png|jpe?g|gif|webp)$', str(a[0]), re.I) and (a[2] or 0) <= 5 << 20
        att = sorted((a for a in att if pic(a)), key=lambda a: int(a[1]))[-last:]
        if att: os.makedirs(g, exist_ok=True)
    out = []
    for f, i, n in att:
        m = re.search(r'\.(png|jpe?g|gif|webp)$', f, re.I)
        if not m or not str(i).isdigit() or (n or 0) > 5 << 20 or len(out) >= 12: continue
        name = f'j{len(out) + 1:02d}_' + (re.sub(r'[^a-z0-9]+', '_', f[:m.start()].lower()).strip('_')[:40] or 'resim') + '.' + m.group(1).lower()
        try:
            req = urllib.request.Request(f'{SITE}/rest/api/3/attachment/content/{i}', headers={'Authorization': 'Basic ' + tok})
            with urllib.request.urlopen(req, timeout=60) as resp: open(os.path.join(g, name), 'wb').write(resp.read())
            out.append(name)
        except OSError as e: log(f'jira image {k} {f}: {e}')
    log(f'jira images {k}: {len(out)}')
    return out


def daily(a):
    for i in range(31):
        if get_lock(): break
        if i == 30: log('no lock in 30 minutes, exiting'); return 1
        time.sleep(60)
    try:
        jira_reset(); update_repos(); update_tool()
        # 1) Jira items: the day's state is committed here (the watch rounds only refresh the page)
        if not os.environ.get('JIRA_TOKEN') or not S.get('JiraScope'): log('JIRA_TOKEN not set, Jira skipped')
        seen = jira_fetch()
        if not seen: jira_reset()                # a fetch that failed half way leaves nothing behind
        build_maps(); jira_seen('' if seen is False else jira_hash())
        for d in DOMAINS:                        # after the build: the items' maps (jira_auto.js) are final then
            try:
                with tree_lock():
                    fs = [f for f in jira_files(d) if os.path.exists(os.path.join(TOOL, f))]
                    if fs and git('status', '--porcelain', '--', *fs, cwd=TOOL):
                        git('add', '--', *fs, cwd=TOOL); git('commit', '--quiet', '-m', f'Ortak - Jira maddeleri ({d}, {TODAY})', cwd=TOOL)
                        log(f'Jira items updated ({d})')
            except RuntimeError as e: log(f'ERROR Jira ({d}): {e}')
        # 2) Claude: the jobs in ClaudeTasks that have something waiting tonight (claude_work); a new session every evening, told what to do by
        #    daily-prompt.md (claude_prompt)
        claude = shutil.which('claude')
        if a.no_claude: log('Claude step off (--no-claude)')
        elif not S.get('Claude'):
            log('Claude step off')
            if os.path.exists(PENDING): os.remove(PENDING)       # commits are not kept for the day Claude is turned on: it starts from that day
        elif not claude: log('ERROR claude command not found')
        elif not (W := claude_work()): log('nothing waits for Claude tonight, Claude not run')
        else:
            prompt = claude_prompt(W)
            run_claude(claude, prompt, ', '.join(f'{t} {n}' for t, n in W.items()))
            build_maps()   # in case Claude changed screens.json / the guides
        # 3) Merkez's test records of the day into the Atlas repo (the PDFs stay on the server), push, publish
        for d in DOMAINS:
            recs = [f'domains/{d}/shared/jira/tests', f'domains/{d}/shared/jira/data/jira_tests.js']
            try:
                with tree_lock():
                    if os.path.isdir(os.path.join(TOOL, recs[0])) and git('status', '--porcelain', '--', *recs, cwd=TOOL):
                        git('add', '--', f'{recs[0]}/*.json', recs[1], cwd=TOOL)
                        if git('diff', '--cached', '--name-only', cwd=TOOL):
                            git('commit', '--quiet', '-m', f'Ortak - Merkez test kayıtları ({d}, {TODAY})', cwd=TOOL); log(f'test records committed ({d})')
            except RuntimeError as e: log(f'ERROR test records ({d}): {e}')
        push_tool(); publish()
    finally: release_lock()
    return 0


def pub_files(d): return [f'domains/{d}/shared/jira/data/{f}' for f in ('jira_releases.js', 'jira_pubdays.js')]


def morning(_):
    """every morning (PubTime; 06:00 Turkish time: a deployment before 06:00 counts for the day before, so the day is complete then): the
    releases DevOps deployed (pub-rel) and the publish / view days of the live branches (pub-days), committed and pushed; then the page"""
    for i in range(31):
        if get_lock(): break
        if i == 30: log('no lock in 30 minutes, exiting'); return 1
        time.sleep(60)
    try:
        jira_reset(); update_repos(); tool = update_tool()
        try: IS.api().prune_pdfs()               # test / documentation PDFs of items whose scope has ended (the rows stay; committed with the day's records)
        except Exception as e: log(f'ERROR pdf temizliği: {type(e).__name__}: {e}')
        for r in S['Repos']:                     # the live branches the days are read from (CM master_2.0): fetched, never checked out
            for b in r.get('PubBranches', []):
                try: git('fetch', '--quiet', 'origin', f'+refs/heads/{b}:refs/remotes/origin/{b}', cwd=os.path.join(REPOS_ROOT, r['Name']))
                except RuntimeError as e: log(f"ERROR {r['Name']} ({b}): {e}")
        for d in DOMAINS:
            try: codemap(d, 'build')             # pub-days names a partial's screens from the graph
            except RuntimeError as e: log(f'ERROR build ({d}): {e}')
            for c in ('pub-rel', 'pub-days'):    # each writes its file only when it could read everything
                try: codemap(d, c)
                except RuntimeError as e: log(f'ERROR {c} ({d}): {e}')
            try:
                with tree_lock():
                    fs = [f for f in pub_files(d) if os.path.exists(os.path.join(TOOL, f))]
                    if fs and git('status', '--porcelain', '--', *fs, cwd=TOOL):
                        git('add', '--', *fs, cwd=TOOL); git('commit', '--quiet', '-m', f'Ortak - Publish günleri ({d}, {TODAY})', cwd=TOOL)
                        log(f'publish days updated ({d})')
            except RuntimeError as e: log(f'ERROR publish days ({d}): {e}')
        ok = jira_fetch() if S.get('JiraWatch', True) else None      # as a watch round: the page is built with the Jira data of now
        build_maps(); jira_seen('' if ok is False else jira_hash())
        push_tool(); (py(os.path.abspath(__file__), 'publish') if tool else publish())
    finally: release_lock()
    return 0


def preprod(_):
    """every day (PreprodTime; 17:00 Turkish time): which CM log triggers are on in PREPROD (cm-logs state: through Merkez, the dictionary
    only), the Geçişler row counts per hospital (gecis state: counts only) and the Genel tab's counts (genel state), committed and pushed; then the page. PREPROD closed (the DBA opens and closes it; mostly at weekends): the tool writes nothing,
    the last read stays on the page and nothing is committed. No Claude here."""
    if not os.environ.get('MERKEZ_URL') or not os.environ.get('MERKEZ_TOKEN'):
        log('MERKEZ_URL / MERKEZ_TOKEN not set: the PREPROD state is not read'); return 0
    for i in range(31):
        if get_lock(): break
        if i == 30: log('no lock in 30 minutes, exiting'); return 1
        time.sleep(60)
    try:
        jira_reset(); tool, new = update_tool(), False
        # (tool, its state files, commit title): the CM log triggers, the Geçişler row counts per hospital (gecis state: counts only) and
        # the Genel tab's counts (genel state: busy hours, monthly volume, integration health; counts only)
        jobs = [(('cm-logs', 'state'), ['cm/web/data/cm_logs_state.js'], 'PREPROD log durumu'),
                (('gecis', 'state'), ['cm/web/data/cm_gecis_state.js', 'enabiz/web/data/enabiz_gecis_state.js', 'mm/web/data/mm_gecis_state.js',
                                      'cmadmin/web/data/ad_gecis_state.js'], 'PREPROD geçiş sayımı'),
                (('genel', 'state'), ['shared/genel/data/genel_state.js'], 'PREPROD genel istatistik')]
        for d in DOMAINS:
            for args, files, title in jobs:
                fs = [f'domains/{d}/{f}' for f in files if os.path.exists(os.path.join(TOOL, 'domains', d, f))]
                if not fs: continue
                try:
                    codemap(d, *args)                # its own line in the log says: read, or closed and kept
                    with tree_lock():
                        if git('status', '--porcelain', '--', *fs, cwd=TOOL):
                            git('add', '--', *fs, cwd=TOOL); git('commit', '--quiet', '-m', f'Ortak - {title} ({d}, {TODAY})', cwd=TOOL)
                            new = True; log(f'{title} updated ({d})')
                except RuntimeError as e:            # a failed read leaves the files as they were; a half-written one is dropped
                    log(f'ERROR {title} ({d}): {e}')
                    try:
                        with tree_lock(): git('checkout', '--', *fs, cwd=TOOL)
                    except RuntimeError: pass
        if new or tool:
            ok = jira_fetch() if S.get('JiraWatch', True) else None      # as a watch round: the page is built with the Jira data of now
            build_maps(); jira_seen('' if ok is False else jira_hash())
            push_tool(); (py(os.path.abspath(__file__), 'publish') if tool else publish())
    finally: release_lock()
    return 0


UNITS = {
    'codemap-api.service': '[Unit]\nDescription=CodeMap API for Merkez (read the map, write test records)\nAfter=network-online.target\n\n'
                           '[Service]\nUser={user}\nEnvironmentFile=-{env}\nExecStart={py} -I {api}\nRestart=on-failure\nRestartSec=30\nKillMode=process\n'
                           'NoNewPrivileges=true\nPrivateTmp=true\nProtectSystem=strict\nProtectHome=true\nReadWritePaths={root} {publish}\n\n'
                           '[Install]\nWantedBy=multi-user.target\n',
    'codemap-watch.service': '[Unit]\nDescription=CodeMap: rebuild the maps when a watched branch moved\nWants=network-online.target\nAfter=network-online.target\n\n'
                             '[Service]\nType=oneshot\nUser={user}\nEnvironmentFile=-{env}\nExecStart={py} -I {script} watch\nTimeoutStartSec=3h\n',
    'codemap-watch.timer': '[Unit]\nDescription=CodeMap watch every {minutes} minutes\n\n[Timer]\nOnBootSec=2min\nOnUnitActiveSec={minutes}min\n'
                           'Persistent=true\n\n[Install]\nWantedBy=timers.target\n',
    'codemap-jira.service': '[Unit]\nDescription=CodeMap: Jira items into the page\nWants=network-online.target\nAfter=network-online.target\n\n'
                            '[Service]\nType=oneshot\nUser={user}\nEnvironmentFile=-{env}\nExecStart={py} -I {script} jira\nTimeoutStartSec=20min\n',
    'codemap-jira.timer': '[Unit]\nDescription=CodeMap Jira every {jira_minutes} minutes\n\n[Timer]\nOnBootSec=3min\nOnUnitActiveSec={jira_minutes}min\n'
                          'Persistent=true\n\n[Install]\nWantedBy=timers.target\n',
    'codemap-daily.service': '[Unit]\nDescription=CodeMap: end-of-day Jira, Claude review, publish\nWants=network-online.target\nAfter=network-online.target\n\n'
                             '[Service]\nType=oneshot\nUser={user}\nEnvironmentFile=-{env}\nExecStart={py} -I {script} daily\nTimeoutStartSec=4h\n',
    'codemap-daily.timer': '[Unit]\nDescription=CodeMap daily on weekdays at {daily}\n\n[Timer]\nOnCalendar=Mon..Fri {daily}\nPersistent=true\n\n'
                           '[Install]\nWantedBy=timers.target\n',
    'codemap-morning.service': '[Unit]\nDescription=CodeMap: DevOps releases and publish days, publish\nWants=network-online.target\nAfter=network-online.target\n\n'
                               '[Service]\nType=oneshot\nUser={user}\nEnvironmentFile=-{env}\nExecStart={py} -I {script} morning\nTimeoutStartSec=3h\n',
    'codemap-morning.timer': '[Unit]\nDescription=CodeMap publish days every day at {morning}\n\n[Timer]\nOnCalendar=*-*-* {morning}\nPersistent=true\n\n'
                             '[Install]\nWantedBy=timers.target\n',
    'codemap-preprod.service': '[Unit]\nDescription=CodeMap: PREPROD log state through Merkez, publish\nWants=network-online.target\nAfter=network-online.target\n\n'
                               '[Service]\nType=oneshot\nUser={user}\nEnvironmentFile=-{env}\nExecStart={py} -I {script} preprod\nTimeoutStartSec=3h\n',
    'codemap-preprod.timer': '[Unit]\nDescription=CodeMap PREPROD log state every day at {preprod}\n\n[Timer]\nOnCalendar=*-*-* {preprod}\nPersistent=true\n\n'
                             '[Install]\nWantedBy=timers.target\n',
    # the browser of the guide job: a container (image built from server/tarayici), up only while a guide is written. It runs as the job's
    # user with nothing but its output folder writable; the test users' passwords are in its own env file (root only) and stay inside it
    # the browser of the page jobs and the guide job: one container per role (instance = role) or the PDF service (instance = pdf), started
    # and stopped by the job itself (polkit lets the job's user do that for these units only). The container runs as the job's user with
    # nothing but its output folder writable; the test users' passwords are in its own env file (root only) and stay inside it
    'atlas-tarayici@.service': '[Unit]\nDescription=Atlas: browser container (%i)\nRequires=docker.service\nAfter=docker.service network-online.target\n\n'
                               '[Service]\nExecStartPre=-/usr/bin/docker rm -f atlas-tarayici-%i\nExecStartPre=-/usr/bin/rm -f {gorsel}/durum-%i.json\n'
                               'ExecStart={py} -I {script} browser-run %i\nExecStop=-/usr/bin/docker stop -t 10 atlas-tarayici-%i\n',
    'codemap-guide@.service': '[Unit]\nDescription=CodeMap: the guide of one screen written again by Claude, with screenshots (%i)\n'
                              'After=network-online.target\n\n'
                              '[Service]\nType=oneshot\nUser={user}\nEnvironmentFile=-{env}\nExecStart={py} -I {script} guide %i\nTimeoutStartSec=3h\n',
    # Atlas's own item tests: the page's "Testi başlat" writes state/test-sira/<KEY>.json through the API; this path unit starts the runner
    'codemap-test.path': '[Unit]\nDescription=CodeMap: an item test was asked from the page\n\n[Path]\nDirectoryNotEmpty={root}/state/test-sira\n'
                         'MakeDirectory=true\n\n[Install]\nWantedBy=paths.target\n',
    'codemap-test.service': '[Unit]\nDescription=CodeMap: the asked item tests, run by Claude in the browser container\n'
                            'After=network-online.target\n\n'
                            '[Service]\nType=oneshot\nUser={user}\nEnvironmentFile=-{env}\nExecStart={py} -I {script} test-queue\nTimeoutStartSec=8h\n',
}


def setup(a):
    v = subprocess.run([PY, '--version'], capture_output=True, text=True).stdout.strip()
    if not v.startswith('Python 3.') or int(v.split('.')[1]) < 12: raise SystemExit(f'Python 3.12+ needed, found: {v} (settings.json "Python")')
    log(f'python: {v}')
    if not shutil.which('git'): raise SystemExit('git not found')
    if S.get('Claude') and not shutil.which('claude'): log('WARNING: claude not found; the daily Claude step will not run')
    if not os.environ.get('JIRA_TOKEN'): log('WARNING: JIRA_USER / JIRA_TOKEN not set; Jira items are not pulled')
    for r in S['Repos']:                                           # read-only, the watched branch only
        p = os.path.join(REPOS_ROOT, r['Name'])
        if os.path.isdir(os.path.join(p, '.git')): log(f"{r['Name']} already there"); continue
        log(f"{r['Name']} cloning ({r['Branch']})")
        git('clone', '--quiet', '-c', 'core.longpaths=true', '--branch', r['Branch'], '--single-branch', r['Url'], p)
    user = S.get('RunAs') or ''
    home = os.path.expanduser('~' + user) if user else os.path.expanduser('~')
    sk = os.path.join(home, '.claude', 'skills', 'codemap'); os.makedirs(sk, exist_ok=True)   # Claude on the server uses the map too
    t = open(os.path.join(TOOL, 'SKILL.md'), encoding='utf-8').read()
    t = (t.replace('C:\\Users\\ornek\\Documents\\Atlas', TOOL).replace('C:\\Users\\ornek\\Documents\\CodeMap', TOOL).replace('C:\\Users\\ornek\\Documents\\Claude-Araclari', TOOL)
          .replace('C:\\Users\\ornek\\source\\repos', REPOS_ROOT).replace('%LOCALAPPDATA%\\codemap\\', DB_DIR + os.sep))
    open(os.path.join(sk, 'SKILL.md'), 'w', encoding='utf-8').write(t); log(f'skill installed: {sk}')
    if user and os.name == 'posix' and os.geteuid() == 0:          # the jobs run as RunAs: it owns the work folders
        for d in [ROOT, TOOL, os.path.join(home, '.claude')] + ([S['Publish']] if S.get('Publish') else []):
            os.makedirs(d, exist_ok=True); subprocess.run(['chown', '-R', f'{user}:{user}', d], check=True)
    if os.name == 'posix' and os.geteuid() == 0 and user:
        subprocess.run(['runuser', '-u', user, '--', PY, '-I', os.path.abspath(__file__), 'build-publish'], check=True)
    else:
        build_maps(); publish()
    if a.no_units or os.name != 'posix': log('systemd units not installed'); return 0
    return install_units(user, api=True)


def install_units(user, api=False):
    """writes the systemd units and turns the timers on. api: the API service is (re)started too (setup). Alone (`units`) it adds a new timer
    to a server that is already set up, without cloning or building anything"""
    if os.name != 'posix' or os.geteuid() != 0: raise SystemExit('run as root to install the systemd units (setup: or pass --no-units)')
    fill = dict(user=user or 'root', env=S.get('EnvFile', '/etc/codemap/codemap.env'), py=PY, script=os.path.abspath(__file__),
                minutes=S.get('WatchMinutes', 15), jira_minutes=S.get('JiraMinutes', 5), daily=S.get('DailyTime', '19:00'), api=os.path.join(HERE, 'codemap_api.py'),
                root=ROOT, publish=S.get('Publish') or ROOT, morning=S.get('PubTime', '06:00 Europe/Istanbul'),
                preprod=S.get('PreprodTime', '17:00 Europe/Istanbul'), tool=TOOL, gorsel=GORSEL,
                benv=S.get('BrowserEnv', '/etc/codemap/tarayici.env'), image=S.get('BrowserImage', 'atlas-tarayici:1'))
    import pwd
    u = pwd.getpwnam(fill['user']); fill.update(uid=u.pw_uid, gid=u.pw_gid)
    os.makedirs(GORSEL, exist_ok=True); os.chown(GORSEL, u.pw_uid, u.pw_gid)
    for name, body in UNITS.items():
        open(os.path.join('/etc/systemd/system', name), 'w').write(body.format(**fill))
    old = '/etc/systemd/system/atlas-tarayici.service'                # the one container of all roles (before 16.11.2026)
    if os.path.exists(old):
        subprocess.run(['systemctl', 'stop', 'atlas-tarayici.service'], capture_output=True); os.remove(old)
    # the job's user may start and stop the browser containers, and nothing else
    os.makedirs('/etc/polkit-1/rules.d', exist_ok=True)
    open('/etc/polkit-1/rules.d/50-atlas-tarayici.rules', 'w').write(
        '// Atlas (codemap_server.py units): the job user starts and stops the browser containers (atlas-tarayici@<rol>) itself\n'
        'polkit.addRule(function (action, subject) {\n'
        f'  if (action.id == "org.freedesktop.systemd1.manage-units" && subject.user == "{fill["user"]}") {{\n'
        '    var unit = action.lookup("unit"), verb = action.lookup("verb");\n'
        '    if (/^atlas-tarayici@[a-z0-9_]+\\.service$/.test(unit) && (verb == "start" || verb == "stop")) return polkit.Result.YES;\n'
        '  }\n});\n')
    for d in (BROWSER_USE,): os.makedirs(d, exist_ok=True); os.chown(d, u.pw_uid, u.pw_gid)
    subprocess.run(['systemctl', 'daemon-reload'], check=True)
    os.makedirs(os.path.join(STATE, 'test-sira'), exist_ok=True); os.chown(os.path.join(STATE, 'test-sira'), u.pw_uid, u.pw_gid)
    subprocess.run(['systemctl', 'enable', '--now', 'codemap-watch.timer', 'codemap-jira.timer', 'codemap-daily.timer', 'codemap-morning.timer', 'codemap-preprod.timer',
                    'codemap-test.path'], check=True)
    if not api: log(f"units written, timers on: watch ({fill['minutes']} min), Jira ({fill['jira_minutes']} min), daily (Mon..Fri {fill['daily']}), morning ({fill['morning']}), preprod ({fill['preprod']}); the API service left as it is"); return 0
    if len(os.environ.get('CODEMAP_API_KEY', '')) >= 24:
        subprocess.run(['systemctl', 'enable', 'codemap-api.service'], check=True)
        subprocess.run(['systemctl', 'restart', 'codemap-api.service'], check=True); log(f"API started on 127.0.0.1:{S.get('ApiPort', 8770)}")
    else: log('WARNING: CODEMAP_API_KEY not set (24+ chars); the API for Merkez is not started')
    log(f"units installed: codemap-watch.timer ({fill['minutes']} min), codemap-daily.timer (Mon..Fri {fill['daily']}), codemap-morning.timer ({fill['morning']}), codemap-preprod.timer ({fill['preprod']}), user {fill['user']}")
    return 0


def build_publish(_):
    build_maps(); publish(); return 0


def map_publish(_):
    """after a test record: only the Jira data file is written again and published (data_publish); if a job runs now, the flag stays for the next watch"""
    if S.get('TarayiciYerel'): log('yerel deneme: sayfa yayınlanmaz (codemap.py map)'); return 0
    if not get_lock(wait=240): log('another job is running; the next watch round rebuilds'); return 0   # a Jira round ends within about a minute and a half
    try:
        while os.path.exists(MAP_FLAG):          # a record written while the page was being exported sets the flag again
            os.remove(MAP_FLAG)
            try:
                data_publish()                   # a test record is in the Jira data file only
            except BaseException:                # failed or stopped (SIGTERM -> SystemExit): keep the request for the next watch
                open(MAP_FLAG, 'a').close(); raise
    finally: release_lock()
    return 0


def show_prompt(_):
    """what Claude would be told if the end-of-day job ran now; nothing is started and the pending commits stay"""
    W = claude_work(dry=True)
    print('\n' + (claude_prompt(W) if W else 'Bu akşam Claude için bekleyen iş yok; Claude çalışmaz.'))
    return 0


def main():
    global JOB
    ap = argparse.ArgumentParser(prog='codemap_server')
    sub = ap.add_subparsers(dest='job', required=True)
    s = sub.add_parser('setup'); s.add_argument('--no-units', action='store_true')
    sub.add_parser('watch'); sub.add_parser('jira')
    s = sub.add_parser('daily'); s.add_argument('--no-claude', action='store_true')
    sub.add_parser('publish'); sub.add_parser('build-publish'); sub.add_parser('map-publish'); sub.add_parser('morning'); sub.add_parser('preprod'); sub.add_parser('units')
    sub.add_parser('claude-prompt')
    s = sub.add_parser('guide'); s.add_argument('key'); s.add_argument('--app', default='cm')
    sub.add_parser('test-queue')
    s = sub.add_parser('browser-run'); s.add_argument('part')
    a = ap.parse_args()
    JOB = a.job
    if hasattr(signal, 'SIGTERM'): signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))   # systemd stop / timeout: the finally blocks free the lock
    try:
        return {'setup': setup, 'watch': watch, 'jira': jira_round, 'daily': daily, 'publish': lambda _: publish() or 0, 'build-publish': build_publish, 'map-publish': map_publish,
                'morning': morning, 'preprod': preprod, 'units': lambda _: install_units(S.get('RunAs') or ''), 'claude-prompt': show_prompt, 'guide': guide, 'test-queue': test_queue, 'browser-run': browser_run}[a.job](a)
    except Exception as e:
        log(f'ERROR: {type(e).__name__}: {e}'); return 1


if __name__ == '__main__':
    sys.exit(main())
