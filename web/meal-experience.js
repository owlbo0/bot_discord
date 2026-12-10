/* Uses the existing signed page identity and picker/input components in meal.html. */
let draftProfileRevision=null, profileSaving=false, generating=false, confirming=false;
let editorState=null, editorVersion=0, estimateBusy=false;
let mealJobId=null,mealPoll=null,restoringDraft=false;
function jobBusy(value){generating=value;$('btnTodayPlan').disabled=value;$('editProfile').disabled=value}
async function draftRequest(path,body){const r=await fetch(url(path),body===undefined?{cache:'no-store'}:{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body),keepalive:true});return readMealResponse(r)}
function saveDraft(){if(restoringDraft||!mealJobId||!currentPlanDraft||generating)return;draftRequest('/api/meal/draft',{jobId:mealJobId,plan:currentPlanDraft,profileRevision:draftProfileRevision}).catch(e=>status('dailyStatus',tr('Chưa lưu được thay đổi bản nháp:')+' '+e.message,true))}
async function restoreDraft(){
  clearTimeout(mealPoll);
  try{const p=await draftRequest('/api/meal/draft');mealJobId=p.jobId||null;
    if(p.state==='running'){jobBusy(true);status('dailyStatus',tr('AI đang tạo thực đơn trên máy chủ. Bạn có thể chuyển trang rồi quay lại.'));mealPoll=setTimeout(restoreDraft,1500);return}
    jobBusy(false);
    if(p.plan){currentPlanDraft=p.plan;draftProfileRevision=p.profileRevision;restoringDraft=true;renderDraft();restoringDraft=false;status('dailyStatus',p.error||tr('Đã khôi phục bản nháp chưa chốt. Bạn có thể sửa rồi chốt.'),!!p.error)}
    else if(p.error)status('dailyStatus',p.error,true);
  }catch(e){jobBusy(false);status('dailyStatus',e.message,true)}
}
const mealMetrics=['calories','protein_g','carbs_g','fat_g','fiber_g'];
const roundMeal=n=>Math.round(n*10)/10;
const cloneMeal=x=>JSON.parse(JSON.stringify(x));

function profileBody(){
  const v=bodyValues();
  return {gender:$('pGender').value,age:v.age,height_cm:v.height,weight_kg:v.weight,
    activity:Number($('pActivity').value),goal_type:currentGoalType,
    goal_weight_change:currentGoalType==='maintain'?0:Number($('pDeltaKg').value),
    meals_count:Number($('pMealsCount').value),preference:$('pPref').value,
    expectedRevision:data.mealProfile?.revision||0};
}
function fillProfile(){
  const p=data.mealProfile;
  if(!p){setGoalType('maintain');return}
  $('pGender').value=p.gender;$('pAge').value=p.age;$('pHeight').value=p.height_cm;$('pWeight').value=p.weight_kg;
  $('pActivity').value=String(p.activity);$('pMealsCount').value=String(p.meals_count);$('pPref').value=p.preference||'';
  $('pDeltaKg').value=p.goal_weight_change||3;setGoalType(p.goal_type);
  ['pGender','pActivity','pMealsCount'].forEach(id=>$(id).dispatchEvent(new Event('change',{bubbles:true})));
}
function renderProfileLabels(){
  const p=data.mealProfile;
  $('btnGenPlan').textContent=tr(p?'Lưu thay đổi':'Lưu hồ sơ & tạo thực đơn');
  if(p){const goal={maintain:'Duy trì cân nặng',lose:'Giảm cân',gain:'Tăng cân'}[p.goal_type];
    $('profileSummaryText').textContent=`${tr(p.gender==='male'?'Nam':'Nữ')} · ${countLabel(p.age,'tuổi')} · ${fmt(p.height_cm)} cm · ${fmt(p.weight_kg)} kg · ${tr(goal)} · ${countLabel(p.meals_count,'bữa/ngày')}`}
}
function renderProfile(){
  const found=!!data.mealProfile;
  $('profileSummary').hidden=!found;$('btnTodayPlan').hidden=!found;$('profileEditor').hidden=found;$('cancelProfile').hidden=!found;
  renderProfileLabels();
}
$('editProfile').onclick=()=>{if(generating)return;fillProfile();$('profileEditor').hidden=false;$('btnTodayPlan').hidden=true;status('pStatus','');$('pWeight').focus()};
$('cancelProfile').onclick=()=>{fillProfile();renderProfile();status('pStatus','')};
$('mealPlanForm').onsubmit=async e=>{
  e.preventDefault();bodyValues();if(profileSaving||!e.target.reportValidity())return;
  const first=!data.mealProfile;profileSaving=true;$('btnGenPlan').disabled=true;
  try{const p=await api('/api/meal/profile',profileBody());data=p.data;renderProfile();renderTodayPlan();status('dailyStatus',tr('Đã lưu hồ sơ riêng. Những lần sau không cần nhập lại.'));if(first)await generateToday()}
  catch(error){status('pStatus',error.message,true)}finally{profileSaving=false;$('btnGenPlan').disabled=false}
};

function sumDraft(plan){
  const totals=Object.fromEntries(mealMetrics.map(k=>[k,0]));
  for(const meal of plan.meals){for(const key of mealMetrics){meal[key]=roundMeal(meal.items.reduce((n,item)=>n+Number(item[key]||0),0));totals[key]+=meal[key]}}
  plan.target_calories=roundMeal(totals.calories);for(const key of mealMetrics.slice(1))plan[key]=roundMeal(totals[key]);return plan;
}
function macroText(item){return `C: ${fmt(item.carbs_g||0)}g · P: ${fmt(item.protein_g||0)}g · L: ${fmt(item.fat_g||0)}g · F: ${fmt(item.fiber_g||0)}g`}
function foodButton(item){
  const safe={name:String(item.name||''),portion:String(item.portion||''),fiberKnown:Object.hasOwn(item,'fiber_g')};
  for(const key of mealMetrics)safe[key]=Number(item[key]||0);
  return `<button type="button" class="food-link" data-food="${esc(JSON.stringify(safe))}" aria-haspopup="dialog">${esc(safe.name)}</button>`;
}
function recipeToggleButton(item,mealType='',planId=null){
  const payload={name:String(item.name||''),portion:String(item.portion||''),meal_type:String(mealType||''),calories:Number(item.calories||0),plan_id:Number.isInteger(planId)?planId:null};
  return `<button type="button" class="recipe-toggle-btn" data-recipe-btn data-recipe="${esc(JSON.stringify(payload))}" aria-expanded="false" title="${esc(tr('Xem cách nấu & nguyên liệu thay thế'))}" aria-label="${esc(tr('Xem cách nấu & nguyên liệu thay thế'))}"><svg viewBox="0 0 12 12" aria-hidden="true" focusable="false"><path d="M4.2 2.2 8 6l-3.8 3.8" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/></svg></button>`;
}
function mealsMarkup(plan,editable=false){
  return plan.meals.map((meal,mi)=>`<div class="plan-meal"><div class="meal-row"><b>${esc(meal.meal_type)}</b><span class="muted">${fmt(meal.calories)} kcal</span></div>${meal.items.map((item,ii)=>`<div class="meal-row"><span>${foodButton(item)} <span class="muted">· ${esc(item.portion)}</span></span><span>${fmt(item.calories)} kcal ${editable?`<button type="button" class="small-button" data-edit-food="${mi}:${ii}">${tr('Sửa')}</button>`:''}</span></div>`).join('')}${editable?`<button type="button" class="small-button" data-add-food="${mi}">${tr('+ Thêm món')}</button>`:''}</div>`).join('');
}
function renderDraft(){
  if(!currentPlanDraft)return;sumDraft(currentPlanDraft);closeFoodPopover();
  $('planTitle').textContent=currentPlanDraft.plan_name;$('planMacros').textContent=`${fmt(currentPlanDraft.target_calories)} ${tr('kcal ước tính')}`;
  $('planMacroBox').textContent=macroText(currentPlanDraft);$('planAdvice').textContent=currentPlanDraft.advice||'';
  $('planMeals').innerHTML=mealsMarkup(currentPlanDraft,true);$('planPreview').hidden=false;
  $('planMeals').querySelectorAll('[data-edit-food]').forEach(b=>b.onclick=()=>openFoodEditor(...b.dataset.editFood.split(':').map(Number)));
  $('planMeals').querySelectorAll('[data-add-food]').forEach(b=>b.onclick=()=>openFoodEditor(Number(b.dataset.addFood),null));
  saveDraft();
}
function currentMealLang(){
  const lang=document.documentElement.lang||'vi';
  return lang==='en'||lang==='zh-CN'?lang:'vi';
}
function renderTodayPlan(){
  const plan=data.todayMeal;$('todayPlan').hidden=!plan;
  if(!plan)return;
  $('todayPlanTotals').textContent=`${pretty(data.today)} · ${fmt(plan.target_calories)} kcal · ${macroText(plan)}`;
  $('todayPlanMeals').innerHTML=mealsMarkup(plan);
  const stale=plan.profileRevision!==data.mealProfile?.revision;
  $('editTodayPlan').disabled=stale;
  $('todayPlanNote').textContent=tr(stale?'Hồ sơ đã cập nhật. Thực đơn này dùng thông số cũ; hãy tạo lại trước khi chốt.':'Lưu thực đơn không tự ghi nhận rằng bạn đã ăn các món này.');
}
async function generateToday(){
  if(generating||confirming)return;jobBusy(true);
  status('dailyStatus',tr('AI đang đọc hồ sơ và tạo bản xem trước…'));
  try{await draftRequest('/api/meal/start',{lang:currentMealLang()});await restoreDraft()}
  catch(error){jobBusy(false);status('dailyStatus',error.message+' '+tr('Hồ sơ và thực đơn đã chốt vẫn được giữ.'),true)}
}
$('btnTodayPlan').onclick=generateToday;
$('editTodayPlan').onclick=()=>{if(!data.todayMeal)return;currentPlanDraft=cloneMeal(data.todayMeal);draftProfileRevision=data.todayMeal.profileRevision;renderDraft();$('planPreview').scrollIntoView({block:'start',behavior:'smooth'})};
$('confirmSavePlan').onclick=async()=>{
  if(!currentPlanDraft||confirming||generating)return;confirming=true;$('confirmSavePlan').disabled=true;
  status('dailyStatus',tr('Đang chốt thực đơn & soạn sẵn nguyên liệu, cách nấu cho các món…'));
  try{const p=await api('/api/meal/confirm',{plan:currentPlanDraft,profileRevision:draftProfileRevision,prewarmRecipes:true,lang:currentMealLang()});data=p.data;hydrateSavedPlanRecipes();currentPlanDraft=null;$('planPreview').hidden=true;closeFoodPopover();renderProfile();renderTodayPlan();renderSavedPlans();status('dailyStatus',tr('Đã chốt thực đơn hôm nay kèm sẵn cách nấu & nguyên liệu thay thế trong nút >.'))}
  catch(error){status('dailyStatus',error.message,true)}finally{confirming=false;$('confirmSavePlan').disabled=false}
};
$('cancelPlan').onclick=async()=>{if(generating)return;try{if(mealJobId)await draftRequest('/api/meal/discard',{jobId:mealJobId});mealJobId=null;currentPlanDraft=null;$('planPreview').hidden=true;closeFoodPopover();status('dailyStatus',tr('Đã bỏ bản nháp; thực đơn đã chốt không thay đổi.'))}catch(e){status('dailyStatus',e.message,true)}};

function factorValue(){const raw=$('editFoodFactor').value.trim();const n=/^\d+(?:[.,]\d+)?$/.test(raw)?Number(raw.replace(',','.')):NaN;return Number.isFinite(n)&&n>=.1&&n<=5?n:null}
function editorChanged(){return !editorState||$('editFoodName').value.trim()!==editorState.base.name||$('editFoodPortion').value.trim()!==editorState.base.portion}
function editorSummary(){
  const factor=factorValue();$('editFoodFactor').setCustomValidity(factor===null?tr('Nhập hệ số từ 0,1 đến 5.'):'');
  $('editFoodSummary').textContent=editorChanged()?tr('Tên món/khẩu phần đã đổi: cần AI ước tính lại trước khi áp dụng.'):factor===null?tr('Kiểm tra hệ số khẩu phần.'):`${fmt(editorState.base.calories*factor)} kcal · ${macroText(Object.fromEntries(mealMetrics.map(k=>[k,editorState.base[k]*factor])))}`;
}
function openFoodEditor(mi,ii){
  if(!currentPlanDraft||confirming||generating)return;editorVersion++;const adding=ii===null;
  const base=adding?{name:'',portion:'',...Object.fromEntries(mealMetrics.map(k=>[k,0]))}:cloneMeal(currentPlanDraft.meals[mi].items[ii]);
  for(const key of mealMetrics)base[key]=Number(base[key]||0);
  editorState={mi,ii,base,adding,estimated:!adding};$('editFoodName').value=base.name;$('editFoodPortion').value=base.portion;$('editFoodFactor').value='1';$('removeFoodItem').hidden=adding;status('foodEditorStatus','');editorSummary();closeFoodPopover();$('foodEditor').showModal();
}
['editFoodName','editFoodPortion','editFoodFactor'].forEach(id=>$(id).oninput=editorSummary);
$('estimateFoodItem').onclick=async()=>{
  if(estimateBusy||!editorState)return;
  if(!$('editFoodName').reportValidity()||!$('editFoodPortion').reportValidity())return;
  const version=editorVersion,name=$('editFoodName').value.trim(),portion=$('editFoodPortion').value.trim();
  estimateBusy=true;$('estimateFoodItem').disabled=true;status('foodEditorStatus',tr('AI đang ước tính món mới…'));
  try{const p=await api('/api/meal/item',{name,portion});if(version!==editorVersion||!$('foodEditor').open)return;
    if(name!==$('editFoodName').value.trim()||portion!==$('editFoodPortion').value.trim()){status('foodEditorStatus',tr('Nội dung đã thay đổi trong lúc tính. Hãy bấm ước tính lại.'),true);return}
    editorState.base=p.item;editorState.estimated=true;$('editFoodName').value=p.item.name;$('editFoodPortion').value=p.item.portion;editorSummary();status('foodEditorStatus',tr('Đã ước tính lại. Bạn có thể áp dụng vào bản nháp.'))}
  catch(error){status('foodEditorStatus',error.message,true)}finally{estimateBusy=false;$('estimateFoodItem').disabled=false}
};
$('foodEditorForm').onsubmit=e=>{
  e.preventDefault();if(!editorState||!currentPlanDraft||estimateBusy)return;const factor=factorValue();
  if(factor===null||!e.target.reportValidity())return;
  if(editorChanged()||!editorState.estimated){status('foodEditorStatus',tr('Hãy nhờ AI ước tính lại tên món/khẩu phần mới trước.'),true);return}
  const item=cloneMeal(editorState.base);for(const key of mealMetrics)item[key]=roundMeal(item[key]*factor);
  if(factor!==1)item.portion=`${fmt(factor)} × (${item.portion})`.slice(0,200);
  const items=currentPlanDraft.meals[editorState.mi].items;
  if(editorState.adding){if(items.length>=15){status('foodEditorStatus',tr('Mỗi bữa tối đa 15 món.'),true);return}items.push(item)}else items[editorState.ii]=item;
  $('foodEditor').close();editorVersion++;renderDraft();
};
$('removeFoodItem').onclick=()=>{if(!editorState||estimateBusy)return;const items=currentPlanDraft.meals[editorState.mi].items;if(items.length<=1){status('foodEditorStatus',tr('Mỗi bữa cần ít nhất một món. Bạn có thể thay món này.'),true);return}items.splice(editorState.ii,1);$('foodEditor').close();editorVersion++;renderDraft()};
$('closeFoodEditor').onclick=()=>{$('foodEditor').close();editorVersion++};$('foodEditor').addEventListener('cancel',()=>editorVersion++);

function foodDetails(item){return `<h3>${esc(item.name)}</h3><p>${esc(item.portion)}</p><b>${tr('Khoảng')} ${fmt(item.calories)} kcal</b><div class="food-numbers"><span>C · Carb<br><b>${fmt(item.carbs_g)} g</b></span><span>P · ${tr('Đạm')}<br><b>${fmt(item.protein_g)} g</b></span><span>L · ${tr('Chất béo')}<br><b>${fmt(item.fat_g)} g</b></span><span>F · ${tr('Chất xơ')}<br><b>${item.fiberKnown?fmt(item.fiber_g)+' g':tr('Chưa có số liệu')}</b></span></div><small>${tr('Ước tính theo khẩu phần. Không phải kết quả đo lường.')}</small>`}
const mobileFood=()=>matchMedia('(hover:none), (max-width:760px)').matches;
let foodAnchor=null,foodCloseTimer=null;
function closeFoodPopover(){clearTimeout(foodCloseTimer);$('foodPopover').hidden=true;foodAnchor?.removeAttribute('aria-describedby');foodAnchor=null}
function placeFoodPopover(){if(!foodAnchor||$('foodPopover').hidden)return;const r=foodAnchor.getBoundingClientRect(),pop=$('foodPopover'),w=pop.offsetWidth,h=pop.offsetHeight;pop.style.left=Math.max(12,Math.min(r.left,innerWidth-w-12))+'px';pop.style.top=Math.max(12,r.bottom+h+8<innerHeight?r.bottom+8:r.top-h-8)+'px'}
function showFood(button,sheet=false){
  clearTimeout(foodCloseTimer);const item=JSON.parse(button.dataset.food);
  if(sheet){closeFoodPopover();$('foodSheetBody').innerHTML=foodDetails(item);$('foodSheet').showModal();return}
  closeFoodPopover();foodAnchor=button;$('foodPopover').innerHTML=foodDetails(item);$('foodPopover').hidden=false;button.setAttribute('aria-describedby','foodPopover');placeFoodPopover();
}
document.addEventListener('pointerover',e=>{const button=e.target.closest?.('[data-food]');if(button&&!mobileFood())showFood(button)});
document.addEventListener('pointerout',e=>{if(e.target.closest?.('[data-food]'))foodCloseTimer=setTimeout(closeFoodPopover,140)});
$('foodPopover').onpointerenter=()=>clearTimeout(foodCloseTimer);$('foodPopover').onpointerleave=()=>foodCloseTimer=setTimeout(closeFoodPopover,140);
document.addEventListener('focusin',e=>{if(e.target.matches?.('[data-food]')&&!mobileFood())showFood(e.target)});
document.addEventListener('focusout',e=>{if(e.target.matches?.('[data-food]'))closeFoodPopover()});
document.addEventListener('click',e=>{const b=e.target.closest?.('[data-food]');if(b)showFood(b,mobileFood());else if(!e.target.closest?.('#foodPopover'))closeFoodPopover()});
document.addEventListener('keydown',e=>{if(e.key==='Escape')closeFoodPopover()});window.addEventListener('resize',closeFoodPopover);document.addEventListener('scroll',closeFoodPopover,{capture:true,passive:true});
$('closeFoodSheet').onclick=()=>$('foodSheet').close();
$('foodSheet').addEventListener('click',e=>{if(e.target!==$('foodSheet'))return;const r=e.target.getBoundingClientRect();if(e.clientX<r.left||e.clientX>r.right||e.clientY<r.top||e.clientY>r.bottom)e.target.close()});
let sheetDrag=null;$('sheetHandle').onpointerdown=e=>{sheetDrag=e.clientY;e.target.setPointerCapture(e.pointerId)};$('sheetHandle').onpointerup=e=>{if(sheetDrag!==null&&e.clientY-sheetDrag>65)$('foodSheet').close();sheetDrag=null};

const RECIPE_STORAGE_KEY='xyallia-meal-recipes-v3';
const recipeCache=new Map();
const prewarmJobs=new Map();
try{
  const stored=JSON.parse(localStorage.getItem(RECIPE_STORAGE_KEY)||'{}');
  for(const [k,v] of Object.entries(stored))recipeCache.set(k,v);
}catch{}
function persistRecipeCache(){
  try{
    const entries=Array.from(recipeCache.entries()).slice(-120);
    localStorage.setItem(RECIPE_STORAGE_KEY,JSON.stringify(Object.fromEntries(entries)));
  }catch{}
}
function currentPrefSig(){
  return String(data?.mealProfile?.preference||'').trim().toLowerCase();
}
function recipeCacheKey(payload){
  const goal=data?.mealProfile?.goal_type||'';
  return `${(payload.name||'').trim().toLowerCase()}|${(payload.portion||'').trim().toLowerCase()}|${goal}|${currentPrefSig()}|${currentMealLang()}`;
}
function hydrateSavedPlanRecipes(){
  const prefSig=currentPrefSig();
  const lang=currentMealLang();
  let added=false;
  for(const plan of (data?.savedPlans||[])){
    for(const meal of (plan.meals||[])){
      for(const item of (meal.items||[])){
        const rec=item?.recipe;
        if(rec&&typeof rec==='object'&&Array.isArray(rec.steps)&&rec.steps.length&&(rec.pref_sig||'')===prefSig&&(rec.lang||'vi')===lang){
          const key=recipeCacheKey({name:item.name,portion:item.portion});
          recipeCache.set(key,rec);
          added=true;
        }
      }
    }
  }
  if(added)persistRecipeCache();
}
function prewarmSavedPlanRecipes(){
  const prefSig=currentPrefSig();
  const lang=currentMealLang();
  const newest=(data?.savedPlans||[])[0];
  if(!newest||!newest.id)return null;
  const missing=(newest.meals||[]).some(m=>(m.items||[]).some(i=>!(i?.recipe&&Array.isArray(i.recipe.steps)&&i.recipe.steps.length&&(i.recipe.pref_sig||'')===prefSig&&(i.recipe.lang||'vi')===lang)));
  if(!missing)return null;
  const jobKey=`${newest.id}:${lang}`;
  if(prewarmJobs.has(jobKey))return prewarmJobs.get(jobKey);
  const job=(async()=>{
    try{
      const res=await api('/api/meal/prewarm-recipes',{plan_id:newest.id,lang});
      if(res?.data){
        data=res.data;
        hydrateSavedPlanRecipes();
      }
    }catch{}finally{
      prewarmJobs.delete(jobKey);
    }
  })();
  prewarmJobs.set(jobKey,job);
  return job;
}
function renderRecipeBody(recipe){
  const ingredientsHtml=(recipe.ingredients||[]).length
    ?`<div class="recipe-section"><div class="recipe-section-title">${tr('Nguyên liệu')}</div><ul class="recipe-ingredients">${recipe.ingredients.map(i=>`<li><b>${esc(i.name)}</b>${i.amount?` · ${esc(i.amount)}`:''}</li>`).join('')}</ul></div>`:'';
  const stepsHtml=(recipe.steps||[]).length
    ?`<div class="recipe-section"><div class="recipe-section-title">${tr('Cách nấu / Chế biến')}</div><ol class="recipe-steps">${recipe.steps.map(s=>`<li>${esc(s)}</li>`).join('')}</ol></div>`:'';
  const subsHtml=(recipe.substitutes||[]).length
    ?`<div class="recipe-section"><div class="recipe-section-title">${tr('Nguyên liệu & gia vị có thể thay thế')}</div><ul class="recipe-subs">${recipe.substitutes.map(s=>`<li class="recipe-sub-row"><div class="recipe-sub-swap"><span class="recipe-sub-orig">${esc(s.original)}</span><span class="recipe-sub-arrow">→</span><span class="recipe-sub-alts">${(s.alternatives||[]).map(esc).join(' · ')}</span></div>${s.note?`<div class="recipe-sub-note">${esc(s.note)}</div>`:''}</li>`).join('')}</ul></div>`:'';
  const tipHtml=recipe.tip?`<div class="recipe-tip"><b>${tr('Mẹo nhỏ')}:</b> ${esc(recipe.tip)}</div>`:'';
  return `<div class="recipe-panel-head"><div class="recipe-badges"><span class="recipe-badge">${esc(recipe.prep_time||'10-15 phút')}</span><span class="recipe-badge">${esc(recipe.difficulty||'Dễ')}</span></div><button type="button" class="recipe-refresh-btn" data-recipe-refresh>${tr('Tạo lại')}</button></div>${ingredientsHtml}${stepsHtml}${subsHtml}${tipHtml}`;
}
async function loadDishRecipe(btn,panel,forceRefresh=false){
  if(panel.dataset.loading==='1')return;
  const payload=JSON.parse(btn.dataset.recipe||'{}');
  const key=recipeCacheKey(payload);
  if(!forceRefresh&&recipeCache.has(key)){
    panel.dataset.loaded='1';
    panel.innerHTML=renderRecipeBody(recipeCache.get(key));
    return;
  }
  panel.dataset.loading='1';
  panel.innerHTML=`<div class="recipe-loading">${tr('Đang tải công thức & gợi ý thay thế…')}</div>`;
  try{
    const lang=currentMealLang();
    const jobKey=payload.plan_id?`${payload.plan_id}:${lang}`:'';
    if(!forceRefresh&&jobKey&&prewarmJobs.has(jobKey)){
      await prewarmJobs.get(jobKey);
      if(recipeCache.has(key)){
        panel.dataset.loaded='1';
        panel.innerHTML=renderRecipeBody(recipeCache.get(key));
        return;
      }
    }
    const res=await api('/api/meal/recipe',{...payload,lang,refresh:forceRefresh});
    if(!res?.recipe)throw new Error(tr('Không nhận được hướng dẫn nấu ăn.'));
    recipeCache.set(key,res.recipe);
    persistRecipeCache();
    panel.dataset.loaded='1';
    panel.innerHTML=renderRecipeBody(res.recipe);
  }catch(err){
    delete panel.dataset.loaded;
    panel.innerHTML=`<div class="recipe-error"><span>${esc(err.message||tr('Không tải được hướng dẫn.'))}</span><button type="button" class="recipe-refresh-btn" data-recipe-refresh>${tr('Thử lại')}</button></div>`;
  }finally{
    delete panel.dataset.loading;
  }
}
document.addEventListener('click',e=>{
  const toggleBtn=e.target.closest?.('[data-recipe-btn]');
  if(toggleBtn){
    closeFoodPopover();
    const wrap=toggleBtn.closest('.plan-dish-wrap');
    const panel=wrap?.querySelector('.recipe-panel');
    if(!panel)return;
    const willOpen=panel.hidden;
    panel.hidden=!willOpen;
    toggleBtn.classList.toggle('is-open',willOpen);
    toggleBtn.setAttribute('aria-expanded',String(willOpen));
    if(willOpen&&panel.dataset.loaded!=='1'){
      loadDishRecipe(toggleBtn,panel,false);
    }
    return;
  }
  const refreshBtn=e.target.closest?.('[data-recipe-refresh]');
  if(refreshBtn){
    const wrap=refreshBtn.closest('.plan-dish-wrap');
    const toggleBtn=wrap?.querySelector('[data-recipe-btn]');
    const panel=wrap?.querySelector('.recipe-panel');
    if(toggleBtn&&panel)loadDishRecipe(toggleBtn,panel,true);
  }
});

hydrateSavedPlanRecipes();fillProfile();renderProfile();renderSavedPlans();renderTodayPlan();
restoreDraft();prewarmSavedPlanRecipes();
window.addEventListener('pageshow',e=>{if(e.persisted)restoreDraft()});

window.addEventListener('xyallia-languagechanged',()=>{hydrateSavedPlanRecipes();setGoalType(currentGoalType);renderTodayPlan();renderSavedPlans();renderProfileLabels();if(currentPlanDraft)renderDraft();prewarmSavedPlanRecipes()});
