// Squat ngang, luật v1. Pure functions; no camera, network or storage access.
const sides=[[11,23,25,27],[12,24,26,28]];
const minVisibility=.65;
const inFrame=p=>p&&Number.isFinite(p.x)&&Number.isFinite(p.y)&&p.x>.02&&p.x<.98&&p.y>.02&&p.y<.98&&(p.visibility??0)>=minVisibility;
const distance=(a,b)=>Math.hypot(a.x-b.x,a.y-b.y);
function angle(a,b,c){
  const ab=distance(a,b),bc=distance(b,c);if(ab<4||bc<4)return NaN;
  const d=((a.x-b.x)*(c.x-b.x)+(a.y-b.y)*(c.y-b.y))/(ab*bc);
  return Math.acos(Math.max(-1,Math.min(1,d)))*180/Math.PI;
}
export function assessPose(poses,width,height,priorSide=null){
  if(poses.length>1)return {hint:'Có nhiều người trong khung; chỉ để một người tập.'};
  if(!poses.length)return {hint:'Chưa thấy người. Lùi lại để thấy từ vai đến mắt cá.'};
  const pts=poses[0],pixels=p=>({x:p.x*width,y:p.y*height});
  const candidates=sides.map((indices,side)=>({indices,side,confidence:indices.every(i=>inFrame(pts[i]))?Math.min(...indices.map(i=>pts[i].visibility)):0})).sort((a,b)=>b.confidence-a.confidence);
  const prior=candidates.find(p=>p.side===priorSide&&p.confidence>0);
  const best=prior&&candidates[0].confidence-prior.confidence<.12?prior:candidates[0];
  if(!best.confidence)return {hint:'Thiếu vai, hông, gối hoặc mắt cá rõ nét. Kiểm tra ánh sáng và khung hình.'};
  const [shoulder,hip,knee,ankle]=best.indices.map(i=>pixels(pts[i]));
  const torso=distance(shoulder,hip),thigh=distance(hip,knee),shin=distance(knee,ankle);
  if(Math.min(torso,thigh,shin)<height*.075)return {hint:'Đứng gần hơn hoặc chỉnh góc để thấy rõ các khớp.'};
  if(([11,12].every(i=>inFrame(pts[i]))&&Math.abs(pts[11].x-pts[12].x)*width>torso*.68)||([23,24].every(i=>inFrame(pts[i]))&&Math.abs(pts[23].x-pts[24].x)*width>torso*.62))return {hint:'Quay ngang khoảng 90° so với camera.'};
  const kneeAngle=angle(hip,knee,ankle),hipAngle=angle(shoulder,hip,knee);
  if(!Number.isFinite(kneeAngle)||!Number.isFinite(hipAngle))return {hint:'Khớp chưa đủ tin cậy.'};
  const top=kneeAngle>=162&&hipAngle>=150&&ankle.y>hip.y;
  const down=kneeAngle<=103&&hip.y>=knee.y-thigh*.25&&shoulder.y<hip.y;
  return {phase:top?'top':down?'down':'middle',side:best.side,indices:best.indices,hint:top?'Đứng thẳng · sẵn sàng':down?'Đã đủ độ sâu · đứng lên':'Tiếp tục chuyển động'};
}

export class SquatCounter {
  constructor(){this.reset()}
  reset(){this.side=null;this.state='seek';this.last=null;this.started=null;this.held=null;this.phase=null}
  frame(pose,t){
    if(!pose.phase||!Number.isFinite(t)){this.reset();return 0}
    if(this.last!==null&&(t<=this.last||t-this.last>350||pose.side!==this.side||this.started!==null&&t-this.started>6500))this.reset();
    this.side=pose.side;this.last=t;
    if(pose.phase!==this.phase){this.phase=pose.phase;this.held=t}
    const stable=t-this.held>=150;
    if(this.state==='seek'&&pose.phase==='top'&&stable)this.state='top';
    if(this.state==='top'&&pose.phase!=='top'&&this.started===null)this.started=t;
    if(this.state==='top'&&pose.phase==='top'&&stable)this.started=null;
    if(this.state==='top'&&pose.phase==='down'&&stable)this.state='down';
    if(this.state==='down'&&pose.phase==='top'&&stable){const counted=t-this.started>=900;this.state='top';this.started=null;return Number(counted)}
    return 0;
  }
}
