#!/usr/bin/env python3
"""Bounded/resumable listing collection; all results remain unreviewed quarantine."""
import concurrent.futures, html, ipaddress, json, os, re, sqlite3, sys, threading, time
from urllib.parse import urlparse
import requests
from extract_listing import extract, blocked
ROOT=os.path.abspath(os.path.join(os.path.dirname(__file__),'..'))
DIR=os.path.join(ROOT,'research'); DB=os.path.join(DIR,'quarantine.sqlite3'); POOL=os.path.join(DIR,'proxycheck','verified.txt')
MAX_PAGE=5816
MAX_ATTEMPTS=max(1,min(200,int(os.environ.get('CATALOG_PAGE_ATTEMPTS','30'))))
lock=threading.Lock();local=threading.local();os.makedirs(DIR,exist_ok=True)
con=sqlite3.connect(DB,check_same_thread=False);con.execute('PRAGMA journal_mode=DELETE');con.execute('CREATE TABLE IF NOT EXISTS pages (page INTEGER PRIMARY KEY, count INTEGER NOT NULL, filtered INTEGER NOT NULL)');con.execute('CREATE TABLE IF NOT EXISTS candidates (url TEXT PRIMARY KEY, name TEXT NOT NULL, page INTEGER NOT NULL, status TEXT NOT NULL DEFAULT "UNREVIEWED")');
if 'poster' not in {x[1] for x in con.execute('PRAGMA table_info(candidates)')}:con.execute('ALTER TABLE candidates ADD COLUMN poster TEXT')
con.execute('CREATE TABLE IF NOT EXISTS cover_pages (page INTEGER PRIMARY KEY)')
# Mark pages captured by the separate direct importer, if its checkpoint exists.
checkpoint=os.path.join(DIR,'import-checkpoint.json')
if os.path.isfile(checkpoint):
 try:
  next_direct=int(json.load(open(checkpoint)).get('nextPage',1))
  con.executemany('INSERT OR IGNORE INTO cover_pages(page) VALUES(?)',[(x,) for x in range(1,min(next_direct,MAX_PAGE+1))])
 except (OSError,ValueError,TypeError):pass
con.commit()
seed=os.path.join(DIR,'crawl-progress.json')
if os.path.exists(seed) and con.execute('SELECT COUNT(*) FROM pages').fetchone()[0]==0:
 data=json.load(open(seed));
 for x in data.get('candidates',[]):
  if not blocked.search(x.get('name','')+' '+x.get('page','')):con.execute('INSERT OR IGNORE INTO candidates(url,name,page) VALUES(?,?,?)',(x['page'],x['name'],0))
 for p in range(1,int(data.get('nextPage',1))):con.execute('INSERT OR IGNORE INTO pages VALUES(?,?,?)',(p,0,0))
 con.commit()
proxies=[]
for x in open(POOL):
 x=x.strip()
 try:
  host,port=x.rsplit(':',1)
  if ipaddress.ip_address(host).is_global and 0<int(port)<65536 and x not in proxies:proxies.append(x)
 except:continue
proxies=proxies[:7]
if not proxies:print('Stopped: no verified proxies',flush=True);sys.exit(1)
completed=set(r[0] for r in con.execute('SELECT page FROM cover_pages'));  todo=iter(p for p in range(1,MAX_PAGE+1) if p not in completed)
queue=[];assigned=0
def get_page():
 global assigned
 with lock:
  if assigned>=MAX_ATTEMPTS:return None
  page=queue.pop(0) if queue else next(todo,None)
  if page is not None:assigned+=1
  return page
def requeue(page):
 with lock:queue.append(page)
def worker(proxy):
 sess=requests.Session();sess.trust_env=False
 while True:
  page=get_page()
  if page is None:return 'completed'
  try:
   r=sess.get(f'https://jav.guru/page/{page}/',proxies={'https':'http://'+proxy},headers={'User-Agent':'Mozilla/5.0'},timeout=(5,10),allow_redirects=False,stream=True,verify=True)
   if r.status_code!=200:
    code=r.status_code;r.close();requeue(page);print('Proxy retired at page',page,'HTTP',code,flush=True);return 'http-'+str(code)
   content=bytearray()
   for chunk in r.iter_content(65536):
    content.extend(chunk)
    if len(content)>2_000_000:raise ValueError('too large')
   r.close();rows,rejected,total=extract(content,page)
   if total==0:requeue(page);print('Proxy retired: listing invalid at',page,flush=True);return 'invalid'
   with lock:
    con.executemany('INSERT INTO candidates(url,name,page,poster) VALUES(?,?,?,?) ON CONFLICT(url) DO UPDATE SET name=excluded.name,poster=COALESCE(excluded.poster,candidates.poster)',rows);con.execute('INSERT OR REPLACE INTO pages VALUES(?,?,?)',(page,len(rows),rejected));con.execute('INSERT OR IGNORE INTO cover_pages(page) VALUES(?)',(page,));con.commit();pc=con.execute('SELECT COUNT(*) FROM cover_pages').fetchone()[0];n=con.execute('SELECT COUNT(*) FROM candidates').fetchone()[0]
    if pc%10==0:print('Pages',pc,'of',MAX_PAGE,'quarantined candidates',n,flush=True)
  except (requests.RequestException,ValueError) as e:
   requeue(page);print('Proxy retired: failure at page',page,'type',type(e).__name__,'detail',str(e)[:180],flush=True);return 'failed'
  time.sleep(4)
print('Starting',len(proxies),'proxies; already saved pages:',len(completed),'total pages:',MAX_PAGE,'attempt cap:',MAX_ATTEMPTS,flush=True)
with concurrent.futures.ThreadPoolExecutor(max_workers=len(proxies)) as pool:
 results=list(pool.map(worker,proxies))
with lock:
 pages=con.execute('SELECT COUNT(*) FROM cover_pages').fetchone()[0];n=con.execute('SELECT COUNT(*) FROM candidates').fetchone()[0]
print('Stopped. Pages saved:',pages,'/',MAX_PAGE,'quarantined:',n,'worker results:',','.join(results),flush=True)
con.close()
