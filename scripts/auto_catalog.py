#!/usr/bin/env python3
"""Best-effort, resumable proxy pool catalog updater (optional deployment)."""
import argparse, concurrent.futures, ipaddress, os, random, re, sqlite3, subprocess, sys, time
from urllib.parse import urlparse
import requests
from extract_listing import extract
import proxy_pool
ROOT=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RESEARCH=os.path.join(ROOT,'research'); DB=os.path.join(RESEARCH,'quarantine.sqlite3')
POOL=os.path.join(RESEARCH,'proxycheck','verified.txt'); STATE=os.path.join(RESEARCH,'proxycheck','pool-state.json'); MAX_PAGE=5816
FEEDS=['https://raw.githubusercontent.com/proxifly/free-proxy-list/main/proxies/protocols/http/data.txt','https://raw.githubusercontent.com/TheSpeedX/PROXY-List/master/http.txt','https://raw.githubusercontent.com/databay-labs/free-proxy-list/master/http.txt','https://raw.githubusercontent.com/proxy4parsing/proxy-list/main/http.txt']
def log(*x):print(time.strftime('%Y-%m-%d %H:%M:%S'),*x,flush=True)
def initialize_db():
 os.makedirs(os.path.dirname(DB),exist_ok=True)
 con=sqlite3.connect(DB)
 try:
  con.execute('CREATE TABLE IF NOT EXISTS pages (page INTEGER PRIMARY KEY, count INTEGER NOT NULL, filtered INTEGER NOT NULL)')
  con.execute('CREATE TABLE IF NOT EXISTS cover_pages (page INTEGER PRIMARY KEY)')
  con.execute('CREATE TABLE IF NOT EXISTS candidates (url TEXT PRIMARY KEY, name TEXT NOT NULL, page INTEGER NOT NULL, status TEXT NOT NULL DEFAULT "UNREVIEWED", poster TEXT)')
  if 'poster' not in {x[1] for x in con.execute('PRAGMA table_info(candidates)')}:con.execute('ALTER TABLE candidates ADD COLUMN poster TEXT')
  con.commit()
 finally:con.close()
def missing_pages(cap=1):
 if not os.path.exists(DB):return list(range(1,min(cap,MAX_PAGE)+1))
 con=sqlite3.connect('file:'+DB+'?mode=ro',uri=True)
 try:
  exists=con.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='cover_pages'").fetchone()
  done={x[0] for x in con.execute('SELECT page FROM cover_pages')} if exists else set()
 finally:con.close()
 return [p for p in range(1,MAX_PAGE+1) if p not in done][:cap]
def save_verified(results):
 con=sqlite3.connect(DB);saved=set()
 try:
  for proxy,status,page,content in results:
   if status!='ok':continue
   rows,rejected,total=extract(content,page)
   if not total:continue
   con.executemany('INSERT INTO candidates(url,name,page,poster) VALUES(?,?,?,?) ON CONFLICT(url) DO UPDATE SET name=excluded.name,poster=COALESCE(excluded.poster,candidates.poster)',rows)
   con.execute('INSERT OR REPLACE INTO pages VALUES(?,?,?)',(page,len(rows),rejected));con.execute('INSERT OR IGNORE INTO cover_pages(page) VALUES(?)',(page,));saved.add(page)
  con.commit()
 finally:con.close()
 return len(saved)
def round_robin_unique(groups,cap):
 groups=[iter(group) for group in groups];out=[];seen=set()
 while groups and len(out)<cap:
  active=[]
  for group in groups:
   while True:
    value=next(group,None)
    if value is None:break
    if value not in seen:
     seen.add(value);out.append(value);active.append(group);break
   if len(out)>=cap:break
  groups=active
 return out
def get_candidates(cap,state=None):
 groups=[];s=requests.Session()
 try:
  for url in FEEDS:
   raw=[]
   try:
    with s.get(url,timeout=(5,12),allow_redirects=False,stream=True) as r:
     if r.status_code!=200:continue
     content=bytearray()
     for chunk in r.iter_content(65536):
      content.extend(chunk)
      if len(content)>2_000_000:raise ValueError('feed too large')
     for line in content.decode('utf-8','replace').splitlines():
      value=line.strip().removeprefix('http://');m=re.fullmatch(r'(\d+\.\d+\.\d+\.\d+):(\d{1,5})',value)
      if m:
       try:
        if ipaddress.ip_address(m[1]).is_global and 0<int(m[2])<65536:raw.append(value)
       except ValueError:pass
   except (requests.RequestException,ValueError) as e:log('Feed unavailable:',type(e).__name__)
   raw=list(dict.fromkeys(raw));random.shuffle(raw)
   if raw:groups.append(raw)
 finally:s.close()
 log('Available proxy feeds:',len(groups),'of',len(FEEDS))
 state=state or {};now=int(time.time());prior=proxy_pool.select_prior(state,cap//3,now)
 fresh=round_robin_unique(groups,max(cap*3,cap));fresh=[p for p in fresh if state.get(p,{}).get('cool',0)<=now]
 result=list(dict.fromkeys(prior+fresh))[:cap];log('Recently successful proxies selected:',sum(p in prior for p in result));return result
def validate(item):
 proxy,page=item;s=requests.Session();s.trust_env=False
 try:
  url='https://jav.guru/' if page==1 else f'https://jav.guru/page/{page}/'
  with s.get(url,proxies={'https':'http://'+proxy},headers={'User-Agent':'Mozilla/5.0'},timeout=(5,8),verify=True,stream=True,allow_redirects=False) as r:
   if r.status_code!=200:return (proxy,str(r.status_code),page,b'')
   content=bytearray()
   for chunk in r.iter_content(65536):
    content.extend(chunk)
    if len(content)>2000000:return (proxy,'oversize',page,b'')
   rows,_,total=extract(content,page)
   return (proxy,'ok' if total else 'invalid',page,bytes(content) if total else b'')
 except requests.exceptions.SSLError:return (proxy,'tls-error',page,b'')
 except requests.RequestException:return (proxy,'network-error',page,b'')
def cmd(args,timeout=180,env=None):
 p=subprocess.run(args,cwd=ROOT,timeout=timeout,env=env,check=False)
 if p.returncode:raise RuntimeError('command failed: '+args[0]+' exit '+str(p.returncode))
def sync(deploy):
 cmd([sys.executable,'scripts/export_quarantine.py']);cmd(['node','scripts/import-catalog.js','0']);cmd(['npm','test'],timeout=120)
 if not deploy:return
 staged=subprocess.run(['git','diff','--cached','--name-only'],cwd=ROOT,text=True,capture_output=True,check=True).stdout.splitlines()
 if staged:raise RuntimeError('Refusing auto-deploy: another change is staged')
 cmd(['git','add','--','reviewed.json']);r=subprocess.run(['git','diff','--cached','--quiet'],cwd=ROOT)
 if r.returncode==0:log('No catalog changes to deploy');return
 if r.returncode!=1:raise RuntimeError('Unable to inspect staged catalog')
 cmd(['git','commit','-m','Update title-filtered catalog'],timeout=60)
 key=os.path.expanduser('~/.ssh/javguru_beamup_ed25519');known=os.path.expanduser('~/beamup-cli-work/known_hosts')
 if not os.path.isfile(key) or not os.path.isfile(known):raise RuntimeError('Deploy key or known-hosts file missing')
 env=os.environ.copy()
 for k in ('HTTP_PROXY','HTTPS_PROXY','ALL_PROXY','http_proxy','https_proxy','all_proxy'):env.pop(k,None)
 env['GIT_SSH_COMMAND']=f'ssh -i {key} -o IdentitiesOnly=yes -o UserKnownHostsFile={known} -o StrictHostKeyChecking=yes'
 cmd(['git','push','beamup','master'],timeout=300,env=env);log('Catalog deployed')
def collect_and_sync(deploy):
 # Pages saved by validation or earlier workers must be imported even if a later worker fails.
 env=os.environ.copy();env['CATALOG_PAGE_ATTEMPTS']='30'
 try:
  cmd([sys.executable,'scripts/crawl_proxy.py'],timeout=300,env=env)
 except (RuntimeError,subprocess.TimeoutExpired) as e:
  log('::warning::Proxy worker stopped; importing saved pages:',str(e))
 sync(deploy)
def main():
 parser=argparse.ArgumentParser();parser.add_argument('--deploy',action='store_true');parser.add_argument('--once',action='store_true');parser.add_argument('--pool-test-count',type=int,default=100);args=parser.parse_args()
 cap=max(1,min(150,args.pool_test_count));os.makedirs(os.path.dirname(POOL),exist_ok=True);initialize_db()
 while True:
  missing=missing_pages(cap)
  # Refresh the newest listings every round, even after historical coverage is complete.
  # Two independent proxies per recent page reduce the effect of a single dead proxy.
  pages=[p for p in range(1,11) for _ in range(2)]+missing
  page=missing[0] if missing else None
  log('Checking proxy pool; refreshing recent pages 1-10; next older page',page,'of',MAX_PAGE)
  state=proxy_pool.load(STATE);proxies=get_candidates(cap,state)
  with concurrent.futures.ThreadPoolExecutor(max_workers=10) as ex:results=list(ex.map(validate,list(zip(proxies,pages))))
  good=[p for p,status,_,_ in results if status=='ok'];counts={status:sum(1 for _,s,_,_ in results if s==status) for _,status,_,_ in results}
  proxy_pool.update(state,results);proxy_pool.save(STATE,state)
  if good:log('Verified pages saved directly:',save_verified(results))
  with open(POOL,'w') as f:f.write('\n'.join(good[:7])+'\n' if good else '')
  log('Proxy validation',counts,'usable',min(len(good),7))
  if good:collect_and_sync(args.deploy)
  else:log('::warning::No usable proxy this round; previous checkpoint retained')
  if args.once:return
  # Free proxies are unstable, and site 429s should not cause continuous hammering.
  log('Cooling down 15 minutes before next round; progress saved')
  time.sleep(900)
if __name__=='__main__':
 try:main()
 except KeyboardInterrupt:log('Stopped by operator')
 except Exception as e:log('Stopped:',type(e).__name__,str(e));sys.exit(1)
