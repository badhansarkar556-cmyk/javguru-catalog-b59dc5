'use strict';
const cheerio = require('cheerio');
const site = 'jav.guru';
function safeUrl(value, allowed) {
  const u = new URL(value);
  if (u.protocol !== 'https:' || u.username || u.password || u.port || !allowed(u.hostname.toLowerCase())) throw new Error('Unapproved destination');
  return u;
}
const isSite = h => h === site;
const isEmbed = h => h === 'maxstream.org';
const isMedia = h => /^s[0-9]+\.maxstream\.org$/.test(h);
function sourceIframes(html) {
  const urls = [];
  for (const m of html.matchAll(/"iframe_url"\s*:\s*"([A-Za-z0-9+/=]+)"/g)) {
    try { let u = safeUrl(Buffer.from(m[1], 'base64').toString('utf8'), isSite); if(u.pathname === '/searcho/') urls.push(u.href); } catch {}
  }
  return [...new Set(urls)];
}
function gatewayUrl(html) {
  const cfg = html.match(/window\.cfg\s*=\s*\{([\s\S]*?)\}/)?.[1];
  if (!cfg) throw new Error('Missing gateway config');
  const get = k => cfg.match(new RegExp('\\b'+k+"\\s*:\\s*'([^']+)'"))?.[1];
  const cid=get('cid'), base=get('base'), rtype=get('rtype');
  const raw=cfg.match(/keys\s*:\s*\[([^\]]+)\]/)?.[1] || '';
  const keys=[...raw.matchAll(/'([^']+)'/g)].map(x=>x[1]);
  if (!cid || !base || !/^[a-z]$/.test(rtype || '') || keys.length!==3 || keys.some(k=>!/^data-[a-z0-9]+$/.test(k))) throw new Error('Invalid gateway config');
  const $=cheerio.load(html); const node=$('[id]').filter((_,el)=>$(el).attr('id')===cid).first();
  const parts=keys.map(k=>node.attr(k)); if(parts.some(p=>!p || !/^[a-zA-Z0-9_-]+$/.test(p))) throw new Error('Missing gateway fields');
  const u=safeUrl(base,isSite); if(u.pathname!='/searcho/') throw new Error('Invalid gateway path');
  u.searchParams.set(rtype+'r',parts.join('').split('').reverse().join('')); return u.href;
}
function unpackPlayer(html) {
  const re=/return p}\('((?:\\.|[^'])*)',\s*(\d+),\s*(\d+),'([^']*)'\.split\('\|'\)\)\)/;
  const m=html.match(re); if(!m || Number(m[2])!==36 || Number(m[3])>5000) throw new Error('Unsupported player encoding');
  const dict=m[4].split('|'); let p=m[1].replace(/\\'/g,"'").replace(/\\\\/g,'\\');
  p=p.replace(/\b[0-9a-z]+\b/g, token=>{const i=parseInt(token,36); return dict[i] || token});
  const value=p.match(/\bfile\s*:\s*["']([^"']+)["']/)?.[1];
  const u=safeUrl(value,isMedia); if(!u.pathname.endsWith('.m3u8')) throw new Error('Not an HLS playlist'); return u.href;
}
async function request(url, allowed, referer) {
  let u=safeUrl(url,allowed);
  const r=await fetch(u,{redirect:'manual',signal:AbortSignal.timeout(10000),headers:{'User-Agent':'Mozilla/5.0','Referer':referer || 'https://jav.guru/'}});
  if (r.status>=300 && r.status<400) return {status:r.status,location:r.headers.get('location'),text:''};
  if(!r.ok) throw new Error('Upstream HTTP '+r.status);
  const size=Number(r.headers.get('content-length')||0);if(size>2_000_000) throw new Error('Response too large');
  let text='';for await(const b of r.body){text+=Buffer.from(b).toString('utf8');if(text.length>2_000_000) throw new Error('Response too large');} return {status:r.status,text};
}
async function resolve(page) {
  const u=safeUrl(page,isSite); if(u.pathname==='/searcho/') throw new Error('Expected a movie page');
  const doc=await request(u.href,isSite); const iframes=sourceIframes(doc.text); let errors=[];
  for(const frame of iframes.slice(0,8)) try {
    const g=await request(frame,isSite,u.href); const dest=gatewayUrl(g.text); const r=await request(dest,isSite,frame);
    if(!r.location) throw new Error('No player redirect'); const embed=safeUrl(new URL(r.location,dest).href,isEmbed);
    const e=await request(embed.href,isEmbed,frame); const media=unpackPlayer(e.text);
    const playlist=await request(media,isMedia,embed.href); if(!playlist.text.startsWith('#EXTM3U')) throw new Error('Invalid playlist');
    return {url:media,referer:embed.href};
  } catch(e) {errors.push(e.message)}
  throw new Error('No supported live player: '+errors.join('; ').slice(0,300));
}
module.exports={safeUrl,isSite,isEmbed,isMedia,sourceIframes,gatewayUrl,unpackPlayer,resolve};
