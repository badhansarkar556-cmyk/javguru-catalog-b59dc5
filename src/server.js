'use strict';
const http=require('node:http'),fs=require('node:fs'),path=require('node:path');
const resolver=require('./resolver');
const {makeProxy}=require('./hls-proxy');
const {accept}=require('./screen');
const dataPath=path.join(__dirname,'..','reviewed.json');
let cacheFile=null,cacheKey='',cacheItems=null;
function load(filename=dataPath){
 const isDefault=filename===dataPath,stat=isDefault?fs.statSync(filename):null,key=isDefault?`${stat.mtimeMs}:${stat.size}`:'';
 if(isDefault&&cacheFile===filename&&cacheKey===key&&cacheItems)return cacheItems;
 const a=JSON.parse(fs.readFileSync(filename,'utf8'));const filtered=filterEntries(a);
 if(isDefault){cacheFile=filename;cacheKey=key;cacheItems=filtered;}return filtered;
}
function filterEntries(a){if(!Array.isArray(a))throw Error('Invalid catalog array');
 const seen=new Set();return a.filter(x=>{
  try {const u=resolver.safeUrl(x.page,resolver.isSite);if(!/^[A-Za-z0-9_-]{1,80}$/.test(x.id)||seen.has(x.id)||typeof x.name!=='string'||!x.name.trim()||x.name.length>300||u.pathname==='/searcho/'||![x.name,x.page,x.description||''].every(accept)||!((x.review?.adultCastEvidenceReviewed===true&&x.review?.adultScenarioEvidenceReviewed===true)||x.review?.screening==='title-only')||typeof x.review?.evidence!=='string'||x.review.evidence.trim().length<20)return false;
   if(x.poster){const p=new URL(x.poster);if(p.protocol!=='https:'||p.username||p.password||p.port||!['cdn.javguru.cc','jav.guru'].includes(p.hostname))return false;}
   seen.add(x.id);return true;
  }catch{return false}
 });
}
const manifest={id:'org.example.javguru.reviewed.prototype',version:'0.6.0',name:'JAV.Guru filtered prototype',description:'Partial catalog; some entries are keyword-filtered only, not age or scene verified. Experimental streaming.',resources:['catalog','meta','stream'],types:['movie'],idPrefixes:['javguru:'],catalogs:[{type:'movie',id:'reviewed',name:'Filtered titles (partial)',extra:[{name:'skip',isRequired:false},{name:'search',isRequired:false}]}]};
function titleOnly(name){return name.replace(/^\s*\[[A-Z]{1,16}-\d+\]\s*/i,'').replace(/^\s*[A-Z]{1,16}-\d+\s*[—–-]\s*/i,'').trim()||name;}
function meta(x){return {id:'javguru:'+x.id,type:'movie',name:titleOnly(x.name),...(x.poster?{poster:x.poster}:{}),...(x.description?{description:x.description}:{})};}
function send(res,status,data){res.writeHead(status,{'Content-Type':'application/json; charset=utf-8','Access-Control-Allow-Origin':'*','Cache-Control':'no-store','X-Content-Type-Options':'nosniff'});res.end(JSON.stringify(data));}
function createHandler(options={}){
 const remote=!options.getItems&&process.env.NODE_ENV==='production'?require('./remote-catalog').createRemoteCatalog({validate:filterEntries}):null;
 const getItems=options.getItems||(()=>{if(remote){remote.refreshIfDue();return remote.current()||load()}return load()}), resolve=options.resolve||resolver.resolve;
 const cache=new Map(),pending=new Map(), proxy=options.proxy||makeProxy();
 function baseUrl(req){const configured=options.publicBaseUrl||process.env.PUBLIC_BASE_URL||(process.env.NODE_ENV==='production'?require('../beamup-public.json').publicBaseUrl:'');if(configured){let u=new URL(configured);if(!['http:','https:'].includes(u.protocol)||u.username||u.password||u.search||u.hash||u.pathname!=='/')throw Error('Invalid public URL');return u.origin;}let host=req.headers.host||'';if(!/^[a-zA-Z0-9.-]+(?::[0-9]{1,5})?$/.test(host))throw Error('Invalid host');let scheme=String(req.headers['x-forwarded-proto']||'').split(',')[0].trim()==='https'?'https':'http';return scheme+'://'+host;}
 async function streamFor(item){
  const hit=cache.get(item.id);if(hit&&hit.page===item.page&&hit.until>Date.now())return hit.value;
  if(pending.has(item.id))return pending.get(item.id);
  const p=resolve(item.page).then(value=>{cache.set(item.id,{page:item.page,value,until:Date.now()+120000});if(cache.size>256)cache.delete(cache.keys().next().value);return value}).finally(()=>pending.delete(item.id));pending.set(item.id,p);return p;
 }
 return async function(req,res){try{
 const raw=new URL(req.url,'http://localhost').pathname;
 if(raw.startsWith('/hls/'))return proxy.handler(req,res,baseUrl(req),raw.slice(5));
 if(req.method==='OPTIONS'){res.writeHead(204,{'Access-Control-Allow-Origin':'*','Access-Control-Allow-Methods':'GET, OPTIONS'});return res.end()} if(req.method!=='GET')return send(res,405,{error:'Method not allowed'});
 if(raw==='/manifest.json')return send(res,200,manifest);if(raw==='/health')return send(res,200,{ok:true});
 const items=getItems();let m=raw.match(/^\/catalog\/movie\/reviewed(?:\/([^/]+))?\.json$/);
 if(m){const opts=new URLSearchParams(m[1]||'');for(const key of opts.keys())if(!['skip','search'].includes(key))return send(res,400,{error:'Unsupported extra'});const skip=opts.get('skip')||'0';if(!/^\d{1,7}$/.test(skip))return send(res,400,{error:'Invalid skip'});let q=(opts.get('search')||'').trim().toLocaleLowerCase();if(q.length>100)return send(res,400,{error:'Search too long'});return send(res,200,{metas:items.filter(x=>!q||x.name.toLocaleLowerCase().includes(q)||x.id.toLocaleLowerCase().includes(q)).slice(Number(skip),Number(skip)+100).map(meta)});}
 const p=decodeURIComponent(raw);m=p.match(/^\/(meta|stream)\/movie\/javguru:([A-Za-z0-9_-]{1,80})\.json$/);if(!m)return send(res,404,{error:'Not found'});const entry=items.find(x=>x.id===m[2]);
 if(!entry)return send(res,200,m[1]==='meta'?{meta:null}:{streams:[]});if(m[1]==='meta')return send(res,200,{meta:meta(entry)});
 try {const stream=await streamFor(entry);return send(res,200,{streams:[{name:'JAV.Guru',description:'Experimental HLS',url:proxy.link(baseUrl(req),stream.url,stream.referer,Date.now()+6*3600*1000),behaviorHints:{notWebReady:true}}]});}catch(e){console.error('Stream resolution failed:',e.message);return send(res,200,{streams:[]});}
 }catch(e){console.error(e.message);if(!res.headersSent)send(res,500,{error:'Internal error'});else res.end();}};
}
const handler=createHandler();if(require.main===module)http.createServer(handler).listen(Number(process.env.PORT)||7000,'0.0.0.0',()=>console.log('Reviewed prototype listening'));
module.exports={handler,createHandler,load,filterEntries,meta,manifest,titleOnly};
