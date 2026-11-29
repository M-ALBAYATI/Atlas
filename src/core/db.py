"""The graph database (SQLite): schema, connection and the meta key / value table."""
import os, sqlite3

from core.config import DB_PATH


SCHEMA = '''
CREATE TABLE IF NOT EXISTS meta(k TEXT PRIMARY KEY, v TEXT);
CREATE TABLE IF NOT EXISTS files(id INTEGER PRIMARY KEY, repo TEXT, path TEXT, mtime REAL, size INT, UNIQUE(repo, path));
CREATE TABLE IF NOT EXISTS defs(fid INT, kind TEXT, proj TEXT, cls TEXT, name TEXT, line INT, extra TEXT);
CREATE TABLE IF NOT EXISTS refs(fid INT, skind TEXT, sproj TEXT, scls TEXT, sname TEXT, rtype TEXT, a TEXT, b TEXT, c TEXT, line INT);
CREATE INDEX IF NOT EXISTS ix_defs ON defs(fid);
CREATE INDEX IF NOT EXISTS ix_refs ON refs(fid);
CREATE TABLE IF NOT EXISTS nodes(id INTEGER PRIMARY KEY, kind TEXT, name TEXT, lname TEXT, file TEXT, line INT);
CREATE TABLE IF NOT EXISTS edges(src INT, dst INT, type TEXT, exact INT, file TEXT, line INT);
'''
def connect():
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    db = sqlite3.connect(DB_PATH)
    db.executescript(SCHEMA)
    return db

def meta(db, k, v=None):
    if v is None:
        r = db.execute('SELECT v FROM meta WHERE k=?', (k,)).fetchone()
        return r[0] if r else None
    db.execute('INSERT OR REPLACE INTO meta VALUES(?,?)', (k, str(v)))
