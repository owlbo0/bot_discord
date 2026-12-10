import {assessPose,SquatCounter} from '/battle-counter.js';

const tr=window.xyalliaTranslate,countLabel=window.xyalliaCount;
const $=id=>document.getElementById(id), el=(tag,text)=>Object.assign(document.createElement(tag),{textContent:text});
let data=JSON.parse($('battleData').textContent), anchor=performance.now(), busy=false, polling=false, authLost=false;
const query=new URLSearchParams(location.search), token=query.get('token');
const endpoint='/api/battle-gym'+(token?'?'+new URLSearchParams({token}):'');
const current=()=>data.rooms.find(r=>r.id===selected), me=r=>r?.players.find(p=>p.me);
const ongoing=r=>['waiting','countdown','running','reporting'].includes(r.state);
let selected=data.rooms.find(r=>r.id===query.get('room'))?.id||data.rooms.find(ongoing)?.id||null;
if(!selected&&query.get('room'))$('inviteCode').value=query.get('room').slice(0,12);
let stream=null, detector=null, generation=0, cameraLoading=false, raf=0, lastVideoTime=-1, lastInference=-Infinity;
let practice=0, practiceSeen=false, lastMode='', priorSide=null, autoScore='', lastState='';
const counter=new SquatCounter(), video=$('poseVideo'), canvas=$('poseOverlay');
const serverTime=()=>data.now+(performance.now()-anchor)/1000;
const names={waiting:'Đang chờ / tập thử',countdown:'Đếm ngược',running:'Đang thi',reporting:'Đã hết giờ · chờ kết quả',finished:'Đã chốt',cancelled:'Đã hủy'};
const reasons={waiting_timeout:'Phòng chờ đã hết hạn.',score_timeout:'Không đủ kết quả trong 3 phút.',left:'Có người rời phòng.',left_after_round:'Có người rời trước khi hai bên gửi điểm.'};
const draftKey=r=>`xyallia-battle-v1:${r.id}:${me(r)?.id}`;
let roundMemory={};
function localScore(r){try{return roundMemory[draftKey(r)]||JSON.parse(sessionStorage.getItem(draftKey(r))||'null')}catch(_){return roundMemory[draftKey(r)]||null}}
function saveLocal(r,reps){const key=draftKey(r), value={reps};roundMemory[key]=value;try{sessionStorage.setItem(key,JSON.stringify(value))}catch(_){}}
function clearLocal(r){if(!r)return;const key=draftKey(r);delete roundMemory[key];try{sessionStorage.removeItem(key)}catch(_){}}
function message(value,error=false){$('battleStatus').textContent=tr(value);$('battleStatus').classList.toggle('error',error)}

async function request(body){
  const config={cache:'no-store',signal:AbortSignal.timeout?.(8000)};
  if(body)Object.assign(config,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)});
  const response=await fetch(endpoint,config);
  if(response.status===403){authLost=true;stopCamera();throw Error('Phiên hết hạn. Dùng /db để mở lại trong cùng tab; lượt đã đếm vẫn còn trong tab này.')}
  const p=await response.json().catch(()=>null);
  if(!response.ok||!p)throw Error(p?.error||tr('Máy chủ chưa phản hồi đúng (HTTP {code}).').replace('{code}',response.status));
  return p;
}
function setData(next,force=false){const changed=force||next.enabled!==data.enabled||next.gymCreditEnabled!==data.gymCreditEnabled||JSON.stringify(next.rooms)!==JSON.stringify(data.rooms);data=next;anchor=performance.now();if(changed)render();else updateClock()}
async function act(body){
  if(busy||authLost)return false;busy=true;render();message('Đang gửi…');
  try{const p=await request(body);selected=p.roomId||selected;setData(p.data,true);message('');return true}
  catch(e){message(e.message,true);return false}finally{busy=false;render()}
}
async function pull(){if(polling||busy||authLost||document.hidden)return;polling=true;
  try{const p=await request();if(!busy&&p.now>=data.now)setData(p)}catch(e){message(authLost?e.message:'Mất kết nối máy chủ. Đồng hồ không dừng; lượt đã đếm được giữ trong tab này.',true)}finally{polling=false}}

function render(){
  const room=current(),mine=me(room),state=room?.state;
  $('availability').textContent=tr(data.enabled?'Mời một người bạn bằng mã phòng. Không có ghép trận công khai.':'Phòng đấu đang tắt trong lúc kiểm chứng bộ đếm. Bạn vẫn có thể bật camera để tập thử.');
  $('creditRule').textContent=tr(data.gymCreditEnabled?'Gym có thể được ghi nhận tối đa một lần/ngày nếu cả hai nộp điểm, bạn đạt ≥5 lượt, đã có mục tiêu Gym và hoàn tất trước 23:00.':'Bản thử nghiệm không tự đánh dấu Gym; tiếp tục dùng voice hoặc Ghi nhận như cũ.');
  $('createButton').disabled=$('joinButton').disabled=busy||authLost||!data.enabled;
  $('roomCard').hidden=!room;$('roomHistory').replaceChildren();
  for(const r of data.rooms){const row=el('li',''),b=el('button',`${r.id} · ${tr(names[r.state])}`);b.type='button';b.onclick=()=>{if(selected!==r.id){stopCamera();counter.reset();practiceSeen=false}selected=r.id;render()};row.append(b);$('roomHistory').append(row)}
  if(!data.rooms.length)$('roomHistory').append(el('li',tr('Chưa có trận nào.')));
  if(!room){$('cameraClock').hidden=true;showCount();return}
  const title=el('strong',room.id);title.className='battle-room-code';const stateText=el('p',tr(names[state]));stateText.id='roomPhase';
  const time=el('p','');time.id='roundTime';time.className='tag';time.hidden=!['countdown','running','reporting'].includes(state);
  const details=[title,stateText,time];
  if(state==='waiting')details.push(el('p',tr('Gửi mã này cho bạn bè. Mỗi bên bật camera, hoàn thành ít nhất 1 lượt thử rồi bấm Sẵn sàng.')));
  if(state==='finished'){const winner=room.players.find(p=>p.id===room.winnerId);details.push(el('p',winner?tr('{winner} thắng · số lượt tự báo cáo').replace('{winner}',()=>winner.name):tr('Hòa · số lượt tự báo cáo')))}
  if(state==='cancelled')details.push(el('p',tr(reasons[room.reason]||'Trận không được tính.')));
  $('roomDetails').replaceChildren(...details);$('players').replaceChildren(...room.players.map(p=>el('li',`${p.name}${p.me?' '+tr('(bạn)'):''} · ${p.reps!==null?countLabel(p.reps,'lượt'):tr(p.submitted?'Đã gửi điểm':p.ready?'Sẵn sàng':'Chưa sẵn sàng')}${p.gymCredit?' · '+tr('Đã ghi nhận Gym'):''}`)));
  $('readyButton').hidden=state!=='waiting';$('readyButton').textContent=tr(mine.ready?'Hủy sẵn sàng':'Sẵn sàng');updateReady();
  $('leaveButton').hidden=!ongoing(room);$('leaveButton').disabled=busy;
  $('sendScore').hidden=state!=='reporting'||mine.submitted||!localScore(room);$('sendScore').disabled=busy;
  if(['reporting','finished','cancelled'].includes(state)&&lastState!==`${room.id}:${state}`)stopCamera();
  lastState=`${room.id}:${state}`;
  if(state==='finished'||state==='cancelled'||mine.submitted)clearLocal(room);
  updateClock();showCount();
  if(state==='reporting'&&!mine.submitted&&localScore(room)&&autoScore!==room.id&&!busy){autoScore=room.id;queueMicrotask(sendScore)}
}
function updateClock(){const r=current(), t=$('roundTime'), clock=$('cameraClock');clock.hidden=!r||!['countdown','running'].includes(r.state);if(!r||!t||t.hidden)return;const now=serverTime();const at=r.state==='countdown'?r.startsAt:r.state==='running'?r.endsAt:r.endsAt+180;
  t.textContent=`${countLabel(Math.max(0,Math.ceil(at-now)),'giây')} ${tr(r.state==='countdown'?'đến lúc bắt đầu':r.state==='running'?'còn lại':'để gửi điểm')}`;
  clock.textContent=t.textContent;
  if(r.endsAt&&now>=r.endsAt&&stream)stopCamera();
}
function showCount(){const r=current();const round=!!r&&(['running','reporting'].includes(r.state)||r.state==='finished'&&!stream);$('repCount').textContent=round?(me(r)?.reps??localScore(r)?.reps??0):practice;$('repLabel').textContent=tr(round?'lượt trong trận':'lượt tập thử')}
function updateReady(){const r=current();$('readyButton').disabled=busy||!r||authLost||(!me(r)?.ready&&(!stream||!practiceSeen))}
async function sendScore(){const r=current(),saved=r&&localScore(r);if(!r||!saved||me(r)?.submitted)return;await act({action:'score',roomId:r.id,reps:saved.reps})}
$('sendScore').onclick=sendScore;
$('createRoom').onsubmit=e=>{e.preventDefault();act({action:'create',exercise:'bodyweight_squat_side',duration:Number($('duration').value)})};
$('joinRoom').onsubmit=e=>{e.preventDefault();act({action:'join',roomId:$('inviteCode').value.trim().toLowerCase()})};
$('readyButton').onclick=()=>{const r=current();if(r)act({action:'ready',roomId:r.id,ready:!me(r).ready})};
$('leaveButton').onclick=()=>{if(current())$('leaveDialog').showModal()};
$('stayInRoom').onclick=()=>$('leaveDialog').close();
$('confirmLeave').onclick=async()=>{const r=current();$('leaveDialog').close();if(r&&await act({action:'leave',roomId:r.id}))stopCamera()};

const mp='https://cdn.jsdelivr.net/npm/@mediapipe/tasks-vision@0.10.21';
async function startCamera(){
  if(stream||cameraLoading)return;
  if(!navigator.mediaDevices?.getUserMedia){$('poseHint').textContent=tr('Camera cần HTTPS hoặc localhost và trình duyệt hỗ trợ.');return}
  const id=++generation;cameraLoading=true;$('startCamera').disabled=true;$('stopCamera').disabled=false;$('poseHint').textContent=tr('Đang mở camera và tải mô hình…');
  let acquired=null, model=null;
  try{
    acquired=await navigator.mediaDevices.getUserMedia({video:{facingMode:'user',width:{ideal:640},height:{ideal:480}},audio:false});
    if(id!==generation)return;
    stream=acquired;video.srcObject=stream;
    stream.getVideoTracks().forEach(track=>track.addEventListener('ended',()=>{if(id===generation)stopCamera('Camera đã ngắt. Có thể bật lại.')}));
    const {FilesetResolver,PoseLandmarker}=await import(`${mp}/vision_bundle.mjs`);
    const files=await FilesetResolver.forVisionTasks(`${mp}/wasm`);
    model=await PoseLandmarker.createFromOptions(files,{baseOptions:{modelAssetPath:'https://storage.googleapis.com/mediapipe-models/pose_landmarker/pose_landmarker_lite/float16/1/pose_landmarker_lite.task',delegate:'CPU'},runningMode:'VIDEO',numPoses:2,minPoseDetectionConfidence:.6,minPosePresenceConfidence:.6,minTrackingConfidence:.6});
    if(id!==generation)return;
    detector=model;await video.play();if(id!==generation)return;
    video.hidden=canvas.hidden=false;$('cameraPlaceholder').hidden=true;lastVideoTime=-1;lastInference=-Infinity;lastMode='';practiceSeen=false;counter.reset();showCount();raf=requestAnimationFrame(frame);
  }catch(e){if(id===generation)stopCamera(e.name==='NotAllowedError'?'Chưa được cấp quyền camera. Bạn có thể cấp quyền và thử lại.':'Không mở được camera hoặc tải mô hình. Kiểm tra quyền và kết nối mạng.');}
  finally{if(id!==generation){acquired?.getTracks().forEach(t=>t.stop());if(model&&model!==detector)try{model.close()}catch(_){}}else cameraLoading=false;}
}
function stopCamera(text='Camera đã tắt. Không có hình ảnh nào được gửi.'){const wasActive=stream||cameraLoading;generation++;cancelAnimationFrame(raf);stream?.getTracks().forEach(t=>t.stop());stream=null;video.pause();video.srcObject=null;try{detector?.close()}catch(_){}detector=null;cameraLoading=false;counter.reset();priorSide=null;video.hidden=canvas.hidden=true;$('cameraPlaceholder').hidden=false;$('startCamera').disabled=false;$('stopCamera').disabled=true;if(wasActive||arguments.length)$('poseHint').textContent=tr(text);updateReady()}
$('startCamera').onclick=startCamera;
$('stopCamera').onclick=()=>{stopCamera();const r=current();if(r?.state==='waiting'&&me(r)?.ready)act({action:'ready',roomId:r.id,ready:false})};
$('resetPractice').onclick=()=>{practice=0;practiceSeen=false;counter.reset();showCount();updateReady()};
addEventListener('pagehide',()=>stopCamera());
addEventListener('online',()=>{pull().then(()=>{if(current()?.state==='reporting')sendScore()})});
function draw(poses,pose,w,h){if(canvas.width!==w||canvas.height!==h){canvas.width=w;canvas.height=h}const ctx=canvas.getContext('2d');ctx.clearRect(0,0,w,h);
  if(poses.length!==1||!pose.indices)return;
  const points=pose.indices.map(i=>poses[0][i]);
  ctx.lineWidth=Math.max(2,w/140);ctx.strokeStyle=ctx.fillStyle='#80edb5';ctx.lineJoin='round';
  ctx.beginPath();points.forEach((p,i)=>i?ctx.lineTo(p.x*w,p.y*h):ctx.moveTo(p.x*w,p.y*h));ctx.stroke();
  for(const p of points){ctx.beginPath();ctx.arc(p.x*w,p.y*h,Math.max(2,w/125),0,Math.PI*2);ctx.fill()}
}
function frame(t){if(!stream||!detector)return;raf=requestAnimationFrame(frame);const room=current(),now=serverTime();
  if(room?.endsAt&&['countdown','running','reporting'].includes(room.state)&&now>=room.endsAt){stopCamera();return}
  if(video.readyState<2||video.currentTime===lastVideoTime){if(t-lastInference>450){counter.reset();draw([],{},canvas.width,canvas.height);$('poseHint').textContent=tr('Camera đang giật hoặc mất khung hình; tạm ngừng đếm.');updateReady()}return}
  if(t-lastInference<65)return;lastVideoTime=video.currentTime;lastInference=t;
  const w=video.videoWidth,h=video.videoHeight;let poses;
  try{poses=detector.detectForVideo(video,t).landmarks||[]}catch(_){stopCamera('Lỗi xử lý khung hình. Hãy thử bật camera lại.');return}
  const pose=assessPose(poses,w,h,priorSide);priorSide=pose.phase?pose.side:null;draw(poses,pose,w,h);
  $('poseHint').textContent=tr(pose.hint);
  const round=!!room?.startsAt&&now>=room.startsAt&&now<room.endsAt;
  const mode=round?`round:${room.id}`:room?.state==='countdown'?'countdown':'practice';
  if(mode!==lastMode){lastMode=mode;counter.reset()}
  if(mode!=='countdown'){
    if(round&&pose.phase&&!localScore(room))saveLocal(room,0);
    if(counter.frame(pose,t)){if(round)saveLocal(room,Math.min(room.duration,(localScore(room)?.reps||0)+1));else{practice++;practiceSeen=true}showCount()}
  }updateReady();
}
render();setInterval(updateClock,200);setInterval(()=>{if(data.rooms.some(ongoing))pull()},1400);

window.addEventListener('xyallia-languagechanged',render);
