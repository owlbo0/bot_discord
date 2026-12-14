(() => {
  const $=id=>document.getElementById(id), node=(tag,txt='',cls='')=>Object.assign(document.createElement(tag),{textContent:txt,className:cls});
  const stages={none:'Chưa phân loại',todo:'Chưa bắt đầu',doing:'Đang làm',blocked:'Bị chặn',ready:'Sẵn sàng',review:'Đang duyệt',done:'Hoàn thành'};
  const tr=window.xyalliaTranslate||((s)=>s);
  const countLabel=window.xyalliaCount;
  const calendarLabel=(date,options)=>new Intl.DateTimeFormat(document.documentElement.lang,options).format(date);
  const priorities={low:'Ưu tiên thấp',medium:'Ưu tiên vừa',high:'Ưu tiên cao'};
  const defaultStages={...stages},defaultPriorities={...priorities};
  function optionLabel(key, saved, base){
    const original=base[key];
    return original&&(!saved||[original,tr(original,'en'),tr(original,'zh-CN')].includes(saved))?tr(original):saved;
  }
  const colors={default:'Mặc định',gray:'Xám',brown:'Nâu',orange:'Cam',yellow:'Vàng',green:'Xanh lá',blue:'Xanh dương',purple:'Tím',pink:'Hồng',red:'Đỏ'};
  const isHexColor=c=>typeof c==='string'&&/^#[0-9a-f]{6}$/i.test(c);
  function applyColor(el,color){
    if(!el)return;
    if(isHexColor(color)){el.dataset.color='custom';el.style.setProperty('--tone',color);el.style.setProperty('--tint',color)}
    else if(color){el.dataset.color=color;el.style.removeProperty('--tone');el.style.removeProperty('--tint')}
    else{delete el.dataset.color;el.style.removeProperty('--tone');el.style.removeProperty('--tint')}
  }
  function formatTime24(raw){
    const s=String(raw??'').trim();
    if(!s)return '';
    if(/^\d+\.\d+$/.test(s))return s;
    const colon=s.match(/^(\d{1,2})\s*[:hH.]\s*(\d{1,2})$/);
    if(colon){
      const h=Math.min(23,Math.max(0,parseInt(colon[1],10)));
      const m=Math.min(59,Math.max(0,parseInt(colon[2],10)));
      return String(h).padStart(2,'0')+':'+String(m).padStart(2,'0');
    }
    const digits=s.replace(/\D/g,'');
    if(!digits)return '';
    let h=0,m=0;
    if(digits.length<=2){h=parseInt(digits,10);m=0}
    else if(digits.length===3){h=parseInt(digits.slice(0,1),10);m=parseInt(digits.slice(1,3),10)}
    else{h=parseInt(digits.slice(0,2),10);m=parseInt(digits.slice(2,4),10)}
    h=Math.min(23,Math.max(0,h));m=Math.min(59,Math.max(0,m));
    return String(h).padStart(2,'0')+':'+String(m).padStart(2,'0');
  }
  function formatHourCell(val){
    const s=String(val??'').trim();
    if(!s)return '—';
    return s.includes(':')?s:s+' h';
  }
  function parseHourValue(val){
    const s=String(val??'').trim();
    if(!s)return 0;
    if(s.includes(':')){const [h,m]=s.split(':').map(Number);return (h||0)+(m||0)/60}
    return Number(s)||0;
  }
  const baseTags={'Thiết kế':'purple','Phát triển':'blue','Nghiên cứu':'gray','Kế hoạch':'yellow','Kiểm thử':'orange','Tài liệu':'green','Họp':'pink'};
  const tagLabel=(key,label=key)=>Object.hasOwn(baseTags,key)&&label===key?tr(key):label;
  const token=new URLSearchParams(location.search).get('token'), endpoint='/api/note'+(token?'?'+new URLSearchParams({token}):'');
  let data=JSON.parse($('noteData').textContent), view='board', busy=false, editing=null, draftId;
  const fields=['title','status','category','priority','due_date','task_type','details','sprint','start_date','estimated','actual','assignee','tags','dependencies','icon','cover','properties'];
  const id=()=>Array.from(crypto.getRandomValues(new Uint8Array(16)),n=>n.toString(16).padStart(2,'0')).join('');
  let pendingComment=null,bySprint=data.preferences?.group!=='status',report='status', pickerKind='', settingsKind='view';
  let activeDocId=(Array.isArray(data.docs)&&data.docs[0]?.id)||null, docSaveTimer=null, docSavedRange=null;
  const form=$('taskForm'), dialog=$('taskDialog');let returnFocus;
  const uploadInputs={icon:$('uploadIcon'),cover:$('uploadCover')};
  const imageLimit=2*1024*1024;
  const previews=new Map(), imageVersions=new Map(), removedImages=new Set();
  const appearanceMenu=$('noteAppearance'), appearanceButtons={icon:$('iconButton'),cover:$('coverButton')};
  let appearanceKind, appearanceTab;
  const emojiChoices=[['🚀','Rocket · Tên lửa'],['📚','Books · Sách'],['💡','Idea · Ý tưởng'],['🎯','Target · Mục tiêu'],['🧪','Science · Khoa học'],['📝','Note · Ghi chú'],['⭐','Star · Sao'],['🎨','Art · Mỹ thuật'],['🎵','Music · Âm nhạc'],['📅','Calendar · Lịch'],['💻','Computer · Máy tính'],['🏋️','Gym · Tập luyện'],['☕','Coffee · Cà phê'],['🌿','Plant · Cây']];
  const symbolChoices=[['▤','List · Danh sách'],['✓','Check · Hoàn thành'],['★','Star · Sao'],['⚑','Flag · Cờ'],['☀','Sun · Mặt trời'],['☾','Moon · Mặt trăng'],['✦','Sparkle · Tia sáng'],['✎','Pencil · Bút'],['⌘','Command · Lệnh'],['⚙','Gear · Cài đặt'],['✉','Mail · Thư'],['⚓','Anchor · Mỏ neo'],['☷','Table · Bảng'],['◷','Clock · Đồng hồ'],['↗','Arrow · Mũi tên'],['◇','Diamond · Kim cương'],['♫','Music · Âm nhạc'],['♥','Heart · Trái tim'],['⚡','Lightning · Tia sét'],['☁','Cloud · Mây'],['●','Circle · Hình tròn']];
  const coverChoices=[['blue','Xanh dương'],['violet','Tím'],['green','Xanh lá']];
  let [year,month]=data.today.split('-').map(Number);month--;
  const format=d=>d.split('-').reverse().join('/');
  function button(label,handler,cls=''){const b=node('button',label,cls);b.type='button';b.onclick=handler;return b}
  function open(task=null,status='none',due='',sprint=''){
    if(busy)return;
    if(dialog.hidden)returnFocus=document.activeElement;
    editing=task?.id||null;draftId=editing||id();pendingComment=null;$('commentText').value='';
    $('dialogTitle').textContent=tr(editing?'Sửa công việc':'Thêm công việc');$('taskError').textContent='';
    for(const key of fields)form.elements[key].value=task?.[key]??task?.extra?.[key]??({status,due_date:due,sprint}[key]||'');
    closeAppearance();removedImages.clear();
    for(const kind of Object.keys(uploadInputs))clearUpload(kind);
    renderComments();showCover();showIcon();syncPickers();
    window.xyalliaEnhanceChoices?.(form);
    dialog.scrollTop=0;highlight();
    dialog.hidden=false;dialog.tabIndex=-1;dialog.focus({preventScroll:true});
  }
  const currentTask=()=>data.tasks.find(t=>t.id===editing);
  function mediaUrl(taskId,kind,version=''){
    const params=new URLSearchParams();
    if(token)params.set('token',token);
    if(version)params.set('v',version);
    return '/api/note/image/'+taskId+'/'+kind+(params.size?'?'+params:'');
  }
  function image(src){return Object.assign(node('img'),{src,alt:''})}
  function taskImage(task,kind){return image(mediaUrl(task.id,kind,imageVersions.get(task.id+'/'+kind)))}
  function clearPreview(kind){
    const url=previews.get(kind);
    if(url)URL.revokeObjectURL(url);
    previews.delete(kind);
  }
  function clearUpload(kind){clearPreview(kind);uploadInputs[kind].value=''}
  function editorImage(kind){
    const preview=previews.get(kind),task=currentTask();
    if(!preview)return !removedImages.has(kind)&&task?.images?.includes(kind)?taskImage(task,kind):null;
    const img=image(preview);
    img.onerror=()=>{
      if(previews.get(kind)!==preview)return;
      clearUpload(kind);
      showAppearance[kind]();
      if(appearanceKind===kind)updateFileName();
      $('taskError').textContent=tr('Không đọc được ảnh. Hãy dùng JPG, PNG hoặc WebP.');
    };
    return img;
  }
  function showCover(){
    const cover=$('taskCover'), preset=form.elements.cover.value, img=editorImage('cover');
    cover.hidden=!(preset||img);cover.dataset.cover=preset;cover.replaceChildren(...(img?[img]:[]));
    appearanceButtons.cover.textContent=tr(cover.hidden?'Thêm ảnh bìa':'Đổi ảnh bìa');
  }
  function showIcon(){$('taskIcon').replaceChildren(editorImage('icon')||form.elements.icon.value||'▤')}
  const showAppearance={icon:showIcon,cover:showCover};
  function closeAppearance(restoreFocus=false){
    if(appearanceMenu.matches(':popover-open'))appearanceMenu.hidePopover();
    const anchor=appearanceButtons[appearanceKind];
    anchor?.setAttribute('aria-expanded','false');
    if(restoreFocus)anchor?.focus({preventScroll:true});
  }
  function positionAppearance(){
    if(!appearanceMenu.matches(':popover-open'))return;
    const bounds=appearanceButtons[appearanceKind].getBoundingClientRect();
    appearanceMenu.style.left=Math.max(8,Math.min(bounds.left,innerWidth-appearanceMenu.offsetWidth-8))+'px';
    appearanceMenu.style.top=Math.max(8,Math.min(bounds.bottom+4,innerHeight-appearanceMenu.offsetHeight-8))+'px';
  }
  function updateFileName(){
    const filename=appearanceMenu.querySelector('[data-appearance-filename]');
    if(filename)filename.textContent=uploadInputs[appearanceKind].files[0]?.name||'';
  }
  function chooseAppearance(value){
    clearUpload(appearanceKind);
    removedImages.add(appearanceKind);
    form.elements[appearanceKind].value=value;
    $('taskError').textContent='';
    showAppearance[appearanceKind]();
    closeAppearance(true);
  }
  function renderAppearance(){
    const kind=appearanceKind,icon=kind==='icon', tabs=node('div','','note-appearance-tabs');
    const choices=icon?[['emoji','Emoji'],['symbols','Biểu tượng']]:[['presets','Ảnh bìa mẫu']];
    choices.push(['upload','Tải ảnh']);
    for(const [key,label] of choices){
      const tab=button(tr(label),()=>{appearanceTab=key;renderAppearance();positionAppearance();appearanceMenu.querySelector('[aria-pressed=true]')?.focus({preventScroll:true})});
      tab.setAttribute('aria-pressed',String(appearanceTab===key));tabs.append(tab);
    }
    tabs.append(button(tr('Gỡ'),()=>chooseAppearance(''),'note-appearance-remove'));
    appearanceMenu.replaceChildren(tabs);
    if(appearanceTab==='upload'){
      const filename=node('small','','note-appearance-hint');filename.dataset.appearanceFilename='';filename.setAttribute('aria-live','polite');
      appearanceMenu.append(button(tr('Chọn tệp'),()=>uploadInputs[kind].click()),filename,
        node('small',tr('JPG, PNG hoặc WebP · tối đa 2 MB mỗi ảnh · chỉ bạn xem.'),'note-appearance-hint'),
        node('small',tr('Ảnh được lưu khi bạn bấm Lưu công việc.'),'note-appearance-hint'));
      updateFileName();
      return;
    }
    if(!icon){
      const grid=node('div','','note-cover-options');
      for(const [value,label] of coverChoices){
        const option=button(tr(label),()=>chooseAppearance(value)), sample=node('span','','note-cover');
        sample.dataset.cover=value;sample.setAttribute('aria-hidden','true');option.prepend(sample);grid.append(option);
      }
      appearanceMenu.append(grid);return;
    }
    const search=node('input'),grid=node('div','','note-appearance-grid');
    search.type='search';search.placeholder=tr('Tìm biểu tượng…');search.setAttribute('aria-label',search.placeholder);
    function renderGrid(){
      const query=fold(search.value.trim());
      const list=appearanceTab==='emoji'?emojiChoices:symbolChoices;
      grid.replaceChildren(...list.filter(([value,label])=>fold(value+' '+label).includes(query)).map(([value,label])=>{
        const option=button(value,()=>chooseAppearance(value));
        option.title=label;option.setAttribute('aria-label',label);return option;
      }));
      if(!grid.childElementCount)grid.append(node('small',tr('Không tìm thấy biểu tượng.'),'note-appearance-hint'));
    }
    search.oninput=renderGrid;
    search.onkeydown=e=>{if(e.key==='Enter'){e.preventDefault();grid.querySelector('button')?.click()}};
    appearanceMenu.append(search,grid);renderGrid();
  }
  for(const [kind,anchor] of Object.entries(appearanceButtons)){
    anchor.onclick=e=>{
      if(busy)return;
      if(appearanceMenu.matches(':popover-open')&&appearanceKind===kind){closeAppearance();return}
      closeAppearance();hidePicker();appearanceKind=kind;
      appearanceTab=previews.has(kind)||(currentTask()?.images?.includes(kind)&&!removedImages.has(kind))?'upload':kind==='icon'?'emoji':'presets';
      appearanceMenu.setAttribute('aria-label',anchor.getAttribute('aria-label')||anchor.textContent);
      renderAppearance();
      appearanceMenu.showPopover();
      positionAppearance();
      anchor.setAttribute('aria-expanded','true');
      if(e.detail===0)appearanceMenu.querySelector('button')?.focus({preventScroll:true});
    };
  }
  appearanceMenu.addEventListener('toggle',()=>{if(!appearanceMenu.matches(':popover-open'))appearanceButtons[appearanceKind]?.setAttribute('aria-expanded','false')});
  appearanceMenu.addEventListener('keydown',e=>{if(e.key==='Escape'){e.preventDefault();e.stopPropagation();closeAppearance(true)}});
  for(const [kind,input] of Object.entries(uploadInputs)){
    input.addEventListener('change',()=>{
      clearPreview(kind);
      const file=input.files[0];
      $('taskError').textContent=file?.size>imageLimit?tr('Ảnh phải không quá 2 MB.'):'';
      if(file&&file.size<=imageLimit)previews.set(kind,URL.createObjectURL(file));
      showAppearance[kind]();
      if(appearanceKind===kind&&file&&file.size<=imageLimit)closeAppearance(true);
      else if(appearanceKind===kind)updateFileName();
    });
  }
  function renderComments(){const task=data.tasks.find(t=>t.id===editing);$('taskComments').hidden=!task;
    $('commentList').replaceChildren(...(task?.extra?.comments||[]).map(c=>{const p=node('div','','note-comment');p.append(node('small',c.at.slice(0,16).replace('T',' '),'muted'),node('p',c.text));return p}));
  }
  function close(){if(busy)return;hidePicker();closeAppearance();dialog.hidden=true;for(const kind of Object.keys(uploadInputs))clearUpload(kind);editing=null;expand(false);highlight();(returnFocus?.isConnected?returnFocus:$('addTask')).focus()}
  function expand(value){dialog.classList.toggle('expanded',value);$('expandTask').setAttribute('aria-pressed',String(value));$('expandTask').setAttribute('aria-label',tr(value?'Thu nhỏ chi tiết':'Mở rộng chi tiết'))}
  function highlight(){document.querySelectorAll('[data-task]').forEach(card=>card.classList.toggle('selected',card.dataset.task===editing))}
  let optimisticSeq=0;
  async function saveOptimistic(payload,applyLocal){
    const seq=++optimisticSeq;
    const prevTasks=data.tasks.map(t=>({...t,extra:{...(t.extra||{})}}));
    $('noteStatus').textContent='';
    $('taskError').textContent='';
    applyLocal();
    render();
    try{
      const r=await fetch(endpoint,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(payload)});
      const p=await r.json().catch(()=>({}));
      if(!r.ok)throw Error(p.error||tr('Chưa lưu được (HTTP {code}).').replace('{code}',r.status));
      if(seq===optimisticSeq){data=p;render()}
      return true;
    }catch(e){
      if(seq===optimisticSeq){data.tasks=prevTasks;render()}
      $('noteStatus').textContent=e.message;
      $('taskError').textContent=e.message;
      return false;
    }
  }
  async function save(payload,uploads=[]){
    if(busy)return false;
    busy=true;$('saveTask').disabled=true;$('noteStatus').textContent=tr('Đang lưu…');$('taskError').textContent='';
    try{const r=await fetch(endpoint,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(payload)});
      const p=await r.json().catch(()=>({}));if(!r.ok)throw Error(p.error||tr('Chưa lưu được (HTTP {code}).').replace('{code}',r.status));data=p;
      if(uploads.length){
        editing=payload.id;
        for(const [kind,file] of uploads){
          const response=await fetch(mediaUrl(editing,kind),{method:'POST',body:file});
          const result=await response.json().catch(()=>({}));
          if(!response.ok)throw Error(tr('Đã lưu công việc; chưa tải được ảnh.')+' '+(result.error||tr('Hãy thử lại.')));
          data=result;
          imageVersions.set(editing+'/'+kind,id());
          removedImages.delete(kind);
          clearUpload(kind);
          showAppearance[kind]();
        }
      }
      $('noteStatus').textContent='';return true
    }catch(e){$('noteStatus').textContent=e.message;$('taskError').textContent=e.message;return false}
    finally{busy=false;$('saveTask').disabled=false;render()}
  }
  function check(t){const input=node('input');input.type='checkbox';input.checked=!!t.done;input.disabled=busy;input.setAttribute('aria-label',tr('Hoàn thành')+': '+t.title);input.onchange=async()=>{input.disabled=true;if(!await save({action:'check',id:t.id,done:input.checked}))input.checked=!!t.done};return input}
  function title(t){
    const uploaded=t.images?.includes('icon'), prefix=!uploaded&&t.extra?.icon?t.extra.icon+' ':'';
    const heading=button(prefix+t.title,()=>open(t),'title'+(t.done?' done':''));
    if(uploaded){const img=taskImage(t,'icon');img.className='note-title-image';img.loading='lazy';heading.prepend(img)}
    return heading;
  }
  const overdue=t=>!t.done&&t.due_date&&t.due_date<data.today;
  const fold=s=>String(s??'').normalize('NFD').replace(/\p{M}/gu,'').toLowerCase().replace(/đ/g,'d');
  function visible(){
    const query=fold($('taskSearch').value.trim()), filter=$('taskFilter').value;
    return data.tasks.filter(t=>(!query||[t.title,t.category,t.extra?.sprint,t.extra?.tags,t.extra?.assignee].some(value=>fold(value).includes(query)))
      && (filter==='open'?!t.done:filter==='done'?!!t.done:filter==='late'?overdue(t):true));
  }
  function pill(label,tone,color){const chip=node('span',label,'note-chip');chip.dataset.tone=tone;
    if(tone==='status'||Object.hasOwn(stages,tone))chip.classList.add('note-status-chip');
    const resolved=color||data.preferences?.status?.[tone]?.color||data.preferences?.priority?.[tone]?.color;
    if(resolved)applyColor(chip,resolved);
    return chip}
  function quickDoneButton(t){
    const isDone=Boolean(t.done||t.status==='done');
    const btn=node('button','','note-quick-done'+(isDone?' is-done':''));
    btn.type='button';
    btn.disabled=busy;
    btn.setAttribute('aria-pressed',String(isDone));
    btn.title=tr(isDone?'Bỏ đánh dấu hoàn thành':'Đánh dấu hoàn thành nhanh');
    btn.setAttribute('aria-label',btn.title+': '+t.title);
    btn.innerHTML=isDone?'<svg viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><polyline points="3.5 8.5 6.8 11.5 12.5 4.5"></polyline></svg>':'';
    btn.onclick=async e=>{
      e.stopPropagation();
      const nextDone=!isDone;
      await saveOptimistic({action:'check',id:t.id,done:nextDone},()=>{
        const target=data.tasks.find(x=>x.id===t.id);
        if(!target)return;
        target.done=nextDone?1:0;
        target.status=nextDone?'done':'todo';
      });
    };
    return btn;
  }
  function card(t){const box=node('article','','note-task'),head=node('div','','note-task-head'),tags=node('div','','note-tags'),heading=title(t);head.append(quickDoneButton(t),heading);box.append(head);
    box.onclick=e=>{if(!e.target.closest('button,input,label'))open(t)};
    box.dataset.task=t.id;
    tags.append(inlineValue(t,'priority'),inlineValue(t,'status'),inlineValue(t,'assignee'));
    const foot=node('div','','note-card-foot');foot.append(inlineValue(t,'due_date'),taskMenuButton(t));box.append(tags,foot);return box;
  }
  const sprints=()=>[...new Set([...(data.preferences?.groups||[]),...data.tasks.map(t=>t.extra?.sprint).filter(Boolean)])].sort((a,b)=>a.localeCompare(b,'vi',{numeric:true}));
  function board(){const wrap=node('div'), grid=node('div','','note-board');
    wrap.append(grid);
    const groups=visible().some(t=>!t.extra?.sprint)?['',...sprints()]:sprints();
    if(bySprint){for(const [index,sprint] of groups.entries()){const col=node('section','','note-column'), items=visible().filter(t=>(t.extra?.sprint||'')===sprint);
      col.dataset.tint=String(index%6);const shade=groupColor(sprint);
      if(shade!=='default')applyColor(col,shade);
      const top=node('div','','note-col-top'),h=node('h2');top.append(h);col.append(top);
      const rename=()=>{const editor=node('form','','growth-actions note-rename'),input=node('input'),saveButton=node('button',tr('Lưu'));input.value=sprint;input.maxLength=50;input.required=true;
        input.setAttribute('aria-label',tr('Tên Sprint mới'));editor.append(input,saveButton);h.replaceWith(editor);input.focus();
        editor.onsubmit=e=>{e.preventDefault();if(input.value.trim())save({action:'rename_sprint',old:sprint,new:input.value.trim()})};
      };
      const badge=pill(sprint||tr('Chưa có Sprint'),'sprint',shade==='default'?null:shade);
      badge.append(document.createTextNode(' '+items.length));
      if(sprint){const direct=button('',rename,'note-inline');direct.setAttribute('aria-label',tr('Đổi tên')+' '+sprint);direct.append(badge);h.append(direct);
        const menu=button('⋯',()=>groupMenu(sprint,menu,rename),'note-rename-toggle');menu.setAttribute('aria-label',tr('Cài đặt nhóm')+' '+sprint);top.append(menu)}
      else h.append(badge);
      col.append(...items.map(card),button(tr('＋ Thêm việc'),()=>open(null,'todo','',sprint),'add-column'));grid.append(col)}
      const more=node('section','','note-add-group');more.append(button(tr('＋ Nhóm mới'),()=>{const f=node('form','','growth-form'), input=node('input'), submit=node('button',tr('Tạo nhóm'));input.required=true;input.maxLength=50;input.placeholder=tr('Tên nhóm mới');input.setAttribute('aria-label',tr('Tên nhóm mới'));f.append(input,submit);more.replaceChildren(f);input.focus();f.onsubmit=e=>{e.preventDefault();if(input.value.trim())save({action:'group',name:input.value.trim()})}}));grid.append(more);return wrap;}
    for(const [key,label] of Object.entries(stages)){const col=node('section','','note-column'),heading=node('h2');col.dataset.stage=key;
      if(data.preferences?.status?.[key]?.color)applyColor(col,data.preferences.status[key].color);
      const items=visible().filter(t=>t.status===key);heading.append(pill(label+' · '+items.length,key));col.append(heading,...items.map(card),button(tr('＋ Thêm việc'),()=>open(null,key),'add-column'));grid.append(col)}
    return wrap;
  }
  function taskTable(items){const wrap=node('div','','note-table-wrap'), table=node('table','','note-table');
    const header=table.createTHead().insertRow();for(const s of ['Công việc','Trạng thái','Ưu tiên','Sprint','Bắt đầu','Ngày hạn','Dự kiến','Thực tế','Phụ trách','Tags','Nhóm','Loại','Nội dung','Phụ thuộc','Xong']){const h=node('th',tr(s));h.scope='col';header.append(h)}
    const body=table.createTBody();
    for(const t of items){const row=body.insertRow(),x=t.extra||{};row.dataset.task=t.id;row.insertCell().append(title(t),taskMenuButton(t));for(const field of ['status','priority','sprint'])row.insertCell().append(inlineValue(t,field));
      row.insertCell().textContent=x.start_date?format(x.start_date):'—';row.insertCell().append(inlineValue(t,'due_date'));
      for(const value of [formatHourCell(x.estimated),formatHourCell(x.actual)])row.insertCell().textContent=value;
      row.insertCell().append(inlineValue(t,'assignee'));
      for(const value of [splitTags(x.tags).map(key=>tagLabel(key,data.preferences?.tags?.[key]?.label||key)).join(', '),t.category,t.task_type,t.details,x.dependencies])row.insertCell().textContent=value||'—';row.insertCell().append(check(t))}
    wrap.append(items.length?table:node('p',tr('Chưa có công việc.')));return wrap;
  }
  const sorted=()=>visible().sort((a,b)=>Number(!!a.done)-Number(!!b.done)||(a.due_date||'9999').localeCompare(b.due_date||'9999'));
  function all(){return taskTable(sorted())}
  function deadlines(){const wrap=node('div','','note-groups'), groups=new Map();for(const t of sorted()){const group=t.extra?.sprint||'';if(!groups.has(group))groups.set(group,[]);groups.get(group).push(t)}
    for(const [label,items] of groups){const section=node('details');section.open=true;section.append(node('summary',(label||tr('Chưa có Sprint'))+' · '+items.length),taskTable(items));wrap.append(section)}
    if(!groups.size)wrap.append(node('p',tr('Chưa có công việc.')));return wrap;
  }
  function monthHeader(){const head=node('div','','growth-actions note-month-head');
    function change(n){const d=new Date(year,month+n,1);year=d.getFullYear();month=d.getMonth();render()}
    head.append(node('strong',calendarLabel(new Date(year,month,1),{month:'long',year:'numeric'})),button('‹',()=>change(-1)),button(tr('Hôm nay'),()=>{[year,month]=data.today.split('-').map(Number);month--;render()}),button('›',()=>change(1)));
    head.children[1].setAttribute('aria-label',tr('Tháng trước'));head.children[3].setAttribute('aria-label',tr('Tháng sau'));return head;
  }
  function calendar(){const panel=node('div','','card note-month-wrap'), grid=node('div','','note-month');
    for(let day=4;day<=10;day++)grid.append(node('strong',calendarLabel(new Date(2021,0,day),{weekday:'short'})));
    const offset=(new Date(year,month,1).getDay()+6)%7;
    for(let i=0;i<offset;i++)grid.append(node('div','','note-day muted'));
    const items=visible(),days=new Date(year,month+1,0).getDate();for(let n=1;n<=days;n++){const key=[String(year).padStart(4,'0'),String(month+1).padStart(2,'0'),String(n).padStart(2,'0')].join('-');
      const day=node('div','','note-day'+(key===data.today?' today':'')), dayButton=button(n,()=>open(null,'todo',key),'note-day-number');dayButton.setAttribute('aria-label',tr('Thêm việc ngày')+' '+format(key));day.append(dayButton);
      for(const t of items.filter(t=>t.due_date===key)){const item=node('div','','note-calendar-task');item.dataset.task=t.id;item.dataset.stage=t.status;item.append(title(t),pill(stages[t.status],t.status));if(t.extra?.sprint)item.append(pill(t.extra.sprint,'sprint'));day.append(item)}grid.append(day)}
    for(let i=0;i<(7-(offset+days)%7)%7;i++)grid.append(node('div','','note-day muted'));
    panel.append(monthHeader(),grid);return panel;
  }
  function stats(){const area=node('section'),grid=node('div','','note-stats'),tabs=node('div','','growth-actions note-report-tabs'), chart=node('div','','note-report'),items=visible();
    for(const [label,count] of [['Tất cả',items.length],['Đã xong',items.filter(t=>t.done).length],['Quá hạn',items.filter(overdue).length],['Đến hạn hôm nay',items.filter(t=>!t.done&&t.due_date===data.today).length]]){const item=node('div',tr(label),'stat');item.append(node('b',count));grid.append(item)}
    for(const [key,label] of [['status','Theo trạng thái'],['priority','Ưu tiên theo trạng thái'],['hours','Giờ theo Sprint'],['trend','Xu hướng hạn']]){const b=button(tr(label),()=>{report=key;render()});b.setAttribute('aria-pressed',String(report===key));tabs.append(b)}
    let rows=[], unit='việc';const total=(list,key)=>list.reduce((n,t)=>n+parseHourValue(t.extra?.[key]),0);
    if(report==='hours'){unit='giờ';rows=[...new Set(items.map(t=>t.extra?.sprint||''))].map(group=>{const ts=items.filter(t=>(t.extra?.sprint||'')===group);return [group||tr('Chưa có Sprint'),[[tr('Dự kiến'),total(ts,'estimated'),'doing'],[tr('Thực tế'),total(ts,'actual'),'done']]]})}
    else if(report==='trend'){rows=[...new Set(items.map(t=>t.due_date.slice(0,7)).filter(Boolean))].sort().map(month=>{const ts=items.filter(t=>t.due_date.startsWith(month+'-'));return [calendarLabel(new Date(month+'-01T00:00:00Z'),{month:'short',year:'numeric',timeZone:'UTC'}),[[tr('Có hạn'),ts.length,'doing'],[tr('Đã xong'),ts.filter(t=>t.done).length,'done']]]})}
    else rows=Object.entries(stages).map(([key,label])=>{const ts=items.filter(t=>t.status===key);
      return [label,report==='status'?[[label,ts.length,key,options('status')[key]?.color]]:Object.entries(options('priority')).map(([p,opt])=>[opt.label,ts.filter(t=>(t.priority||'')===p).length,p,opt.color])];
    });
    const max=Math.max(1,...rows.flatMap(([,bars])=>bars.map(([,n])=>n)));
    for(const [label,bars] of rows){const row=node('div','','note-report-row'),heading=node('strong',label);heading.style.gridRow='span '+bars.length;row.append(heading);for(const [name,n,tone,color] of bars){const bar=node('div','','note-bar'),fill=node('span');fill.dataset.tone=tone;if(color)applyColor(fill,color);fill.style.width=(n/max*100)+'%';bar.append(fill);row.append(bar,node('small',name+' · '+countLabel(Number(n.toFixed(2)),unit),'muted'))}chart.append(row)}
    if(!items.length||!rows.length)chart.replaceChildren(node('p',tr('Chưa có dữ liệu để hiển thị.'),'muted'));
    area.append(grid,tabs,chart);return area;
  }
  function timeline(){const panel=node('section'), head=monthHeader(), wrap=node('div','','note-timeline-wrap'), grid=node('div','','note-timeline');
    const count=new Date(year,month+1,0).getDate(), prefix=String(year).padStart(4,'0')+'-'+String(month+1).padStart(2,'0')+'-';
    const first=prefix+'01',last=prefix+count;
    const items=sorted().map(t=>{const start=t.extra?.start_date||t.due_date,end=t.due_date||start;return {t,start,end:end<start?start:end}}).filter(({start,end})=>start&&start<=last&&end>=first);
    grid.style.gridTemplateColumns='repeat('+count+', minmax(43px, 1fr))';
    head.append(node('span',tr('Khoảng bắt đầu → ngày hạn · việc có một mốc chỉ chiếm một ngày'),'muted'));
    for(let i=1;i<=count;i++)grid.append(node('span',i,'note-tick'));
    items.forEach(({t,start,end},i)=>{const b=title(t),from=start<first?1:Number(start.slice(-2)),to=end>last?count:Number(end.slice(-2));b.classList.add('note-marker');b.dataset.stage=t.status;b.dataset.task=t.id;b.style.gridRow=String(i+2);b.style.gridColumn=from+' / '+(to+1);b.title=t.title+' · '+format(start)+(end!==start?' → '+format(end):'');b.setAttribute('aria-label',b.title);grid.append(b)});
    wrap.append(grid);panel.append(head,wrap);if(!items.length)panel.append(node('p',tr('Không có việc đã lên lịch trong tháng này.'),'muted'));return panel;
  }
  function trash(){const panel=node('section','','note-trash');panel.append(node('h2',tr('Thùng rác')));
    const tasks=(data.trash||[]).filter(t=>!t.extra?.trash_group),groups=data.preferences?.trashed_groups||[];
    for(const name of groups){const count=(data.trash||[]).filter(t=>t.extra?.trash_group===name).length;const row=node('div','','note-trash-row');row.append(node('span',name+' · '+countLabel(count,'việc')),button(tr('Khôi phục Sprint'),()=>save({action:'restore_group',name})));panel.append(row)}
    for(const t of tasks){const row=node('div','','note-trash-row');row.append(node('span',t.title),button(tr('Khôi phục'),()=>save({action:'restore',id:t.id})));panel.append(row)}
    if(!tasks.length&&!groups.length)panel.append(node('p',tr('Thùng rác trống.'),'muted'));return panel;
  }

  // Rich Text Notes Tab (Google Docs-style Toolbar: Heading, Font, Size, B, I, U, Text Color, Highlight)
  function notes(){
    if(!Array.isArray(data.docs))data.docs=[];
    const shell=node('section','','note-docs-shell');
    const side=node('aside','','note-docs-side');
    const main=node('div','','note-docs-main');
    const listWrap=node('div','','note-docs-list');
    const query=fold($('taskSearch').value.trim());

    if(!activeDocId||!data.docs.some(d=>d.id===activeDocId)){
      activeDocId=data.docs[0]?.id||id();
    }
    const ensureCurrentDoc=()=>{
      let doc=data.docs.find(d=>d.id===activeDocId);
      if(!doc){
        doc={id:activeDocId,title:'',content:'',updated_at:'',_draft:true};
        data.docs.unshift(doc);
      }
      return doc;
    };
    const cur=ensureCurrentDoc();

    const newBtn=button(tr('＋ Ghi chú mới'),()=>{
      clearTimeout(docSaveTimer);
      const nid=id();
      data.docs.unshift({id:nid,title:'',content:'',updated_at:'',_draft:true});
      activeDocId=nid;
      render();
      shell.querySelector('.note-doc-title-input')?.focus();
    },'primary note-docs-new');

    function drawDocList(){
      listWrap.replaceChildren();
      const filtered=data.docs.filter(d=>!query||fold((d.title||'')+' '+(d.content||'').replace(/<[^>]+>/g,' ')).includes(query));
      for(const d of filtered){
        const item=node('div','','note-doc-item'+(d.id===activeDocId?' is-active':''));
        const info=node('div','','note-doc-item-main');
        info.append(
          node('span',d.title||tr('Ghi chú chưa đặt tên'),'note-doc-item-title'),
          node('span',d.updated_at?d.updated_at.slice(0,16).replace('T',' '):tr('Bản nháp mới'),'note-doc-item-date')
        );
        const del=button('×',async e=>{
          e.stopPropagation();
          clearTimeout(docSaveTimer);
          if(d._draft){
            data.docs=data.docs.filter(x=>x.id!==d.id);
            if(activeDocId===d.id)activeDocId=data.docs[0]?.id||null;
            render();
            return;
          }
          try{
            const r=await fetch(endpoint,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({action:'delete_doc',id:d.id})});
            const p=await r.json().catch(()=>({}));
            if(r.ok&&p.docs){data=p;if(activeDocId===d.id)activeDocId=data.docs[0]?.id||null;render()}
          }catch(_){}
        },'note-doc-del');
        del.setAttribute('aria-label',tr('Xóa ghi chú'));
        item.onclick=()=>{if(activeDocId===d.id)return;clearTimeout(docSaveTimer);activeDocId=d.id;render()};
        item.append(info,del);
        listWrap.append(item);
      }
      if(!filtered.length)listWrap.append(node('small',tr('Không có ghi chú phù hợp.'),'muted'));
    }
    drawDocList();
    side.append(newBtn,listWrap);

    // Editor Header
    const head=node('div','','note-doc-head');
    const titleInput=node('input','','note-doc-title-input');
    titleInput.type='text';titleInput.maxLength=150;titleInput.value=cur.title||'';
    titleInput.placeholder=tr('Tiêu đề ghi chú…');titleInput.setAttribute('aria-label',tr('Tiêu đề ghi chú'));
    const saveState=node('span',cur._draft?tr('Chưa lưu'):tr('Đã lưu'),'note-doc-save-state');
    const saveBtn=button(tr('Lưu'),()=>persistDoc(true),'primary note-doc-save-btn');
    head.append(titleInput,saveState,saveBtn);

    // Google Docs-style Toolbar
    const toolbar=node('div','','note-rt-toolbar');
    toolbar.setAttribute('role','toolbar');toolbar.setAttribute('aria-label',tr('Định dạng văn bản'));

    const editor=node('div','','note-doc-editor');
    editor.contentEditable='true';
    editor.setAttribute('data-placeholder',tr('Bắt đầu viết ghi chú tại đây…'));
    editor.innerHTML=cur.content||'';

    let currentFontSize=15, currentTextColor='#efeeec', currentHiColor='#ffd54f';

    function captureRange(){
      const sel=window.getSelection();
      if(sel&&sel.rangeCount>0){
        const r=sel.getRangeAt(0);
        if(editor.contains(r.commonAncestorContainer))docSavedRange=r.cloneRange();
      }
    }
    function restoreRange(){
      editor.focus({preventScroll:true});
      if(!docSavedRange)return;
      const sel=window.getSelection();
      if(sel){sel.removeAllRanges();sel.addRange(docSavedRange)}
    }
    function applyInlineCss(prop,val){
      restoreRange();
      const sel=window.getSelection();
      if(!sel||!sel.rangeCount)return;
      const range=sel.getRangeAt(0);
      if(!editor.contains(range.commonAncestorContainer))return;
      if(range.collapsed){
        const span=document.createElement('span');
        span.style[prop]=val;
        span.appendChild(document.createTextNode('\u200B'));
        range.insertNode(span);
        const nr=document.createRange();
        nr.setStart(span.firstChild,1);nr.collapse(true);
        sel.removeAllRanges();sel.addRange(nr);
        docSavedRange=nr.cloneRange();
      }else{
        const span=document.createElement('span');
        span.style[prop]=val;
        const frag=range.extractContents();
        span.appendChild(frag);
        range.insertNode(span);
        const nr=document.createRange();
        nr.selectNodeContents(span);
        sel.removeAllRanges();sel.addRange(nr);
        docSavedRange=nr.cloneRange();
      }
      scheduleDocSave();
    }

    // 1. Heading / Block dropdown
    const blockWrap=node('div','','note-rt-select-wrap');
    const blockSel=node('select');blockSel.dataset.choice='';blockSel.setAttribute('aria-label',tr('Kiểu chữ'));
    for(const [val,lbl] of [['p','Văn bản thường'],['h1','Tiêu đề'],['h2','Tiêu đề phụ'],['h3','Mục nhỏ']]){
      blockSel.append(Object.assign(node('option',tr(lbl)),{value:val}));
    }
    blockSel.onchange=()=>{
      restoreRange();
      try{document.execCommand('formatBlock',false,blockSel.value)}catch(_){}
      const sizes={p:15,h1:26,h2:20,h3:17};
      if(sizes[blockSel.value]){currentFontSize=sizes[blockSel.value];sizeInput.value=String(currentFontSize)}
      scheduleDocSave();syncToolbar();
    };
    blockWrap.append(blockSel);

    // 2. Font family dropdown
    const fontWrap=node('div','','note-rt-select-wrap is-font');
    const fontSel=node('select');fontSel.dataset.choice='';fontSel.setAttribute('aria-label',tr('Font chữ'));
    const styleNow=document.documentElement.dataset.style||'classic';
    const fontNow=document.documentElement.dataset.font||'nunito';
    const fontChoices=styleNow==='notebook'
      ? ['Mali','Patrick Hand','Caveat','Lora','Nunito','Georgia','Arial','Consolas','Times New Roman','Verdana']
      : ['Nunito','Mali','Patrick Hand','Caveat','Lora','Arial','Georgia','Consolas','Times New Roman','Verdana'];
    for(const fname of fontChoices){
      fontSel.append(Object.assign(node('option',fname),{value:fname}));
    }
    if(styleNow==='notebook'){
      fontSel.value=fontNow==='handwritten'?'Patrick Hand':fontNow==='academic'?'Lora':'Mali';
    }
    fontSel.onchange=()=>{applyInlineCss('fontFamily',fontSel.value);syncToolbar()};
    fontWrap.append(fontSel);

    // 3. Font size stepper (- [ 15 ] +)
    const sizeBox=node('div','','note-rt-size');
    const sizeDec=button('−',()=>{setFontSize(currentFontSize-1)});sizeDec.setAttribute('aria-label',tr('Giảm cỡ chữ'));
    const sizeInput=node('input');sizeInput.type='number';sizeInput.min='10';sizeInput.max='72';sizeInput.value=String(currentFontSize);sizeInput.setAttribute('aria-label',tr('Cỡ chữ'));
    const sizeInc=button('+',()=>{setFontSize(currentFontSize+1)});sizeInc.setAttribute('aria-label',tr('Tăng cỡ chữ'));
    function setFontSize(px){
      const next=Math.max(10,Math.min(72,Math.round(Number(px)||15)));
      currentFontSize=next;sizeInput.value=String(next);
      applyInlineCss('fontSize',next+'px');
    }
    sizeDec.onmousedown=e=>{e.preventDefault();captureRange()};
    sizeInc.onmousedown=e=>{e.preventDefault();captureRange()};
    sizeInput.onfocus=()=>sizeInput.select();
    sizeInput.onchange=()=>setFontSize(sizeInput.value);
    sizeBox.append(sizeDec,sizeInput,sizeInc);

    // 4. B / I / U
    const mkFormatBtn=(label,cmd,cls,titleTxt)=>{
      const b=button(label,()=>{restoreRange();try{document.execCommand(cmd,false,null)}catch(_){}scheduleDocSave();syncToolbar()},'note-rt-btn '+cls);
      b.onmousedown=e=>{e.preventDefault();captureRange()};
      b.title=tr(titleTxt);b.setAttribute('aria-pressed','false');
      return b;
    };
    const boldBtn=mkFormatBtn('B','bold','is-bold','In đậm (Ctrl+B)');
    const italicBtn=mkFormatBtn('I','italic','is-italic','In nghiêng (Ctrl+I)');
    const underBtn=mkFormatBtn('U','underline','is-underline','Gạch chân (Ctrl+U)');

    // 5. Text color (A with live bar -> unified Dark HSV Color Picker)
    const textColorBar=node('span','','note-rt-color-bar');textColorBar.style.background=currentTextColor;
    const textColorBtn=button('',e=>{
      e.preventDefault();e.stopPropagation();
      if(typeof window.xyalliaOpenColorPicker==='function'){
        window.xyalliaOpenColorPicker(textColorBtn,currentTextColor,hex=>{
          currentTextColor=hex;textColorBar.style.background=hex;
          restoreRange();
          try{document.execCommand('foreColor',false,hex)}catch(_){applyInlineCss('color',hex)}
          scheduleDocSave();
        });
      }
    },'note-rt-btn');
    textColorBtn.onmousedown=e=>{e.preventDefault();captureRange()};
    textColorBtn.title=tr('Màu chữ');textColorBtn.setAttribute('aria-label',tr('Màu chữ'));
    textColorBtn.append(node('span','A'),textColorBar);

    // 6. Highlight color (Highlighter SVG icon -> unified Dark HSV Color Picker)
    const hiColorBar=node('span','','note-rt-color-bar');hiColorBar.style.background=currentHiColor;
    const hiBtn=button('',e=>{
      e.preventDefault();e.stopPropagation();
      if(typeof window.xyalliaOpenColorPicker==='function'){
        window.xyalliaOpenColorPicker(hiBtn,currentHiColor,hex=>{
          currentHiColor=hex;hiColorBar.style.background=hex;
          restoreRange();
          try{
            if(!document.execCommand('hiliteColor',false,hex))document.execCommand('backColor',false,hex);
          }catch(_){applyInlineCss('backgroundColor',hex)}
          scheduleDocSave();
        });
      }
    },'note-rt-btn');
    hiBtn.onmousedown=e=>{e.preventDefault();captureRange()};
    hiBtn.title=tr('Màu nổi bật (highlight)');hiBtn.setAttribute('aria-label',tr('Màu nổi bật'));
    hiBtn.innerHTML='<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="m9 11-6 6v3h9l3-3"/><path d="m22 12-4.6 4.6a2 2 0 0 1-2.8 0l-5.2-5.2a2 2 0 0 1 0-2.8L14 4"/></svg>';
    hiBtn.append(hiColorBar);

    const clearHiBtn=button(tr('Bỏ nền'),()=>{
      restoreRange();
      try{
        if(!document.execCommand('hiliteColor',false,'transparent'))document.execCommand('backColor',false,'transparent');
      }catch(_){applyInlineCss('backgroundColor','transparent')}
      scheduleDocSave();
    },'note-rt-btn note-rt-clear-hi');
    clearHiBtn.onmousedown=e=>{e.preventDefault();captureRange()};
    clearHiBtn.title=tr('Xóa màu nền chữ đang chọn');

    const sep=()=>node('span','','note-rt-sep');
    toolbar.append(blockWrap,sep(),fontWrap,sep(),sizeBox,sep(),boldBtn,italicBtn,underBtn,textColorBtn,hiBtn,clearHiBtn);

    function syncToolbar(){
      try{
        boldBtn.setAttribute('aria-pressed',String(document.queryCommandState('bold')));
        italicBtn.setAttribute('aria-pressed',String(document.queryCommandState('italic')));
        underBtn.setAttribute('aria-pressed',String(document.queryCommandState('underline')));
      }catch(_){}
      const sel=window.getSelection();
      if(sel&&sel.rangeCount>0){
        const elNode=sel.anchorNode?.nodeType===1?sel.anchorNode:sel.anchorNode?.parentElement;
        if(elNode&&editor.contains(elNode)){
          const cs=getComputedStyle(elNode);
          const px=parseInt(cs.fontSize,10);
          if(Number.isFinite(px)&&px>=10&&px<=72){currentFontSize=px;sizeInput.value=String(px)}
          const block=elNode.closest('h1,h2,h3,p');
          const tag=block?block.tagName.toLowerCase():'p';
          if(blockSel.value!==tag){blockSel.value=tag;window.xyalliaEnhanceChoices?.(blockWrap)}
        }
      }
    }

    async function persistDoc(force=false){
      clearTimeout(docSaveTimer);
      const tVal=titleInput.value.trim();
      const htmlVal=editor.innerHTML;
      if(!force&&!tVal&&!editor.textContent.trim()&&cur._draft)return;
      saveState.textContent=tr('Đang lưu…');
      try{
        const r=await fetch(endpoint,{
          method:'POST',
          headers:{'Content-Type':'application/json'},
          body:JSON.stringify({action:'save_doc',id:activeDocId,title:tVal||tr('Ghi chú chưa đặt tên'),content:htmlVal})
        });
        const p=await r.json().catch(()=>({}));
        if(!r.ok)throw Error(p.error||tr('Chưa lưu được.'));
        data=p;
        const saved=data.docs?.find(d=>d.id===activeDocId);
        if(saved&&!titleInput.value.trim())titleInput.value=saved.title;
        saveState.textContent=tr('Đã lưu');
        drawDocList();
      }catch(err){
        saveState.textContent=err.message||tr('Lỗi lưu');
      }
    }
    function scheduleDocSave(){
      saveState.textContent=tr('Chưa lưu…');
      clearTimeout(docSaveTimer);
      docSaveTimer=setTimeout(()=>persistDoc(false),900);
    }

    titleInput.oninput=()=>{
      const d=data.docs.find(x=>x.id===activeDocId);
      if(d)d.title=titleInput.value;
      drawDocList();
      scheduleDocSave();
    };
    editor.addEventListener('input',scheduleDocSave);
    editor.addEventListener('keyup',()=>{captureRange();syncToolbar()});
    editor.addEventListener('mouseup',()=>{captureRange();syncToolbar()});
    editor.addEventListener('blur',captureRange);

    main.append(head,toolbar,editor);
    shell.append(side,main);
    queueMicrotask(()=>window.xyalliaEnhanceChoices?.(toolbar));
    return shell;
  }

  function render(){for(const [kind,labels] of [['status',stages],['priority',priorities]])for(const [key,v] of Object.entries(options(kind)))if(key)labels[key]=v.label;
    $('noteContent').classList.toggle('wrap-cells',data.preferences?.wrap!==false);
    const modeBar=$('boardModeControls');
    if(modeBar){
      modeBar.replaceChildren();
      if(view==='board'){
        for(const [label,mode] of [['Theo Sprint',true],['Theo trạng thái',false]]){
          const b=button(tr(label),()=>{bySprint=mode;render()});
          b.setAttribute('aria-pressed',String(bySprint===mode));
          modeBar.append(b);
        }
      }
    }
    document.querySelectorAll('[data-view]').forEach(b=>b.setAttribute('aria-pressed',String(b.dataset.view===view)));$('noteContent').replaceChildren(({board,deadlines,calendar,timeline,stats,all,trash,notes})[view]());highlight()}
  document.querySelectorAll('[data-view]').forEach(b=>b.onclick=()=>{view=b.dataset.view;render()});
  $('addTask').onclick=()=>open();$('closeTask').onclick=close;document.addEventListener('keydown',e=>{if(e.key==='Escape'&&!dialog.hidden&&!document.querySelector(':popover-open,dialog[open]'))close()});
  $('expandTask').onclick=()=>expand(!dialog.classList.contains('expanded'));
  $('taskSearch').oninput=render;$('taskFilter').onchange=render;
  for(const timeField of ['estimated','actual']){
    const inp=form.elements[timeField];
    if(!inp)continue;
    inp.addEventListener('blur',()=>{inp.value=formatTime24(inp.value)});
    inp.addEventListener('keydown',e=>{if(e.key==='Enter')inp.value=formatTime24(inp.value)});
  }
  let outsideSideDown=false;
  document.addEventListener('pointerdown',e=>{
    outsideSideDown=!dialog.hidden&&!dialog.contains(e.target)&&!e.target.closest?.('#notePicker,#noteAppearance,.xy-choice-popover,.xy-color-popover,dialog,[data-task],#addTask,.add-column,.note-day-number');
  },true);
  document.addEventListener('click',e=>{
    if(!outsideSideDown)return;
    outsideSideDown=false;
    if(dialog.hidden||busy)return;
    if(document.querySelector('dialog[open],.xy-choice-popover:popover-open,.xy-color-popover:popover-open,#notePicker:popover-open,#noteAppearance:popover-open'))return;
    if(!dialog.contains(e.target)&&!e.target.closest?.('[data-task],#addTask,.add-column,.note-day-number'))close();
  },true);
  form.onsubmit=async e=>{
    e.preventDefault();if(busy)return;
    for(const timeField of ['estimated','actual'])if(form.elements[timeField])form.elements[timeField].value=formatTime24(form.elements[timeField].value);
    const uploads=Object.entries(uploadInputs).map(([kind,input])=>[kind,input.files[0]]).filter(([,file])=>file);
    if(uploads.some(([,file])=>file.size>imageLimit)){$('taskError').textContent=tr('Ảnh phải không quá 2 MB.');return}
    const remove_images=[...removedImages].filter(kind=>!uploadInputs[kind].files.length);
    const payload={action:editing?'edit':'add',id:draftId,...Object.fromEntries(new FormData(form)),remove_images};
    closeAppearance();
    for(const input of Object.values(uploadInputs))input.disabled=true;
    window.xyalliaEnhanceChoices?.(form);
    try{if(await save(payload,uploads))close()}
    finally{
      for(const input of Object.values(uploadInputs))input.disabled=false;
      window.xyalliaEnhanceChoices?.(form);
    }
  };
  $('commentForm').onsubmit=async e=>{e.preventDefault();if(!editing||busy)return;const message=$('commentText').value.trim();if(!message)return;
    if(!pendingComment||pendingComment.message!==message)pendingComment={action:'comment',id:editing,commentId:id(),message};
    if(await save(pendingComment)){pendingComment=null;$('commentText').value='';renderComments()}
  };
  const picker=$('notePicker'),settings=$('settingsDialog');
  const fieldLabels={status:'Trạng thái',priority:'Ưu tiên',tags:'Tags',sprint:'Sprint',view:'Bố cục'};
  const defaults={doing:'blue',done:'green',ready:'purple',review:'yellow',blocked:'red',low:'blue',medium:'yellow',high:'red'};
  const groupColor=name=>data.preferences?.group_colors?.[name]||'default';
  function splitTags(value){return (value||'').split(',').map(v=>v.trim()).filter(Boolean)}
  function options(kind){
    if(kind==='sprint')return Object.fromEntries([['',{label:tr('Chưa có Sprint'),color:'gray'}],...sprints().map(label=>[label,{label,color:groupColor(label)==='default'?'blue':groupColor(label)}])]);
    const base=kind==='status'?defaultStages:kind==='priority'?{'':'Không đặt',...defaultPriorities}:Object.fromEntries([...new Set([...Object.keys(baseTags),...data.tasks.flatMap(t=>splitTags(t.extra?.tags)),...splitTags(form.elements.tags.value)])].map(key=>[key,key]));
    const result={...Object.fromEntries(Object.entries(base).map(([key,label])=>[key,{label:kind==='tags'?label:tr(label),color:(kind==='tags'?baseTags[key]:defaults[key])||'gray'}])),...data.preferences?.[kind]};
    if(kind!=='tags')for(const [key,item] of Object.entries(result))result[key]={...item,label:optionLabel(key,item.label,base)};
    return result;
  }
  function syncPickers(){for(const control of document.querySelectorAll('[data-picker]')){
    const key=control.dataset.picker,value=form.elements[key].value, opts=options(key), parts=key==='tags'?splitTags(value):[value];
    control.replaceChildren(...(parts.length?parts.map(part=>pill(key==='tags'?tagLabel(part,opts[part]?.label||part):opts[part]?.label||part,key,opts[part]?.color)): [node('span',tr('Chọn tags'),'muted')]),node('span','⌄','muted note-caret'));
  }}
  let popupAnchor;
  function clearPopupAnchor(){popupAnchor?.setAttribute('aria-expanded','false');popupAnchor=null}
  picker.addEventListener('toggle',()=>{if(!picker.matches(':popover-open'))clearPopupAnchor()});
  function hidePicker(){if(picker.matches(':popover-open'))picker.hidePopover();clearPopupAnchor()}
  function showPopup(anchor, width){
    const bounds=anchor.getBoundingClientRect(),w=Math.min(width,innerWidth-16);
    popupAnchor=anchor;anchor.setAttribute('aria-expanded','true');
    picker.style.width=w+'px';picker.showPopover();
    picker.style.left=Math.max(8,Math.min(bounds.left,innerWidth-w-8))+'px';
    picker.style.top=Math.max(8,Math.min(bounds.bottom+4,innerHeight-picker.offsetHeight-8))+'px';
    (picker.querySelector('input')||picker.querySelector('button'))?.focus({preventScroll:true});
  }
  function palette(selected,onChange,onLive){
    const list=node('div','','note-color-list');list.append(node('small',tr('Màu sắc'),'muted'));
    for(const [key,label] of Object.entries(colors)){const b=button('',()=>onChange(key),'note-choice note-color-choice');
      b.setAttribute('aria-pressed',String(key===selected));const name=node('span',tr(label),'note-color-name'),dot=node('i','','note-dot');applyColor(dot,key);name.prepend(dot);
      b.append(name,node('span',key===selected?'✓':''));list.append(b)}
    const customBtn=button('',e=>{
      e.preventDefault();e.stopPropagation();
      const startHex=isHexColor(selected)?selected:'#3d5a80';
      if(typeof window.xyalliaOpenColorPicker==='function'){
        window.xyalliaOpenColorPicker(customBtn,startHex,hex=>{
          if(typeof onLive==='function')onLive(hex);
          else onChange(hex);
        });
      }
    },'note-choice note-color-choice note-color-custom-btn');
    const cName=node('span',isHexColor(selected)?selected:tr('Bảng màu…'),'note-color-name');
    const cDot=node('i','','note-dot');applyColor(cDot,isHexColor(selected)?selected:'#3d5a80');
    cName.prepend(cDot);
    customBtn.append(cName,node('span',isHexColor(selected)?'✓':'›'));
    list.append(customBtn);
    return list;
  }
  function groupMenu(sprint,anchor,rename){hidePicker();pickerKind='group';picker.replaceChildren(
    node('strong',sprint),button(tr('✎ Đổi tên nhóm'),()=>{hidePicker();rename()},'note-choice'),
    button(tr('♲ Chuyển vào thùng rác'),()=>trashConfirm(anchor,sprint,{action:'trash_group',name:sprint}), 'note-choice note-danger'),
    palette(groupColor(sprint),async color=>{hidePicker();await save({action:'group_color',name:sprint,color})}));
    showPopup(anchor,192);
  }
  function trashConfirm(anchor,label,payload){
    hidePicker();pickerKind='trash';
    picker.replaceChildren(node('strong',tr('Chuyển vào thùng rác?')),node('p',label,'muted'),
      node('p',payload.action==='trash_group'?tr('Các việc trong Sprint cũng được chuyển vào thùng rác.'):tr('Bạn có thể khôi phục việc này.'),'muted'),
      button(tr('Hủy'),()=>{hidePicker();anchor.focus()},'note-choice'),
      button(tr('Chuyển vào thùng rác'),async()=>{hidePicker();if(await save(payload)&&editing&&!data.tasks.some(t=>t.id===editing))close()},'note-choice note-danger'));
    showPopup(anchor,245);
  }
  function taskMenuButton(t){
    const b=button('⋯',()=>{hidePicker();pickerKind='task-menu';picker.replaceChildren(
      button(tr('Mở chi tiết'),()=>{hidePicker();open(t)},'note-choice'),
      button(tr('♲ Chuyển vào thùng rác'),()=>trashConfirm(b,t.title,{action:'trash',id:t.id}),'note-choice note-danger'));showPopup(b,205)},'note-task-menu');
    b.setAttribute('aria-label',tr('Tùy chọn')+': '+t.title);return b;
  }
  const inlineLabels={status:'Trạng thái',priority:'Ưu tiên',sprint:'Sprint',assignee:'Người phụ trách',due_date:'Ngày hạn'};
  function inlineValue(t,field){
    const current=t[field]??t.extra?.[field]??'', label=tr(inlineLabels[field]), b=button('',()=>inlineEdit(t,field,current,b),'note-inline');
    if(field==='status'||field==='priority')b.classList.add('note-chip-trigger');
    b.setAttribute('aria-label',tr('Sửa')+' '+label+': '+t.title);
    if(field==='status'||field==='priority'||field==='sprint'){
      const opt=options(field)[current];b.append(pill(opt?.label||label,current||field,opt?.color));
    }else{
      b.textContent=current?(field==='due_date'?format(current):current):label;
      if(!current)b.classList.add('muted');
      if(field==='due_date'&&overdue(t))b.classList.add('note-overdue');
    }
    return b;
  }
  function inlineEdit(t,field,current,anchor){
    if(busy)return;hidePicker();pickerKind='inline';
    const submit=async value=>{
      hidePicker();
      const ok=await saveOptimistic({action:'inline',id:t.id,field,value},()=>{
        const target=data.tasks.find(x=>x.id===t.id);
        if(!target)return;
        if(field==='assignee'||field==='sprint'){
          target.extra=target.extra||{};
          target.extra[field]=value;
        }else{
          target[field]=value;
          if(field==='status')target.done=value==='done'?1:0;
        }
      });
      if(ok&&editing===t.id){form.elements[field].value=value;syncPickers()}
    };
    picker.replaceChildren(node('strong',tr(inlineLabels[field])));
    if(['status','priority','sprint'].includes(field)){
      const list=node('div','','note-picker-list');
      for(const [key,opt] of Object.entries(options(field))){
        const b=button('',()=>submit(key),'note-choice');b.append(pill(opt.label,key||field,opt.color),node('span',key===current?'✓':''));list.append(b)}
      picker.append(list);
    }else{
      const editor=node('form','','growth-form'),input=node('input'), apply=node('button',tr('Lưu'));
      input.type=field==='due_date'?'date':'text';input.value=current;input.maxLength=80;input.setAttribute('aria-label',tr(inlineLabels[field]));editor.append(input,apply);
      if(field==='due_date'){input.dataset.choice='';window.xyalliaEnhanceChoices?.(editor)}
      editor.onsubmit=e=>{e.preventDefault();submit(input.value)};picker.append(editor);
    }
    showPopup(anchor,230);
  }
  function pick(kind,anchor){
    const same=picker.matches(':popover-open')&&pickerKind===kind;
    hidePicker();if(same)return;pickerKind=kind;drawPicker();
    showPopup(anchor,Math.max(anchor.getBoundingClientRect().width,kind==='tags'?340:230));
  }
  function drawPicker(){
    const kind=pickerKind,input=form.elements[kind],opts=options(kind),multi=kind==='tags', list=node('div','','note-picker-list');
    const selected=()=>multi?splitTags(input.value):[input.value];
    picker.replaceChildren(node('strong',tr(fieldLabels[kind])),list);
    const change=key=>{
      if(multi){const values=selected(),next=(values.includes(key)?values.filter(v=>v!==key):[...values,key]).join(', ');if(next.length>180)return;input.value=next;drawPicker()}
      else{input.value=key;hidePicker();$('pick-'+kind).focus()}
      syncPickers();
    };
    const active=node('div','','note-picker-input');if(multi&&selected().length){for(const key of selected()){
      const b=button(tagLabel(key,opts[key]?.label||key)+' ×',()=>change(key),'note-chip');applyColor(b,opts[key]?.color||'gray');active.append(b)}}
    if(multi||kind==='sprint'){
      const query=node('input');query.placeholder=tr(multi?'Tìm hoặc tạo tag…':'Tìm hoặc nhập Sprint…');query.maxLength=multi?40:50;query.setAttribute('aria-label',query.placeholder);active.append(query);picker.insertBefore(active,list);
      query.oninput=()=>drawChoices(query.value);
      query.onkeydown=e=>{if(e.key==='Enter'&&query.value.trim()&&!query.value.includes(',')){e.preventDefault();const name=query.value.trim();const match=Object.entries(opts).find(([key,item])=>fold(multi?tagLabel(key,item.label):item.label)===fold(name));change(match?.[0]??name)}};
    }
    function drawChoices(query=''){
      list.replaceChildren();let previous='';
      const entries=Object.entries(opts);
      if(kind==='status')entries.sort(([a],[b])=>Number(a==='done')-Number(b==='done'));
      for(const [key,item] of entries){
        const display=multi?tagLabel(key,item.label):item.label;
        if(query&&!fold(display).includes(fold(query))&&!fold(key).includes(fold(query)))continue;
        const group=kind==='status'?(['none','todo'].includes(key)?'Cần làm':key==='done'?'Đã xong':'Đang thực hiện'):'';
        if(group&&group!==previous){list.append(node('small',tr(group),'muted note-picker-group'));previous=group}
        const b=button('',()=>change(key),'note-choice');b.setAttribute('aria-pressed',String(selected().includes(key)));b.append(pill(display,key,item.color),node('span',selected().includes(key)?'✓':'','muted'));list.append(b);
      }
      const clean=query.trim();
      if(clean&&!clean.includes(',')&&!Object.entries(opts).some(([key,item])=>fold(key)===fold(clean)||fold(multi?tagLabel(key,item.label):item.label)===fold(clean)))list.append(button(tr('＋ Tạo “{name}”').replace('{name}',()=>clean),()=>change(clean),'note-choice'));
    }
    drawChoices();
    if(kind!=='sprint')picker.append(button(tr('⚙ Chỉnh thuộc tính'),()=>openSettings(kind),'note-picker-edit'));
  }
  document.querySelectorAll('[data-picker]').forEach(b=>b.onclick=()=>pick(b.dataset.picker,b));
  for(const kind of ['status','priority','tags']){
    const label=document.querySelector('label[for="pick-'+kind+'"]');
    const trigger=button(tr(fieldLabels[kind]),()=>{
      hidePicker();pickerKind='property';picker.replaceChildren(node('strong',tr(fieldLabels[kind])),
        button(tr('⚙ Chỉnh thuộc tính'),()=>openSettings(kind),'note-choice'),
        button(tr('▦ Tùy chỉnh bố cục'),()=>openSettings('view'),'note-choice'));
      showPopup(trigger,185);
    },'note-property-trigger');trigger.dataset.propertyLabel=kind;trigger.setAttribute('aria-haspopup','dialog');label.replaceWith(trigger);
  }
  dialog.addEventListener('scroll',()=>{hidePicker();positionAppearance()});
  window.addEventListener('resize',positionAppearance);
  function openSettings(kind){if(busy)return;hidePicker();settingsKind=kind;drawSettings();$('settingsError').textContent='';if(!settings.open)settings.showModal()}
  function drawSettings(){
    const fields=$('settingsFields');fields.replaceChildren();$('settingsTitle').textContent=tr('Cài đặt')+' · '+tr(fieldLabels[settingsKind]);
    if(settingsKind==='view'){
      const group=node('select'), label=node('label',tr('Nhóm bảng theo'));group.name='group';group.dataset.choice='';
      for(const [key,name] of [['sprint','Sprint'],['status','Trạng thái']])group.append(Object.assign(node('option',tr(name)),{value:key}));
      group.value=bySprint?'sprint':'status';label.append(group);
      const wrap=node('input'), checkLabel=node('label',tr('Tự xuống dòng nội dung trong bảng'));wrap.type='checkbox';wrap.name='wrap';wrap.checked=data.preferences?.wrap!==false;checkLabel.prepend(wrap);fields.append(label,checkLabel);window.xyalliaEnhanceChoices?.(fields);return;
    }
    function optionRow(key,value){
      const row=node('div','','note-option-edit'),name=node('input'), color=node('input'),menu=node('details','','note-color-menu'), trigger=node('summary');row.dataset.option=key;
      name.value=value.label;name.maxLength=40;name.required=true;name.placeholder=tr('Tên tùy chọn');name.setAttribute('aria-label',tr('Tên tùy chọn'));
      if(settingsKind==='tags'&&key)name.readOnly=true;
      color.type='hidden';color.value=value.color;
      function refreshColor(keepOpen=false){
        const dot=node('i','','note-dot');applyColor(dot,color.value);
        const labelText=isHexColor(color.value)?color.value:tr(colors[color.value]||color.value);
        trigger.replaceChildren(dot,document.createTextNode(labelText));
        if(!keepOpen){
          menu.replaceChildren(trigger,palette(
            color.value,
            key=>{color.value=key;refreshColor(false);menu.open=false;trigger.focus()},
            hex=>{color.value=hex;refreshColor(true)}
          ));
        }
      }
      refreshColor();row.append(name,menu,color);return row;
    }
    for(const [key,value] of Object.entries(options(settingsKind)))if(key)fields.append(optionRow(key,value));
    fields.append(button(tr('＋ Thêm tùy chọn'),()=>{const key=settingsKind==='tags'?'':'x'+id().slice(0,6);const row=optionRow(key,{label:'',color:'gray'});fields.insertBefore(row,fields.lastElementChild);row.firstChild.focus()}));
  }
  $('noteSettings').onclick=()=>openSettings('view');
  document.querySelectorAll('[data-settings]').forEach(b=>b.onclick=()=>openSettings(b.dataset.settings));
  $('closeSettings').onclick=()=>{if(!busy)settings.close()};
  settings.addEventListener('cancel',e=>{if(busy)e.preventDefault()});
  $('settingsForm').onsubmit=async e=>{e.preventDefault();const sf=e.target;
    let payload;
    if(settingsKind==='view')payload={action:'view_settings',group:sf.elements.group.value,wrap:sf.elements.wrap.checked};
    else payload={action:'options',kind:settingsKind,options:Object.fromEntries([...$('settingsFields').querySelectorAll('[data-option]')].map(row=>{
      const label=row.firstChild.value.trim();return [row.dataset.option||label,{label,color:row.lastChild.value}]
    }))};
    if(await save(payload)){if(payload.group){bySprint=payload.group==='sprint';render()}syncPickers();settings.close()}else $('settingsError').textContent=$('noteStatus').textContent;
  };
  window.addEventListener('xyallia-languagechanged',()=>{
    hidePicker();closeAppearance();render();syncPickers();
    appearanceButtons.icon.setAttribute('aria-label',tr('Đổi biểu tượng'));
    if(!dialog.hidden)showCover();
    document.querySelectorAll('[data-property-label]').forEach(b=>{b.textContent=tr(fieldLabels[b.dataset.propertyLabel])});
    if(!dialog.hidden){$('dialogTitle').textContent=tr(editing?'Sửa công việc':'Thêm công việc');expand(dialog.classList.contains('expanded'))}
  });
  render();
})();
