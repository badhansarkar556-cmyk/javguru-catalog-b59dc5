"""Short-lived, host-specific health data for public IP:port proxies; no credentials."""
import ipaddress,json,os,re,time
TTL=6*3600;MAX_ITEMS=500
def valid_proxy(value):
 if not isinstance(value,str):return False
 m=re.fullmatch(r'(\d+\.\d+\.\d+\.\d+):(\d{1,5})',value)
 if not m:return False
 try:return ipaddress.ip_address(m[1]).is_global and 0<int(m[2])<65536
 except ValueError:return False
def load(path,now=None):
 now=int(time.time() if now is None else now)
 try:
  if os.path.getsize(path)>1_000_000:return {}
  with open(path,encoding='utf-8') as f:data=json.load(f)
  records=data.get('proxies',[]) if isinstance(data,dict) else []
 except (OSError,ValueError,TypeError):return {}
 if not isinstance(records,list):return {}
 out={}
 for x in records[:1000]:
  if not isinstance(x,dict) or not valid_proxy(x.get('proxy')):continue
  try:
   seen=int(x.get('seen',0));last_ok=int(x.get('last_ok',0));streak=max(0,min(int(x.get('streak',0)),20));cool=max(0,min(int(x.get('cool',0)),now+3600));ok=max(0,min(int(x.get('ok',0)),10000));fail=max(0,min(int(x.get('fail',0)),10000))
  except (TypeError,ValueError,OverflowError):continue
  if seen>now+60 or seen<now-TTL or last_ok>now+60:continue
  out[x['proxy']]={'proxy':x['proxy'],'seen':seen,'last_ok':last_ok,'streak':streak,'cool':cool,'ok':ok,'fail':fail}
 return out
def select_prior(state,cap,now=None):
 now=int(time.time() if now is None else now)
 usable=[x for x in state.values() if x['last_ok']>=now-TTL and x['last_ok']>0 and x['cool']<=now]
 usable.sort(key=lambda x:(x['ok']/(x['ok']+x['fail']+1),x['last_ok']),reverse=True)
 return [x['proxy'] for x in usable[:cap]]
def update(state,results,now=None):
 now=int(time.time() if now is None else now)
 for row in results:
  if len(row)<2:continue
  proxy,status=row[:2]
  if not valid_proxy(proxy):continue
  x=state.setdefault(proxy,{'proxy':proxy,'seen':now,'last_ok':0,'streak':0,'cool':0,'ok':0,'fail':0});x['seen']=now
  if status=='ok':x['ok']+=1;x['last_ok']=now;x['streak']=0;x['cool']=0
  else:
   x['fail']+=1;x['streak']=min(x['streak']+1,20)
   delay=([900,1800,3600][min(x['streak']-1,2)] if status in ('403','429') else [20,60,120,240][min(x['streak']-1,3)])
   x['cool']=now+delay
 return state
def save(path,state,now=None):
 now=int(time.time() if now is None else now);os.makedirs(os.path.dirname(path),exist_ok=True)
 rows=sorted((v for v in state.values() if v['seen']>=now-TTL),key=lambda v:(v['last_ok'],v['seen']),reverse=True)[:MAX_ITEMS]
 tmp=path+'.tmp'
 with open(tmp,'w',encoding='utf-8') as f:json.dump({'proxies':rows},f,separators=(',',':'))
 os.replace(tmp,path)
