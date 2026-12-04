'use strict';
const crypto=require('node:crypto');const {Readable}=require('node:stream');const {pipeline}=require('node:stream/promises');const {safeUrl,isMedia,isEmbed}=require('./resolver');
function makeProxy(secret=crypto.randomBytes(32),fetcher=fetch){
 function token(data){const value=Buffer.from(JSON.stringify(data)).toString('base64url');const sig=crypto.createHmac('sha256',secret).update(value).digest('base64url');return value+'.'+sig;}
 function parse(s){if(s.length>8192)throw Error('Token too long');let [v,sig,...extra]=s.split('.');if(!v||!sig||extra.length)throw Error('Malformed token');let expected=crypto.createHmac('sha256',secret).update(v).digest();let given=Buffer.from(sig,'base64url');if(given.length!==expected.length||!crypto.timingSafeEqual(given,expected))throw Error('Invalid signature');let data=JSON.parse(Buffer.from(v,'base64url').toString());if(!Number.isSafeInteger(data.exp)||data.exp<Date.now()||data.exp>Date.now()+8*3600*1000)throw Error('Expired token');safeUrl(data.url,isMedia);safeUrl(data.ref,isEmbed);return data;}
 function link(base,url,ref,exp){safeUrl(url,isMedia);safeUrl(ref,isEmbed);const pathname=new URL(url).pathname.toLowerCase();const ext=pathname.match(/\.(m3u8|ts|key|m4s|mp4)$/)?.[1]||'bin';return base+'/hls/'+token({url,ref,exp})+'.'+ext;}
 function rewrite(text,original,base,ref,exp){if(!text.startsWith('#EXTM3U'))throw Error('Invalid playlist');return text.split(/\r?\n/).map(line=>{
  if(!line)return line;
  if(line.startsWith('#'))return line.replace(/URI="([^"]+)"/g,(_,uri)=>'URI="'+link(base,new URL(uri,original).href,ref,exp)+'"');
  return link(base,new URL(line.trim(),original).href,ref,exp);
 }).join('\n');}
 async function handler(req,res,base,raw){
  let d;try{d=parse(raw.replace(/\.(m3u8|ts|key|m4s|mp4|bin)$/,''))}catch{return fail(res,403,'Invalid or expired stream link')}
  if(!['GET','HEAD'].includes(req.method))return fail(res,405,'Method not allowed');
  const range=req.headers.range;if(range&&!/^bytes=\d*-\d*$/.test(range))return fail(res,416,'Invalid range');
  const controller=new AbortController(),timer=setTimeout(()=>controller.abort(),20000);res.on('close',()=>controller.abort());
  try{
   const headers={'User-Agent':'Mozilla/5.0',Referer:d.ref};if(range)headers.Range=range;
   let upstream=await fetcher(d.url,{method:req.method,headers,redirect:'manual',signal:controller.signal});
   if(!upstream.ok||upstream.status===206&&!range)throw Error('Upstream HTTP '+upstream.status);
   let isPlaylist=new URL(d.url).pathname.toLowerCase().endsWith('.m3u8');
   if(isPlaylist&&req.method==='GET'){
    let text='';for await(const b of upstream.body){text+=Buffer.from(b).toString('utf8');if(text.length>2_000_000)throw Error('Playlist too large');}
    let out=rewrite(text,d.url,base,d.ref,d.exp);res.writeHead(200,{'Content-Type':'application/vnd.apple.mpegurl','Access-Control-Allow-Origin':'*','Cache-Control':'no-store','X-Content-Type-Options':'nosniff'});return res.end(out);
   }
   let h={'Access-Control-Allow-Origin':'*','Cache-Control':'no-store','X-Content-Type-Options':'nosniff'};for(let k of ['content-type','content-length','content-range','accept-ranges']){let v=upstream.headers.get(k);if(v)h[k]=v;}
   res.writeHead(upstream.status,h);if(req.method==='HEAD'||!upstream.body)return res.end();await pipeline(Readable.fromWeb(upstream.body),res);
  }catch(e){if(!res.headersSent)fail(res,502,'Upstream stream unavailable');else if(!res.writableEnded)res.destroy();}finally{clearTimeout(timer)}
 }
 return {link,parse,rewrite,handler};
}
function fail(res,status,message){res.writeHead(status,{'Content-Type':'text/plain','Access-Control-Allow-Origin':'*','Cache-Control':'no-store'});res.end(message);}
module.exports={makeProxy};
