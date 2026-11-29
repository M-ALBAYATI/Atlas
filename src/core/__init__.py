"""Code map package. Layers, lowest first:

  config, text                    settings, paths and text helpers
  parsers/                        one parser per language (C#, Razor / JS, Angular, PL/SQL)
  parse, db, build, resolve       files -> facts -> graph (SQLite)
  queries                         questions on the graph
  views/                          screen map, UI navigation map, display conditions, the HTML map
  apps/<app>/                     what only one app needs: cm, enabiz, mm, cmadmin
  tools/                          Jira items, screen guides (kılavuz)
  cli                             the command line (codemap.py)"""
