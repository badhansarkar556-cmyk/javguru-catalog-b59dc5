'use strict';
// Explicit opt-in title-only catalog importer. Stops on rate limits and persists after every page.
const fs=require('node:fs'),path=require('node:path'),crypto=require('node:crypto');
const {parse}=require('./discover'),{accept}=require('../src/screen');
const root=path.join(__dirname,'..'), dest=path.join(root,'reviewed.json'), checkpoint=path.join(root,'research','import-checkpoint.json');
// Prior reviews found ambiguity or conflicts; numerical title ambiguity also withheld.
const denied=new Set(['asi-023','jur-933','jqj-019','ipzz-993','jur-961','jur-919','snos-513','jur-916']);
let records=JSON.parse(fs.readFileSync(dest)),byPage=new Map(records.map(x=>[x.page,x])),ids=new Set(records.map(x=>x.id));
function incorporate(rows){let added=0,posters=0,excluded=0;
 for(const row of rows){
  if(!row||typeof row.name!=='string'||typeof row.page!=='string'||!accept(row.name)||!accept(row.page)){excluded++;continue}
  let m=row.name.match(/^\[([A-Za-z]+-\d+)\]/), id=m?m[1].toLowerCase():crypto.createHash('sha256').update(row.page).digest('hex').slice(0,16);
  if(denied.has(id)){excluded++;continue} let existing=byPage.get(row.page);
  if(existing){if(row.poster&&!existing.poster){existing.poster=row.poster;posters++}continue}
  if(ids.has(id))continue;
  const x={id,name:row.name.slice(0,300),page:row.page,poster:row.poster||null,review:{screening:'title-only',evidence:'Listing title and URL keyword screening only. Cast, character ages and scenes have not been verified.'}};
  records.push(x);byPage.set(x.page,x);ids.add(id);added++;
 }
 return {added,posters,excluded};
}
function save(){const tmp=dest+'.tmp';fs.writeFileSync(tmp,JSON.stringify(records,null,2)+'\n');fs.renameSync(tmp,dest)}
async function main(){
 const seed=path.join(root,'research','quarantine-export.json');if(fs.existsSync(seed)){console.log('Quarantine',incorporate(JSON.parse(fs.readFileSync(seed))));save()}
 for(const f of ['home.html','page-2.html']){let p=path.join(root,'research',f);if(fs.existsSync(p)){console.log(f,incorporate(parse(fs.readFileSync(p,'utf8'))));save()}}
 let limit=Number(process.argv[2]||0);if(!Number.isInteger(limit)||limit<0||limit>5816)throw Error('Give an integer limit 0-5816');
 let cp=fs.existsSync(checkpoint)?JSON.parse(fs.readFileSync(checkpoint)):{nextPage:1};
 while(limit>0&&cp.nextPage<=5816){const page=cp.nextPage,url=page===1?'https://jav.guru/':`https://jav.guru/page/${page}/`;
  let response;try{response=await fetch(url,{redirect:'manual',signal:AbortSignal.timeout(15000),headers:{'User-Agent':'Mozilla/5.0'}})}catch(e){console.log('Stopped: network error page',page);break}
  if(!response.ok){console.log('Stopped: page',page,'HTTP',response.status,'retry-after',response.headers.get('retry-after')||'not specified');await response.body?.cancel();break}
  const length=Number(response.headers.get('content-length')||0);if(length>2000000){console.log('Stopped: oversized page',page);await response.body?.cancel();break}
  const reader=response.body.getReader();let chunks=[],size=0,tooLarge=false;for(;;){let {value,done}=await reader.read();if(done)break;size+=value.length;if(size>2000000){tooLarge=true;await reader.cancel();break}chunks.push(value)}if(tooLarge){console.log('Stopped: oversized page',page);break}
  let rows=parse(Buffer.concat(chunks).toString('utf8'));if(!rows.length){console.log('Stopped: invalid listing',page);break}
  console.log('Page',page,incorporate(rows));save();cp.nextPage++;fs.mkdirSync(path.dirname(checkpoint),{recursive:true});fs.writeFileSync(checkpoint,JSON.stringify(cp));limit--;if(limit>0)await new Promise(r=>setTimeout(r,3000));
 }
 const {load}=require('../src/server');const visible=load();console.log('Visible:',visible.length,'with poster:',visible.filter(x=>x.poster).length,'next page:',cp.nextPage,'(of ~5816).');
}
if(require.main===module)main().catch(e=>{console.error('Stopped:',e.message);process.exitCode=1});
module.exports={incorporate};
