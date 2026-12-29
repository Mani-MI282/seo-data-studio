import sqlite3, json
from pathlib import Path
from datetime import datetime
import pandas as pd

DATA=Path(__file__).resolve().parent.parent / 'data'; DATA.mkdir(exist_ok=True)
def conn():
 c=sqlite3.connect(DATA/'studio.sqlite3'); c.row_factory=sqlite3.Row; c.execute('PRAGMA foreign_keys=ON'); return c
def now(): return datetime.now().isoformat(timespec='seconds')
def init():
 with conn() as c:
  c.executescript('''CREATE TABLE IF NOT EXISTS projects(id INTEGER PRIMARY KEY,name TEXT NOT NULL,domain TEXT,client TEXT,created TEXT);
 CREATE TABLE IF NOT EXISTS snapshots(id INTEGER PRIMARY KEY,project INTEGER REFERENCES projects(id),name TEXT,kind TEXT,created TEXT,rows TEXT,filename TEXT);
 CREATE TABLE IF NOT EXISTS records(id INTEGER PRIMARY KEY,project INTEGER REFERENCES projects(id),kind TEXT,payload TEXT,created TEXT);
 CREATE TABLE IF NOT EXISTS mappings(id INTEGER PRIMARY KEY,project INTEGER REFERENCES projects(id),name TEXT,payload TEXT);''')
def query(sql,args=()):
 with conn() as c: return [dict(r) for r in c.execute(sql,args).fetchall()]
def execute(sql,args=()):
 with conn() as c: return c.execute(sql,args).lastrowid
def save_snapshot(p,name,kind,df,filename):
 return execute('INSERT INTO snapshots(project,name,kind,created,rows,filename) VALUES(?,?,?,?,?,?)',(p,name,kind,now(),df.to_json(orient='table',force_ascii=False,date_format='iso'),filename))
def load_snapshot(id):
 from io import StringIO
 r=query('SELECT * FROM snapshots WHERE id=?',(id,))[0]
 return pd.read_json(StringIO(r['rows']),orient='table')
def add_record(p,kind,payload): return execute('INSERT INTO records(project,kind,payload,created) VALUES(?,?,?,?)',(p,kind,json.dumps(payload,ensure_ascii=False),now()))
def records(p,kind):
 return [dict(id=r['id'],created=r['created'],**json.loads(r['payload'])) for r in query('SELECT * FROM records WHERE project=? AND kind=? ORDER BY id DESC',(p,kind))]
