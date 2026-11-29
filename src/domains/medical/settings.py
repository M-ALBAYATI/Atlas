"""Medical domain settings: the repos the graph reads (folder names under CODEMAP_REPOS_ROOT) and the app repo groups."""

APPS = ('cm', 'enabiz', 'mm', 'cmadmin')               # one folder per project: <app>/code, web, data, screenshots, guides
APP_TITLES = {'cm': 'AtlasPlus CM', 'enabiz': 'E-Nabız', 'mm': 'MM', 'cmadmin': 'CM Admin'}
REPOS = ('CM', 'KLN_DB', 'ENabizV3', 'ENabizFrontend', 'DEMO.MM.CP.2.0', 'DEMO.MM.CP.2.0.WEB', 'CmWebAdminPresentation', 'WebApi')
MM_REPOS = ('DEMO.MM.CP.2.0', 'DEMO.MM.CP.2.0.WEB')     # MM (Material Management): Demo.MM.* back end, DepoPlus web
AD_REPOS = ('CmWebAdminPresentation', 'WebApi')       # CM Admin: Angular front end, ASP.NET Core back end (WebApi / Application / Repositories)
AD_PRE = 'CMAdmin.'                                   # CM Admin back-end projects in the graph: WebApi -> CMAdmin.WebApi (bare names would be ambiguous)
# the short name the Jira tab shows on a commit of each repo (core/tools/jira_map.py)
REPO_LABELS = {'CM': 'CM', 'KLN_DB': 'DB', 'ENabizV3': 'E-Nabız', 'ENabizFrontend': 'E-Nabız', 'DEMO.MM.CP.2.0': 'MM Servis', 'DEMO.MM.CP.2.0.WEB': 'MM Web',
               'CmWebAdminPresentation': 'CM Admin UI', 'WebApi': 'CM Admin API'}
