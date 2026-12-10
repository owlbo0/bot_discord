const {chromium}=require(process.env.QA_PLAYWRIGHT||'playwright');
const assert=require('node:assert/strict'), crypto=require('node:crypto'),fs=require('node:fs');
const base='http://127.0.0.1:'+(process.env.PREVIEW_PORT||'18761');
const link=(id,page)=>{const payload=`${id}.${Math.floor(Date.now()/1000)+120}`;return `${base}/${page}?token=${payload}.${crypto.createHmac('sha256','preview-loopback-only').update(payload).digest('base64url')}`};
async function browser(){return chromium.launch({executablePath:process.env.QA_BROWSER,headless:true})}
async function main(){const b=await browser();try{
 const stage=process.argv[2]||'before'; const pages=stage==='before'?['dashboard','streak','calendar','record','meal','guide']:['note','battle-gym'];
 fs.mkdirSync(`samples/growth-${stage}`,{recursive:true});
 for(const [layout,size] of Object.entries({desktop:{width:1440,height:1000},mobile:{width:390,height:844}})){
  const p=await b.newPage({viewport:size,animations:'disabled'});
  await p.route('**/*',r=>r.request().url().startsWith(base)?r.continue():r.abort());
  for(const name of pages){const url=link(111,name)+(name==='record'?'#gym':'');const response=await p.goto(url,{waitUntil:'networkidle'});assert.equal(response.status(),200,name);await p.screenshot({path:`samples/growth-${stage}/${name}-${layout}.png`,fullPage:true,animations:'disabled'});}
  await p.close();
 }
 console.log(`Captured ${pages.length*2} screenshots (${stage}, local fixture)`);
}finally{await b.close()}}
if(require.main===module)main().catch(e=>{console.error(e);process.exitCode=1});
module.exports={browser,link,base};
