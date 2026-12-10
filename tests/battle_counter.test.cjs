const {test}=require('node:test'),assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path');
const source=fs.readFileSync(path.join(__dirname,'../web/battle-counter.js'),'utf8');
const counterModule=import('data:text/javascript;base64,'+Buffer.from(source).toString('base64'));
const coords={top:[[.5,.18],[.5,.42],[.5,.63],[.5,.84]],down:[[.46,.28],[.40,.61],[.63,.62],[.63,.84]],middle:[[.50,.24],[.45,.49],[.59,.61],[.56,.84]]};
function skeleton(phase){const ps=Array.from({length:33},()=>({x:.5,y:.5,visibility:0}));[11,23,25,27].forEach((k,i)=>{const [x,y]=coords[phase][i];ps[k]={x,y,visibility:.97}});return ps}
function clip(assessPose,SquatCounter,frames){const c=new SquatCounter();let t=0,total=0;for(const value of frames){if(typeof value==='number'){t+=value;continue}const poses=value==='lost'?[]:value==='multi'?[skeleton('top'),skeleton('down')]:[skeleton(value)];total+=c.frame(assessPose(poses,640,480),t);t+=100}return total}
const full=['top','top','top','middle','middle','middle','down','down','down','middle','middle','middle','top','top','top'];
test('one count per full cycle and none while standing',async()=>{const {assessPose,SquatCounter}=await counterModule;assert.equal(clip(assessPose,SquatCounter,full),1);assert.equal(clip(assessPose,SquatCounter,[...full,...full,...Array(40).fill('top')]),2);assert.equal(clip(assessPose,SquatCounter,Array(40).fill('top')),0)});
test('shallow, fast, out-of-frame, multiple people and camera gaps do not count',async()=>{const {assessPose,SquatCounter}=await counterModule;
 for(const frames of [full.map(p=>p==='down'?'middle':p),['top','top','top','down','down','down','top','top','top'],[...full.slice(0,9),'lost',...full.slice(9)],[...full.slice(0,9),'multi',...full.slice(9)],[...full.slice(0,9),1200,...full.slice(9)]])assert.equal(clip(assessPose,SquatCounter,frames),0);
});
test('pose diagnostics reject weak visibility and frontal stance',async()=>{const {assessPose}=await counterModule;const lost=skeleton('top');lost[27].visibility=.25;assert.match(assessPose([lost],640,480).hint,/Thiếu/);
 const front=skeleton('top');front[12]={x:.7,y:.18,visibility:.97};assert.match(assessPose([front],640,480).hint,/Quay ngang/);assert.match(assessPose([],640,480).hint,/Chưa thấy/);
});
