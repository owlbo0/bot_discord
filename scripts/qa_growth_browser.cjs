const assert=require('node:assert/strict');
const {chromium}=require(process.env.QA_PLAYWRIGHT||'playwright');
const {link,base}=require('./qa_growth_capture.cjs');
const model=`export const FilesetResolver={forVisionTasks:async()=>({})};
export const PoseLandmarker={createFromOptions:async()=>({close(){},detectForVideo(video,t){
 const x=(t%2200), phase=x<480||x>1690?'top':x>760&&x<1340?'down':'middle';
 const coords={top:[[.5,.18],[.5,.42],[.5,.63],[.5,.84]],down:[[.46,.28],[.40,.61],[.63,.62],[.63,.84]],middle:[[.50,.24],[.45,.49],[.59,.61],[.56,.84]]};
 const ps=Array.from({length:33},()=>({x:.5,y:.5,visibility:0}));[11,23,25,27].forEach((k,i)=>{const [x,y]=coords[phase][i];ps[k]={x,y,visibility:.97}});
 return {landmarks:[ps]};
}})};`;
async function main(){const b=await chromium.launch({executablePath:process.env.QA_BROWSER,headless:true,args:['--use-fake-device-for-media-stream','--use-fake-ui-for-media-stream']});try{
 const errors=[];
 async function open(uid,view){const c=await b.newContext({viewport:view});await c.route('**/*',r=>{const u=r.request().url();if(u.startsWith(base))return r.continue();if(u.endsWith('/vision_bundle.mjs'))return r.fulfill({contentType:'application/javascript',headers:{'Access-Control-Allow-Origin':'*'},body:model});return r.abort()});const p=await c.newPage();p.on('pageerror',e=>errors.push(e.message));await p.goto(link(uid,'dashboard'));assert.equal(new URL(p.url()).search,'');return [c,p]}
 const [ca,a]=await open(111,{width:1440,height:1000}),[cb,bp]=await open(222,{width:390,height:844});
 await a.click('.nav a[href^="/record"]');await a.fill('#waterAmount','250');await a.click('#saveWater');await a.waitForFunction(()=>document.querySelector('#waterStatus').textContent.includes('Đã cộng'));
 await a.click('.nav a[href^="/note"]');assert.ok(await bp.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
 for(const p of [a,bp])await p.click('.nav a[href^="/battle-gym"]');
 await a.click('#createButton');await a.locator('.battle-room-code').waitFor();const room=await a.locator('.battle-room-code').innerText();await bp.fill('#inviteCode',room);await bp.click('#joinButton');await bp.locator('.battle-room-code').waitFor();
 for(const p of [a,bp])await p.click('#startCamera');
 for(const p of [a,bp])await p.waitForFunction(()=>Number(document.querySelector('#repCount').textContent)>=1,null,{timeout:12000});
 await a.evaluate(()=>window.qaTrack=document.querySelector('video').srcObject.getVideoTracks()[0]);await a.click('#readyButton');await bp.click('#readyButton');
 for(const p of [a,bp])await p.waitForFunction(()=>document.querySelector('#roomPhase')?.textContent==='Đang thi',null,{timeout:14000});
 await bp.waitForFunction(()=>document.querySelector('#repLabel').textContent==='lượt trong trận'&&Number(document.querySelector('#repCount').textContent)>=2,null,{timeout:12000});
 const before=Number(await bp.locator('#repCount').innerText());await bp.reload();await bp.waitForFunction(n=>Number(document.querySelector('#repCount').textContent)>=n,before);assert.equal(await bp.evaluate(()=>document.querySelector('video').srcObject),null);await bp.click('#startCamera');
 await ca.setOffline(true);
 await a.waitForFunction(()=>window.qaTrack.readyState==='ended'&&document.querySelector('video').srcObject===null,null,{timeout:36000});
 await ca.setOffline(false);
 for(const p of [a,bp])await p.waitForFunction(()=>document.querySelector('#roomPhase')?.textContent==='Đã chốt',null,{timeout:13000});
 assert.match(await a.locator('#roomDetails').innerText(),/tự báo cáo/);assert.equal(await bp.evaluate(()=>document.querySelector('video').srcObject),null);
 assert.ok(await bp.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
 await a.screenshot({path:'samples/growth-after/battle-result-desktop.png',fullPage:true,animations:'disabled'});await bp.screenshot({path:'samples/growth-after/battle-result-mobile.png',fullPage:true,animations:'disabled'});
 await a.click('#sessionLogout');await a.waitForURL('**/dashboard');assert.match(await a.locator('body').innerText(),/hết hạn/);assert.deepEqual(errors,[]);
 console.log('PASS: live localhost browser, session/token exchange, Ghi nhận→Note, simulated camera readiness, 1v1, reload, offline at finish, server result, track release, mobile and logout. Synthetic video/landmarks only.');
}finally{await b.close()}}
main().catch(e=>{console.error(e);process.exitCode=1});
