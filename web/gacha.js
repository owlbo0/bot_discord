(() => {
  'use strict';

  const root = document.getElementById('gachaRoot');
  if (!root) return;

  const data = typeof DATA === 'object' && DATA ? DATA : {};
  const tokenParam = new URLSearchParams(location.search || '').get('token') || '';
  const apiUrl = (path) => {
    if (!tokenParam) return path;
    return path + (path.indexOf('?') === -1 ? '?' : '&') + 'token=' + encodeURIComponent(tokenParam);
  };

  const getLang = () => {
    let raw = (document.documentElement && document.documentElement.lang) || '';
    if (!raw) {
      try { raw = localStorage.getItem('xyallia-language') || 'vi'; } catch (_) { raw = 'vi'; }
    }
    if (raw === 'en' || raw === 'zh-CN') return raw;
    return 'vi';
  };

  const I18N = {
    vi: {
      devTitle: 'Tính năng đang phát triển',
      devSub: 'Khu vực Gacha hiện chỉ đang mở thử nghiệm nội bộ và chưa phát hành công khai.',
      resultTitle: 'Kết quả',
      resultSub: 'Bấm vào thẻ sau khi lật để xem công thức hoặc hướng dẫn GIF chi tiết.',
      claim: 'Nhận',
      flipAll: 'Lật thẻ thường',
      flipHintPending: 'Bấm từng thẻ để lật · còn {n} thẻ',
      flipHintDone: 'Đã lật hết! Bấm vào thẻ để xem công thức / GIF chi tiết.',
      close: 'Đóng',
      leftCounter: 'Còn {left}/{total} chưa trúng',
      doneCounter: 'Đã quay hết {total}/{total} · Có thể làm mới kho',
      rollErr: 'Không quay được.',
      machineErr: 'Lỗi máy Gacha',
      dailyMenuTitle: 'Thực đơn 1 ngày (Sáng · Trưa · Tối)',
      foodRollTitle: 'Kết quả quay đồ ăn',
      gymComboTitle: 'Combo 5 bài tập hôm nay',
      gymRollTitle: 'Kết quả quay bài tập',
      mainIng: 'Nguyên liệu chính:',
      stepsTitle: 'Cách chế biến tham khảo:',
      loadingRecipe: 'Đang tải & dịch công thức...',
      primaryMuscle: 'Cơ chính: ',
      suggest: 'Gợi ý: ',
      defaultSets: '3 hiệp × 12 lần',
      secMuscles: 'Nhóm cơ hỗ trợ: ',
      gymStepsTitle: 'Hướng dẫn động tác (GIF minh họa):',
      foodCatalogTitle: 'Kho Gacha Đồ Ăn Đa Quốc Gia',
      gymCatalogTitle: 'Kho Bài Tập Gym (GIF)',
      searchFoodPh: 'Tìm tên món ăn...',
      searchGymPh: 'Tìm bài tập, dụng cụ, nhóm cơ...',
      loadingCatalog: 'Đang tải kho...',
      loading: 'Đang tải...',
      noMatch: 'Không có mục nào khớp bộ lọc này.',
      loadErr: 'Không tải được kho dữ liệu.',
      prev: '← Trước',
      next: 'Sau →',
      pageLabel: 'Trang',
      pageInputAria: 'Nhập số trang',
      itemsSuffix: 'mục',
      init3d: 'Đang khởi tạo máy Gacha 3D…',
      soundOn: '🔊 Âm thanh: Bật',
      soundOff: '🔇 Âm thanh: Tắt',
      topbarSub: 'Máy Gacha 3D ({food} món ăn · {gym} bài tập Gym kèm GIF)',
      dragTip: 'Kéo để xoay · Chạm để quay',
      roll1Meal: 'Quay 1 bữa',
      roll1Day: 'Quay 1 ngày',
      roll1: 'Quay x1',
      roll5: 'Quay x5',
      resetPool: 'Làm mới kho',
      viewPool: 'Xem kho ({n})',
      foodMachine: 'Máy gacha đồ ăn',
      gymMachine: 'Máy gacha gym',
      mealWish: 'Mong muốn bữa ăn',
      cuisineWish: 'Ẩm thực quốc gia',
      muscleWish: 'Hôm nay muốn tập gì?',
      gymStyleWish: 'Chế độ tập',
      gymStyles: {
        all: 'Tất cả (Gym & Calisthenics)',
        calisthenics: 'Calisthenics (Body weight)',
        gym: 'Phòng Gym (Tạ & Máy)'
      },
      loadFailTitle: 'Không tải được máy Gacha',
      loadFailSub: 'Vui lòng tải lại trang hoặc dùng /db để mở lại.',
      historyTitle: 'Lịch sử gần đây',
      historySeeAll: 'Xem tất cả →',
      historyClear: 'Xoá lịch sử',
      historyEmpty: 'Chưa có lượt quay nào. Hãy thử quay máy đồ ăn hoặc gym ở trên!',
      historyModalTitle: 'Lịch sử quay Gacha',
      justNow: 'Vừa xong',
      minsAgo: '{n} phút trước',
      hoursAgo: '{n} giờ trước',
      daysAgo: '{n} ngày trước',
      slots: { 'Bữa sáng': 'Bữa sáng', 'Bữa trưa': 'Bữa trưa', 'Bữa tối': 'Bữa tối' },
      origins: { 'Quốc tế': 'Quốc tế', 'Ẩm thực thế giới': 'Ẩm thực thế giới' },
      countries: {},
      meals: {},
      muscles: {}
    },
    en: {
      devTitle: 'Feature in Development',
      devSub: 'The Gacha area is currently in internal testing and not yet publicly available.',
      resultTitle: 'Results',
      resultSub: 'Click a revealed card to view the full recipe or animated GIF guide.',
      claim: 'Claim',
      flipAll: 'Flip Common',
      flipHintPending: 'Tap each card to flip · {n} left',
      flipHintDone: 'All revealed! Tap any card to view recipe or GIF guide.',
      close: 'Close',
      leftCounter: '{left}/{total} remaining',
      doneCounter: 'All {total}/{total} drawn · Ready to reset',
      rollErr: 'Could not roll.',
      machineErr: 'Gacha machine error',
      dailyMenuTitle: 'Daily Menu (Breakfast · Lunch · Dinner)',
      foodRollTitle: 'Food Roll Result',
      gymComboTitle: 'Today’s 5-Exercise Combo',
      gymRollTitle: 'Workout Roll Result',
      mainIng: 'Key Ingredients:',
      stepsTitle: 'Suggested Preparation:',
      loadingRecipe: 'Loading & translating recipe...',
      primaryMuscle: 'Target: ',
      suggest: 'Suggested: ',
      defaultSets: '3 sets × 12 reps',
      secMuscles: 'Secondary muscles: ',
      gymStepsTitle: 'Exercise Instructions (GIF Guide):',
      foodCatalogTitle: 'Global Food Gacha Catalog',
      gymCatalogTitle: 'Gym Exercise Catalog (GIF)',
      searchFoodPh: 'Search dish name...',
      searchGymPh: 'Search exercise, equipment, muscle...',
      loadingCatalog: 'Loading catalog...',
      loading: 'Loading...',
      noMatch: 'No items match this filter.',
      loadErr: 'Failed to load catalog.',
      prev: '← Prev',
      next: 'Next →',
      pageLabel: 'Page',
      pageInputAria: 'Enter page number',
      itemsSuffix: 'items',
      init3d: 'Initializing 3D Gacha machines…',
      soundOn: '🔊 Sound: On',
      soundOff: '🔇 Sound: Off',
      topbarSub: '3D Gacha Studio ({food} dishes · {gym} Gym exercises with GIF)',
      dragTip: 'Drag to rotate · Tap to roll',
      roll1Meal: 'Roll 1 Meal',
      roll1Day: 'Roll Full Day',
      roll1: 'Roll x1',
      roll5: 'Roll x5',
      resetPool: 'Reset Pool',
      viewPool: 'Catalog ({n})',
      foodMachine: 'Food Gacha Machine',
      gymMachine: 'Gym Gacha Machine',
      mealWish: 'Meal Preference',
      cuisineWish: 'Cuisine / Country',
      muscleWish: 'What to train today?',
      gymStyleWish: 'Training Mode',
      gymStyles: {
        all: 'All (Gym & Calisthenics)',
        calisthenics: 'Calisthenics (Bodyweight)',
        gym: 'Gym (Weights & Machines)'
      },
      loadFailTitle: 'Failed to load Gacha Studio',
      loadFailSub: 'Please reload the page or reopen via /db.',
      historyTitle: 'Recent History',
      historySeeAll: 'View all →',
      historyClear: 'Clear history',
      historyEmpty: 'No rolls yet. Try spinning the Food or Gym machine above!',
      historyModalTitle: 'Gacha Roll History',
      justNow: 'Just now',
      minsAgo: '{n}m ago',
      hoursAgo: '{n}h ago',
      daysAgo: '{n}d ago',
      slots: { 'Bữa sáng': 'Breakfast', 'Bữa trưa': 'Lunch', 'Bữa tối': 'Dinner' },
      origins: { 'Quốc tế': 'International', 'Ẩm thực thế giới': 'World Cuisine' },
      countries: {
        all: 'All Countries', vn: 'Vietnam', fr: 'France', it: 'Italy', es: 'Spain', gb: 'United Kingdom',
        gr: 'Greece', us: 'United States', jp: 'Japan', kr: 'South Korea', cn: 'China', th: 'Thailand',
        my: 'Malaysia', tr: 'Turkey', mx: 'Mexico', in: 'India', br: 'Brazil', de: 'Germany', ru: 'Russia',
        pt: 'Portugal', ca: 'Canada', au: 'Australia', ph: 'Philippines', id: 'Indonesia', ma: 'Morocco',
        pl: 'Poland', ar: 'Argentina', jm: 'Jamaica', ie: 'Ireland', ua: 'Ukraine', eg: 'Egypt', world: 'Other Countries'
      },
      meals: {
        all: 'All Meals', breakfast: 'Breakfast', lunch: 'Lunch', dinner: 'Dinner',
        late: 'Late Night', drink: 'Drinks', snack: 'Snacks', bar: 'Bar & Grill'
      },
      muscles: {
        all: 'Random (Full Body)', chest: 'Chest', back: 'Back', 'upper legs': 'Legs',
        shoulders: 'Shoulders & Neck', 'upper arms': 'Arms', waist: 'Core & Abs', cardio: 'Cardio'
      }
    },
    'zh-CN': {
      devTitle: '功能开发中',
      devSub: '扭蛋专区目前仅限内部测试，尚未公开发布。',
      resultTitle: '抽取结果',
      resultSub: '点击翻开的卡片可查看详细食谱或 GIF 动作指导。',
      claim: '收下',
      flipAll: '翻开普通卡',
      flipHintPending: '点击卡片翻开 · 剩余 {n} 张',
      flipHintDone: '已全部翻开！点击卡片查看食谱或 GIF 指导。',
      close: '关闭',
      leftCounter: '剩余 {left}/{total} 未抽中',
      doneCounter: '已抽完 {total}/{total} · 可重置奖池',
      rollErr: '抽取失败。',
      machineErr: '扭蛋机出错',
      dailyMenuTitle: '一日三餐菜单（早 · 午 · 晚）',
      foodRollTitle: '美食抽取结果',
      gymComboTitle: '今日 5 组训练组合',
      gymRollTitle: '健身动作抽取结果',
      mainIng: '主要食材：',
      stepsTitle: '参考做法：',
      loadingRecipe: '正在加载并翻译食谱...',
      primaryMuscle: '目标肌群：',
      suggest: '建议组数：',
      defaultSets: '3 组 × 12 次',
      secMuscles: '辅助肌群：',
      gymStepsTitle: '动作说明（GIF 演示）：',
      foodCatalogTitle: '全球美食扭蛋图鉴',
      gymCatalogTitle: '健身动作图鉴（GIF）',
      searchFoodPh: '搜索菜名...',
      searchGymPh: '搜索动作、器械、肌群...',
      loadingCatalog: '正在加载图鉴...',
      loading: '加载中...',
      noMatch: '没有符合筛选条件的项目。',
      loadErr: '无法加载图鉴数据。',
      prev: '← 上一页',
      next: '下一页 →',
      pageLabel: '第',
      pageInputAria: '输入页码',
      itemsSuffix: '项',
      init3d: '正在初始化 3D 扭蛋机…',
      soundOn: '🔊 音效：开',
      soundOff: '🔇 音效：关',
      topbarSub: '3D 扭蛋机（{food} 道美食 · {gym} 个带 GIF 健身动作）',
      dragTip: '拖动旋转 · 点击抽取',
      roll1Meal: '抽 1 餐',
      roll1Day: '抽 1 天菜单',
      roll1: '单抽 x1',
      roll5: '五连抽 x5',
      resetPool: '重置奖池',
      viewPool: '查看图鉴 ({n})',
      foodMachine: '美食扭蛋机',
      gymMachine: '健身扭蛋机',
      mealWish: '用餐偏好',
      cuisineWish: '国家风味',
      muscleWish: '今天想练什么？',
      gymStyleWish: '训练方式',
      gymStyles: {
        all: '全部（健身房与自重）',
        calisthenics: 'Calisthenics（自重训练）',
        gym: '健身房（器械与自由重量）'
      },
      loadFailTitle: '无法加载扭蛋机',
      loadFailSub: '请刷新页面或使用 /db 重新打开。',
      historyTitle: '最近抽取记录',
      historySeeAll: '查看全部 →',
      historyClear: '清空记录',
      historyEmpty: '暂无抽取记录，快试试上面的美食或健身扭蛋机吧！',
      historyModalTitle: '扭蛋抽取记录',
      justNow: '刚刚',
      minsAgo: '{n}分钟前',
      hoursAgo: '{n}小时前',
      daysAgo: '{n}天前',
      slots: { 'Bữa sáng': '早餐', 'Bữa trưa': '午餐', 'Bữa tối': '晚餐' },
      origins: { 'Quốc tế': '国际风味', 'Ẩm thực thế giới': '世界美食' },
      countries: {
        all: '全部国家', vn: '越南', fr: '法国', it: '意大利', es: '西班牙', gb: '英国',
        gr: '希腊', us: '美国', jp: '日本', kr: '韩国', cn: '中国', th: '泰国',
        my: '马来西亚', tr: '土耳其', mx: '墨西哥', in: '印度', br: '巴西', de: '德国', ru: '俄罗斯',
        pt: '葡萄牙', ca: '加拿大', au: '澳大利亚', ph: '菲律宾', id: '印度尼西亚', ma: '摩洛哥',
        pl: '波兰', ar: '阿根廷', jm: '牙买加', ie: '爱尔兰', ua: '乌克兰', eg: '埃及', world: '其他国家'
      },
      meals: {
        all: '全部餐次', breakfast: '早餐', lunch: '午餐', dinner: '晚餐',
        late: '夜宵', drink: '饮品', snack: '小吃甜点', bar: '下酒菜'
      },
      muscles: {
        all: '随机（全身）', chest: '胸部', back: '背部', 'upper legs': '腿部',
        shoulders: '肩颈', 'upper arms': '手臂', waist: '核心腹肌', cardio: '有氧'
      }
    }
  };

  const t = (key, vars) => {
    const lang = getLang();
    const dict = I18N[lang] || I18N.vi;
    let str = dict[key] !== undefined ? dict[key] : (I18N.vi[key] || key);
    if (vars) {
      for (const [k, v] of Object.entries(vars)) {
        str = str.replace(new RegExp('\\{' + k + '\\}', 'g'), String(v));
      }
    }
    return str;
  };
  const tCountry = (code, fallback) => {
    const lang = getLang();
    const map = (I18N[lang] && I18N[lang].countries) || {};
    if (code && code !== 'world' && map[code]) return map[code];
    if (code === 'all' && map.all) return map.all;
    const origMap = (I18N[lang] && I18N[lang].origins) || {};
    if (fallback && origMap[fallback]) return origMap[fallback];
    if (code === 'world' && (!fallback || fallback === 'Quốc gia khác') && map.world) return map.world;
    return fallback || (map[code] || '');
  };
  const tMeal = (id, fallback) => {
    const map = (I18N[getLang()] && I18N[getLang()].meals) || {};
    return map[id] || fallback || id;
  };
  const tMuscle = (id, fallback) => {
    const map = (I18N[getLang()] && I18N[getLang()].muscles) || {};
    return map[id] || fallback || id;
  };
  const tGymStyle = (id, fallback) => {
    const map = (I18N[getLang()] && I18N[getLang()].gymStyles) || {};
    return map[id] || fallback || id;
  };
  const tSlot = (slot) => {
    const map = (I18N[getLang()] && I18N[getLang()].slots) || {};
    return map[slot] || slot;
  };

  if (!data.gachaAllowed) {
    const devCard = document.createElement('div');
    devCard.className = 'card gacha-dev-card';
    devCard.innerHTML =
      '<div class="gacha-dev-ico" aria-hidden="true">🛠️</div>' +
      '<h2 style="margin:0">' + t('devTitle') + '</h2>' +
      '<p class="gacha-sub">' + t('devSub') + '</p>';
    root.replaceChildren(devCard);
    return;
  }

  const DOODLE = {
    food: '<svg class="gacha-doodle" viewBox="0 0 100 100" aria-hidden="true"><path d="M14 52h72c-2 22-16 32-36 32S16 74 14 52Z" fill="#ff7a2b"/><path d="M38 84h24v7H38Z" fill="#d95f1e"/><path d="M24 52c4-12 14-10 18-4 5-10 18-9 21 0 5-6 12-4 13 4" fill="#ffd98a"/><path d="M52 40 88 12M60 43 93 23"/></svg>',
    gym: '<svg class="gacha-doodle" viewBox="0 0 100 100" aria-hidden="true"><path d="M30 46h40v9H30Z" fill="#f1ede6"/><path d="M18 28h13v45H18ZM69 28h13v45H69Z" fill="#ff7a2b"/><path d="M7 37h11v27H7ZM82 37h11v27H82Z" fill="#d95f1e"/></svg>',
    bag: '<svg viewBox="0 0 100 100" aria-hidden="true"><path d="M24 12l7 7 6-7 7 7 6-7 6 7 7-7 6 7 7-7v76l-7-7-6 7-7-7-6 7-6-7-7 7-6-7-7 7Z" fill="#fffaf0"/><path d="M24 27h52M24 73h52"/><path d="M40 43c1-13 21-13 20 0 0 7-10 7-10 15M50 66v1"/></svg>'
  };

  let soundEnabled = true;
  let audioCtx = null;

  const SFX_URLS = {
    nut: '/gacha-sound/1-van-nut.wav?v=2',
    spin: '/gacha-sound/2-xao-goi-mu.wav?v=2',
    flip: '/gacha-sound/3-lat-the.wav?v=2',
    ss: '/gacha-sound/4-lat-ss.wav?v=2',
    chargeSS: '/gacha-sound/5-tich-luc-ss.wav?v=2',
    chargeSSS: '/gacha-sound/6-tich-luc-sss.wav?v=2',
    chimeS: '/gacha-sound/7-chuong-s.wav?v=2',
    sss: '/gacha-sound/8-lat-sss.wav?v=2'
  };
  const sfxCache = {};
  const sfxFailed = {};
  for (const [k, url] of Object.entries(SFX_URLS)) {
    try {
      const a = new Audio(url);
      a.preload = 'auto';
      a.addEventListener('error', () => { sfxFailed[k] = true; });
      sfxCache[k] = a;
    } catch (_) {
      sfxFailed[k] = true;
    }
  }
  function playSfx(k, rate, delaySec) {
    if (!soundEnabled) return;
    const url = SFX_URLS[k];
    if (!url || sfxFailed[k]) {
      playTone(k === 'spin' || k === 'nut' ? 'spin' : 'reveal', k === 'sss' ? 5 : (k === 'ss' ? 4 : 2));
      return;
    }
    const go = () => {
      try {
        const a = new Audio(url);
        a.playbackRate = rate || 1;
        a.volume = 0.9;
        const p = a.play();
        if (p && typeof p.catch === 'function') {
          p.catch(() => {
            playTone(k === 'spin' || k === 'nut' ? 'spin' : 'reveal', k === 'sss' ? 5 : (k === 'ss' ? 4 : 2));
          });
        }
      } catch (_) {}
    };
    if (delaySec) setTimeout(go, delaySec * 1000);
    else go();
  }

  function playTone(kind, rarity) {
    if (!soundEnabled) return;
    try {
      const AC = window.AudioContext || window.webkitAudioContext;
      if (!AC) return;
      if (!audioCtx) audioCtx = new AC();
      if (audioCtx.state === 'suspended') Promise.resolve(audioCtx.resume()).catch(() => {});
      const now = audioCtx.currentTime;
      const osc = audioCtx.createOscillator();
      const gain = audioCtx.createGain();
      osc.connect(gain);
      gain.connect(audioCtx.destination);
      if (kind === 'spin') {
        osc.type = 'triangle';
        osc.frequency.setValueAtTime(190, now);
        osc.frequency.exponentialRampToValueAtTime(360, now + 0.14);
        gain.gain.setValueAtTime(0.06, now);
        gain.gain.exponentialRampToValueAtTime(0.001, now + 0.16);
        osc.start(now);
        osc.stop(now + 0.17);
      } else {
        const baseFreq = [330, 392, 493.88, 587.33, 783.99][(rarity || 1) - 1] || 392;
        osc.type = rarity >= 4 ? 'sine' : 'triangle';
        osc.frequency.setValueAtTime(baseFreq, now);
        osc.frequency.exponentialRampToValueAtTime(baseFreq * 1.45, now + 0.14);
        gain.gain.setValueAtTime(0.08, now);
        gain.gain.exponentialRampToValueAtTime(0.001, now + 0.34);
        osc.start(now);
        osc.stop(now + 0.36);
      }
    } catch (_) {}
  }

  function el(tag, attrs, children) {
    const node = document.createElement(tag);
    if (attrs) {
      for (const [k, v] of Object.entries(attrs)) {
        if (k === 'className') node.className = v;
        else if (k === 'textContent') node.textContent = v;
        else if (k === 'innerHTML') node.innerHTML = v;
        else if (k.startsWith('on') && typeof v === 'function') node[k.toLowerCase()] = v;
        else if (k === 'disabled') node.disabled = Boolean(v);
        else if (k === 'hidden') node.hidden = Boolean(v);
        else if (v !== null && v !== undefined) node.setAttribute(k, String(v));
      }
    }
    if (Array.isArray(children)) {
      for (const ch of children) {
        if (ch) node.appendChild(ch);
      }
    }
    return node;
  }

  function createItemVisual(item, useGif) {
    const primary = useGif && item.gifUrl ? item.gifUrl : (item.img || item.thumbUrl || '');
    const fallback = useGif && item.gifFallbackUrl ? item.gifFallbackUrl : (item.thumbFallbackUrl || '');
    const doodleKey = item.machine === 'gym' ? 'gym' : 'food';
    if (!primary) {
      const wrap = el('div');
      wrap.innerHTML = DOODLE[doodleKey];
      return wrap.firstChild;
    }

    const img = el('img', {
      alt: item.name || '',
      loading: useGif ? 'eager' : 'lazy',
      className: item.machine === 'gym' ? 'is-contain' : ''
    });
    let stage = 0;
    img.onerror = () => {
      if (stage === 0 && fallback && img.src !== fallback) {
        stage = 1;
        img.src = fallback;
      } else if (stage <= 1 && item.thumbUrl && img.src !== item.thumbUrl) {
        stage = 2;
        img.src = item.thumbUrl;
      } else if (stage < 3 && img.parentNode) {
        stage = 3;
        const holder = document.createElement('div');
        holder.innerHTML = DOODLE[doodleKey];
        if (holder.firstChild) img.replaceWith(holder.firstChild);
      }
    };
    img.src = primary;
    return img;
  }

  const STORAGE_KEYS = { food: 'xyallia-gacha-used-food-v2', gym: 'xyallia-gacha-used-gym-v2' };
  const STORAGE_HISTORY_KEY = 'xyallia-gacha-history-v1';
  const readUsed = (machine) => {
    try {
      const arr = JSON.parse(localStorage.getItem(STORAGE_KEYS[machine]) || '[]');
      return Array.isArray(arr) ? arr.map(String) : [];
    } catch (_) {
      return [];
    }
  };
  const writeUsed = (machine, list) => {
    try {
      localStorage.setItem(STORAGE_KEYS[machine], JSON.stringify(list.slice(-1500)));
    } catch (_) {}
  };
  const readHistory = () => {
    try {
      const arr = JSON.parse(localStorage.getItem(STORAGE_HISTORY_KEY) || '[]');
      return Array.isArray(arr) ? arr : [];
    } catch (_) {
      return [];
    }
  };
  const writeHistory = (list) => {
    try {
      localStorage.setItem(STORAGE_HISTORY_KEY, JSON.stringify(list.slice(0, 80)));
    } catch (_) {}
  };
  const formatTimeAgo = (ts) => {
    const diffSec = Math.max(0, Math.floor((Date.now() - (Number(ts) || Date.now())) / 1000));
    if (diffSec < 60) return t('justNow');
    const mins = Math.floor(diffSec / 60);
    if (mins < 60) return t('minsAgo', { n: mins });
    const hours = Math.floor(mins / 60);
    if (hours < 24) return t('hoursAgo', { n: hours });
    return t('daysAgo', { n: Math.floor(hours / 24) });
  };

  const state = {
    meta: null,
    busyFood: false,
    busyGym: false,
    foodCountry: 'all',
    foodMealType: 'all',
    gymMuscle: 'all',
    gymStyle: 'all',
    usedFood: readUsed('food'),
    usedGym: readUsed('gym'),
    history: readHistory(),
    historyBodyEl: null,
    machines3d: { food: null, gym: null },
    statusEls: { food: null, gym: null },
    btnRefs: { food: [], gym: [] }
  };

  // Hidden SVG wobble filter + Notebook Result Dialog + Catalog/Detail Modals
  const wobbleSvg = document.createElementNS('http://www.w3.org/2000/svg', 'svg');
  wobbleSvg.setAttribute('width', '0');
  wobbleSvg.setAttribute('height', '0');
  wobbleSvg.setAttribute('aria-hidden', 'true');
  wobbleSvg.style.position = 'absolute';
  wobbleSvg.innerHTML = '<filter id="gachaWobble"><feTurbulence baseFrequency=".05" numOctaves="2" seed="3"/><feDisplacementMap in="SourceGraphic" scale="4"/></filter>';

  const resultDialog = el('dialog', { className: 'gacha-result-dlg', 'aria-label': 'Gacha Results' });
  const resultTitle = el('h2', { textContent: t('resultTitle') });
  const resultSub = el('p', { className: 'gacha-result-sub', textContent: t('resultSub') });
  const resultCards = el('div', { className: 'gacha-flip-cards' });
  const flipAllBtn = el('button', { type: 'button', className: 'gacha-all-btn', textContent: t('flipAll') });
  const resultOk = el('button', { type: 'button', className: 'gacha-ok-btn', textContent: t('claim'), onclick: () => resultDialog.close() });
  const resultBtns = el('div', { className: 'gacha-result-btns' }, [flipAllBtn, resultOk]);
  resultDialog.append(resultTitle, resultSub, resultCards, resultBtns);

  const catalogDialog = el('dialog', { className: 'gacha-dialog' });
  const detailDialog = el('dialog', { className: 'gacha-dialog' });
  document.body.append(wobbleSvg, resultDialog, catalogDialog, detailDialog);

  const RARE_TIME = { 4: { charge: 1.7, flip: 1.4 }, 5: { charge: 2.8, flip: 2.2 } };
  const isRareItem = (item) => Number(item && item.rarity) >= 4;
  let flipLock = false;
  let flipPending = 0;
  let flipItems = [];

  resultDialog.addEventListener('cancel', (e) => {
    if (flipLock) e.preventDefault();
  });

  function updateFlipHint() {
    resultSub.textContent = flipPending > 0
      ? t('flipHintPending', { n: flipPending })
      : t('flipHintDone');
    flipAllBtn.disabled = flipLock || !resultCards.querySelector('.gacha-flip:not(.is-open)');
    resultOk.disabled = flipLock;
  }

  function flipCardNode(card, item) {
    if (flipLock || card.classList.contains('is-open')) return;
    const rNum = Number(item.rarity) || 1;
    const rName = item.rarityName || 'B';
    if (!isRareItem(item)) {
      card.style.setProperty('--ft', '.55s');
      card.classList.add('is-open');
      playSfx('flip', rName === 'A' ? 1.12 : 1);
      if (rNum === 3 || rName === 'S') {
        playSfx('chimeS', 1, 0.15);
        card.classList.add('is-shine');
      }
      flipPending = Math.max(0, flipPending - 1);
      updateFlipHint();
      return;
    }

    const calm = window.matchMedia && window.matchMedia('(prefers-reduced-motion:reduce)').matches;
    const timing = RARE_TIME[rNum] || RARE_TIME[4];
    const ch = calm ? 0.3 : timing.charge;
    const fl = calm ? 0.01 : timing.flip;
    flipLock = true;
    resultDialog.classList.add('is-rare');
    resultCards.classList.add('is-focus');
    card.classList.add('is-active', 'is-big');

    const rc = card.getBoundingClientRect();
    const dr = resultDialog.getBoundingClientRect();
    const burst = el('div', {
      className: 'gacha-burst',
      style: `left:${rc.left - dr.left + rc.width / 2}px;top:${rc.top - dr.top + rc.height / 2}px;--r-color:${item.rarityColor || '#ff7a2b'};--ct:${ch}s`
    });
    resultDialog.appendChild(burst);
    card.style.setProperty('--ct', ch + 's');
    card.classList.add('is-charging');
    playSfx(rNum === 5 ? 'chargeSSS' : 'chargeSS');
    updateFlipHint();

    setTimeout(() => {
      if (!resultDialog.open) {
        burst.remove();
        flipLock = false;
        return;
      }
      card.classList.remove('is-charging');
      card.style.setProperty('--ft', fl + 's');
      card.classList.add('is-open');
      playSfx(rNum === 5 ? 'sss' : 'ss', 1, fl * 0.45);
      setTimeout(() => {
        burst.classList.add('is-pop');
        card.classList.add('is-shine');
      }, fl * 450);
      setTimeout(() => {
        card.classList.remove('is-big', 'is-active');
        resultCards.classList.remove('is-focus');
        resultDialog.classList.remove('is-rare');
        burst.remove();
        flipLock = false;
        flipPending = Math.max(0, flipPending - 1);
        updateFlipHint();
      }, fl * 1000 + 900);
    }, ch * 1000);
  }

  flipAllBtn.onclick = () => {
    if (flipLock) return;
    [...resultCards.querySelectorAll('.gacha-flip:not(.is-open)')].forEach((card, i) => {
      const idx = Number(card.dataset.idx);
      const it = flipItems[idx];
      if (it && !isRareItem(it)) {
        setTimeout(() => flipCardNode(card, it), i * 90);
      }
    });
  };

  function showFlipResults(title, items) {
    if (resultDialog.open) resultDialog.close();
    resultDialog.querySelectorAll('.gacha-burst').forEach((b) => b.remove());
    flipLock = false;
    flipPending = items.length;
    flipItems = items;
    resultDialog.className = 'gacha-result-dlg';
    resultCards.className = 'gacha-flip-cards';
    resultTitle.textContent = title || t('resultTitle');
    flipAllBtn.textContent = t('flipAll');
    resultOk.textContent = t('claim');

    resultCards.replaceChildren(...items.map((item, idx) => {
      const rName = item.rarityName || 'B';
      const picChildren = [createItemVisual(item, item.machine === 'gym')];
      if (item.slot) picChildren.push(el('span', { className: 'gacha-flip-slot', textContent: tSlot(item.slot) }));
      picChildren.push(el('span', {
        className: 'gacha-flip-rarity rk-' + rName,
        style: '--r-color:' + (item.rarityColor || '#4b69ff') + (item.rarity === 5 ? ';color:#2b2420' : ''),
        textContent: rName
      }));

      const metaText = item.machine === 'food'
        ? tCountry(item.country, item.countryName || '')
        : (tMuscle(item.bodyPart, item.bodyPartVi) || item.equipment || '');

      const front = el('div', {
        className: 'gacha-flip-face gacha-flip-front',
        style: '--r-color:' + (item.rarityColor || '#4b69ff')
      }, [
        el('div', { className: 'gacha-flip-pic' }, picChildren),
        el('div', { className: 'gacha-flip-name', textContent: item.name }),
        el('div', { className: 'gacha-flip-meta', textContent: metaText })
      ]);

      const back = el('div', { className: 'gacha-flip-face gacha-flip-back', innerHTML: DOODLE.bag });
      const card = el('div', {
        className: 'gacha-flip',
        'data-idx': String(idx),
        role: 'button',
        tabindex: '0',
        style: '--d:' + (idx * 0.18) + 's;--r-color:' + (item.rarityColor || '#ff7a2b')
      }, [back, front]);
      card.onclick = () => {
        if (!card.classList.contains('is-open')) {
          flipCardNode(card, item);
        } else if (!flipLock) {
          openDetailModal(item);
        }
      };
      card.onkeydown = (e) => {
        if (e.key === 'Enter' || e.key === ' ') {
          e.preventDefault();
          card.click();
        }
      };
      return card;
    }));

    updateFlipHint();
    resultDialog.showModal();
  }

  function updateMachineUi(machine) {
    if (!state.meta) return;
    const total = state.meta.counts[machine] || 0;
    const used = machine === 'food' ? state.usedFood : state.usedGym;
    const left = Math.max(0, total - used.length);
    const busy = machine === 'food' ? state.busyFood : state.busyGym;
    const statusEl = state.statusEls[machine];
    if (statusEl) {
      statusEl.textContent = left > 0
        ? t('leftCounter', { left, total })
        : t('doneCounter', { total });
    }
    const btns = state.btnRefs[machine] || [];
    btns.forEach((b) => { b.disabled = busy; });
  }

  async function runRoll(machine, mode) {
    if (machine === 'gym' && mode === 'multi' && window.innerWidth <= 680) {
      mode = 'single';
    }
    const busyKey = machine === 'food' ? 'busyFood' : 'busyGym';
    if (state[busyKey]) return;
    state[busyKey] = true;
    updateMachineUi(machine);
    playSfx('nut');
    playSfx('spin');
    if (state.machines3d[machine]) state.machines3d[machine].spin();

    const excludeIds = machine === 'food' ? state.usedFood : state.usedGym;
    const payload = machine === 'food'
      ? { machine: 'food', mode, country: state.foodCountry, mealType: state.foodMealType, excludeIds }
      : { machine: 'gym', mode, muscle: state.gymMuscle, style: state.gymStyle, excludeIds };

    const spinFloor = new Promise((res) => setTimeout(res, 1350));
    let rollData = null;
    let rollErr = null;
    try {
      const [resp] = await Promise.all([
        fetch(apiUrl('/api/gacha/roll'), {
          method: 'POST',
          credentials: 'same-origin',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify(payload)
        }).then(async (r) => {
          const json = await r.json().catch(() => ({}));
          if (!r.ok) throw new Error(json.error || t('rollErr'));
          return json;
        }),
        spinFloor
      ]);
      rollData = resp;
    } catch (err) {
      rollErr = err;
      await spinFloor;
    }

    state[busyKey] = false;
    if (rollErr) {
      updateMachineUi(machine);
      if (state.statusEls[machine]) state.statusEls[machine].textContent = rollErr.message || t('machineErr');
      return;
    }

    const items = Array.isArray(rollData && rollData.items) ? rollData.items : [];
    const usedArr = machine === 'food' ? state.usedFood : state.usedGym;
    const seenSet = new Set(usedArr);
    for (const it of items) {
      if (it && it.id && !seenSet.has(String(it.id))) {
        seenSet.add(String(it.id));
        usedArr.push(String(it.id));
      }
    }
    writeUsed(machine, usedArr);
    if (items.length) {
      const nowTs = Date.now();
      const newEntries = items.map((it) => ({ ts: nowTs, item: it }));
      state.history = [...newEntries, ...state.history].slice(0, 80);
      writeHistory(state.history);
      renderHistoryStrip();
    }
    updateMachineUi(machine);

    const dlgTitle = machine === 'food'
      ? (mode === 'multi' ? t('dailyMenuTitle') : t('foodRollTitle'))
      : (mode === 'multi' ? t('gymComboTitle') : t('gymRollTitle'));
    if (items.length) showFlipResults(dlgTitle, items);
  }

  async function openDetailModal(item) {
    detailDialog.innerHTML = '';
    const closeBtn = el('button', { type: 'button', className: 'gacha-btn', textContent: t('close'), onclick: () => detailDialog.close() });
    const titleEl = el('h3', { textContent: item.name });
    const head = el('div', { className: 'gacha-dialog-head' }, [titleEl, closeBtn]);

    const body = el('div', { className: 'gacha-dialog-body' });
    const mediaBox = el('div', {
      className: 'gacha-detail-media',
      style: '--r-color:' + (item.rarityColor || '#4b69ff')
    }, [createItemVisual(item, item.machine === 'gym')]);

    const infoBox = el('div', { className: 'gacha-detail-info' });
    const rName = item.rarityName || 'B';
    const badges = el('div', { className: 'gacha-detail-badges' }, [
      el('span', {
        className: 'gacha-tag rk-' + rName,
        style: 'background:' + (item.rarityColor || '#4b69ff') + ';color:' + (item.rarity === 5 ? '#2b2420' : '#fff') + ';border-color:#2b2420;letter-spacing:.04em',
        textContent: rName
      })
    ]);

    if (item.machine === 'food') {
      badges.appendChild(el('span', { className: 'gacha-tag', textContent: tCountry(item.country, item.countryName) }));
      for (const mId of (item.mealTypes || [])) {
        badges.appendChild(el('span', { className: 'gacha-tag', textContent: tMeal(mId, mId) }));
      }
      infoBox.append(badges);
      if (item.desc) infoBox.appendChild(el('p', { style: 'margin:0;line-height:1.5', textContent: item.desc }));

      const extraWrap = el('div', { className: 'gacha-detail-info' });
      const renderFoodExtras = (d) => {
        if (d.name && titleEl) titleEl.textContent = d.name;
        extraWrap.innerHTML = '';
        if (Array.isArray(d.ingredients) && d.ingredients.length) {
          extraWrap.appendChild(el('strong', { textContent: t('mainIng') }));
          extraWrap.appendChild(el('div', { className: 'gacha-ing-list' }, d.ingredients.slice(0, 14).map((x) =>
            el('span', { className: 'gacha-tag', textContent: x })
          )));
        }
        if (d.instructions) {
          extraWrap.appendChild(el('strong', { textContent: t('stepsTitle') }));
          extraWrap.appendChild(el('p', {
            style: 'margin:0;font-size:13px;line-height:1.55;white-space:pre-line',
            textContent: d.instructions
          }));
        }
      };
      renderFoodExtras(item);
      infoBox.appendChild(extraWrap);

      if (item.mdb || !item.instructions) {
        const loadingHint = el('p', { className: 'gacha-sub', textContent: t('loadingRecipe') });
        extraWrap.appendChild(loadingHint);
        const uiLang = getLang();
        const detailPath = '/api/gacha/food-detail/' + encodeURIComponent(item.id) + '?lang=' + encodeURIComponent(uiLang);
        fetch(apiUrl(detailPath), { credentials: 'same-origin' })
          .then((r) => r.json())
          .then((full) => {
            if (full && !full.error) renderFoodExtras(full);
            else loadingHint.remove();
          })
          .catch(() => loadingHint.remove());
      }
    } else {
      badges.appendChild(el('span', { className: 'gacha-tag', textContent: tMuscle(item.bodyPart, item.bodyPartVi) }));
      badges.appendChild(el('span', { className: 'gacha-tag', textContent: item.equipment }));
      if (item.target) badges.appendChild(el('span', { className: 'gacha-tag', textContent: t('primaryMuscle') + item.target }));
      infoBox.append(badges);

      infoBox.appendChild(el('div', {
        className: 'gacha-tag',
        style: 'justify-self:start',
        textContent: t('suggest') + (item.setsReps || t('defaultSets'))
      }));

      if (Array.isArray(item.secondaryMuscles) && item.secondaryMuscles.length) {
        infoBox.appendChild(el('div', {
          style: 'font-size:12.5px;color:var(--muted)',
          textContent: t('secMuscles') + item.secondaryMuscles.join(', ')
        }));
      }

      if (Array.isArray(item.steps) && item.steps.length) {
        infoBox.appendChild(el('strong', { textContent: t('gymStepsTitle') }));
        infoBox.appendChild(el('ol', { className: 'gacha-steps' }, item.steps.map((s) => el('li', { textContent: s }))));
      }
    }

    body.appendChild(el('div', { className: 'gacha-detail-layout' }, [mediaBox, infoBox]));
    detailDialog.appendChild(el('div', { className: 'gacha-dialog-inner' }, [head, body]));
    detailDialog.showModal();
  }

  function buildCatalogCard(item) {
    const firstMealId = (item.mealTypes || [])[0] || '';
    const firstMealLabel = firstMealId ? tMeal(firstMealId, (item.mealTypeLabels || [])[0] || '') : ((item.mealTypeLabels || [])[0] || '');
    const sub = item.machine === 'food'
      ? (tCountry(item.country, item.countryName) + (firstMealLabel ? ' · ' + firstMealLabel : ''))
      : (tMuscle(item.bodyPart, item.bodyPartVi) + ' · ' + item.equipment);

    return el('button', {
      type: 'button',
      className: 'gacha-card',
      style: '--r-color:' + (item.rarityColor || '#4b69ff'),
      onclick: () => openDetailModal(item)
    }, [
      el('div', { className: 'gacha-card-media' }, [
        createItemVisual(item, false),
        el('span', {
          className: 'gacha-card-rarity-pill rk-' + (item.rarityName || 'B'),
          style: item.rarity === 5 ? 'color:#2b2420' : '',
          textContent: item.rarityName || 'B'
        })
      ]),
      el('div', { className: 'gacha-card-body' }, [
        el('div', { className: 'gacha-card-title', textContent: item.name }),
        el('div', { className: 'gacha-card-sub', textContent: sub })
      ])
    ]);
  }

  async function openCatalogModal(machine) {
    const cState = {
      machine,
      q: '',
      country: state.foodCountry,
      mealType: state.foodMealType,
      muscle: state.gymMuscle,
      style: state.gymStyle,
      page: 1
    };

    catalogDialog.innerHTML = '';
    const title = machine === 'food' ? t('foodCatalogTitle') : t('gymCatalogTitle');
    const closeBtn = el('button', { type: 'button', className: 'gacha-btn', textContent: t('close'), onclick: () => catalogDialog.close() });
    const head = el('div', { className: 'gacha-dialog-head' }, [el('h3', { textContent: title }), closeBtn]);

    const searchIn = el('input', {
      type: 'search',
      className: 'gacha-search-input',
      placeholder: machine === 'food' ? t('searchFoodPh') : t('searchGymPh')
    });

    const filterRow = [searchIn];
    if (machine === 'food') {
      const selC = el('select', { className: 'gacha-search-input', 'data-choice': '', 'aria-label': t('cuisineWish') }, state.meta.countries.map((c) => {
        const opt = el('option', { value: c.id, textContent: tCountry(c.id, c.name) });
        if (c.id === cState.country) opt.selected = true;
        return opt;
      }));
      selC.onchange = () => { cState.country = selC.value; cState.page = 1; loadPage(); };
      const selM = el('select', { className: 'gacha-search-input', 'data-choice': '', 'aria-label': t('mealWish') }, state.meta.mealTypes.map((m) => {
        const opt = el('option', { value: m.id, textContent: tMeal(m.id, m.name) });
        if (m.id === cState.mealType) opt.selected = true;
        return opt;
      }));
      selM.onchange = () => { cState.mealType = selM.value; cState.page = 1; loadPage(); };
      filterRow.push(selC, selM);
    } else {
      const selMu = el('select', { className: 'gacha-search-input', 'data-choice': '', 'aria-label': t('muscleWish') }, state.meta.muscles.map((m) => {
        const opt = el('option', { value: m.id, textContent: tMuscle(m.id, m.name) });
        if (m.id === cState.muscle) opt.selected = true;
        return opt;
      }));
      selMu.onchange = () => { cState.muscle = selMu.value; cState.page = 1; loadPage(); };
      const styles = Array.isArray(state.meta.gymStyles) ? state.meta.gymStyles : [
        { id: 'all', name: 'Tất cả (Gym & Calisthenics)' },
        { id: 'calisthenics', name: 'Calisthenics (Body weight)' },
        { id: 'gym', name: 'Phòng Gym (Tạ & Máy)' }
      ];
      const selSt = el('select', { className: 'gacha-search-input', 'data-choice': '', 'aria-label': t('gymStyleWish') }, styles.map((s) => {
        const opt = el('option', { value: s.id, textContent: tGymStyle(s.id, s.name) });
        if (s.id === cState.style) opt.selected = true;
        return opt;
      }));
      selSt.onchange = () => { cState.style = selSt.value; cState.page = 1; loadPage(); };
      filterRow.push(selMu, selSt);
    }

    const filtersEl = el('div', { className: 'gacha-catalog-filters' }, filterRow);
    const gridEl = el('div', { className: 'gacha-catalog-grid' });
    let totalPagesCache = 1;
    const pagePrefixEl = el('span', { textContent: t('pageLabel') });
    const pageInputEl = el('input', {
      type: 'number',
      className: 'gacha-page-input',
      min: '1',
      max: '1',
      value: '1',
      'aria-label': t('pageInputAria')
    });
    const pageSuffixEl = el('span', { textContent: '/ 1' });
    const statusCenter = el('div', { className: 'gacha-pager-center' }, [pagePrefixEl, pageInputEl, pageSuffixEl]);
    const prevBtn = el('button', { type: 'button', className: 'gacha-btn', textContent: t('prev') });
    const nextBtn = el('button', { type: 'button', className: 'gacha-btn', textContent: t('next') });
    const pagerEl = el('div', { className: 'gacha-pager' }, [prevBtn, statusCenter, nextBtn]);

    const jumpToPage = () => {
      const parsed = parseInt(pageInputEl.value, 10);
      const target = Number.isFinite(parsed) ? Math.min(Math.max(1, parsed), totalPagesCache) : cState.page;
      pageInputEl.value = String(target);
      if (target !== cState.page) {
        cState.page = target;
        loadPage();
      }
    };
    pageInputEl.addEventListener('keydown', (e) => {
      if (e.key === 'Enter') {
        e.preventDefault();
        jumpToPage();
      }
    });
    pageInputEl.addEventListener('change', jumpToPage);

    let debTimer = null;
    searchIn.oninput = () => {
      clearTimeout(debTimer);
      debTimer = setTimeout(() => {
        cState.q = searchIn.value.trim();
        cState.page = 1;
        loadPage();
      }, 220);
    };
    prevBtn.onclick = () => { if (cState.page > 1) { cState.page--; loadPage(); } };
    nextBtn.onclick = () => { if (cState.page < totalPagesCache) { cState.page++; loadPage(); } };

    async function loadPage() {
      const qs = new URLSearchParams({
        machine: cState.machine,
        q: cState.q,
        page: String(cState.page),
        pageSize: '24'
      });
      if (machine === 'food') {
        qs.set('country', cState.country);
        qs.set('mealType', cState.mealType);
      } else {
        qs.set('muscle', cState.muscle);
        qs.set('style', cState.style);
      }
      gridEl.innerHTML = '<div class="gacha-sub">' + t('loading') + '</div>';
      try {
        const r = await fetch(apiUrl('/api/gacha/catalog?' + qs.toString()), { credentials: 'same-origin' });
        const d = await r.json();
        gridEl.replaceChildren(...(d.items || []).map(buildCatalogCard));
        if (!(d.items || []).length) gridEl.innerHTML = '<div class="gacha-sub">' + t('noMatch') + '</div>';
        cState.page = d.page || 1;
        totalPagesCache = d.totalPages || 1;
        pageInputEl.max = String(totalPagesCache);
        pageInputEl.value = String(cState.page);
        pageSuffixEl.textContent = `/ ${totalPagesCache} (${d.total || 0} ${t('itemsSuffix')})`;
        prevBtn.disabled = cState.page <= 1;
        nextBtn.disabled = cState.page >= totalPagesCache;
      } catch (_) {
        gridEl.innerHTML = '<div class="gacha-sub">' + t('loadErr') + '</div>';
      }
    }

    const body = el('div', { className: 'gacha-dialog-body' }, [filtersEl, gridEl, pagerEl]);
    catalogDialog.appendChild(el('div', { className: 'gacha-dialog-inner' }, [head, body]));
    catalogDialog.showModal();
    window.xyalliaEnhanceChoices?.(catalogDialog);
    loadPage();
  }

  function buildHistoryItem(entry) {
    const item = entry && entry.item ? entry.item : {};
    const sub = item.machine === 'food'
      ? tCountry(item.country, item.countryName || '')
      : (tMuscle(item.bodyPart, item.bodyPartVi) || item.equipment || '');
    return el('button', {
      type: 'button',
      className: 'gacha-history-item',
      onclick: () => openDetailModal(item)
    }, [
      el('div', { className: 'gacha-history-thumb' }, [createItemVisual(item, false)]),
      el('div', { className: 'gacha-history-meta' }, [
        el('div', { className: 'gacha-history-name', textContent: item.name || '' }),
        el('div', { className: 'gacha-history-sub', textContent: (item.rarityName ? '[' + item.rarityName + '] ' : '') + sub }),
        el('div', { className: 'gacha-history-time', textContent: formatTimeAgo(entry.ts) })
      ])
    ]);
  }

  function renderHistoryStrip() {
    if (!state.historyBodyEl) return;
    if (!state.history.length) {
      state.historyBodyEl.innerHTML = '<div class="gacha-sub">' + t('historyEmpty') + '</div>';
      return;
    }
    const strip = el('div', { className: 'gacha-history-strip' }, state.history.slice(0, 5).map(buildHistoryItem));
    state.historyBodyEl.replaceChildren(strip);
  }

  function openHistoryModal() {
    catalogDialog.innerHTML = '';
    const clearBtn = el('button', {
      type: 'button',
      className: 'gacha-btn',
      textContent: t('historyClear'),
      onclick: () => {
        state.history = [];
        writeHistory([]);
        renderHistoryStrip();
        catalogDialog.close();
      }
    });
    const closeBtn = el('button', { type: 'button', className: 'gacha-btn', textContent: t('close'), onclick: () => catalogDialog.close() });
    const head = el('div', { className: 'gacha-dialog-head' }, [
      el('h3', { textContent: t('historyModalTitle') }),
      el('div', { className: 'gacha-history-actions' }, [clearBtn, closeBtn])
    ]);
    const listWrap = state.history.length
      ? el('div', { className: 'gacha-history-list' }, state.history.map(buildHistoryItem))
      : el('div', { className: 'gacha-sub', textContent: t('historyEmpty') });
    const body = el('div', { className: 'gacha-dialog-body' }, [listWrap]);
    catalogDialog.appendChild(el('div', { className: 'gacha-dialog-inner' }, [head, body]));
    catalogDialog.showModal();
  }

  function buildHistoryCard() {
    const bodyEl = el('div');
    state.historyBodyEl = bodyEl;
    return el('section', { className: 'card gacha-history-card' }, [
      el('div', { className: 'gacha-history-head' }, [
        el('h3', { textContent: t('historyTitle') }),
        el('div', { className: 'gacha-history-actions' }, [
          el('button', { type: 'button', className: 'gacha-history-link', textContent: t('historySeeAll'), onclick: openHistoryModal })
        ])
      ]),
      bodyEl
    ]);
  }

  function renderStudio() {
    if (!state.meta) {
      root.innerHTML = '<div class="card" style="padding:20px">' + t('init3d') + '</div>';
      return;
    }

    const soundBtn = el('button', {
      type: 'button',
      className: 'gacha-sound-btn',
      textContent: soundEnabled ? t('soundOn') : t('soundOff'),
      onclick: () => {
        soundEnabled = !soundEnabled;
        soundBtn.textContent = soundEnabled ? t('soundOn') : t('soundOff');
      }
    });

    const topbar = el('div', { className: 'gacha-topbar' }, [
      el('p', {
        className: 'gacha-sub',
        textContent: t('topbarSub', { food: state.meta.counts.food, gym: state.meta.counts.gym })
      }),
      soundBtn
    ]);

    // 1. Food 3D Machine Panel
    const foodCounter = el('p', { className: 'gacha-panel-counter' });
    state.statusEls.food = foodCounter;
    const foodStage = el('div', { className: 'gacha-stage3d' }, [
      el('span', { className: 'gacha-stage3d-tip', textContent: t('dragTip') })
    ]);
    const mealSel = el('select', { 'data-choice': '', 'aria-label': t('mealWish'), onchange: (e) => { state.foodMealType = e.target.value; } },
      state.meta.mealTypes.map((m) => el('option', { value: m.id, textContent: tMeal(m.id, m.name), ...(m.id === state.foodMealType ? { selected: 'selected' } : {}) }))
    );
    const countrySel = el('select', { 'data-choice': '', 'aria-label': t('cuisineWish'), onchange: (e) => { state.foodCountry = e.target.value; } },
      state.meta.countries.map((c) => el('option', { value: c.id, textContent: tCountry(c.id, c.name), ...(c.id === state.foodCountry ? { selected: 'selected' } : {}) }))
    );

    const foodBtns = [
      el('button', { type: 'button', className: 'gacha-btn is-main', textContent: t('roll1Meal'), onclick: () => runRoll('food', 'single') }),
      el('button', { type: 'button', className: 'gacha-btn is-main', textContent: t('roll1Day'), onclick: () => runRoll('food', 'multi') }),
      el('button', {
        type: 'button',
        className: 'gacha-btn',
        textContent: t('resetPool'),
        onclick: () => { state.usedFood = []; writeUsed('food', []); updateMachineUi('food'); }
      }),
      el('button', { type: 'button', className: 'gacha-btn', textContent: t('viewPool', { n: state.meta.counts.food }), onclick: () => openCatalogModal('food') })
    ];
    state.btnRefs.food = foodBtns;

    const foodPanel = el('section', { className: 'card gacha-panel' }, [
      el('div', { className: 'gacha-panel-head' }, [
        el('div', { className: 'gacha-panel-title-row' }, [
          el('img', { className: 'gacha-head-mascot', src: '/owlbo/eating.png', alt: 'Owlbo Eating' }),
          el('h2', { textContent: t('foodMachine') })
        ]),
        foodCounter
      ]),
      foodStage,
      el('div', { className: 'gacha-wish-box' }, [
        el('div', { className: 'gacha-wish-grid' }, [
          el('label', { className: 'gacha-field' }, [el('span', { textContent: t('mealWish') }), mealSel]),
          el('label', { className: 'gacha-field' }, [el('span', { textContent: t('cuisineWish') }), countrySel])
        ])
      ]),
      el('div', { className: 'gacha-btns' }, foodBtns)
    ]);

    // 2. Gym 3D Machine Panel
    const gymCounter = el('p', { className: 'gacha-panel-counter' });
    state.statusEls.gym = gymCounter;
    const gymStage = el('div', { className: 'gacha-stage3d' }, [
      el('span', { className: 'gacha-stage3d-tip', textContent: t('dragTip') })
    ]);
    const muscleSel = el('select', { 'data-choice': '', 'aria-label': t('muscleWish'), onchange: (e) => { state.gymMuscle = e.target.value; } },
      state.meta.muscles.map((m) => el('option', { value: m.id, textContent: tMuscle(m.id, m.name), ...(m.id === state.gymMuscle ? { selected: 'selected' } : {}) }))
    );
    const gymStyles = Array.isArray(state.meta.gymStyles) ? state.meta.gymStyles : [
      { id: 'all', name: 'Tất cả (Gym & Calisthenics)' },
      { id: 'calisthenics', name: 'Calisthenics (Body weight)' },
      { id: 'gym', name: 'Phòng Gym (Tạ & Máy)' }
    ];
    const styleSel = el('select', { 'data-choice': '', 'aria-label': t('gymStyleWish'), onchange: (e) => { state.gymStyle = e.target.value; } },
      gymStyles.map((s) => el('option', { value: s.id, textContent: tGymStyle(s.id, s.name), ...(s.id === state.gymStyle ? { selected: 'selected' } : {}) }))
    );

    const gymBtns = [
      el('button', { type: 'button', className: 'gacha-btn is-main', textContent: t('roll1'), onclick: () => runRoll('gym', 'single') }),
      el('button', { type: 'button', className: 'gacha-btn is-main is-gym-multi', textContent: t('roll5'), onclick: () => runRoll('gym', 'multi') }),
      el('button', {
        type: 'button',
        className: 'gacha-btn',
        textContent: t('resetPool'),
        onclick: () => { state.usedGym = []; writeUsed('gym', []); updateMachineUi('gym'); }
      }),
      el('button', { type: 'button', className: 'gacha-btn', textContent: t('viewPool', { n: state.meta.counts.gym }), onclick: () => openCatalogModal('gym') })
    ];
    state.btnRefs.gym = gymBtns;

    const gymPanel = el('section', { className: 'card gacha-panel' }, [
      el('div', { className: 'gacha-panel-head' }, [
        el('div', { className: 'gacha-panel-title-row' }, [
          el('img', { className: 'gacha-head-mascot', src: '/owlbo/workout.png', alt: 'Owlbo Workout' }),
          el('h2', { textContent: t('gymMachine') })
        ]),
        gymCounter
      ]),
      gymStage,
      el('div', { className: 'gacha-wish-box' }, [
        el('div', { className: 'gacha-wish-grid' }, [
          el('label', { className: 'gacha-field' }, [el('span', { textContent: t('muscleWish') }), muscleSel]),
          el('label', { className: 'gacha-field' }, [el('span', { textContent: t('gymStyleWish') }), styleSel])
        ])
      ]),
      el('div', { className: 'gacha-btns is-mobile-3' }, gymBtns)
    ]);

    root.replaceChildren(
      el('div', { className: 'gacha-wrap' }, [
        topbar,
        el('div', { className: 'gacha-machines' }, [foodPanel, gymPanel]),
        buildHistoryCard()
      ])
    );
    renderHistoryStrip();
    window.xyalliaEnhanceChoices?.(root);

    if (typeof window.machine3D === 'function') {
      state.machines3d.food = window.machine3D(foodStage, () => {
        if (!state.busyFood) runRoll('food', 'single');
      });
      state.machines3d.gym = window.machine3D(gymStage, () => {
        if (!state.busyGym) runRoll('gym', 'single');
      });
    }
    updateMachineUi('food');
    updateMachineUi('gym');
  }

  async function init() {
    renderStudio();
    try {
      const r = await fetch(apiUrl('/api/gacha/bootstrap'), { credentials: 'same-origin' });
      if (!r.ok) throw new Error('Bootstrap failed');
      state.meta = await r.json();
      renderStudio();
    } catch (_) {
      root.innerHTML = '<div class="card gacha-dev-card"><h3>' + t('loadFailTitle') + '</h3><p class="gacha-sub">' + t('loadFailSub') + '</p></div>';
    }
  }

  window.addEventListener('xyallia-languagechanged', () => {
    resultTitle.textContent = t('resultTitle');
    resultSub.textContent = t('resultSub');
    resultOk.textContent = t('claim');
    renderStudio();
  });

  init();
})();
