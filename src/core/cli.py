"""Command line: python codemap.py <command> (build, stats, find, up, down, table, rel, path, screen, nav, map and the data tools)."""
import argparse, importlib, sys

from core.build import build, print_stats
from core.config import EXT, MAP_OUT, REPOS
from core.db import connect
from core.queries import KIND_ALIAS, find_path, loc, neighbours, pick, rel_report, table_report, tree
from core.views.conditions import nav_report
from core.views.export import export_data, export_map
from core.views.screen import screen_report

import core.views.angular, domains.medical.cmadmin.code.nav     # their Nav classes add themselves to views.nav.NAV_TYPES


TOOLS = {   # data tools: python codemap.py <tool> [arguments]; each module's main(argv) does the work
    'cm-columns': 'domains.medical.cm.code.columns', 'cm-logs': 'domains.medical.cm.code.logs', 'cm-switches': 'domains.medical.cm.code.switches', 'ext-screens': 'domains.medical.cm.code.extscreens','en-columns': 'domains.medical.enabiz.code.columns', 'ad-columns': 'domains.medical.cmadmin.code.columns',
    'ad-shots': 'domains.medical.cmadmin.code.shots', 'mm-colusage': 'domains.medical.mm.code.colusage',
    'cm-process': 'domains.medical.cm.code.process', 'cm-usage': 'domains.medical.cm.code.usage',
    'bridge-cm': 'domains.medical.cm.code.bridge', 'bridge-en': 'domains.medical.enabiz.code.bridge', 'bridge-mm': 'domains.medical.mm.code.bridge',
    'bridge-ad': 'domains.medical.cmadmin.code.bridge', 'check': 'core.tools.check', 'jira': 'core.tools.jira', 'jira-zor': 'core.tools.jira_difficulty', 'jira-tur': 'core.tools.jira_type', 'jira-map': 'core.tools.jira_map', 'pub-days': 'core.tools.pub_days', 'pub-rel': 'core.tools.pub_releases', 'jira-risk': 'core.tools.jira_risk', 'guides': 'core.tools.guides', 'guide-web': 'core.tools.guide_web', 'guide-tara': 'core.tools.guide_tara', 'gecis': 'core.tools.gecis', 'genel': 'core.tools.genel'}


def main(argv=None):
    args = sys.argv[1:] if argv is None else argv
    if args and args[0] in TOOLS: return importlib.import_module(TOOLS[args[0]]).main(args[1:])
    ap = argparse.ArgumentParser(prog='codemap', description='Offline code graph: JS/Razor -> MVC -> WebAPI -> Utility -> DAL -> Oracle',
                                 epilog='data tools (python codemap.py <tool> ...): ' + ', '.join(TOOLS))
    sp = ap.add_subparsers(dest='cmd', required=True)
    b = sp.add_parser('build', help='parse changed files and rebuild the graph'); b.add_argument('--repo', action='append')
    b.add_argument('--full', action='store_true', help='reparse everything')
    sp.add_parser('stats')
    f = sp.add_parser('find'); f.add_argument('text'); f.add_argument('--kind'); f.add_argument('--cap', type=int, default=30)
    for c in ('callers', 'callees', 'down', 'up'):
        p = sp.add_parser(c); p.add_argument('node'); p.add_argument('--all', action='store_true', help='use every match')
        p.add_argument('--cap', type=int, default=40 if c in ('callers', 'callees') else 80)
        p.add_argument('--depth', type=int, default=12)
        p.add_argument('--tables', action='store_true', help='down: include tables ([R] read / [W] write)')
        p.add_argument('--cm-only', action='store_true', help=f'hide procs outside KLN_DB (marked "{EXT.strip()}")')
    p = sp.add_parser('table', help='who writes / reads a CM table, and from which screens')
    p.add_argument('node'); p.add_argument('--cap', type=int, default=40)
    g = p.add_mutually_exclusive_group(); g.add_argument('--writes', action='store_true'); g.add_argument('--reads', action='store_true')
    p = sp.add_parser('path'); p.add_argument('a'); p.add_argument('b')
    p = sp.add_parser('rel', help='table relations: declared FKs and join columns seen in PL/SQL')
    p.add_argument('node'); p.add_argument('--cap', type=int, default=30)
    p = sp.add_parser('screen', help='screen map: buttons/menus of a view or preset -> js fn -> web action -> procs -> tables')
    p.add_argument('node', nargs='?', default='--list', help='preset name from screens.json, a view, or --list')
    p.add_argument('--list', dest='node', action='store_const', const='--list')
    p.add_argument('--cap', type=int, default=600); p.add_argument('--grep', help='only elements whose label/section contains this')
    p.add_argument('--all', action='store_true', help='also elements hidden by the profile / preset hide_cond (e.g. nurse-only)')
    p.add_argument('--profile', type=int, help='GetProfileTypeId() to show: 1 hekim, 2 hemşire, 0 all (default: preset "profile", 1 for Doktor)')
    p = sp.add_parser('nav', help='UI navigation map: which screens / popups / tabs a user reaches from the main menu (no procs/tables)')
    p.add_argument('node', nargs='?', default='--list', help='preset name from screens.json (Doktor) or a view')
    p.add_argument('--list', dest='node', action='store_const', const='--list')
    p.add_argument('--depth', type=int, default=5); p.add_argument('--service', help='service name or code, e.g. Ortopedi, 25')
    p.add_argument('--all', action='store_true', help='also data-only actions as "işlem" leaves')
    p.add_argument('--profile', type=int, help='1 hekim, 2 hemşire, 0 all (default: preset profile, 1 for Doktor)')
    p.add_argument('--cap', type=int, default=1500)
    p.add_argument('--cond', action='store_true', help='display conditions ("çıkma şartı") under each node: what it checks, where the value is set, which procs')
    p = sp.add_parser('map', help='write an offline visual HTML map (screens -> procs -> CM tables)')
    p.add_argument('--out', default=MAP_OUT)
    p.add_argument('--hub', type=float, default=20, help='tables reached by more than this %% of screens are "common"')
    p.add_argument('--only', help='only the data files of these groups (e.g. jr): the page keeps its code and graph (a Jira round, a test record)')
    a = ap.parse_args(argv)
    if hasattr(sys.stdout, 'reconfigure'): sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    if a.cmd == 'build': return build(a.repo or REPOS, a.full)
    if a.cmd == 'map' and a.only: return export_data(a.out, [g.strip() for g in a.only.split(',') if g.strip()])
    db = connect()
    if not db.execute('SELECT 1 FROM nodes LIMIT 1').fetchone():
        print('graph is empty: run  python codemap.py build'); return 1
    if a.cmd == 'stats': return print_stats(db)
    if a.cmd == 'map': return export_map(db, a.out, a.hub)
    if a.cmd == 'rel': return rel_report(db, a.node, a.cap)
    if a.cmd == 'nav': return nav_report(db, a.node, a.depth, a.service, a.all, a.profile, a.cap, a.cond)
    if a.cmd == 'screen': return screen_report(db, a.node, a.cap, a.all, a.grep, a.profile)
    if a.cmd == 'find':
        k = KIND_ALIAS.get((a.kind or '').lower(), (a.kind or '').lower())
        rows = db.execute('SELECT kind, name, file, line FROM nodes WHERE lname LIKE ?' + (' AND kind=?' if k else '') +
                          ' ORDER BY length(name)', (f'%{a.text.lower()}%',) + ((k,) if k else ())).fetchall()
        for r in rows[:a.cap]: print(f'{r[0]} {r[1]}  {loc(r[2], r[3])}')
        if len(rows) > a.cap: print(f'... {len(rows) - a.cap} more')
        if not rows: print('no match')
        return
    if a.cmd == 'path':
        x, y = pick(db, a.a, False), pick(db, a.b, False)
        if x and y: find_path(db, x[0][0], y[0][0])
        return
    if a.cmd == 'table':
        rows = pick(db, a.node if ':' in a.node else 'table:' + a.node, False)
        if rows: table_report(db, rows, 'writes' if a.writes else 'reads' if a.reads else None, a.cap)
        return 0 if rows else 1
    rows = pick(db, a.node, a.all)
    if not rows: return 1
    if a.cmd in ('callers', 'callees'): neighbours(db, rows, a.cmd == 'callers', a.cap)
    else: tree(db, rows, a.cmd == 'up', a.depth, a.cap, a.tables, a.cm_only)
