'use strict';
// Only public JSON from the fixed, user-authorized GitHub repository. Never execute it.
const SOURCE='https://raw.githubusercontent.com/phoenixfalcoverse-sys/javguru-catalog-b59dc5/main/reviewed.json';
function createRemoteCatalog({validate,fetcher=fetch,intervalMs=300000,maxBytes=64*1024*1024}){
 let latest=null,next=0,pending=null;
 function refreshIfDue(){
  if(pending||Date.now()<next)return pending;
  next=Date.now()+intervalMs;
  pending=(async()=>{
   const r=await fetcher(SOURCE,{redirect:'manual',headers:{'Accept':'application/json'},signal:AbortSignal.timeout(45000)});
   if(!r.ok)throw Error(`catalog HTTP ${r.status}`);
   if(Number(r.headers.get('content-length')||0)>maxBytes){await r.body?.cancel();throw Error('catalog too large')}
   const reader=r.body.getReader(),chunks=[];let total=0;
   for(;;){const {done,value}=await reader.read();if(done)break;total+=value.length;if(total>maxBytes){await reader.cancel();throw Error('catalog too large')}chunks.push(value)}
   const parsed=JSON.parse(Buffer.concat(chunks).toString('utf8'));const items=validate(parsed);
   if(!items.length)throw Error('catalog is empty or invalid');latest=items;
  })().catch(e=>console.error('Remote catalog refresh failed:',e.message)).finally(()=>{pending=null});
  return pending;
 }
 return {refreshIfDue,current:()=>latest};
}
module.exports={createRemoteCatalog,SOURCE};
