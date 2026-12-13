/* Shared theme and appearance preferences. */
(() => {
  (function isolateUserStorage(){
    try{
      const meta=document.querySelector('meta[name="xyallia-user"]');
      const uid=meta?String((JSON.parse(meta.getAttribute('content')||'{}')||{}).id||''):'';
      if(!uid)return;
      const prev=localStorage.getItem('xyallia-active-uid')||'';
      if(prev&&prev!==uid){
        const keys=[
          'xyallia-ai-config-v1',
          'xyallia-study-player-v1',
          'xyallia-study-custom-yt-v1',
          'xyallia-study-display-v1',
          'xyallia-study-pomo-v1',
          'xyallia-gacha-used-food-v2',
          'xyallia-gacha-used-gym-v2',
          'xyallia-gacha-history-v1',
          'xyallia-meal-recipes-v1',
          'xyallia-translate-settings-v1'
        ];
        const savePrev=!prev.startsWith('900000');
        for(const k of keys){
          const cur=localStorage.getItem(k);
          if(savePrev){
            if(cur!==null)localStorage.setItem('xyallia-u:'+prev+':'+k,cur);
            else localStorage.removeItem('xyallia-u:'+prev+':'+k);
          }else{
            localStorage.removeItem('xyallia-u:'+prev+':'+k);
          }
          const next=localStorage.getItem('xyallia-u:'+uid+':'+k);
          if(next!==null)localStorage.setItem(k,next);
          else localStorage.removeItem(k);
        }
        try{
          sessionStorage.removeItem('xyallia-ai-history-v1');
          sessionStorage.removeItem('xyallia-bubble-dismissed');
        }catch(_){}
      }
      localStorage.setItem('xyallia-active-uid',uid);
    }catch(_){}
  })();
  const root=document.documentElement;
  const langs={vi:'Tiếng Việt',en:'English','zh-CN':'简体中文'};
  const styleDefs={
    classic:{
      name:'Cổ điển',
      desc:'Viền đậm · Bóng cứng nổi khối',
      defaultFont:'nunito',
      defaultPalette:'sunset',
      fonts:{nunito:'Nunito',system:'System',serif:'Georgia',mono:'Monospace'},
      palettes:{
        sunset:['Cam Hoàng Hôn','#ffdcc2','#ffab70','#f87332','#d74d13'],
        matcha:['Matcha & Forest','#d4e5d1','#9bc7a0','#568f5a','#285f35'],
        indigo:['Deep Indigo','#d3e4ff','#93b7ee','#3d80e3','#243b88'],
        berry:['Dusty Berry','#f9d8dd','#eca6ac','#ca536e','#86293e'],
        honey:['Honey Ochre','#ffebbd','#f6c46a','#d79422','#895709'],
        charcoal:['Night Charcoal','#234e48','#317d73','#36b4a0','#78e4d3']
      },
      darkRamps:{
        sunset:['#593018','#934117','#d95b1e','#ff812f'],
        matcha:['#23462c','#326b42','#4d9c61','#75cd83'],
        indigo:['#223f74','#2c57a0','#387bdd','#69aaff'],
        berry:['#4d262f','#823746','#bd5269','#f47d91'],
        honey:['#4d3516','#80531d','#c5892d','#ffc326'],
        charcoal:['#234e48','#317d73','#36b4a0','#78e4d3']
      }
    },
    notebook:{
      name:'Sổ tay học thuật',
      desc:'Giấy vẽ tay · Pastel giấy nhớ · Chữ viết sổ',
      defaultFont:'sketch_editorial',
      defaultPalette:'sage_ink',
      fonts:{
        sketch_editorial:'Editorial Sketch (Lora + Mali)',
        handwritten:'Handwritten (Patrick Hand)',
        editorial:'Editorial Serif (Lora + Sans)',
        academic:'Academic Book (Lora)'
      },
      palettes:{
        sage_ink:['Sage & Ink','#e7eee4','#c5d7bf','#8fb08a','#4f6f4c'],
        lavender_note:['Lavender Notes','#eeebf8','#cfc6eb','#9b8cd0','#5c4d96'],
        terracotta_ink:['Terracotta Clay','#f7e8e4','#e9c3b8','#cf8a78','#964a3a'],
        highlighter_gold:['Highlighter Yellow','#fcf4cf','#f5e089','#dfb73e','#99730e'],
        cobalt_margin:['Cobalt Ink','#e6eef8','#b8d0ec','#6e99cf','#2c5896'],
        sepia_archive:['Sepia Archive','#f2eadf','#dbcab4','#b39574','#6e5237']
      },
      darkRamps:{
        sage_ink:['#253324','#385036','#577a54','#8ab486'],
        lavender_note:['#28233b','#413863','#6b5ca0','#a597db'],
        terracotta_ink:['#38231e','#5c372f','#965649','#d48c7d'],
        highlighter_gold:['#383016','#5e4f1e','#9c822c','#e0c154'],
        cobalt_margin:['#1e2b3d','#2d4668','#4a73ab','#82aee3'],
        sepia_archive:['#2e261f','#4a3c30','#7a634f','#b89c82']
      }
    }
  };
  const fonts=Object.assign({},styleDefs.classic.fonts,styleDefs.notebook.fonts);
  const palettes=Object.assign({},styleDefs.classic.palettes,styleDefs.notebook.palettes);
  const darkRamps=Object.assign({},styleDefs.classic.darkRamps,styleDefs.notebook.darkRamps);
  const strings=Object.fromEntries(`Cài đặt|Settings|设置
Chọn tệp|Choose file|选择文件
Chưa chọn tệp|No file selected|未选择文件
Chọn ngày|Select date|选择日期
Bỏ ngày|Clear date|清除日期
Lọc trạng thái|Filter status|筛选状态
Nhóm bảng theo|Group board by|看板分组方式
Thời lượng|Duration|时长
Ngôn ngữ|Language|语言
Font chữ|Font|字体
Bảng màu|Color palette|配色
Đóng|Close|关闭
Tối|Dark|深色
Sáng|Light|浅色
Thoát web|Sign out|退出
Thử thoát lại|Retry sign out|重试退出
Dashboard|Dashboard|仪表盘
Streak|Streak|连续记录
Calendar|Calendar|日历
Ghi nhận|Log|记录
Thực đơn|Meal plan|饮食计划
Hướng dẫn|Guide|指南
Note|Note|笔记
Battle Gym|Battle Gym|健身对战
Pet|Gacha|扭蛋
Gacha|Gacha|扭蛋
Study|Study|自习
Study With Me · Không gian tập trung|Study With Me · Focus space|自习室 · 专注空间
Study With Me|Study With Me|自习室
Nghe nhạc không bản quyền, trộn âm thanh môi trường và bật chế độ Tiết kiệm pin để học bền bỉ hơn.|Play copyright-free music, mix ambient sounds, and switch on Battery Saver for longer focus sessions.|播放免版权音乐、混合环境音并开启省电模式以持续专注学习。
Chế độ thường|Standard mode|常规模式
Tiết kiệm pin|Battery Saver|省电模式
Không gian & Hiệu năng|Space & Performance|场景与性能
Đổi bối cảnh nền hoặc bật Tiết kiệm pin / Low-GPU (tắt video nền, giới hạn vẽ dưới 15 FPS).|Switch background scenes or enable Battery Saver / Low-GPU (disables background video, caps canvas under 15 FPS).|切换背景场景或开启省电 / 低 GPU 模式（关闭背景视频，画布限制在 15 FPS 以下）。
Tiết kiệm pin / Low-GPU|Battery Saver / Low-GPU|省电 / 低 GPU
Mở Mini Player & Mixer|Open Mini Player & Mixer|打开迷你播放器与混音器
Đồng hồ tập trung cá nhân|Personal focus timer|个人专注计时器
Bộ đếm cục bộ giúp bạn chia phiên Pomodoro. Streak Study chính thức vẫn tính qua phòng voice Discord.|Local timer for Pomodoro blocks. Official Study streaks are still tracked in Discord voice rooms.|本地番茄钟用于划分学习时段。正式自习连胜仍通过 Discord 语音频道统计。
25 phút|25 min|25 分钟
50 phút|50 min|50 分钟
Bắt đầu|Start|开始
Tạm dừng|Pause|暂停
Đặt lại|Reset|重置
Mini Player học tập|Study Mini Player|学习迷你播放器
Phát nhạc|Play|播放
Nhấn để tiếp tục phát|Click to resume playback|点击继续播放
Mở rộng trình phát|Expand player|展开播放器
Thu gọn trình phát|Collapse player|收起播放器
Thu về thẻ gọn|Collapse to card|收起为卡片
Mở ngăn chọn bài & Mixer|Open track picker & mixer|打开选曲与混音器
Tua thời gian bài nhạc|Seek track position|拖动播放进度
Bài trước|Previous track|上一首
Bài tiếp theo|Next track|下一首
Bật tiếng|Unmute|取消静音
Tắt tiếng|Mute|静音
Âm lượng nhạc nền|Music volume|背景音乐音量
Trình duyệt tạm giữ tự phát khi chuyển trang — nhấn ▶ để tiếp tục.|Browser paused autoplay across pages — click ▶ to resume.|浏览器在切换页面后暂停了自动播放 — 点击 ▶ 继续。
Tất cả|All|全部
Tập trung|Focus|专注
Mưa|Rainy|雨声
Đêm|Night|夜晚
Chọn bài theo mood|Pick track by mood|按氛围选曲
Không gian Study With Me|Study With Me scene|自习场景
Âm thanh môi trường|Ambient mixer|环境音混音
Tĩnh · Reduced Motion|Static · Reduced Motion|静态 · 减弱动画
Low-GPU · 10 FPS|Low-GPU · 10 FPS|低 GPU · 10 FPS
Video nền · Muted|Video · Muted|背景视频 · 静音
Canvas · 30 FPS|Canvas · 30 FPS|画布 · 30 FPS
Note · Không gian cá nhân|Note · Private workspace|笔记 · 私人空间
Kế hoạch Sprint|Sprint planner|冲刺计划
Sắp xếp từng việc, theo dõi hạn và tiến độ.|Plan your work, deadlines and progress.|规划任务、截止日期和进度。
↗ Xem lịch bận/rảnh trong Calendar|↗ Check availability in Calendar|↗ 在日历中查看忙闲
▥ Bảng Sprint|▥ Sprint board|▥ 冲刺看板
☷ Bảng theo Sprint|☷ Sprint table|☷ 冲刺表格
▦ Lịch hạn|▦ Due dates|▦ 截止日期
↦ Timeline|↦ Timeline|↦ 时间线
◫ Phân tích|◫ Analytics|◫ 分析
☰ Tất cả việc|☰ All tasks|☰ 所有任务
＋ Thêm việc|＋ New task|＋ 新建任务
⚙ Cài đặt Note|⚙ Note settings|⚙ 笔记设置
♲ Thùng rác|♲ Trash|♲ 回收站
Tìm công việc…|Search tasks…|搜索任务…
Mọi trạng thái|All statuses|所有状态
Chưa hoàn thành|Open|未完成
Đã hoàn thành|Completed|已完成
Quá hạn|Overdue|已逾期
Riêng tư|Private|私人
Trạng thái|Status|状态
Ưu tiên|Priority|优先级
Ngày bắt đầu|Start date|开始日期
Ngày hạn|Due date|截止日期
Tên công việc|Task name|任务名称
Thuộc tính|Properties|属性
Giờ dự kiến|Estimated hours|预计工时
Giờ thực tế|Actual hours|实际工时
Người phụ trách|Assigned to|负责人
Nhóm / môn học|Category / subject|类别 / 科目
Loại việc|Task type|任务类型
Tags|Tags|标签
Phụ thuộc|Dependencies|依赖项
Nội dung công việc|Task notes|任务内容
Lưu công việc|Save task|保存任务
Ghi chú cập nhật|Updates|更新记录
Thêm ghi chú riêng|Add a private update|添加私人更新
Thêm ghi chú|Add update|添加更新
Chưa có Sprint|No sprint|未分配冲刺
Theo Sprint|By sprint|按冲刺
Theo trạng thái|By status|按状态
＋ Nhóm mới|＋ New group|＋ 新建分组
Chưa phân loại|Uncategorized|未分类
Chưa bắt đầu|Not started|未开始
Đang làm|In progress|进行中
Bị chặn|Blocked|受阻
Sẵn sàng|Ready|已就绪
Đang duyệt|In review|审核中
Hoàn thành|Completed|已完成
Ưu tiên thấp|Low|低
Ưu tiên vừa|Medium|中
Ưu tiên cao|High|高
Hôm nay|Today|今天
Thùng rác|Trash|回收站
Khôi phục|Restore|恢复
Tạo nhóm|Create group|创建分组
Tên nhóm mới|New group name|新分组名称
Sửa công việc|Edit task|编辑任务
Thêm công việc|New task|新建任务
Biểu tượng & ảnh bìa|Icon & cover|图标与封面
Upload ảnh biểu tượng|Upload icon|上传图标
Upload ảnh bìa|Upload cover|上传封面
＋ Thuộc tính bổ sung|＋ More properties|＋ 更多属性
Lưu cài đặt|Save settings|保存设置
Mở chi tiết|Open details|打开详情
Chuyển vào thùng rác|Move to trash|移至回收站
Chuyển vào thùng rác?|Move to trash?|移至回收站？
Không đặt|Not set|未设置
Không có|None|无
Chọn tags|Select tags|选择标签
Tìm hoặc tạo tag…|Find or create a tag…|查找或创建标签…
Tìm hoặc nhập Sprint…|Find or enter a sprint…|查找或输入冲刺…
Ví dụ: Toán|e.g. Mathematics|例如：数学
Ví dụ: Bài tập|e.g. Homework|例如：作业
Việc hoặc tài liệu cần có trước|Task or material required first|前置任务或资料
Viết nội dung, các bước cần làm hoặc tài liệu…|Write notes, steps or reference material…|填写备注、步骤或参考资料…
Ví dụ: Mức độ khó: Vừa|e.g. Difficulty: Medium|例如：难度：中等
Mỗi dòng một thuộc tính|One property per line|每行一个属性
Ảnh bìa mẫu|Cover preset|封面预设
Biểu tượng|Icon|图标
Đóng chi tiết|Close details|关闭详情
Mở rộng chi tiết|Expand details|展开详情
Thu nhỏ chi tiết|Collapse details|收起详情
⚙ Chỉnh thuộc tính|⚙ Edit property|⚙ 编辑属性
▦ Tùy chỉnh bố cục|▦ Customize layout|▦ 自定义布局
Bố cục|Layout|布局
Màu sắc|Colors|颜色
Chưa có công việc.|No tasks yet.|暂无任务。
Thùng rác trống.|Trash is empty.|回收站为空。
Khôi phục Sprint|Restore sprint|恢复冲刺
Hủy|Cancel|取消
Lưu|Save|保存
Công việc|Task|任务
Xong|Done|完成
Nhóm|Category|类别
Loại|Type|类型
Nội dung|Notes|内容
Phụ trách|Assigned to|负责人
Bắt đầu|Start|开始
Dự kiến|Estimated|预计
Thực tế|Actual|实际
Tất cả|All|全部
Đã xong|Completed|已完成
Đến hạn hôm nay|Due today|今日到期
Cần làm|To do|待办
Đang thực hiện|In progress|进行中
Tháng trước|Previous month|上个月
Tháng sau|Next month|下个月
Ảnh được lưu khi bạn bấm Lưu công việc.|Images are saved when you click Save task.|点击“保存任务”后保存图片。
Thêm ảnh bìa|Add cover|添加封面
Đổi ảnh bìa|Change cover|更换封面
Đổi biểu tượng|Change icon|更换图标
Tải ảnh|Upload|上传图片
Gỡ|Remove|移除
Tìm biểu tượng…|Filter icons…|搜索图标…
Không tìm thấy biểu tượng.|No matching icons.|找不到匹配的图标。
Không đọc được ảnh. Hãy dùng JPG, PNG hoặc WebP.|Could not open the image. Use JPG, PNG, or WebP.|无法读取图片。请使用 JPG、PNG 或 WebP。
JPG, PNG hoặc WebP · tối đa 2 MB mỗi ảnh · chỉ bạn xem.|JPG, PNG or WebP · up to 2 MB per image · private.|JPG、PNG 或 WebP · 每张最多 2 MB · 仅自己可见。`.split('\n').map(row=>{const [vi,en,zh]=row.split('|');return [vi,[en,zh]]}));
  function read(key,fallback){try{return localStorage.getItem(key)||fallback}catch(_){return fallback}}
  const english=Object.fromEntries(`Hướng dẫn Owl|Owl Guide
Một nơi để theo dõi và cải thiện thói quen mỗi ngày|Track and improve your daily habits in one place
1 · Thiết lập mục tiêu|1 · Set your goals
Study và Gym|Study and Gym
Chọn thời lượng cần hoàn thành trong ngày. Bot tính riêng thời gian của từng người trong phòng Mission.|Choose a daily time target. The bot tracks each person's time separately in the Mission room.
Meal, Drink và Sleep|Meal, Drink and Sleep
Đánh dấu hoàn thành mỗi ngày. Khi bổ sung số lượng chi tiết, dashboard sẽ tự dùng dữ liệu đó.|Mark each goal complete daily. When you record quantities, the dashboard uses them automatically.
2 · Bắt đầu tính giờ|2 · Start tracking time
Vào ➕ Creator Channel|Join ➕ Creator Channel
Bot tạo phòng Mission và bắt đầu theo dõi. Dùng các nút trong phòng để đổi Study hoặc Gym.|The bot creates a Mission room and starts tracking. Use the room buttons to switch between Study and Gym.
Nghỉ 10 phút|Take a 10-minute break
Sau khi hoàn thành một mục tiêu, thời gian nghỉ không được cộng vào Study/Gym.|After you complete a goal, break time is excluded from Study and Gym.
3 · Hoàn thành trong ngày|3 · Complete your daily goals
Mốc 23:00 · UTC+7|23:00 cutoff · UTC+7
Bot chốt nhiệm vụ theo giờ Việt Nam. Nếu vào phòng trước 23:00, phiên đủ điều kiện có thể hoàn thành sau nửa đêm theo giới hạn challenge.|The bot closes out goals on Vietnam time. If you join before 23:00, an eligible session can finish after midnight within the challenge limits.
Hoàn thành các mục tiêu đã đăng ký để duy trì chuỗi ngày. Xem lịch bằng trang Streak.|Complete your registered goals to keep your streak. Open Streak to see your history.
4 · Các lệnh chính|4 · Main commands
— mở toàn bộ không gian web|— open the web workspace
— đánh dấu mục tiêu thủ công|— manually mark a goal complete
— tìm nội dung giải trí và học tập|— find entertainment and learning resources
5 · Đồng bộ lịch bận|5 · Import your busy schedule
Vào Calendar → Đồng bộ lịch, gửi ảnh/link hoặc tệp iCal. Kiểm tra và xác nhận các khung giờ trước khi thêm vào lịch chung.|Go to Calendar → Import schedule, then submit an image, link, or iCal file. Review and confirm the time slots before adding them to the shared calendar.
6 · Bằng chứng Gym|6 · Gym evidence
Vào Ghi nhận → Gym, gửi ảnh/video buổi tập và xác nhận đồng ý gửi AI. Đủ tiêu chí thì Gym được hoàn thành tự động; không rõ hoặc AI lỗi thì không đánh dấu. Hoàn tất trước 23:00 (UTC+7). Video chỉ xét 60 giây đầu; bot không xác minh danh tính hoặc ảnh chụp hôm nay, không cộng giờ voice giả.|Go to Log → Gym, submit a workout photo or video, and consent to AI review. Gym is marked complete automatically when the submission meets the criteria. Finish before 23:00 (UTC+7). Only the first 60 seconds of video are reviewed. The bot cannot verify identity or when the media was captured. No voice time is added.
Liên kết cá nhân hết hạn sau 15 phút. Dùng /db để tạo liên kết mới.|Personal links expire after 15 minutes. Use /db to create a new one.
Dashboard cá nhân · UTC+7|Personal dashboard · UTC+7
Chuỗi hiện tại|Current streak
Kỷ lục|Best streak
Mục tiêu hôm nay|Today's goals
Ma trận kỷ luật · 30 ngày|Consistency matrix · 30 days
Tổng quan tiến độ|Progress overview
Cân bằng mục tiêu · 30 ngày|Goal balance · 30 days
Study/Gym dùng thời gian tích lũy. Meal, Drink, Sleep và các mục khác dùng trạng thái hoàn thành mỗi ngày.|Study and Gym track accumulated time. Meal, Drink, Sleep, and other goals track daily completion.
Streak · 24 tuần gần nhất|Streak · Last 24 weeks
Freeze còn lại|Freezes left
Lịch hoàn thành|Completion history
Ít|Less
Nhiều|More
Mục tiêu đã xong|Goals completed
Bảng xếp hạng|Leaderboard
Streak tự cập nhật từ thao tác trên Discord và web.|Your streak updates automatically from Discord and the web.
Thành viên|Member
Chưa có dữ liệu|No data yet
Không tìm thấy hồ sơ Discord cho liên kết này. Hãy quay lại Discord và dùng /db để tạo liên kết cá nhân mới.|No Discord profile was found for this link. Use /db in Discord to create a new personal link.
Không nhận được dữ liệu|No data received
Chưa rõ mục tiêu ngày này|No goal recorded for this day
Tập luyện|Gym
Học tập|Study
Ăn uống|Meals
Uống nước|Water
Giấc ngủ|Sleep
Thời gian tích lũy|Accumulated time
Trạng thái hoàn thành|Completion status
Chưa hoàn thành mục tiêu|Goal incomplete
Đã hoàn thành mục tiêu|Goal completed
ngày|day
ngày (số nhiều)|days
mục|goal
mục (số nhiều)|goals
việc|task
việc (số nhiều)|tasks
giờ|hour
giờ (số nhiều)|hours
phút|min
giây|sec
Ưu tiên theo trạng thái|Priority by status
Giờ theo Sprint|Hours by sprint
Xu hướng hạn|Due date trend
Có hạn|With a due date
Chưa có dữ liệu để hiển thị.|No data to display.
Khoảng bắt đầu → ngày hạn · việc có một mốc chỉ chiếm một ngày|Start → due date · Tasks with one date span one day
Không có việc đã lên lịch trong tháng này.|No tasks scheduled this month.
Thêm việc ngày|Add task on
Chế độ xem|Views
Tìm công việc|Search tasks
Chọn|Select
Chọn tùy chọn|Select an option
Cài đặt Note|Note settings
Xanh dương|Blue
Tím|Purple
Xanh lá|Green
Chọn trạng thái|Select status
Chọn ưu tiên|Select priority
Chọn Sprint|Select sprint
Cam Hoàng Hôn|Sunset Orange
Lịch chung thành viên|Shared member calendar
Nhập lịch bận từ ảnh hoặc link|Import a busy schedule from an image or link
Đồng bộ lịch|Import schedule
+ Đăng ký lịch|+ Add schedule
Lịch của tôi|My schedule
Chọn server|Select server
Tìm tên thành viên…|Search for a member…
Tìm tên thành viên|Search for a member
Bấm vào thẻ màu để xem lý do và chi tiết lịch. Mỗi thẻ ghi tiêu đề, tên thành viên và giờ bận.|Select a colored card to see its details. Each card shows the title, member, and busy hours.
Lịch tháng|Month view
Đang tải lịch…|Loading calendar…
Giờ Việt Nam · Lịch đăng ký từ web và Discord được đồng bộ tự động.|Vietnam time · Schedules sync automatically between the web and Discord.
Chi tiết lịch bận|Schedule details
Ngày|Date
Khung giờ|Time slot
Lý do|Reason
Loại lịch|Schedule type
Múi giờ|Time zone
Việt Nam · UTC+7|Vietnam · UTC+7
Sửa ngày này|Edit this day
Sửa lịch lặp lại|Edit recurring schedule
Xóa lịch|Delete schedule
Xóa ngày này|Delete this day
Xóa lịch lặp lại|Delete recurring schedule
Giữ lại|Keep it
Đăng ký lịch bận|Add a busy schedule
Tiêu đề|Title
VD: Đi học, Tập gym, Đi làm…|e.g. Class, gym, work…
Lý do (không bắt buộc)|Reason (optional)
Ghi thêm lý do hoặc nội dung lịch để mọi người biết…|Add a reason or details for other members…
Màu thẻ lịch|Schedule card color
Chọn màu thẻ lịch|Choose a schedule card color
Màu có sẵn|Preset colors
Xem trước|Preview
Áp dụng|Applies to
Một ngày|One day
Lặp lại mỗi ngày|Repeats daily
Lịch này áp dụng mỗi ngày. Nếu chỉ đăng ký hôm nay, hãy chọn “Một ngày”.|This schedule repeats daily. Choose “One day” to apply it only to today.
Bận trong khung giờ|Busy during these hours
Bận cả ngày|Busy all day
Rảnh cả ngày (bỏ lịch bận của ngày)|Free all day (clear that day's busy schedule)
Từ|From
Đến|To
Lịch bận sẽ xuất hiện cho các thành viên cùng server. Bạn đang chỉnh lịch của chính mình.|Members of your server can see your busy schedule. You are editing your own schedule.
Lưu lịch|Save schedule
Đồng bộ lịch bận|Import a busy schedule
Đóng đồng bộ lịch|Close schedule import
Gửi ảnh thời khóa biểu, link Google Calendar/iCal hoặc trang lịch công khai. Đây là nhập một lần theo khoảng ngày đã chọn, không tự theo dõi thay đổi ở link nguồn. Lịch ăn/tập vẫn thiết lập bên Discord.|Submit a timetable image, a Google Calendar/iCal link, or a public schedule page. This imports the selected dates once. Set up meal and workout schedules in Discord.
Cách gửi|Import method
Tải ảnh hoặc tệp .ics|Upload an image or .ics file
Dán link lịch|Paste a calendar link
Ảnh hoặc lịch của bạn|Your image or calendar
JPG, PNG, WebP, ICS · tối đa 8 MB|JPG, PNG, WebP, ICS · Up to 8 MB
Link có quyền đọc|Link with read access
Nhập từ ngày|Import from
Đến hết ngày|Through
Ghi chú giúp AI đọc đúng|Notes to help the AI read your schedule
VD: Chỉ lấy lịch của Khoa, áp dụng tuần này. Tiết 1: 07:00–07:45…|e.g. Import only Khoa's schedule this week. Period 1: 07:00–07:45…
Ghi rõ ngày/năm và giờ học theo tiết nếu ảnh chưa có. Ảnh/trang chữ được gửi Gemini khi bạn bấm đọc; iCal được đọc trực tiếp. Link yêu cầu đăng nhập hoặc PDF không hỗ trợ thì gửi ảnh thay thế.|Specify the dates, year, and class times if they are missing. Images and text pages are sent to Gemini when you start the import. iCal is read directly. Upload an image for links that require sign-in or unsupported PDFs.
Đọc & xem trước lịch|Read and preview schedule
Kiểm tra trước khi đồng bộ|Review before importing
Xác nhận & đưa vào Calendar|Confirm and add to Calendar
Bỏ bản xem trước|Discard preview
Chỉ lưu lịch của bạn. Thành viên cùng server sẽ thấy trên Calendar. Không nhân đôi mục giống hệt hoặc ghi đè lịch cũ.|This saves your schedule for members of your server to see on Calendar. Existing entries are preserved and exact duplicates are skipped.
Lịch đã nhập của tôi|My imported schedule
Ghi nhận · Owl|Log · Owl
Ghi nhận mỗi ngày|Daily log
· Giờ Việt Nam · UTC+7|· Vietnam time · UTC+7
Ghi lại bữa ăn, đồ uống, lượng nước và gửi bằng chứng tập Gym. Đồng bộ lịch bận đã chuyển sang nút “Đồng bộ lịch” trên Calendar.|Log meals, drinks, and water, or submit Gym evidence. To import your busy schedule, use “Import schedule” on Calendar.
AI đọc ảnh/video cần GEMINI_API_KEY trên máy chủ. Bạn vẫn có thể ghi nước bằng ml. Thiếu key hoặc AI lỗi sẽ không tạo kết quả giả hay tự hoàn thành Gym.|AI image and video analysis requires GEMINI_API_KEY on the server. You can still log water in ml. If analysis is unavailable, Gym stays pending and no estimate is saved.
Tổng đã ghi nhận hôm nay|Today's totals
Calo đã nạp|Calories logged
Ước tính từ ảnh đã lưu|Estimated from saved entries
Nước đã uống|Water logged
Từ số ml bạn nhập|Based on the ml you enter
Nhật ký hôm nay|Today's log
0 mục|0 entries
Chưa có bữa ăn|No meals yet
Nhật ký riêng tư|Private log
Chụp rõ bữa ăn hoặc đồ uống. AI ước tính theo khẩu phần nhìn thấy; bạn kiểm tra rồi lưu. Không phải phép đo chính xác hay tư vấn dinh dưỡng.|Take a clear photo of your meal or drink. AI estimates the visible portion for you to review before saving. The result is an estimate and cannot replace professional advice.
Ảnh bữa ăn / đồ uống|Meal or drink photo
JPG, PNG, WebP · tối đa 8 MB|JPG, PNG, WebP · Up to 8 MB
Khẩu phần thực tế|Actual portion
VD: Tôi ăn hết phần này; cơm khoảng 1 bát; cà phê sữa 250 ml, ít đường…|e.g. I ate the whole serving, including about one bowl of rice and 250 ml of milk coffee with less sugar…
Khi phân tích, ảnh và ghi chú được gửi tới Gemini. Máy chủ không lưu ảnh gốc; chỉ lưu kết quả bạn xác nhận. Không gửi ảnh có thông tin nhạy cảm.|Analysis sends the photo and notes to Gemini. The server saves only the results you confirm. Avoid including sensitive information in photos.
Ước tính calo từ ảnh|Estimate calories from photo
Kết quả ước tính|Estimated nutrition
Lưu vào nhật ký hôm nay|Save to today's log
Bạn có thể sửa khẩu phần/calo trước khi lưu. Drink có calo không tự được cộng vào lượng nước.|You can edit portions and calories before saving. Caloric drinks are logged separately from water intake.
Ghi nước uống|Log water
Đơn vị nước|Water unit
Lít (L)|Liters (L)
+ Ghi nước|+ Log water
1 Lít|1 L
1.5 Lít|1.5 L
2 Lít|2 L
Đã nạp hôm nay|Today's intake
Chỉ bạn xem được|Only you can see this
Nhật ký không tự đổi mục tiêu hoặc đánh dấu hoàn thành Meal/Drink đã thiết lập trong Discord.|Your Discord Meal and Drink goals are tracked separately from this log.
💡 Lên thực đơn theo chỉ số cơ thể|💡 Plan meals around your profile
Tính TDEE, BMR và AI thiết kế thực đơn riêng|Calculate TDEE and BMR and generate a personal meal plan with AI
Mở mục Thực đơn →|Open Meal plan →
Làm việc trực tiếp với bot|Direct review by the bot
Ghi nhận tập Gym|Log a workout
Gửi ảnh hoặc video buổi tập. AI xét người xuất hiện, trang phục, bối cảnh/dụng cụ và dấu hiệu tập luyện. Nếu đủ tiêu chí, Gym hôm nay được hoàn thành tự động trên web và Discord; không cần chủ bot duyệt.|Submit a workout photo or video. AI checks for a person, clothing, setting or equipment, and signs of exercise. If the submission meets the criteria, today's Gym goal is marked complete on the web and Discord.
Bằng chứng buổi tập hôm nay|Today's workout evidence
JPG, PNG, WebP tối đa 8 MB · MP4, WebM tối đa 12 MB|JPG, PNG, WebP up to 8 MB · MP4, WebM up to 12 MB
Ghi chú buổi tập|Workout notes
VD: Tập chân ở phòng gym, hoặc tập chống đẩy tại nhà…|e.g. Leg day at the gym, or push-ups at home…
Tôi xác nhận đây là ảnh/video buổi tập hôm nay của mình và đồng ý gửi nội dung tới Gemini để kiểm tra.|I confirm this photo or video shows my workout today and consent to sending it to Gemini for review.
AI xem tối đa 8 khung hình trong 60 giây đầu video, không đọc âm thanh. Không xác minh được danh tính, thời điểm chụp hay toàn bộ thời lượng buổi tập. Không rõ → không công nhận. Không lưu ảnh/video gốc, chỉ lưu kết quả riêng của bạn. Gửi và hoàn tất kiểm tra trước 23:00 (UTC+7).|AI reviews up to 8 frames from the first 60 seconds, without audio. It cannot verify identity, capture time, or full workout duration. Unclear evidence does not count. Only your private result is saved. Submit and finish the review before 23:00 (UTC+7).
Gửi bằng chứng & kiểm tra Gym|Submit evidence for Gym review
Đây là công nhận theo tiêu chí của challenge, không phải xác minh danh tính hay bảo đảm chống gian lận.|Credit follows the challenge criteria. The review cannot verify identity or guarantee fraud prevention.
Kết quả hôm nay|Today's results
Xyallia · Không cộng giờ voice giả · Liên kết cá nhân hết hạn sau 15 phút|Xyallia · Evidence adds no voice time · Personal links expire after 15 minutes
Xóa ghi nhận này?|Delete this entry?
Chỉ xóa mục đã chọn khỏi nhật ký của bạn.|Only the selected entry will be removed from your log.
Xóa ghi nhận|Delete entry
Lên thực đơn · Owl|Meal plan · Owl
Lên thực đơn dinh dưỡng|Nutrition meal planner
Nhập hồ sơ một lần, tạo thực đơn bằng một chạm. Bạn có thể sửa món và khẩu phần trước khi chốt. Các số liệu dinh dưỡng là ước tính, không thay thế tư vấn chuyên môn.|Set up your profile once and generate a meal plan in one click. Edit dishes and portions before confirming. Nutrition figures are estimates and cannot replace professional advice.
Cá nhân hóa theo thể trạng|Personalized for your profile
Hồ sơ & thực đơn hôm nay|Profile & today's meal plan
Sửa thông số|Edit profile
AI Tạo thực đơn hôm nay|Generate today's meal plan
Thông số được lưu trong hồ sơ riêng của tài khoản Discord, dùng lại ở lần truy cập sau.|Your profile is saved privately to your Discord account for future visits.
Giới tính|Sex
Nam|Male
Nữ|Female
Tuổi (năm)|Age (years)
Chiều cao (cm)|Height (cm)
Cân nặng (kg)|Weight (kg)
Mức độ vận động hàng ngày|Daily activity level
Ít vận động (ngồi học / làm việc văn phòng)|Sedentary (studying or office work)
Vận động nhẹ (tập luyện 1-3 buổi/tuần)|Lightly active (1–3 workouts per week)
Vận động vừa (tập thể thao 3-5 buổi/tuần)|Moderately active (3–5 workouts per week)
Vận động nhiều (tập cường độ cao 6-7 buổi/tuần)|Very active (6–7 intense workouts per week)
Mục tiêu thể trạng của bạn|Your body weight goal
Duy trì vóc dáng|Maintenance
Duy trì cân nặng|Maintain weight
Giảm cân|Lose weight
Tăng cân|Gain weight
Duy trì cân nặng:|Maintain weight:
Thực đơn giữ mức năng lượng nạp vào tương đương năng lượng tiêu thụ (TDEE). Giúp bạn giữ vững vóc dáng săn chắc, dẻo dai và không bị thay đổi cân nặng.|The plan targets your total daily energy expenditure (TDEE) to help maintain your weight.
Số kg muốn thay đổi|Target weight change (kg)
Số bữa ăn trong ngày|Meals per day
2 bữa (Nhịn ăn gián đoạn 16:8)|2 meals (16:8 intermittent fasting)
3 bữa (Sáng, Trưa, Tối - Cơ bản)|3 meals (breakfast, lunch, dinner)
4 bữa (3 chính + 1 phụ xế chiều · Giảm tải cơm)|4 meals (3 main meals and an afternoon snack)
5 bữa (3 chính + 2 phụ: sáng, chiều · Đa dạng món)|5 meals (3 main meals and morning and afternoon snacks)
6 bữa (3 chính + 3 phụ: sáng, chiều, tối)|6 meals (3 main meals and morning, afternoon, and evening snacks)
Ghi chú làm rõ (sở thích, dị ứng, khẩu vị...)|Notes (preferences, allergies, tastes…)
VD: thích ăn vặt, không cay, thích cơm tấm, ít dầu mỡ...|e.g. Enjoys snacks, avoids spicy foods, likes broken rice, prefers less oil…
Lưu hồ sơ & tạo thực đơn|Save profile and generate a plan
Hủy chỉnh sửa|Cancel editing
Chốt & tính lại thông số|Confirm and recalculate nutrition
Hủy xem|Close preview
Đã chốt hôm nay|Confirmed today
Sửa thực đơn|Edit meal plan
Lưu thực đơn không tự ghi nhận rằng bạn đã ăn các món này.|Log what you eat separately after saving a meal plan.
Đã lưu trữ|Archive
Thực đơn đã chốt|Confirmed meal plans
Danh sách các thực đơn bạn đã chốt lưu. Bạn có thể mở chi tiết từng món bất cứ lúc nào hoặc xóa khi không còn áp dụng.|Open any saved plan to see dish details, or delete plans you no longer use.
Xyallia · Hệ thống thực đơn cá nhân hóa · Không chia sẻ công khai|Xyallia · Personalized meal plans · Private
Phân tích món ăn|Dish nutrition
Đóng chi tiết món|Close dish details
Chỉnh món & khẩu phần|Edit dish and portion
Tên món|Dish name
Khẩu phần gốc (mô tả)|Original portion (description)
Lượng ăn so với phần trên|Portion multiplier
0,5 = nửa phần · 1 = một phần · 1,5 = một phần rưỡi.|0.5 = half a serving · 1 = one serving · 1.5 = one and a half servings.
AI ước tính lại món này|Re-estimate this dish with AI
Đổi tên món hoặc mô tả khẩu phần cần AI ước tính lại. Chỉ đổi hệ số lượng ăn thì tính lại ngay, không gọi AI.|Renaming a dish or changing its portion description requires a new AI estimate. Changing the multiplier recalculates the totals immediately.
Áp dụng vào bản nháp|Apply to draft
Bỏ món|Remove dish
Đấu bạn bè · tự nguyện|Optional challenges with friends
Tập thử camera hoặc thi 1v1. Thắng, thua, bỏ cuộc hay không tham gia không làm mất streak Gym.|Practice with your camera or compete 1v1. Your Gym streak is independent of match results or participation.
Thử nghiệm|Experimental
Camera & tập thử|Camera & practice
Đặt máy ngang hông, quay ngang người, đủ sáng và thấy vai đến mắt cá. Chỉ một người trong khung.|Place the camera at hip height in good lighting. Face sideways with your shoulders through ankles visible. Keep only one person in frame.
Camera đang tắt|Camera is off
Camera chỉ bật khi bạn bấm. Video và khớp được xử lý trên thiết bị; không gửi hình, âm thanh hay landmark lên Xyallia.|The camera starts when you turn it on. Video and pose landmarks are processed on your device.
Bật camera|Start camera
Dừng camera|Stop camera
Đặt lại lượt thử|Reset practice reps
lượt tập thử|practice reps
Bật camera cần tải mô hình MediaPipe. Không ép biên độ nếu thấy đau hoặc không thoải mái.|Starting the camera loads the MediaPipe model. Avoid forcing the movement if it hurts or feels uncomfortable.
Phòng 1v1|1v1 room
Rời phòng|Leave room
Gửi lại kết quả|Resubmit score
Bài thi & luật|Exercise & rules
Squat không tạ · quay ngang · luật v1|Bodyweight squat · Side view · Rules v1
Đứng thẳng → hạ đủ sâu (hông gần ngang gối) → đứng thẳng lại. Thiếu khớp, mất dấu hoặc đứng yên không tính lượt. Hai bên thi cùng thời lượng, điểm bằng nhau là hòa.|Stand tall, lower until your hips are near knee height, then stand tall again. Tracking must see the required joints throughout a rep. Both players get the same time. Equal scores result in a draw.
Máy chủ giữ thời gian và chốt kết quả; số lượt do trình duyệt gửi, không xác minh độc lập. Chỉ dùng để đấu vui.|The server keeps time and records the result. Rep counts are self-reported by each browser. Matches are for fun.
30 giây|30 seconds
45 giây|45 seconds
60 giây|60 seconds
Tạo phòng|Create room
Mã phòng từ bạn bè|Friend's room code
12 ký tự|12 characters
Tham gia|Join
Trận của bạn|Your matches
Xyallia · Chỉ chia sẻ mã phòng với người bạn muốn mời|Xyallia · Share your room code only with the friend you want to invite
Rời phòng?|Leave room?
Trận này sẽ bị hủy cho cả hai. Gym và streak không bị trừ.|This cancels the match for both players. Gym progress and streaks are unaffected.
Ở lại|Stay
Hoàn tác|Undo
Đánh dấu xong|Mark complete
Chưa thiết lập mục tiêu|No goals set
Không thể cập nhật|Could not update
hoàn thành|complete
trung bình|average
Lịch bận|Busy schedule
Cả ngày|All day
lịch khác|more
thành viên|member
thành viên (số nhiều)|members
khung giờ trong tháng|time slot this month
khung giờ trong tháng (số nhiều)|time slots this month
Chưa có lịch phù hợp trong tháng này.|No matching schedules this month.
Chưa tìm thấy server chung. Hãy mở liên kết mới từ Discord.|No shared server found. Open a new link from Discord.
Lịch ngày|Schedule for
Chưa có lịch.|No scheduled events.
Chưa ghi lý do|No reason given
Nhập từ ảnh / link|Imported from image or link
Thiết lập riêng ngày này|Set for this day only
Đây là ngày đã qua. Bạn có thể cập nhật lịch lặp lại cho kế hoạch hiện tại.|This date has passed. You can still update your recurring schedule.
Bạn có thể chỉnh riêng ngày này hoặc thay đổi lịch lặp lại.|Edit this day or change the recurring schedule.
Lịch do thành viên đăng ký. Bạn có thể xem thông tin này.|This schedule was added by another member.
Không tải được lịch.|Could not load the calendar.
Hãy nhập tiêu đề cho lịch.|Enter a title for the schedule.
Giờ bắt đầu phải trước giờ kết thúc.|The start time must be before the end time.
Đang lưu…|Saving…
Không thể lưu lịch.|Could not save the schedule.
Xóa mục lịch này|Delete this schedule entry
Chỉ xóa mục nhập này, không ảnh hưởng các lịch khác cùng ngày.|Only this imported entry will be removed.
Xóa ngày này: chỉ bỏ lịch của ngày đang xem.|Only the schedule for this day will be removed.
Xóa lịch lặp lại: bỏ lịch lặp ở mọi ngày; các lịch riêng từng ngày vẫn được giữ.|This removes the recurring schedule and keeps individual day entries.
Đang xóa…|Deleting…
Không thể xóa lịch.|Could not delete the schedule.
Sửa|Edit
Xóa|Delete
Cam|Orange
Hồng|Pink
Vàng|Yellow
Màu|Color
Tiêu đề lịch|Schedule title
Bỏ mục lịch|Remove schedule entry
Chưa có lịch nhập. Lịch đã đặt trong Calendar/Discord vẫn được giữ.|No imported entries yet. Existing Calendar and Discord schedules are still available.
Xóa riêng mục lịch này?|Delete only this schedule entry?
Đã xóa mục lịch.|Schedule entry deleted.
Không xử lý được lịch.|Could not process the schedule.
Không tải được lịch đã nhập.|Could not load the imported schedule.
Lưu chỉnh sửa lịch|Save schedule changes
Không tìm thấy mục lịch của bạn.|Your schedule entry could not be found.
Chỉnh riêng mục đã nhập; các lịch khác không thay đổi.|Changes apply to this imported entry only.
Hãy dán link lịch.|Paste a calendar link.
Chọn ảnh/tệp lịch nhỏ hơn 8 MB.|Choose a schedule image or file under 8 MB.
Đang đọc lịch… Có thể mất khoảng một phút.|Reading the schedule… This may take about a minute.
Không đọc được lịch.|Could not read the schedule.
Kiểm tra ngày, giờ và tiêu đề trước khi lưu.|Review the dates, times, and titles before saving.
Đọc được {n} mục. Chưa lưu cho đến khi xác nhận.|Found {n} entries. Confirm to save them.
Đã lưu {n} mục vào lịch chung.|Saved {n} entries to the shared calendar.
Gym hôm nay: Đã hoàn thành|Today's Gym goal: Complete
Gym hôm nay: Chưa hoàn thành|Today's Gym goal: Incomplete
Ảnh|Photo
Được công nhận|Accepted
Chưa đủ bằng chứng|Insufficient evidence
Chưa gửi bằng chứng Gym hôm nay.|No Gym evidence submitted today.
Nước|Water
Ước tính|Estimated
Đạm|Protein
Béo|Fat
Chất béo|Fat
kcal ước tính|estimated kcal
Món / đồ uống|Dish or drink
Khẩu phần|Portion
Calo (kcal)|Calories (kcal)
Đạm, carb, chất béo (gram)|Protein, carbs, and fat (grams)
Không thể xử lý.|Could not complete the request.
Hãy chọn ảnh bữa ăn/đồ uống.|Choose a photo of your meal or drink.
Ảnh phải nhỏ hơn 8 MB.|The photo must be under 8 MB.
Đang đọc nội dung… Có thể mất khoảng một phút.|Analyzing… This may take about a minute.
Không phân tích được.|Analysis failed.
Đã ước tính. Kiểm tra khẩu phần rồi lưu bên dưới.|Estimate ready. Review the portions and save below.
Đã lưu vào nhật ký riêng của bạn hôm nay.|Saved to your private log for today.
Nhập lượng nước từ 1 ml đến 5 Lít (5.000 ml).|Enter an amount between 1 ml and 5 liters (5,000 ml).
Đã cộng {amount}.|Added {amount}.
Ảnh tối đa 8 MB; video tối đa 12 MB.|Maximum size: 8 MB for photos and 12 MB for videos.
Bot đang kiểm tra bằng chứng… Có thể mất khoảng một phút.|The bot is checking your evidence… This may take about a minute.
Chưa kiểm tra được bằng chứng.|Could not review the evidence.
Được công nhận Gym hôm nay|Today's Gym goal credited
Chưa đủ bằng chứng để công nhận|Insufficient evidence for credit
Có người|Person visible
Trang phục|Workout clothing
Bối cảnh tập|Workout setting
Hoạt động tập|Exercise activity
Gym đã hoàn thành. Web, Discord và Streak dùng chung kết quả này.|Gym is complete. The web, Discord, and Streak share this result.
Bằng chứng này chưa đạt; kết quả Gym đã hoàn thành trước đó vẫn được giữ.|This submission did not meet the criteria. Your existing Gym completion is still recorded.
Gym chưa được đánh dấu hoàn thành.|Gym remains incomplete.
Đã xóa ghi nhận. Tổng hôm nay đã cập nhật.|Entry deleted. Today's totals have been updated.
Liên kết hết hạn. Dùng /db trong Discord để mở lại.|Link expired. Use /db in Discord to open a new one.
mục ghi nhận|entry
mục ghi nhận (số nhiều)|entries
Xóa thực đơn đã chốt này?|Delete this confirmed meal plan?
Máy chủ chưa nạp API Thực đơn mới (HTTP 404). Hãy khởi động lại tiến trình bot hiện tại một lần rồi tải lại trang.|The meal plan API is unavailable (HTTP 404). Restart the bot, then reload this page.
Liên kết đã hết hạn hoặc không được phép truy cập. Dùng /db trong Discord để mở lại.|The link has expired or access was denied. Use /db in Discord to open a new one.
Phản hồi Thực đơn không đúng định dạng. Hãy tải lại trang.|The meal plan response has an invalid format. Reload the page.
Nhập số nguyên|Enter a whole number
Nhập số|Enter a number
cm (không phải mét)|cm
Giảm cân / Giảm mỡ|Weight loss / fat loss
Mục tiêu: Bạn muốn giảm bao nhiêu kg?|How many kilograms would you like to lose?
(Gợi ý: giảm từ 1 đến 5 kg an toàn trong 1-2 tháng)|(Suggested range: 1–5 kg over 1–2 months)
Tăng cân / Tăng cơ|Weight gain / muscle gain
Mục tiêu: Bạn muốn tăng bao nhiêu kg?|How many kilograms would you like to gain?
(Gợi ý: tăng từ 1 đến 3 kg cơ nạc trong 1-2 tháng)|(Suggested range: 1–3 kg of lean mass over 1–2 months)
Kiểm tra các ô thông số: đang thiếu hoặc sai định dạng/đơn vị. Chưa tính năng lượng.|Enter valid measurements to calculate your energy needs.
(Giữ nguyên cân nặng)|(Maintain current weight)
Chuyển hóa cơ bản (BMR):|Basal metabolic rate (BMR):
Tổng tiêu hao vận động (TDEE):|Total daily energy expenditure (TDEE):
Năng lượng mục tiêu:|Energy target:
kcal/ngày|kcal/day
({calories} kcal để giảm {kg}kg an toàn)|({calories} kcal adjustment to lose {kg} kg)
(+{calories} kcal để tăng {kg}kg khoa học)|(+{calories} kcal to gain {kg} kg)
Xem chi tiết các bữa ăn|View meal details
Chưa có thực đơn nào được chốt lưu.|No confirmed meal plans yet.
Lưu thay đổi|Save changes
tuổi|year old
tuổi (số nhiều)|years old
bữa/ngày|meal/day
bữa/ngày (số nhiều)|meals/day
Chưa lưu được thay đổi bản nháp:|Could not save draft changes:
AI đang tạo thực đơn trên máy chủ. Bạn có thể chuyển trang rồi quay lại.|AI is generating your meal plan on the server. You can leave this page and come back.
Đã khôi phục bản nháp chưa chốt. Bạn có thể sửa rồi chốt.|Your draft was restored. You can edit it before confirming.
Đã lưu hồ sơ riêng. Những lần sau không cần nhập lại.|Your private profile has been saved for future visits.
Hồ sơ đã cập nhật. Thực đơn này dùng thông số cũ; hãy tạo lại trước khi chốt.|Your profile changed. Generate a new plan with the updated details before confirming.
AI đang đọc hồ sơ và tạo bản xem trước…|AI is reading your profile and preparing a preview…
Hồ sơ và thực đơn đã chốt vẫn được giữ.|Your profile and confirmed meal plans are saved.
Đã chốt thực đơn hôm nay. Tổng kcal và C : P : L : F đã được server tính lại từ các món.|Today's plan is confirmed. The server recalculated calories and C : P : L : F from the dishes.
Đã bỏ bản nháp; thực đơn đã chốt không thay đổi.|Draft discarded. Confirmed plans are still saved.
Nhập hệ số từ 0,1 đến 5.|Enter a multiplier between 0.1 and 5.
Tên món/khẩu phần đã đổi: cần AI ước tính lại trước khi áp dụng.|The dish name or portion changed. Run a new AI estimate before applying.
Kiểm tra hệ số khẩu phần.|Check the portion multiplier.
AI đang ước tính món mới…|AI is estimating the new dish…
Nội dung đã thay đổi trong lúc tính. Hãy bấm ước tính lại.|The dish changed during analysis. Run the estimate again.
Đã ước tính lại. Bạn có thể áp dụng vào bản nháp.|Estimate updated. You can apply it to the draft.
Hãy nhờ AI ước tính lại tên món/khẩu phần mới trước.|Run a new AI estimate for the updated dish name or portion first.
Mỗi bữa tối đa 15 món.|Each meal can contain up to 15 dishes.
Mỗi bữa cần ít nhất một món. Bạn có thể thay món này.|Each meal needs at least one dish. You can replace this one.
Chưa có số liệu|No nutrition data yet
+ Thêm món|+ Add dish
Khoảng|About
Đang chờ / tập thử|Waiting / practice
Đếm ngược|Countdown
Đang thi|In progress
Đã hết giờ · chờ kết quả|Time is up · Waiting for scores
Đã chốt|Finished
Đã hủy|Canceled
Phòng chờ đã hết hạn.|The waiting room expired.
Không đủ kết quả trong 3 phút.|Both scores were not submitted within 3 minutes.
Có người rời phòng.|A player left the room.
Có người rời trước khi hai bên gửi điểm.|A player left before both scores were submitted.
Phiên hết hạn. Dùng /db để mở lại trong cùng tab; lượt đã đếm vẫn còn trong tab này.|Session expired. Use /db to reopen in the same tab and keep your rep count.
Máy chủ chưa phản hồi đúng (HTTP {code}).|Invalid server response (HTTP {code}).
Đang gửi…|Sending…
Mất kết nối máy chủ. Đồng hồ không dừng; lượt đã đếm được giữ trong tab này.|Connection lost. The clock keeps running and your rep count stays in this tab.
Mời một người bạn bằng mã phòng. Không có ghép trận công khai.|Invite a friend with a room code. Matches are invite-only.
Phòng đấu đang tắt trong lúc kiểm chứng bộ đếm. Bạn vẫn có thể bật camera để tập thử.|Matches are disabled while the counter is being tested. You can still practice with your camera.
Gym có thể được ghi nhận tối đa một lần/ngày nếu cả hai nộp điểm, bạn đạt ≥5 lượt, đã có mục tiêu Gym và hoàn tất trước 23:00.|You can earn Gym credit once per day when both players submit scores, you reach at least five reps, you have a Gym goal, and you finish before 23:00.
Bản thử nghiệm không tự đánh dấu Gym; tiếp tục dùng voice hoặc Ghi nhận như cũ.|This trial tracks matches only. Use a voice room or Log for Gym credit.
Chưa có trận nào.|No matches yet.
Gửi mã này cho bạn bè. Mỗi bên bật camera, hoàn thành ít nhất 1 lượt thử rồi bấm Sẵn sàng.|Share this code with a friend. Each player starts the camera, completes one practice rep, and selects Ready.
{winner} thắng · số lượt tự báo cáo|{winner} wins · Self-reported reps
Hòa · số lượt tự báo cáo|Draw · Self-reported reps
Trận không được tính.|This match did not count.
(bạn)|(you)
lượt|rep
lượt (số nhiều)|reps
Đã gửi điểm|Score submitted
Chưa sẵn sàng|Not ready
Đã ghi nhận Gym|Gym credited
Hủy sẵn sàng|Unready
đến lúc bắt đầu|until start
còn lại|remaining
để gửi điểm|to submit your score
lượt trong trận|match reps
Camera cần HTTPS hoặc localhost và trình duyệt hỗ trợ.|Camera access requires HTTPS or localhost and a supported browser.
Đang mở camera và tải mô hình…|Starting the camera and loading the model…
Camera đã ngắt. Có thể bật lại.|The camera disconnected. You can start it again.
Chưa được cấp quyền camera. Bạn có thể cấp quyền và thử lại.|Allow camera access and try again.
Không mở được camera hoặc tải mô hình. Kiểm tra quyền và kết nối mạng.|Could not start the camera or load the model. Check your permissions and connection.
Camera đã tắt. Không có hình ảnh nào được gửi.|Camera off. No images were sent.
Camera đang giật hoặc mất khung hình; tạm ngừng đếm.|The video is lagging or dropping frames. Counting paused.
Lỗi xử lý khung hình. Hãy thử bật camera lại.|Could not process a frame. Restart the camera.
Thiếu vai, hông, gối hoặc mắt cá rõ nét. Kiểm tra ánh sáng và khung hình.|Make sure your shoulder, hip, knee, and ankle are visible. Check the lighting and framing.
Tên Sprint mới|New sprint name
Đổi tên|Rename
Cài đặt nhóm|Group settings
Mặc định|Default
Xám|Gray
Nâu|Brown
Đỏ|Red
✎ Đổi tên nhóm|✎ Rename group
♲ Chuyển vào thùng rác|♲ Move to trash
Các việc trong Sprint cũng được chuyển vào thùng rác.|The tasks in this sprint also go to the trash.
Bạn có thể khôi phục việc này.|You can restore this task.
Tùy chọn|Options
Tự xuống dòng nội dung trong bảng|Wrap text in table cells
Tên tùy chọn|Option name
＋ Thêm tùy chọn|＋ Add option
Ảnh phải không quá 2 MB.|Images must be 2 MB or smaller.
Hãy thử lại.|Try again.
Đã lưu công việc; chưa tải được ảnh.|Task saved. The image upload failed.
Bữa ăn|Meal
Ngày hoàn thành|Days completed
Chưa ghi nhận bữa ăn hoặc nước hôm nay.|No meals or water logged today.
Chi tiết các bữa ăn|Meal details
phút (số nhiều)|min
Có nhiều người trong khung; chỉ để một người tập.|More than one person is in frame. Keep only one person in view.
Chưa thấy người. Lùi lại để thấy từ vai đến mắt cá.|No person detected. Step back so your shoulders through ankles are visible.
Đứng gần hơn hoặc chỉnh góc để thấy rõ các khớp.|Move closer or adjust the camera angle so your joints are visible.
Quay ngang khoảng 90° so với camera.|Turn sideways, about 90° to the camera.
Khớp chưa đủ tin cậy.|The camera could not reliably detect your joints.
Đứng thẳng · sẵn sàng|Stand tall · Ready
Đã đủ độ sâu · đứng lên|Depth reached · Stand up
Tiếp tục chuyển động|Keep moving
Thiết kế|Design
Phát triển|Development
Nghiên cứu|Research
Kế hoạch|Planning
Kiểm thử|Testing
Tài liệu|Documentation
Họp|Meeting
＋ Tạo “{name}”|＋ Create “{name}”
bữa|meal
bữa (số nhiều)|meals
Chất xơ|Fiber
Ước tính theo khẩu phần. Không phải kết quả đo lường.|Estimated from the portion size.
Chưa lưu được (HTTP {code}).|Could not save (HTTP {code}).
Cửa sổ mưa|Rainy Window
Thư viện đêm|Late Night Library
Quán cafe yên tĩnh|Quiet Cafe
Bàn học bình minh|Dawn Study Desk
Mưa rơi|Rain
Quán cafe|Cafe
Lật sách / gõ phím|Pages & Keys
Nền Study tùy chỉnh|Custom Study Background
YouTube Study With Me · Tắt tiếng|YouTube Study With Me · Muted
Chỉ nghe nền|Ambient only
Đang tắt nhạc nền|Music muted
Mini Player học tập|Study Mini Player
Cài đặt khung Study With Me|Study With Me Settings
Chọn FPS|Choose FPS
Chọn chất lượng|Choose quality
Nhẹ|Low
Vừa|Medium
Cao|High
Tắt|Off
Đang bật|On
YouTube tự điều chỉnh độ phân giải theo băng thông mạng.|YouTube automatically adjusts resolution based on your network speed.
Upload nền (Video / Ảnh)|Upload Background (Video / Image)
Link YouTube Study With Me|YouTube Study With Me Link
Quay về nền mặc định|Reset to Default Background
Điều khiển video Study|Study video controls
Chỉnh khung hình đã upload (Phóng to / Thu nhỏ / Xoay)|Edit uploaded frame (Zoom / Rotate)
Chỉnh khung hình đã upload|Edit uploaded frame
Cài đặt (FPS, Quality, Save Energy, Upload, YouTube)|Settings (FPS, Quality, Save Energy, Upload, YouTube)
Toàn màn hình (F / F11)|Fullscreen (F / F11)
Toàn màn hình|Fullscreen
Cộng đồng học chung|Study Community
Đang học chung|Studying Together
Số người đang học|Active learners
Tìm tên thành viên đang học...|Search active learners...
Đang đồng bộ phòng học…|Syncing study room…
Phiên học gần đây|Recent Sessions
Đồng bộ Web & Discord Voice|Synced with Web & Discord Voice
Tìm tên thành viên...|Search members...
Chưa có phiên học nào gần đây.|No recent study sessions yet.
Xem trước & Chỉnh khung nền Study|Preview & Edit Study Background
Chọn tệp từ máy|Choose file
Xoay trái 90°|Rotate left 90°
Xoay phải 90°|Rotate right 90°
Đổi tệp|Change file
Đặt lại góc|Reset framing
Dán link YouTube Study With Me|Paste YouTube Study With Me Link
Video phát tắt tiếng và lặp lại làm nền. Nhạc nền và tiếng mưa vẫn điều chỉnh riêng bằng Mini Player ở góc dưới.|Video plays muted on loop as your background. Adjust music and ambient sounds separately in the bottom Mini Player.
Áp dụng làm nền|Apply as Background
Cài đặt Pomodoro|Pomodoro Settings
Số chặng Work (x)|Work sessions (x)
Số lần Long Break (x)|Long breaks (x)
Lưu cài đặt|Apply
THIẾT LẬP LẠI POMODORO|RESET POMODORO
Thao tác này sẽ đặt lại toàn bộ tiến trình Pomodoro của bạn về giai đoạn tập trung đầu tiên. Bạn có chắc chắn muốn tiếp tục không?|This will reset your entire Pomodoro progress back to the first focus session. Are you sure you want to continue?
Đặt lại tiến trình|Reset progress
Hoàn thành chặng Work!|Work session complete!
Bắt đầu chặng tiếp|Start next session
Đóng thông báo|Close notification
Số lần học tập chưa làm|Missed study sessions
Số lần luyện tập chưa làm|Missed workout sessions
Số ngày học tập chưa làm|Missed study days
Số ngày luyện tập chưa làm|Missed workout days
Tính từ lúc tham gia|Counted since joining
Tổng giờ học|Total study hours
Tổng giờ luyện tập|Total workout hours
Trung bình giờ/ngày|Daily average
lần|time
lần (số nhiều)|times
Ít|Low
Trung bình|Average
Tốt|Good
Chăm chỉ|Diligent
Quán bar|Bar
Bãi biển|Beach
Lửa trại|Campfire
Thành phố|City
Phố đêm|City Night
Sa mạc|Desert
Khu rừng|Forest
Đêm khuya|Night
Công viên|Park
Cabin máy bay|Plane
Sân chơi|Playground
Tàu hỏa|Railroad
Dòng suối|River
Mưa bão|Storm
Tàu ngầm|Submarine
Đầm lầy|Swamp
Đĩa than|Vinyl
Thác nước|Waterfall
Nhiễu trắng|White Noise
Chuông gió|Wind Chimes
Chọn thêm|Add sounds
Thu gọn|Hide
Ghim yêu thích|Pin favorite
Bỏ ghim|Unpin
Phong cách giao diện|UI Style
Cổ điển|Classic
Sổ tay học thuật|Editorial Notebook
Viền đậm · Bóng cứng nổi khối|Bold borders · Crisp offset shadows
Giấy kem · Viền mực mảnh · Học thuật|Warm paper · Thin ink lines · Editorial
Tác giả|Author
Xem cách nấu & nguyên liệu thay thế|View recipe & ingredient substitutes
Nguyên liệu|Ingredients
Cách nấu / Chế biến|Cooking / Preparation steps
Nguyên liệu & gia vị có thể thay thế|Flexible ingredient & seasoning substitutes
Mẹo nhỏ|Tip
Tạo lại|Regenerate
Thử lại|Retry
Đang tải công thức & gợi ý thay thế…|Loading recipe & substitute suggestions…
Không nhận được hướng dẫn nấu ăn.|Could not load cooking instructions.
Không tải được hướng dẫn.|Failed to load instructions.
Đang chốt thực đơn & soạn sẵn nguyên liệu, cách nấu cho các món…|Confirming meal plan & preparing recipes and substitutes…
Đã chốt thực đơn hôm nay kèm sẵn cách nấu & nguyên liệu thay thế trong nút >.|Confirmed today's meal plan with ready-to-view recipes & substitutes in the > button.
Chất xơ|Fiber
Ước tính theo khẩu phần. Không phải kết quả đo lường.|Estimated per serving. Not laboratory measurements.
Hướng dẫn Xyallia|Xyallia Guide
Toàn bộ tính năng theo dõi thói quen, học tập, thực đơn, lịch trình và trợ lý AI cá nhân|All-in-one habit tracking, study space, meal planner, schedule sync, and personal AI assistant
1 · Mục tiêu & Dashboard|1 · Goals & Dashboard
Study và Gym|Study and Gym
Đặt thời lượng mục tiêu mỗi ngày. Bot tính riêng thời gian của từng người trong phòng Mission Voice.|Set daily duration targets. The bot tracks each member's time individually in Mission Voice rooms.
Meal, Drink và Sleep|Meal, Drink, and Sleep
Đánh dấu hoàn thành mỗi ngày ngay trên Dashboard hoặc trang Ghi nhận.|Check off daily completion directly on the Dashboard or the Log page.
Ma trận kỷ luật & Rank|Discipline Matrix & Rank
Lọc 7D / 30D / 90D để xem số ngày chưa làm tính từ ngày tham gia kèm mức đánh giá (Ít < 1h50 · Trung bình ≥ 1h50 · Tốt ≥ 3h · Chăm chỉ ≥ 5h/ngày). Rank xếp hạng toàn server theo Tổng giờ All-time và Chuỗi Streak.|Filter 7D / 30D / 90D to see missed days since joining with activity tiers (Low < 1h50 · Average ≥ 1h50 · Good ≥ 3h · Diligent ≥ 5h/day). Rank sorts the server by All-time hours and Streak.
2 · Tính giờ trong Discord Voice & Streak|2 · Discord Voice Tracking & Streak
Vào ➕ Creator Channel|Join ➕ Creator Channel
Bot tự tạo phòng Mission riêng và bắt đầu đếm giờ. Dùng các nút ngay trong phòng thoại để chuyển giữa Study, Gym hoặc xem thời gian. Nghỉ giải lao 10 phút không bị tính trùng vào Study/Gym.|The bot creates your Mission Voice room and starts tracking time. Use the room buttons to switch between Study, Gym, or check time. 10-minute breaks are excluded from Study/Gym totals.
Mốc 23:00 (UTC+7) & Điều kiện giữ Streak|23:00 (UTC+7) Cutoff & Streak Rules
Hệ thống tách thời lượng theo ngày lịch (00:00 UTC+7). Vào phòng trước 23:00 và hoàn thành đủ mục tiêu đã đăng ký để duy trì chuỗi ngày trên trang Streak.|Time splits at midnight (00:00 UTC+7). Join a room before 23:00 and complete all registered daily goals to keep your Streak alive.
3 · Study With Me, Pomodoro & Nhạc nền|3 · Study With Me, Pomodoro & Audio
Video nền Cozy Cabin Rainy Day phát lặp mượt tắt tiếng, hỗ trợ tải video/ảnh từ máy hoặc dán link YouTube Study With Me. Nhấn F để bật toàn màn hình, mở đồng hồ Pomodoro và bảng Note ngay trên khung học.|Looping Cozy Cabin Rainy Day video background (muted), plus local video/image upload or YouTube Study With Me links. Press F for fullscreen, and open Pomodoro or quick Notes right on the study stage.
Mini Player, Spotify & 24 âm thanh nền|Mini Player, Spotify & 24 Ambient Sounds
Phát nhạc liền mạch xuyên suốt các trang nhờ App Shell. Dán link Spotify (hỗ trợ tối đa 100 bài/playlist), YouTube hoặc tải file MP3, kết hợp 24 âm thanh môi trường có ghim yêu thích và chế độ Chỉ nghe nền.|Continuous playback across all pages via the App Shell. Paste Spotify links (up to 100 tracks/playlist), YouTube, or local MP3 files, mixed with 24 pinnable ambient sounds and Ambient-only mode.
4 · Thực đơn AI & Công thức nấu ăn|4 · AI Meal Planner & Recipes
Tính BMR/TDEE & lên thực đơn 2–6 bữa|BMR/TDEE & 2–6 Meal Plans
Lưu hồ sơ thể trạng một lần (chiều cao, cân nặng, mức vận động, mục tiêu và ghi chú dị ứng). Hỗ trợ tạo thực đơn và công thức theo cả 3 ngôn ngữ Tiếng Việt, English và 简体中文.|Save your body profile once (height, weight, activity, goal, and allergy notes). Supports meal plans and recipes in Vietnamese, English, and Simplified Chinese.
Bấm nút > xem cách nấu & nguyên liệu thay thế|Click > for Recipes & Substitutes
Ngay khi chốt thực đơn, AI soạn sẵn nguyên liệu, các bước nấu và gợi ý thay thế gia vị/nguyên liệu linh hoạt trong nút > ở cột Thực đơn đã chốt — mở tức thì không cần chờ và luôn tuân thủ danh sách dị ứng bạn đã ghi.|As soon as you confirm a meal plan, AI pre-generates ingredients, cooking steps, and flexible ingredient/seasoning substitutes inside the > button under Confirmed meal plans — instant open with zero wait, strictly respecting your allergy list.
5 · Translate, Notepad & Gợi ý học cùng Trancy|5 · Translate, Notepad & Learn Better with Trancy
Translate 3 chế độ|3-Mode Translate Studio
Chuyển nhanh giữa Văn bản, Dịch file (PDF, truyện tranh/ảnh OCR, CBZ/ZIP, EPUB, DOCX, LaTeX, MD, HTML) và Học qua Video (phụ đề song ngữ, Shadowing, Chính tả, Điền từ, Quiz, quản lý Từ vựng và Phân tích câu AI).|Switch seamlessly between Text, File Translation (PDF, comic/image OCR, CBZ/ZIP, EPUB, DOCX, LaTeX, MD, HTML), and Video Learning (bilingual subtitles, Shadowing, Dictation, Cloze, Quiz, Vocabulary manager, and AI Sentence Analysis).
Đề xuất cài thêm Extension Trancy để học tốt hơn|Recommended: Install the Trancy Browser Extension
Để tối ưu việc học ngoại ngữ hằng ngày khi xem YouTube, Netflix, Coursera hoặc đọc báo web, bạn nên cài thêm tiện ích trình duyệt Trancy — hỗ trợ phụ đề song ngữ thông minh, chế độ rạp phim/đọc chuyên sâu, tra từ AI theo ngữ cảnh và lưu flashcard ôn tập trực tiếp:|For an even better daily language-learning workflow on YouTube, Netflix, Coursera, and web articles, we recommend installing the Trancy browser extension — offering smart bilingual subtitles, theater/reading modes, contextual AI lookups, and flashcard review:
Notepad|Notepad
Bảng viết tay/vẽ tự do, hỗ trợ nhập PDF, nhập/xuất tệp .xynote và ảnh PNG gọn trong nút menu ≡ ở góc trên.|Freehand writing & drawing board supporting PDF import, .xynote import/export, and PNG export neatly tucked into the ≡ menu button.
6 · Note (Sprint Planner) & Ghi nhận|6 · Note (Sprint Planner) & Daily Log
Note (6 chế độ xem)|Note (6 Views)
Quản lý công việc theo Bảng Sprint, Bảng theo Sprint, Lịch hạn, Timeline, Phân tích và Tất cả việc, kèm Thùng rác khôi phục an toàn.|Organize tasks across Sprint Board, Sprint Table, Due Dates, Timeline, Analytics, and All Tasks, with safe Trash recovery.
Trang Ghi nhận|Log Page
Ghi lượng nước, bữa ăn hoặc gửi ảnh/video buổi tập để AI kiểm chứng tự động trước 23:00 (UTC+7) (video xét 60 giây đầu).|Log water, meals, or upload workout photos/videos for automatic AI verification before 23:00 (UTC+7) (videos review the first 60 seconds).
7 · Đồng bộ Calendar & Nhắc lịch riêng trước 1 giờ|7 · Calendar Sync & 1-Hour Private Reminders
Nhập lịch thi / thời khóa biểu tự động|Auto-Import Exam & Class Schedules
Vào Calendar → Đồng bộ lịch để nhập từ ảnh bảng lịch thi/thời khóa biểu (tự nhận định dạng giờ Việt và tự ước lượng giờ kết thúc nếu ảnh thiếu), link Google Calendar/iCal hoặc tệp .ics.|Go to Calendar → Import schedule to import from timetable/exam screenshots (auto-parses time formats and estimates missing end times), Google Calendar/iCal links, or .ics files.
Bot gửi DM nhắc trước 1 giờ|Private Discord DM Reminder (1 Hour Before)
Với mọi lịch có giờ cụ thể bạn đã đồng bộ hoặc đăng ký theo ngày trên Calendar, Bot sẽ tự động gửi tin nhắn riêng (Discord DM) nhắc bạn chuẩn bị trước giờ bắt đầu 1 tiếng.|For every timed schedule synced or registered by date on Calendar, the bot automatically sends you a private Discord DM reminder 1 hour before start time.
8 · Trợ lý AI (BYOK) & Giao diện cá nhân hóa|8 · Personal AI Assistant (BYOK) & Themes
Trợ lý AI (BYOK)|Personal AI Assistant (BYOK)
Bấm Cài đặt (hoặc nút Key ở góc dưới) để nhập API Key riêng (Gemini, OpenAI, Claude, Groq, OpenRouter, DeepSeek, xAI…), tải danh sách model và theo dõi token trong ngày.|Click Settings (or the Key button) to configure your own API key (Gemini, OpenAI, Claude, Groq, OpenRouter, DeepSeek, xAI…), load models, and monitor daily token usage.
Giao diện & 3 ngôn ngữ|Appearance & 3 Languages
Tùy chỉnh Sáng/Tối, 2 phong cách (Cổ điển & Sổ tay học thuật), 6 bảng màu, 8 font chữ (đồng bộ cả icon thanh bên) và 3 ngôn ngữ (Tiếng Việt · English · 简体中文).|Customize Light/Dark mode, 2 UI styles (Classic & Editorial Notebook), 6 color palettes, 8 fonts (synced with sidebar icons), and 3 languages (Tiếng Việt · English · 简体中文).
9 · Các lệnh Discord chính|9 · Main Discord Commands
Mở toàn bộ không gian web cá nhân|Open your full personal web workspace
Mở nhanh từng trang web tương ứng|Jump directly to each web page
Đánh dấu hoàn thành mục tiêu thủ công|Manually check off a daily goal
Phát nhạc trong phòng thoại|Play music in your voice channel
Thanh nhạc|Music player
Linh vật|Mascot
Liên kết cá nhân có hiệu lực mở trong 15 phút (phiên trình duyệt duy trì tối đa 12 giờ). Dùng /db trên Discord để lấy liên kết mới.|Personal links are valid for 15 minutes to open (browser sessions stay active for up to 12 hours). Use /db in Discord to generate a new link.`.split('\n').map(row=>row.split('|')));
  const chinese=Object.fromEntries(`Lên thực đơn · Xyallia|饮食计划 · Xyallia
· AI Sports Nutritionist · BMR & TDEE|· AI 运动营养师 · BMR 与 TDEE
Lên thực đơn dinh dưỡng|智能营养饮食计划
Nhập hồ sơ một lần, tạo thực đơn bằng một chạm. Bạn có thể sửa món và khẩu phần trước khi chốt. Các số liệu dinh dưỡng là ước tính, không thay thế tư vấn chuyên môn.|填写一次身体档案，一键生成专属食谱。确认前可自由修改菜品与份量。营养数据为估算值，不可替代专业医疗建议。
Cá nhân hóa theo thể trạng|按体质个性化定制
Hồ sơ & thực đơn hôm nay|个人档案与今日食谱
Sửa thông số|修改身体参数
AI Tạo thực đơn hôm nay|AI 生成今日食谱
Thông số được lưu trong hồ sơ riêng của tài khoản Discord, dùng lại ở lần truy cập sau.|参数仅保存在您的 Discord 私人档案中，下次访问自动复用。
Giới tính|性别
Nam|男
Nữ|女
Tuổi (năm)|年龄（岁）
Chiều cao (cm)|身高（cm）
Cân nặng (kg)|体重（kg）
Mức độ vận động hàng ngày|日常运动强度
Ít vận động (ngồi học / làm việc văn phòng)|久坐（学习 / 办公室工作）
Vận động nhẹ (tập luyện 1-3 buổi/tuần)|轻度运动（每周锻炼 1–3 次）
Vận động vừa (tập thể thao 3-5 buổi/tuần)|中度运动（每周锻炼 3–5 次）
Vận động nhiều (tập cường độ cao 6-7 buổi/tuần)|高强度运动（每周锻炼 6–7 次）
Mục tiêu thể trạng của bạn|您的体型目标
Duy trì vóc dáng|维持体型
Duy trì cân nặng|维持体重
Giảm cân|减脂减重
Tăng cân|健康增重
Duy trì cân nặng:|维持体重：
Thực đơn giữ mức năng lượng nạp vào tương đương năng lượng tiêu thụ (TDEE). Giúp bạn giữ vững vóc dáng săn chắc, dẻo dai và không bị thay đổi cân nặng.|食谱热量与每日总消耗（TDEE）保持平衡，帮助您维持紧致健康的体型与稳定体重。
Số kg muốn thay đổi|目标变化体重（kg）
Số bữa ăn trong ngày|每日餐数
2 bữa (Nhịn ăn gián đoạn 16:8)|2 餐（16:8 轻断食）
3 bữa (Sáng, Trưa, Tối - Cơ bản)|3 餐（早、午、晚基础三餐）
4 bữa (3 chính + 1 phụ xế chiều · Giảm tải cơm)|4 餐（3 正餐 + 1 下午加餐 · 减少精米负担）
5 bữa (3 chính + 2 phụ: sáng, chiều · Đa dạng món)|5 餐（3 正餐 + 上午/下午加餐 · 丰富多样）
6 bữa (3 chính + 3 phụ: sáng, chiều, tối)|6 餐（3 正餐 + 早/午/晚 3 次加餐）
Ghi chú làm rõ (sở thích, dị ứng, khẩu vị...)|补充备注（口味、过敏源、忌口…）
VD: thích ăn vặt, không cay, thích cơm tấm, ít dầu mỡ...|例如：海鲜过敏、不吃辣、偏好清淡少油…
Lưu hồ sơ & tạo thực đơn|保存档案并生成食谱
Lưu thay đổi|保存修改
Hủy chỉnh sửa|取消编辑
Chốt & tính lại thông số|确认食谱并重算营养
Hủy xem|关闭预览
Đã chốt hôm nay|今日已确认食谱
Sửa thực đơn|修改食谱
Lưu thực đơn không tự ghi nhận rằng bạn đã ăn các món này.|保存食谱不会自动记录为已进食，请按实际饮食另行记录。
Đã lưu trữ|已归档
Thực đơn đã chốt|已确认的食谱
Danh sách các thực đơn bạn đã chốt lưu. Bạn có thể mở chi tiết từng món bất cứ lúc nào hoặc xóa khi không còn áp dụng.|您已确认保存的食谱列表。随时可展开查看每道菜的做法与替换建议，或删除不再使用的食谱。
Xyallia · Hệ thống thực đơn cá nhân hóa · Không chia sẻ công khai|Xyallia · 个性化饮食计划系统 · 仅私人可见
Phân tích món ăn|菜品营养分析
Đóng chi tiết món|关闭菜品详情
Chỉnh món & khẩu phần|编辑菜品与份量
Tên món|菜品名称
Khẩu phần gốc (mô tả)|原始份量说明
Lượng ăn so với phần trên|份量倍率
0,5 = nửa phần · 1 = một phần · 1,5 = một phần rưỡi.|0.5 = 半份 · 1 = 1 份 · 1.5 = 1.5 份。
AI ước tính lại món này|让 AI 重新估算此菜品
Đổi tên món hoặc mô tả khẩu phần cần AI ước tính lại. Chỉ đổi hệ số lượng ăn thì tính lại ngay, không gọi AI.|修改菜名或份量说明需要 AI 重新估算；仅修改倍率会立即重算，无需调用 AI。
Áp dụng vào bản nháp|应用到草稿
Bỏ món|移除菜品
Xóa thực đơn đã chốt này?|确定删除这份已确认的食谱？
Máy chủ chưa nạp API Thực đơn mới (HTTP 404). Hãy khởi động lại tiến trình bot hiện tại một lần rồi tải lại trang.|服务器尚未加载最新食谱接口（HTTP 404），请重启一次 bot 后刷新页面。
Liên kết đã hết hạn hoặc không được phép truy cập. Dùng /db trong Discord để mở lại.|链接已过期或无访问权限，请在 Discord 中使用 /db 重新打开。
Phản hồi Thực đơn không đúng định dạng. Hãy tải lại trang.|食谱响应格式异常，请刷新页面重试。
Nhập số nguyên|请输入整数
Nhập số|请输入数字
cm (không phải mét)|厘米（非米）
Giảm cân / Giảm mỡ|减重 / 减脂
Mục tiêu: Bạn muốn giảm bao nhiêu kg?|目标：您计划减重多少公斤？
(Gợi ý: giảm từ 1 đến 5 kg an toàn trong 1-2 tháng)|（建议：1–2 个月内安全减重 1–5 公斤）
Tăng cân / Tăng cơ|增重 / 增肌
Mục tiêu: Bạn muốn tăng bao nhiêu kg?|目标：您计划增重多少公斤？
(Gợi ý: tăng từ 1 đến 3 kg cơ nạc trong 1-2 tháng)|（建议：1–2 个月内科学增肌 1–3 公斤）
Kiểm tra các ô thông số: đang thiếu hoặc sai định dạng/đơn vị. Chưa tính năng lượng.|请检查身体参数：存在空缺或格式/单位错误，暂未计算热量。
(Giữ nguyên cân nặng)|（维持当前体重）
Chuyển hóa cơ bản (BMR):|基础代谢率（BMR）：
Tổng tiêu hao vận động (TDEE):|每日总热量消耗（TDEE）：
Năng lượng mục tiêu:|每日目标热量：
kcal/ngày|千卡/天
({calories} kcal để giảm {kg}kg an toàn)|（每日调整 {calories} 千卡以安全减重 {kg} 公斤）
(+{calories} kcal để tăng {kg}kg khoa học)|（每日增加 +{calories} 千卡以科学增重 {kg} 公斤）
Xem chi tiết các bữa ăn|查看各餐详情
Chưa có thực đơn nào được chốt lưu.|暂无已确认保存的食谱。
tuổi|岁
bữa/ngày|餐/天
Chưa lưu được thay đổi bản nháp:|未能保存草稿修改：
AI đang tạo thực đơn trên máy chủ. Bạn có thể chuyển trang rồi quay lại.|AI 正在服务器生成食谱，您可以先切换页面稍后返回。
Đã khôi phục bản nháp chưa chốt. Bạn có thể sửa rồi chốt.|已恢复未确认的食谱草稿，您可以修改后再确认。
Đã lưu hồ sơ riêng. Những lần sau không cần nhập lại.|私人档案已保存，下次访问无需重新填写。
Hồ sơ đã cập nhật. Thực đơn này dùng thông số cũ; hãy tạo lại trước khi chốt.|档案已更新，当前食谱基于旧参数，请重新生成后再确认。
AI đang đọc hồ sơ và tạo bản xem trước…|AI 正在读取档案并生成预览…
Hồ sơ và thực đơn đã chốt vẫn được giữ.|您的档案与已确认食谱均已保留。
Đã chốt thực đơn hôm nay. Tổng kcal và C : P : L : F đã được server tính lại từ các món.|已确认今日食谱，服务器已重新汇总总热量与碳蛋脂纤数据。
Đã bỏ bản nháp; thực đơn đã chốt không thay đổi.|已放弃草稿，已确认的食谱不受影响。
Nhập hệ số từ 0,1 đến 5.|请输入 0.1 到 5 之间的倍率。
Tên món/khẩu phần đã đổi: cần AI ước tính lại trước khi áp dụng.|菜名或份量已更改：应用前请先让 AI 重新估算。
Kiểm tra hệ số khẩu phần.|请检查份量倍率。
AI đang ước tính món mới…|AI 正在估算新菜品营养…
Nội dung đã thay đổi trong lúc tính. Hãy bấm ước tính lại.|计算期间内容已被修改，请点击重新估算。
Đã ước tính lại. Bạn có thể áp dụng vào bản nháp.|已重新估算完成，可应用到草稿中。
Hãy nhờ AI ước tính lại tên món/khẩu phần mới trước.|请先让 AI 重新估算修改后的菜名或份量。
Mỗi bữa tối đa 15 món.|每餐最多 15 道菜品。
Mỗi bữa cần ít nhất một món. Bạn có thể thay món này.|每餐至少需保留 1 道菜品，您可以直接替换它。
Chưa có số liệu|暂无数据
+ Thêm món|+ 添加菜品
Khoảng|约
kcal ước tính|估算千卡
Đạm|蛋白质
Chất béo|脂肪
Chất xơ|膳食纤维
Ước tính theo khẩu phần. Không phải kết quả đo lường.|按份量估算，非实验室精确测定值。
Sửa|编辑
Xóa|删除
Xem cách nấu & nguyên liệu thay thế|查看做法与可替换食材
Nguyên liệu|所需食材
Cách nấu / Chế biến|烹饪 / 制作步骤
Nguyên liệu & gia vị có thể thay thế|可灵活替换的食材与调味料
Mẹo nhỏ|小贴士
Tạo lại|重新生成
Thử lại|重试
Đang tải công thức & gợi ý thay thế…|正在加载做法与食材替换建议…
Không nhận được hướng dẫn nấu ăn.|未能获取烹饪步骤。
Không tải được hướng dẫn.|加载烹饪指南失败。
Đang chốt thực đơn & soạn sẵn nguyên liệu, cách nấu cho các món…|正在确认食谱并预先生成各道菜的做法与替换建议…
Đã chốt thực đơn hôm nay kèm sẵn cách nấu & nguyên liệu thay thế trong nút >.|今日食谱已确认，点击 > 按钮即可直接查看做法与替换食材。
Tác giả|作者
Hướng dẫn Owl|Owl 使用指南
Toàn bộ tính năng theo dõi thói quen, học tập, thực đơn, lịch trình và trợ lý AI cá nhân|集习惯追踪、沉浸学习、AI 食谱、日程同步与个人 AI 助手于一体
1 · Mục tiêu & Dashboard|1 · 每日目标与仪表盘
Study và Gym|学习（Study）与健身（Gym）
Đặt thời lượng mục tiêu mỗi ngày. Bot tính riêng thời gian của từng người trong phòng Mission Voice.|设置每日目标时长，Bot 会在 Mission 语音频道中独立统计每位成员的时长。
Meal, Drink và Sleep|饮食、饮水与睡眠
Đánh dấu hoàn thành mỗi ngày ngay trên Dashboard hoặc trang Ghi nhận.|在仪表盘或记录页中一键打卡每日完成状态。
Ma trận kỷ luật & Rank|自律矩阵与排行榜
Lọc 7D / 30D / 90D để xem số ngày chưa làm tính từ ngày tham gia kèm mức đánh giá (Ít < 1h50 · Trung bình ≥ 1h50 · Tốt ≥ 3h · Chăm chỉ ≥ 5h/ngày). Rank xếp hạng toàn server theo Tổng giờ All-time và Chuỗi Streak.|按 7D / 30D / 90D 筛选加入以来未完成天数及活跃等级（偏少 < 1h50 · 中等 ≥ 1h50 · 良好 ≥ 3h · 勤奋 ≥ 5h/天），排行榜按总时长与连续打卡排序。
2 · Tính giờ trong Discord Voice & Streak|2 · Discord 语音计时与连胜
Vào ➕ Creator Channel|加入 ➕ Creator 频道
Bot tự tạo phòng Mission riêng và bắt đầu đếm giờ. Dùng các nút ngay trong phòng thoại để chuyển giữa Study, Gym hoặc xem thời gian. Nghỉ giải lao 10 phút không bị tính trùng vào Study/Gym.|Bot 自动创建专属 Mission 语音房并开始计时，可在房间内按钮切换 Study/Gym 或查看时长，10 分钟休息不会重复计入。
Mốc 23:00 (UTC+7) & Điều kiện giữ Streak|23:00（UTC+7）结算与连胜条件
Hệ thống tách thời lượng theo ngày lịch (00:00 UTC+7). Vào phòng trước 23:00 và hoàn thành đủ mục tiêu đã đăng ký để duy trì chuỗi ngày trên trang Streak.|系统按 00:00（UTC+7）切分自然日。23:00 前进房并完成所有已登记目标即可保持 Streak 连胜。
3 · Study With Me, Pomodoro & Nhạc nền|3 · 自习室、番茄钟与背景音乐
Video nền Cozy Cabin Rainy Day phát lặp mượt tắt tiếng, hỗ trợ tải video/ảnh từ máy hoặc dán link YouTube Study With Me. Nhấn F để bật toàn màn hình, mở đồng hồ Pomodoro và bảng Note ngay trên khung học.|默认静音循环播放 Cozy Cabin Rainy Day 实景视频，也支持上传本地视频/图片或粘贴 YouTube 自习链接。按 F 进入全屏，可随时展开番茄钟与快捷笔记。
Mini Player, Spotify & 24 âm thanh nền|迷你播放器、Spotify 与 24 种环境音
Phát nhạc liền mạch xuyên suốt các trang nhờ App Shell. Dán link Spotify (hỗ trợ tối đa 100 bài/playlist), YouTube hoặc tải file MP3, kết hợp 24 âm thanh môi trường có ghim yêu thích và chế độ Chỉ nghe nền.|依托 App Shell 切换页面音乐不中断。支持 Spotify（单歌单最多 100 首）、YouTube 与本地 MP3，自由混搭 24 种可置顶环境音及纯环境音模式。
4 · Thực đơn AI & Công thức nấu ăn|4 · AI 饮食计划与菜谱做法
Tính BMR/TDEE & lên thực đơn 2–6 bữa|计算 BMR/TDEE 与 2–6 餐食谱
Lưu hồ sơ thể trạng một lần (chiều cao, cân nặng, mức vận động, mục tiêu và ghi chú dị ứng). Hỗ trợ tạo thực đơn và công thức theo cả 3 ngôn ngữ Tiếng Việt, English và 简体中文.|填写一次身体档案（身高、体重、运动量、目标及过敏忌口），支持越南语、英语与简体中文三种语言生成食谱与菜谱。
Bấm nút > xem cách nấu & nguyên liệu thay thế|点击 > 查看做法与替换食材
Ngay khi chốt thực đơn, AI soạn sẵn nguyên liệu, các bước nấu và gợi ý thay thế gia vị/nguyên liệu linh hoạt trong nút > ở cột Thực đơn đã chốt — mở tức thì không cần chờ và luôn tuân thủ danh sách dị ứng bạn đã ghi.|确认食谱时 AI 会预先生成好每道菜的食材、步骤及灵活替换建议，点击已确认食谱中的 > 按钮即可秒开查看，并严格遵守您填写的过敏忌口。
5 · Translate, Notepad & Gợi ý học cùng Trancy|5 · 翻译、手写本与推荐 Trancy 插件
Translate 3 chế độ|三合一翻译工作室
Chuyển nhanh giữa Văn bản, Dịch file (PDF, truyện tranh/ảnh OCR, CBZ/ZIP, EPUB, DOCX, LaTeX, MD, HTML) và Học qua Video (phụ đề song ngữ, Shadowing, Chính tả, Điền từ, Quiz, quản lý Từ vựng và Phân tích câu AI).|快速切换文本翻译、文件翻译（PDF、漫画/图片 OCR、CBZ/ZIP、EPUB、DOCX、LaTeX、MD、HTML）与视频精学（双语字幕、跟读、听写、填空、测验、词汇表与 AI 长句解析）。
Đề xuất cài thêm Extension Trancy để học tốt hơn|推荐安装 Trancy 浏览器插件提升学习效率
Để tối ưu việc học ngoại ngữ hằng ngày khi xem YouTube, Netflix, Coursera hoặc đọc báo web, bạn nên cài thêm tiện ích trình duyệt Trancy — hỗ trợ phụ đề song ngữ thông minh, chế độ rạp phim/đọc chuyên sâu, tra từ AI theo ngữ cảnh và lưu flashcard ôn tập trực tiếp:|为了在日常浏览 YouTube、Netflix、Coursera 和外文网页时获得更佳语言学习体验，推荐配合安装 Trancy 浏览器扩展——支持智能双语字幕、影院/阅读专注模式、AI 语境查词与生词卡片复习：
Notepad|手写笔记（Notepad）
Bảng viết tay/vẽ tự do, hỗ trợ nhập PDF, nhập/xuất tệp .xynote và ảnh PNG gọn trong nút menu ≡ ở góc trên.|自由手写与绘图画板，右上角 ≡ 菜单集成导入 PDF、导入/导出 .xynote 及导出 PNG 图片功能。
6 · Note (Sprint Planner) & Ghi nhận|6 · 任务冲刺（Note）与日常记录
Note (6 chế độ xem)|Note（6 种视图）
Quản lý công việc theo Bảng Sprint, Bảng theo Sprint, Lịch hạn, Timeline, Phân tích và Tất cả việc, kèm Thùng rác khôi phục an toàn.|支持冲刺看板、冲刺表格、截止日期、时间线、数据分析与全部任务 6 种视图，并配备可恢复回收站。
Trang Ghi nhận|记录页（Log）
Ghi lượng nước, bữa ăn hoặc gửi ảnh/video buổi tập để AI kiểm chứng tự động trước 23:00 (UTC+7) (video xét 60 giây đầu).|记录饮水量、餐食，或在 23:00（UTC+7）前上传训练照片/视频由 AI 自动审核打卡（视频检测前 60 秒）。
7 · Đồng bộ Calendar & Nhắc lịch riêng trước 1 giờ|7 · 日历同步与提前 1 小时私信提醒
Nhập lịch thi / thời khóa biểu tự động|自动导入考试表与课程表
Vào Calendar → Đồng bộ lịch để nhập từ ảnh bảng lịch thi/thời khóa biểu (tự nhận định dạng giờ Việt và tự ước lượng giờ kết thúc nếu ảnh thiếu), link Google Calendar/iCal hoặc tệp .ics.|前往日历 → 同步日程，支持上传课程表/考试表截图（自动识别时间格式并智能补全缺失的结束时间）、Google 日历 / iCal 链接或 .ics 文件。
Bot gửi DM nhắc trước 1 giờ|提前 1 小时 Discord 私信提醒
Với mọi lịch có giờ cụ thể bạn đã đồng bộ hoặc đăng ký theo ngày trên Calendar, Bot sẽ tự động gửi tin nhắn riêng (Discord DM) nhắc bạn chuẩn bị trước giờ bắt đầu 1 tiếng.|对于您在日历中同步或按日登记的每一项具体时段日程，Bot 都会在开始前 1 小时自动发送 Discord 私信提醒您提前准备。
8 · Trợ lý AI (BYOK) & Giao diện cá nhân hóa|8 · 个人 AI 助手（BYOK）与外观定制
Trợ lý AI (BYOK)|个人 AI 助手（BYOK）
Bấm Cài đặt (hoặc nút Key ở góc dưới) để nhập API Key riêng (Gemini, OpenAI, Claude, Groq, OpenRouter, DeepSeek, xAI…), tải danh sách model và theo dõi token trong ngày.|点击设置（或右下角 Key 按钮）配置自有 API Key（支持 Gemini、OpenAI、Claude、Groq、OpenRouter、DeepSeek、xAI 等），拉取模型列表并追踪当日 Token 消耗。
Giao diện & 3 ngôn ngữ|界面风格与三语切换
Tùy chỉnh Sáng/Tối, 2 phong cách (Cổ điển & Sổ tay học thuật), 6 bảng màu, 8 font chữ (đồng bộ cả icon thanh bên) và 3 ngôn ngữ (Tiếng Việt · English · 简体中文).|支持浅色/深色主题、2 种界面风格（经典与学术手账）、6 套配色、8 种字体（侧边栏图标同步匹配）以及越南语 · English · 简体中文三语切换。
9 · Các lệnh Discord chính|9 · 常用 Discord 指令
Mở toàn bộ không gian web cá nhân|打开个人网页工作台
Mở nhanh từng trang web tương ứng|快速打开对应网页
Đánh dấu hoàn thành mục tiêu thủ công|手动标记完成每日目标
Phát nhạc trong phòng thoại|在语音频道播放音乐
Thanh nhạc|音乐栏
Linh vật|吉祥物
Liên kết cá nhân có hiệu lực mở trong 15 phút (phiên trình duyệt duy trì tối đa 12 giờ). Dùng /db trên Discord để lấy liên kết mới.|个人链接 15 分钟内有效（浏览器登录会话最长保持 12 小时），可在 Discord 中输入 /db 获取新链接。`.split('\n').map(row=>row.split('|')));
  function write(key,value){try{localStorage.setItem(key,value)}catch(_){}}
  const system=window.matchMedia?.('(prefers-color-scheme: dark)');
  const theme=(sKey=activeStyleKey())=>{
    const fallback=sKey==='notebook'?'light':read('theme',system?.matches?'dark':'light');
    return read('xyallia-theme-'+sKey,fallback)==='dark'?'dark':'light';
  };
  let language=read('xyallia-language','vi');
  if(!Object.hasOwn(langs,language))language='vi';
  function t(text,target=language){
    if(target==='vi')return text;
    if(target==='en'&&Object.hasOwn(english,text))return english[text];
    if(target==='zh-CN'&&Object.hasOwn(chinese,text))return chinese[text];
    return strings[text]?.[target==='en'?0:1]??text;
  }
  window.xyalliaTranslate=t;
  const originals=new Map(), attributes=new Map();
  const keyFor=value=>value.trim().replace(/\s+/g,' ');
  const translatable=value=>Object.hasOwn(strings,keyFor(value))||Object.hasOwn(english,keyFor(value))||Object.hasOwn(chinese,keyFor(value));
  window.xyalliaCount=(count,unit)=>{
    const key=language==='en'&&count!==1?unit+' (số nhiều)':unit;
    return new Intl.NumberFormat(language).format(count)+' '+t(key);
  };
  let capturedPage=false;
  function collect(el){
    for(const a of el.querySelectorAll?.('.nav a[href^="/battle-gym"],.nav a[href^="/pet"],.nav a[href^="/gacha"]')||[]){
      if(a.textContent.trim()==='Battle Gym'||a.textContent.trim()==='Pet')a.textContent='Gacha';
    }
    const walker=document.createTreeWalker(el,NodeFilter.SHOW_TEXT);
    while(walker.nextNode()){
      const n=walker.currentNode;
      if(translatable(n.nodeValue)&&!n.parentElement.closest('script,style,#noteContent'))originals.set(n,n.nodeValue);
    }
    for(const n of el.querySelectorAll('[placeholder],[aria-label],[title]')){
      const labels=['placeholder','aria-label','title'].map(key=>[key,n.getAttribute(key)]).filter(([,v])=>v&&translatable(v));
      if(labels.length)attributes.set(n,labels);
    }
  }
  function localize(){
    root.lang=language;
    for(const [n,v] of originals)if(n.isConnected)n.nodeValue=language==='vi'?v:v.replace(v.trim(),()=>t(keyFor(v)));
    for(const [n,labels] of attributes)if(n.isConnected)for(const [key,value] of labels)n.setAttribute(key,t(keyFor(value)));
  }
  // Capture authored text before page scripts render account data.
  window.xyalliaLocalizeTemplate=(template=document)=>{
    if(template===document)capturedPage=true;
    collect(template);
    localize();
  };
  function activeStyleKey(){
    const s=read('xyallia-style','classic');
    return Object.hasOwn(styleDefs,s)?s:'classic';
  }
  function activeStyleDef(){return styleDefs[activeStyleKey()]}
  function apply(){
    const sKey=activeStyleKey(),sDef=styleDefs[sKey];
    const savedFont=read('xyallia-font-'+sKey,sKey==='classic'?read('xyallia-font',sDef.defaultFont):sDef.defaultFont);
    const savedPalette=read('xyallia-palette-'+sKey,sKey==='classic'?read('xyallia-palette',sDef.defaultPalette):sDef.defaultPalette);
    const font=Object.hasOwn(sDef.fonts,savedFont)?savedFont:sDef.defaultFont;
    const palette=Object.hasOwn(sDef.palettes,savedPalette)?savedPalette:sDef.defaultPalette;
    root.dataset.style=sKey;
    root.dataset.theme=theme();
    root.dataset.font=font;
    root.dataset.palette=palette;
    ramp(palette,sKey).forEach((color,i)=>root.style.setProperty('--heat-'+(i+1),color));
    root.lang=language;
  }
  function ramp(key,sKey=activeStyleKey()){
    const sDef=styleDefs[sKey]||styleDefs.classic;
    if(root.dataset.theme==='dark')return (sDef.darkRamps[key]||darkRamps[key]||darkRamps.sunset);
    return ((sDef.palettes[key]||palettes[key]||palettes.sunset)).slice(1);
  }
  apply();
  if(document.body)window.xyalliaLocalizeTemplate();
  const el=(tag,text='')=>Object.assign(document.createElement(tag),{textContent:text});
  const choices=new WeakMap();
  const makeButton=(label,fn,cls)=>Object.assign(el('button',label),{type:'button',onclick:fn,className:cls});
  function vietnamToday(){
    const parts=new Intl.DateTimeFormat('en',{timeZone:'Asia/Ho_Chi_Minh',year:'numeric',month:'2-digit',day:'2-digit'}).formatToParts(new Date());
    return ['year','month','day'].map(key=>parts.find(p=>p.type===key).value).join('-');
  }
  const dateLabel=iso=>new Intl.DateTimeFormat(root.lang||'vi',{dateStyle:'medium',timeZone:'UTC'}).format(new Date(iso+'T00:00:00Z'));
  function shouldAutoEnhanceSelect(source){
    if(source.tagName!=='SELECT')return false;
    if(source.hasAttribute('data-choice'))return true;
    if(source.hasAttribute('data-native-select')||source.hidden)return false;
    if(source.closest('.gender-control, .gender-picker, .unit-picker'))return false;
    return true;
  }
  function enhanceChoices(scope=document){
    if(!HTMLElement.prototype.showPopover||!scope)return;
    const raw=scope.querySelectorAll?scope.querySelectorAll('[data-choice], select'):[];
    const sources=scope.matches?.('[data-choice], select')?[scope,...raw]:[...raw];
    const seen=new Set();
    for(const source of sources){
      if(seen.has(source))continue;
      seen.add(source);
      if(choices.has(source)){choices.get(source)();continue}
      if(!source.matches('select,input[type=date],input[type=file]'))continue;
      if(source.tagName==='SELECT'&&!shouldAutoEnhanceSelect(source))continue;
      if(source.tagName==='SELECT'&&!source.hasAttribute('data-choice'))source.setAttribute('data-choice','');
      const isDate=source.type==='date',isFile=source.type==='file';
      const caption=()=>source.getAttribute('aria-label')||[...(source.labels?.[0]?.childNodes||[])].filter(n=>n.nodeType===Node.TEXT_NODE).map(n=>n.textContent).join('').trim();
      const trigger=makeButton('',open,'xy-choice-trigger'),panel=el('div');
      const content=el('span'),arrow=el('span',isFile?'＋':'⌄');arrow.setAttribute('aria-hidden','true');
      trigger.append(content,arrow);panel.className='xy-choice-popover';panel.popover='auto';
      panel.setAttribute('role','dialog');
      if(!isFile)trigger.setAttribute('aria-haspopup','dialog');
      source.after(trigger,panel);source.hidden=true;
      function refresh(){
        const value=isDate?(source.value?dateLabel(source.value):t('Chọn ngày')):isFile?(source.files[0]?.name||t('Chưa chọn tệp')):source.selectedOptions[0]?.textContent||'—';
        content.textContent=value;trigger.disabled=source.disabled;trigger.title=value;
        trigger.hidden=source.hasAttribute('data-xy-hidden')||source.classList.contains('is-hidden');
        trigger.setAttribute('aria-label',[caption(),isFile?t('Chọn tệp'):'',value].filter(Boolean).join(': '));
      }
      choices.set(source,refresh);source.addEventListener('change',refresh);
      panel.addEventListener('toggle',()=>trigger.setAttribute('aria-expanded',String(panel.matches(':popover-open'))));
      function popupKeys(e){
        if(!panel.matches(':popover-open'))return;
        if(e.key==='Escape'){e.preventDefault();e.stopPropagation();panel.hidePopover();trigger.focus({preventScroll:true});return}
        if(!isDate&&['ArrowDown','ArrowUp'].includes(e.key)){e.preventDefault();
          const buttons=[...panel.querySelectorAll('button:not(:disabled)')], i=buttons.indexOf(document.activeElement), down=e.key==='ArrowDown';
          const next=i<0?(down?0:buttons.length-1):(i+(down?1:-1)+buttons.length)%buttons.length;
          buttons[next]?.focus();
        }
      }
      panel.addEventListener('keydown',popupKeys);
      trigger.addEventListener('keydown',popupKeys);
      function choose(value){
        panel.hidePopover();source.value=value;refresh();
        source.dispatchEvent(new Event('input',{bubbles:true}));source.dispatchEvent(new Event('change',{bubbles:true}));
        if(trigger.isConnected)trigger.focus({preventScroll:true});
      }
      function renderOptions(){
        panel.replaceChildren(el('strong',caption()));
        for(const opt of source.options){
          const b=makeButton('',()=>choose(opt.value),'xy-choice-option');
          b.disabled=opt.disabled||!!opt.parentElement?.disabled;
          b.setAttribute('aria-pressed',String(opt.selected));b.append(el('span',opt.textContent),el('span',opt.selected?'✓':''));
          panel.append(b);
        }
      }
      let year,month;
      function renderDate(focusDay=false){
        const language=root.lang||'vi', current=vietnamToday();
        const start=new Date(Date.UTC(year,month-1,1)), offset=(start.getUTCDay()+6)%7;
        const count=new Date(Date.UTC(year,month,0)).getUTCDate();
        const prefix=String(year).padStart(4,'0')+'-'+String(month).padStart(2,'0')+'-';
        const monthTitle=new Intl.DateTimeFormat(language,{year:'numeric',month:'long',timeZone:'UTC'}).format(start);
        const top=el('div'),grid=el('div'),foot=el('div');
        top.className='xy-choice-cal-head';grid.className='xy-choice-cal-grid';foot.className='xy-choice-cal-foot';
        function move(n){const d=new Date(Date.UTC(year,month-1+n,1));year=d.getUTCFullYear();month=d.getUTCMonth()+1;renderDate(true)}
        const prev=makeButton('‹',()=>move(-1),'xy-cal-arrow'),next=makeButton('›',()=>move(1),'xy-cal-arrow');
        prev.setAttribute('aria-label',t('Tháng trước'));next.setAttribute('aria-label',t('Tháng sau'));
        prev.disabled=year===1000&&month===1;next.disabled=year===9999&&month===12;
        top.append(prev,el('strong',monthTitle),next);
        const weekday=new Intl.DateTimeFormat(language,{weekday:'short',timeZone:'UTC'});
        for(let i=0;i<7;i++)grid.append(el('small',weekday.format(new Date(Date.UTC(2024,0,1+i)))));
        for(let i=0;i<offset;i++)grid.append(el('span'));
        for(let day=1;day<=count;day++){
          const iso=prefix+String(day).padStart(2,'0'), b=makeButton(String(day),()=>choose(iso),'xy-cal-day');
          b.setAttribute('aria-label',dateLabel(iso));b.setAttribute('aria-pressed',String(iso===source.value));
          if(iso===current)b.setAttribute('aria-current','date');
          grid.append(b);
        }
        foot.append(makeButton(t('Bỏ ngày'),()=>choose(''),'xy-choice-option'),makeButton(t('Hôm nay'),()=>choose(current),'xy-choice-option'));
        panel.replaceChildren(top,grid,foot);
        if(focusDay)(grid.querySelector('[aria-pressed=true]')||grid.querySelector('button'))?.focus({preventScroll:true});
      }
      function open(event){
        if(isFile){source.click();return}
        if(panel.matches(':popover-open')){panel.hidePopover();return}
        refresh();
        panel.setAttribute('aria-label',isDate?t('Chọn ngày'):caption());
        if(isDate){[year,month]=(source.value||vietnamToday()).split('-').map(Number);renderDate()}else renderOptions();
        const a=trigger.getBoundingClientRect(),w=Math.min(innerWidth-16,Math.max(a.width,isDate?280:155));
        panel.style.width=w+'px';panel.showPopover();
        const ph=panel.offsetHeight;
        const topPos=(a.bottom+4+ph>innerHeight-8&&a.top-4-ph>=8)?(a.top-ph-4):Math.max(8,Math.min(a.bottom+4,innerHeight-ph-8));
        panel.style.left=Math.max(8,Math.min(a.left,innerWidth-w-8))+'px';
        panel.style.top=topPos+'px';
        if(isDate||event.detail===0){
          (panel.querySelector('[aria-pressed=true]:not(:disabled)')||panel.querySelector('button:not(:disabled)'))?.focus({preventScroll:true});
        }
      }
      refresh();
    }
  }
  let choiceObserver=null;
  function observeChoices(){
    if(choiceObserver||!document.body||typeof MutationObserver==='undefined')return;
    const pending=new Set();
    let queued=false;
    const flush=()=>{
      queued=false;
      for(const node of pending){
        if(node.isConnected)enhanceChoices(node);
      }
      pending.clear();
    };
    const schedule=node=>{
      if(!node)return;
      pending.add(node);
      if(!queued){queued=true;queueMicrotask(flush)}
    };
    choiceObserver=new MutationObserver(mutations=>{
      for(const m of mutations){
        if(m.type==='childList'){
          const sel=m.target?.closest?.('select');
          if(sel&&choices.has(sel)){schedule(sel);continue}
          for(const n of m.addedNodes){
            if(n.nodeType!==Node.ELEMENT_NODE)continue;
            if(n.classList?.contains('xy-choice-trigger')||n.classList?.contains('xy-choice-popover'))continue;
            if(n.matches?.('[data-choice], select')||n.querySelector?.('[data-choice], select'))schedule(n);
          }
        }else if(m.type==='attributes'){
          const elTarget=m.target;
          if(elTarget?.tagName==='SELECT'&&choices.has(elTarget))schedule(elTarget);
          else if(elTarget?.tagName==='OPTION'){
            const sel=elTarget.closest('select');
            if(sel&&choices.has(sel))schedule(sel);
          }
        }
      }
    });
    choiceObserver.observe(document.body,{
      childList:true,
      subtree:true,
      attributes:true,
      attributeFilter:['disabled','selected','hidden','class','data-xy-hidden']
    });
  }
  window.xyalliaEnhanceChoices=enhanceChoices;
  window.addEventListener('xyallia-languagechanged',()=>enhanceChoices());

  // =========================================================
  // UNIFIED DARK HSV COLOR PICKER (Matches Reference Image 1)
  // =========================================================
  const colorInputs=new WeakMap();
  let sharedColorPopover=null;
  function normalizeHex(raw,fallback='#3d5a80'){
    const s=String(raw||'').trim();
    if(/^#[0-9a-f]{6}$/i.test(s))return s.toLowerCase();
    if(/^#[0-9a-f]{3}$/i.test(s))return '#'+s[1]+s[1]+s[2]+s[2]+s[3]+s[3];
    if(/^[0-9a-f]{6}$/i.test(s))return '#'+s.toLowerCase();
    return fallback;
  }
  function hexToHsv(hex){
    const h=normalizeHex(hex);
    const r=parseInt(h.slice(1,3),16)/255,g=parseInt(h.slice(3,5),16)/255,b=parseInt(h.slice(5,7),16)/255;
    const max=Math.max(r,g,b),min=Math.min(r,g,b),d=max-min;
    let hue=0;
    if(d){
      if(max===r)hue=((g-b)/d)%6;
      else if(max===g)hue=(b-r)/d+2;
      else hue=(r-g)/d+4;
      hue=Math.round(hue*60);if(hue<0)hue+=360;
    }
    return {h:hue,s:max?d/max:0,v:max};
  }
  function hsvToHex(h,s,v){
    const c=v*s,x=c*(1-Math.abs(((h/60)%2)-1)),m=v-c;
    let r=0,g=0,b=0;
    if(h<60){r=c;g=x}else if(h<120){r=x;g=c}else if(h<180){g=c;b=x}
    else if(h<240){g=x;b=c}else if(h<300){r=x;b=c}else{r=c;b=x}
    const to2=n=>Math.round(Math.max(0,Math.min(255,(n+m)*255))).toString(16).padStart(2,'0');
    return '#'+to2(r)+to2(g)+to2(b);
  }
  function ensureColorPopover(){
    if(sharedColorPopover&&sharedColorPopover.isConnected)return sharedColorPopover;
    const pop=el('div');pop.className='xy-color-popover';
    if(HTMLElement.prototype.showPopover)pop.popover='auto';
    pop.setAttribute('role','dialog');pop.setAttribute('aria-label',t('Bảng màu'));
    const sv=el('div');sv.className='xy-color-sv';
    const svKnob=el('span');svKnob.className='xy-color-sv-knob';sv.append(svKnob);
    const hue=el('div');hue.className='xy-color-hue';
    const hueKnob=el('span');hueKnob.className='xy-color-hue-knob';hue.append(hueKnob);
    const hexInput=el('input');hexInput.type='text';hexInput.className='xy-color-hex';hexInput.maxLength=7;hexInput.spellcheck=false;hexInput.setAttribute('aria-label','Hex color');
    pop.append(sv,hue,hexInput);
    document.body.append(pop);
    let state={h:214,s:0.52,v:0.5},cb=null,activeDrag='';
    function paint(syncInput=true){
      const pure=hsvToHex(state.h,1,1),hex=hsvToHex(state.h,state.s,state.v);
      sv.style.backgroundColor=pure;
      svKnob.style.left=(state.s*100)+'%';svKnob.style.top=((1-state.v)*100)+'%';
      hueKnob.style.left=(state.h/360*100)+'%';hueKnob.style.background=pure;
      if(syncInput)hexInput.value=hex;
      return hex;
    }
    function emit(syncInput=true){const hex=paint(syncInput);if(typeof cb==='function')cb(hex)}
    function updateSv(e){
      const r=sv.getBoundingClientRect();
      state.s=Math.max(0,Math.min(1,(e.clientX-r.left)/Math.max(1,r.width)));
      state.v=Math.max(0,Math.min(1,1-(e.clientY-r.top)/Math.max(1,r.height)));
      emit(true);
    }
    function updateHue(e){
      const r=hue.getBoundingClientRect();
      const ratio=Math.max(0,Math.min(1,(e.clientX-r.left)/Math.max(1,r.width)));
      state.h=Math.round(ratio*359);
      emit(true);
    }
    sv.addEventListener('pointerdown',e=>{e.preventDefault();e.stopPropagation();activeDrag='sv';try{sv.setPointerCapture(e.pointerId)}catch(_){}updateSv(e)});
    sv.addEventListener('pointermove',e=>{if(activeDrag==='sv')updateSv(e)});
    hue.addEventListener('pointerdown',e=>{e.preventDefault();e.stopPropagation();activeDrag='hue';try{hue.setPointerCapture(e.pointerId)}catch(_){}updateHue(e)});
    hue.addEventListener('pointermove',e=>{if(activeDrag==='hue')updateHue(e)});
    window.addEventListener('pointermove',e=>{if(activeDrag==='sv')updateSv(e);else if(activeDrag==='hue')updateHue(e)});
    const stopDrag=()=>{activeDrag=''};
    sv.addEventListener('pointerup',stopDrag);sv.addEventListener('pointercancel',stopDrag);
    hue.addEventListener('pointerup',stopDrag);hue.addEventListener('pointercancel',stopDrag);
    window.addEventListener('pointerup',stopDrag);window.addEventListener('pointercancel',stopDrag);
    pop.addEventListener('pointerdown',e=>{e.stopPropagation()});
    pop.addEventListener('click',e=>{e.stopPropagation()});
    hexInput.addEventListener('input',()=>{
      const raw=hexInput.value.trim();
      if(/^#?[0-9a-f]{6}$/i.test(raw)){
        state=hexToHsv(raw);emit(false);
      }
    });
    hexInput.addEventListener('change',()=>{
      state=hexToHsv(hexInput.value);emit(true);
    });
    pop._open=(anchor,initialHex,onChange)=>{
      cb=onChange;state=hexToHsv(initialHex);paint(true);
      const host=anchor.closest('dialog[open]')||document.body;
      if(pop.parentElement!==host){
        if(HTMLElement.prototype.hidePopover&&pop.matches(':popover-open')){
          try{pop.hidePopover()}catch(_){}
        }
        host.append(pop);
      }
      if(HTMLElement.prototype.showPopover){
        if(!pop.matches(':popover-open'))pop.showPopover();
      }else{
        pop.style.display='grid';
      }
      const r=anchor.getBoundingClientRect(),pw=pop.offsetWidth||236,ph=pop.offsetHeight||244;
      let left=Math.max(8,Math.min(r.left,innerWidth-pw-8));
      let top=r.bottom+6;
      if(top+ph>innerHeight-8)top=Math.max(8,r.top-ph-6);
      pop.style.left=left+'px';pop.style.top=top+'px';
    };
    sharedColorPopover=pop;
    return pop;
  }
  window.xyalliaOpenColorPicker=function(anchor,initialHex,onChange){
    if(!anchor)return;
    ensureColorPopover()._open(anchor,initialHex,onChange);
  };
  function enhanceColors(scope=document){
    const inputs=[...(scope.matches?.('input[type="color"]')?[scope]:[]),...scope.querySelectorAll('input[type="color"]')];
    for(const inp of inputs){
      if(colorInputs.has(inp)){colorInputs.get(inp)();continue}
      inp.setAttribute('data-xy-color-enhanced','1');
      inp.tabIndex=-1;
      const btn=el('button');btn.type='button';btn.className='xy-color-trigger';
      btn.setAttribute('aria-label',inp.getAttribute('aria-label')||t('Chọn màu'));
      btn.setAttribute('aria-haspopup','dialog');
      const fill=el('span');fill.className='xy-color-trigger-fill';btn.append(fill);
      inp.after(btn);
      function refresh(){
        const hex=normalizeHex(inp.value,'#bad8ef');
        fill.style.background=hex;btn.title=hex;
      }
      colorInputs.set(inp,refresh);
      inp.addEventListener('input',refresh);
      inp.addEventListener('change',refresh);
      btn.onclick=e=>{
        e.preventDefault();e.stopPropagation();
        window.xyalliaOpenColorPicker(btn,inp.value,hex=>{
          inp.value=hex;refresh();
          inp.dispatchEvent(new Event('input',{bubbles:true}));
          inp.dispatchEvent(new Event('change',{bubbles:true}));
        });
      };
      refresh();
    }
  }
  window.xyalliaEnhanceColors=enhanceColors;
  function mountGlobalTranslate(){
    if(location.pathname==='/translate')return;
    if(!document.querySelector('link[href^="/translate-global.css"]')){
      document.head.append(Object.assign(document.createElement('link'),{rel:'stylesheet',href:'/translate-global.css?v=3'}));
    }
    if(!document.querySelector('script[src^="/translate-global.js"]')){
      document.head.append(Object.assign(document.createElement('script'),{src:'/translate-global.js?v=3',defer:true}));
    }
  }
  function mountUserBadge(fallbackContainer){
    if(document.querySelector('.xy-user-badge'))return;
    if(!root.classList.contains('xy-embed')&&document.querySelector('.nav'))return;
    let userMeta=document.querySelector('meta[name="xyallia-user"]');
    if(!userMeta){
      try{
        if(window.parent&&window.parent!==window){
          userMeta=window.parent.document.querySelector('meta[name="xyallia-user"]');
        }
      }catch(_){}
    }
    if(!userMeta)return;
    try{
      const u=JSON.parse(userMeta.getAttribute('content')||'{}');
      const uname=String(u.username||u.displayName||'').trim();
      if(!uname)return;
      const slot=document.querySelector('[data-xy-user-slot]');
      const head=document.querySelector('.head');
      if(!slot&&!head&&(!fallbackContainer||document.body.classList.contains('xy-notepad-page')))return;
      const badge=el('div');badge.className='xy-user-badge';badge.title='Discord: '+uname;
      const wrap=el('span');wrap.className='xy-user-avatar-wrap';
      if(u.avatarUrl){
        const img=el('img');img.className='xy-user-avatar';img.src=u.avatarUrl;img.alt=uname;
        img.onerror=()=>{img.replaceWith(Object.assign(el('span',uname.slice(0,1)),{className:'xy-user-avatar-fallback'}))};
        wrap.append(img);
      }else{
        wrap.append(Object.assign(el('span',uname.slice(0,1)),{className:'xy-user-avatar-fallback'}));
      }
      const dot=el('span');dot.className='xy-user-dot';dot.setAttribute('aria-hidden','true');
      wrap.append(dot);
      const nameEl=el('span',uname);nameEl.className='xy-user-name';
      badge.append(wrap,nameEl);
      if(slot){
        slot.replaceChildren(badge);
      }else if(head){
        const studyTag=head.querySelector('#studyModeTag');
        if(studyTag)studyTag.hidden=true;
        const existingRight=Array.from(head.children).slice(1).filter(n=>!n.hidden);
        if(existingRight.length){
          const rightWrap=el('div');rightWrap.className='xy-head-right';
          for(const node of existingRight)rightWrap.append(node);
          rightWrap.append(badge);
          head.append(rightWrap);
        }else{
          head.append(badge);
        }
      }else if(fallbackContainer){
        fallbackContainer.append(badge);
      }
    }catch(_){}
  }
  function setup(){
    const isEmbed=new URLSearchParams(location.search).get('embed')==='1';
    if(isEmbed){
      root.classList.add('xy-embed');
      if(!capturedPage)window.xyalliaLocalizeTemplate();
      enhanceChoices();
      observeChoices();
      enhanceColors();
      mountGlobalTranslate();
      mountUserBadge(null);
      const refreshEmbedTheme=()=>{
        language=read('xyallia-language','vi');
        if(!Object.hasOwn(langs,language))language='vi';
        apply();
      };
      window.addEventListener('storage',refreshEmbedTheme);
      window.addEventListener('message',e=>{
        if(e.origin===location.origin&&e.data&&e.data.type==='xyallia-theme-sync')refreshEmbedTheme();
      });
      return;
    }
    const nav=document.querySelector('.nav');if(!nav)return;
    mountGlobalTranslate();
    const inShell=(()=>{try{return window.self!==window.top&&Boolean(window.parent&&window.parent.__xyalliaShell)}catch(_){return false}})();
    if(!document.querySelector('link[href^="/ai-widget.css"]')){
      document.head.append(Object.assign(document.createElement('link'),{rel:'stylesheet',href:'/ai-widget.css?v=9'}));
    }
    if(!inShell){
      if(!document.querySelector('link[href^="/study-player.css"]')){
        document.head.append(Object.assign(document.createElement('link'),{rel:'stylesheet',href:'/study-player.css?v=19'}));
      }
      if(!document.querySelector('script[src^="/study-player.js"]')){
        document.head.append(Object.assign(document.createElement('script'),{src:'/study-player.js?v=28',defer:true}));
      }
      if(!document.querySelector('script[src^="/ai-widget.js"]')){
        document.head.append(Object.assign(document.createElement('script'),{src:'/ai-widget.js?v=11',defer:true}));
      }
      if(!document.querySelector('link[href^="/notif-widget.css"]')){
        document.head.append(Object.assign(document.createElement('link'),{rel:'stylesheet',href:'/notif-widget.css?v=3'}));
      }
      if(!document.querySelector('script[src^="/notif-widget.js"]')){
        document.head.append(Object.assign(document.createElement('script'),{src:'/notif-widget.js?v=3',defer:true}));
      }
    }
    const SHELL_PATHS=new Set(['/dashboard','/streak','/calendar','/record','/meal','/note','/battle-gym','/pet','/gacha','/study','/notepad','/translate','/guide']);
    function isShellTarget(href){
      try{
        const u=new URL(href,location.href);
        if(u.origin!==location.origin)return false;
        if(u.searchParams.get('embed')==='1')return false;
        return SHELL_PATHS.has(u.pathname);
      }catch(_){return false}
    }
    if(!inShell){
      window.__xyalliaSyncAppearance=()=>{
        language=read('xyallia-language','vi');
        if(!Object.hasOwn(langs,language))language='vi';
        apply();localize();
        window.dispatchEvent(new Event('themechanged'));
        window.dispatchEvent(new Event('xyallia-languagechanged'));
        for(const f of document.querySelectorAll('iframe')){
          try{f.contentWindow&&f.contentWindow.postMessage({type:'xyallia-theme-sync'},location.origin)}catch(_){}
        }
      };
      window.__xyalliaNavigate=(targetUrl,skipPush)=>{
        const resolved=new URL(targetUrl,location.href).href;
        let frame=document.getElementById('xyAppFrame');
        if(!frame){
          window.__xyalliaShell=true;
          window.dispatchEvent(new Event('xyallia-shell-suspend'));
          for(const child of Array.from(document.body.children)){
            if(!child.matches||!child.matches('.xy-study-player,.xy-mascot-wrap,.xy-ai-fab,.xy-ai-panel,.xy-notif-fab,.xy-notif-panel'))child.remove();
          }
          document.documentElement.style.height='100%';
          document.documentElement.style.overflow='hidden';
          document.body.style.margin='0';
          document.body.style.padding='0';
          document.body.style.height='100%';
          document.body.style.overflow='hidden';
          frame=document.createElement('iframe');
          frame.id='xyAppFrame';
          frame.title='Owl Workspace';
          frame.setAttribute('allow','camera; microphone; fullscreen; clipboard-read; clipboard-write; autoplay');
          frame.setAttribute('allowfullscreen','');
          Object.assign(frame.style,{position:'fixed',inset:'0',width:'100%',height:'100%',border:'0',zIndex:'1',background:'var(--paper)'});
          frame.addEventListener('load',()=>{
            try{
              if(frame.contentDocument&&frame.contentDocument.title)document.title=frame.contentDocument.title;
              if(frame.contentWindow&&frame.contentWindow.location.pathname==='/logout'){
                location.href=frame.contentWindow.location.href;
              }
            }catch(_){}
          });
          document.body.prepend(frame);
          window.addEventListener('popstate',()=>{
            if(isShellTarget(location.href))window.__xyalliaNavigate(location.href,true);
          });
        }
        frame.src=resolved;
        if(!skipPush){
          try{history.pushState({xyShellUrl:resolved},'',resolved)}catch(_){}
        }
      };
    } else {
      window.addEventListener('themechanged',()=>{
        try{window.parent.__xyalliaSyncAppearance&&window.parent.__xyalliaSyncAppearance()}catch(_){}
        for(const f of document.querySelectorAll('iframe.xy-notepad-frame')){
          try{f.contentWindow&&f.contentWindow.postMessage({type:'xyallia-theme-sync'},location.origin)}catch(_){}
        }
      });
      window.addEventListener('xyallia-languagechanged',()=>{try{window.parent.__xyalliaSyncAppearance&&window.parent.__xyalliaSyncAppearance()}catch(_){}});
    }
    document.addEventListener('click',e=>{
      if(e.defaultPrevented||e.button!==0||e.metaKey||e.ctrlKey||e.shiftKey||e.altKey)return;
      const a=e.target&&e.target.closest?e.target.closest('a[href]'):null;
      if(!a||a.target==='_blank'||a.hasAttribute('download'))return;
      if(inShell&&a.getAttribute('href')==='/logout'){
        e.preventDefault();
        window.top.location.href=a.href;
        return;
      }
      if(!isShellTarget(a.href))return;
      e.preventDefault();
      if(inShell){
        try{window.parent.__xyalliaNavigate(a.href)}catch(_){location.href=a.href}
      }else{
        window.__xyalliaNavigate(a.href);
      }
    });
    if(!capturedPage)window.xyalliaLocalizeTemplate();
    enhanceChoices();
    observeChoices();
    enhanceColors();

    // Inject hidden SVG sketch-ink filters for Notebook handwritten/editorial icon sync
    if(!document.getElementById('xyIconSvgDefs')){
      const defsWrap=document.createElement('div');
      defsWrap.id='xyIconSvgDefs';
      defsWrap.setAttribute('aria-hidden','true');
      defsWrap.style.cssText='position:absolute;width:0;height:0;overflow:hidden;pointer-events:none';
      defsWrap.innerHTML='<svg xmlns="http://www.w3.org/2000/svg" width="0" height="0">'
        +'<defs>'
        +'<filter id="xySketchInk" x="-12%" y="-12%" width="124%" height="124%">'
        +'<feTurbulence type="fractalNoise" baseFrequency="0.065" numOctaves="2" seed="3" result="noise"/>'
        +'<feDisplacementMap in="SourceGraphic" in2="noise" scale="0.95" xChannelSelector="R" yChannelSelector="G"/>'
        +'</filter>'
        +'<filter id="xySketchInkHand" x="-14%" y="-14%" width="128%" height="128%">'
        +'<feTurbulence type="fractalNoise" baseFrequency="0.075" numOctaves="2" seed="7" result="noise"/>'
        +'<feDisplacementMap in="SourceGraphic" in2="noise" scale="1.25" xChannelSelector="R" yChannelSelector="G"/>'
        +'</filter>'
        +'</defs></svg>';
      document.body.append(defsWrap);
    }

    // Inject crisp 18px line SVG icons into every sidebar navigation item
    const NAV_ICONS={
      '/dashboard':'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><rect x="3.5" y="3.5" width="7" height="7" rx="1.6"/><rect x="13.5" y="3.5" width="7" height="5.2" rx="1.6"/><rect x="13.5" y="11.8" width="7" height="8.7" rx="1.6"/><rect x="3.5" y="13.5" width="7" height="7" rx="1.6"/></svg>',
      '/streak':'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><path d="M12.3 2.5c.4 3 3.7 5.2 3.7 9.5a4.5 4.5 0 0 1-9 0c0-1.6.6-3.1 1.6-4.3.2 1.3 1 2.2 2 2.4-.3-2.5.4-5.2 1.7-7.6z"/></svg>',
      '/calendar':'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><rect x="3.5" y="4.5" width="17" height="16" rx="2.5"/><line x1="8" y1="2.5" x2="8" y2="6.5"/><line x1="16" y1="2.5" x2="16" y2="6.5"/><line x1="3.5" y1="9.8" x2="20.5" y2="9.8"/><path d="M12.2 12.6v5m-1.6-3.6l1.6-1.4"/></svg>',
      '/record':'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="8.5" r="5.2"/><path d="M8.6 13.2L7 21l5-2.6L17 21l-1.6-7.8"/></svg>',
      '/meal':'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><path d="M6 3v6.5a2.5 2.5 0 0 0 5 0V3M8.5 3v18"/><path d="M16 3v18M16 3c2.1 0 3.5 1.8 3.5 4.8V12H16"/></svg>',
      '/note':'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><path d="M5 4h14a1 1 0 0 1 1 1v9l-5 6H5a1 1 0 0 1-1-1V5a1 1 0 0 1 1-1z"/><path d="M14 20v-5.5a.5.5 0 0 1 .5-.5H20"/></svg>',
      '/pet':'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><path d="M21 8l-9-5-9 5v8l9 5 9-5V8z"/><path d="M3.3 7.2L12 12l8.7-4.8"/><path d="M12 12v10"/></svg>',
      '/battle-gym':'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><path d="M21 8l-9-5-9 5v8l9 5 9-5V8z"/><path d="M3.3 7.2L12 12l8.7-4.8"/><path d="M12 12v10"/></svg>',
      '/gacha':'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><path d="M21 8l-9-5-9 5v8l9 5 9-5V8z"/><path d="M3.3 7.2L12 12l8.7-4.8"/><path d="M12 12v10"/></svg>',
      '/study':'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><path d="M2.5 6A2.5 2.5 0 0 1 5 3.5h7v16H5a2.5 2.5 0 0 0-2.5 2V6z"/><path d="M21.5 6A2.5 2.5 0 0 0 19 3.5h-7v16h7a2.5 2.5 0 0 1 2.5 2V6z"/></svg>',
      '/notepad':'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><rect x="5" y="3.5" width="15" height="17" rx="2"/><line x1="9" y1="3.5" x2="9" y2="20.5"/><line x1="3" y1="8" x2="5" y2="8"/><line x1="3" y1="12" x2="5" y2="12"/><line x1="3" y1="16" x2="5" y2="16"/><line x1="12.5" y1="9" x2="16.5" y2="9"/><line x1="12.5" y1="13" x2="16.5" y2="13"/></svg>',
      '/translate':'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><path d="M5 8l6 6"/><path d="M4 14l6-6 2-3"/><path d="M2 5h12"/><path d="M7 2h1"/><path d="M22 22l-5-10-5 10"/><path d="M14 18h6"/></svg>',
      '/guide':'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="9"/><path d="M9.5 9.4a2.5 2.5 0 0 1 4.8.8c0 1.6-2.3 2-2.3 3.4"/><circle cx="12" cy="17.2" r="0.8" fill="currentColor" stroke="none"/></svg>'
    };
    const enhanceNavIcons=()=>{
      for(const a of nav.querySelectorAll('a[href]')){
        let path='';
        try{path=new URL(a.getAttribute('href'),location.origin).pathname.replace(/\/+$/,'')||'/';}catch(_){}
        if(!a.querySelector('.xy-nav-text')){
          const textNodes=[];
          for(const n of a.childNodes){
            if(n.nodeType===3&&n.textContent.trim())textNodes.push(n);
          }
          if(textNodes.length){
            const txt=textNodes.map(n=>n.textContent).join('').replace(/\s+/g,' ').trim();
            textNodes.forEach(n=>n.remove());
            const span=document.createElement('span');
            span.className='xy-nav-text';
            span.textContent=txt;
            a.append(span);
            if(txt&&!a.title)a.title=txt;
          }
        }
        if(a.querySelector('.xy-nav-ico'))continue;
        const svg=NAV_ICONS[path];
        if(!svg)continue;
        const ico=document.createElement('span');
        ico.className='xy-nav-ico';
        ico.setAttribute('aria-hidden','true');
        ico.innerHTML=svg;
        a.prepend(ico);
      }
    };
    enhanceNavIcons();

    if(!nav.querySelector('.xy-sb-scroll')){
      const guideLink=nav.querySelector('a[href="/guide"], a[href^="/guide?"]');
      if(guideLink)guideLink.remove();

      const prof=el('div');prof.className='xy-sb-profile';
      let userObj={};
      try{
        let um=document.querySelector('meta[name="xyallia-user"]');
        if(!um&&window.parent&&window.parent!==window){
          um=window.parent.document.querySelector('meta[name="xyallia-user"]');
        }
        if(um)userObj=JSON.parse(um.getAttribute('content')||'{}')||{};
      }catch(_){}
      const profNameText=String(userObj.displayName||userObj.username||'Owl').trim()||'Owl';
      const profSubText=userObj.username?('@'+String(userObj.username).trim()):'Workspace';
      const avWrap=el('span');avWrap.className='xy-user-avatar-wrap';
      if(userObj.avatarUrl){
        const img=el('img');img.className='xy-user-avatar';img.src=userObj.avatarUrl;img.alt=profNameText;
        img.onerror=()=>{img.replaceWith(Object.assign(el('span',profNameText.slice(0,1).toUpperCase()),{className:'xy-user-avatar-fallback'}))};
        avWrap.append(img);
      }else{
        avWrap.append(Object.assign(el('span',profNameText.slice(0,1).toUpperCase()),{className:'xy-user-avatar-fallback'}));
      }
      const avDot=el('span');avDot.className='xy-user-dot';avDot.setAttribute('aria-hidden','true');
      avWrap.append(avDot);
      const profMeta=el('div');profMeta.className='xy-sb-prof-meta';
      const profBrand=el('span',profSubText);profBrand.className='xy-sb-prof-brand';
      const profName=el('span',profNameText);profName.className='xy-sb-prof-name';
      profMeta.append(profBrand,profName);
      prof.append(avWrap,profMeta);
      prof.title=profNameText;
      nav.prepend(prof);

      const scrollArea=el('div');scrollArea.className='xy-sb-scroll';
      const secLabel=el('div','MAIN');secLabel.className='xy-sb-sec-label';
      scrollArea.append(secLabel);

      const GROUPS=[
        {id:'dashboard',label:'Dashboard',icon:NAV_ICONS['/dashboard'],paths:['/dashboard','/streak','/calendar']},
        {id:'log',label:'Log',icon:NAV_ICONS['/record'],paths:['/record','/meal']},
        {id:'study',label:'Study',icon:NAV_ICONS['/study'],paths:['/study','/note','/notepad','/translate']}
      ];
      const GROUPS_KEY='xyallia-sb-groups';
      let savedGroups={};
      try{savedGroups=JSON.parse(sessionStorage.getItem(GROUPS_KEY)||'{}')||{}}catch(_){}
      const saveGroups=()=>{try{sessionStorage.setItem(GROUPS_KEY,JSON.stringify(savedGroups))}catch(_){}};

      const navLinks=Array.from(nav.querySelectorAll('a[href]'));
      const byPath=new Map();
      const usedLinks=new Set();
      for(const a of navLinks){
        let p='';
        try{p=new URL(a.getAttribute('href'),location.origin).pathname.replace(/\/+$/,'')||'/';}catch(_){}
        if(p&&!byPath.has(p))byPath.set(p,a);
      }

      const CHEV_SVG='<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.1" stroke-linecap="round" stroke-linejoin="round" width="14" height="14" aria-hidden="true"><polyline points="6 9 12 15 18 9"/></svg>';

      const flyout=el('div');flyout.className='xy-sb-flyout';flyout.hidden=true;
      const flyTitle=el('div');flyTitle.className='xy-sb-flyout-title';
      const flyList=el('div');flyList.className='xy-sb-flyout-list';
      flyout.append(flyTitle,flyList);
      document.body.append(flyout);

      let flyTimer=null,activeFlyGroupId='';
      const hideFlyout=()=>{clearTimeout(flyTimer);flyout.hidden=true;activeFlyGroupId='';};
      const showFlyout=(grp,btn,links)=>{
        if(window.innerWidth<961||!root.classList.contains('xy-sb-collapsed'))return;
        clearTimeout(flyTimer);
        activeFlyGroupId=grp.id;
        flyTitle.textContent=grp.label;
        flyList.replaceChildren();
        for(const orig of links){
          const clone=orig.cloneNode(true);
          clone.addEventListener('click',()=>hideFlyout());
          flyList.append(clone);
        }
        flyout.hidden=false;
        const r=btn.getBoundingClientRect();
        flyout.style.left=Math.round(r.right+12)+'px';
        const fh=flyout.offsetHeight||160;
        const maxTop=Math.max(12,window.innerHeight-fh-12);
        flyout.style.top=Math.max(12,Math.min(Math.round(r.top),maxTop))+'px';
      };
      const scheduleHideFlyout=()=>{clearTimeout(flyTimer);flyTimer=setTimeout(hideFlyout,180);};
      flyout.addEventListener('mouseenter',()=>clearTimeout(flyTimer));
      flyout.addEventListener('mouseleave',scheduleHideFlyout);

      for(const grp of GROUPS){
        const links=[];
        for(const p of grp.paths){
          const a=byPath.get(p);
          if(a){links.push(a);usedLinks.add(a);}
        }
        if(!links.length)continue;
        const hasActive=links.some(a=>a.classList.contains('active'));
        const isOpen=hasActive||(savedGroups[grp.id]!==undefined?Boolean(savedGroups[grp.id]):grp.id==='dashboard');

        const wrap=el('div');
        wrap.className='xy-sb-group'+(hasActive?' has-active':'')+(isOpen?' is-open':'');
        const btn=el('button');btn.type='button';btn.className='xy-sb-group-btn';btn.title=grp.label;
        btn.setAttribute('aria-expanded',isOpen?'true':'false');
        const ico=el('span');ico.className='xy-nav-ico';ico.setAttribute('aria-hidden','true');ico.innerHTML=grp.icon||'';
        const lbl=el('span',grp.label);lbl.className='xy-sb-group-label';
        const chev=el('span');chev.className='xy-sb-chevron';chev.innerHTML=CHEV_SVG;
        btn.append(ico,lbl,chev);

        const sub=el('div');sub.className='xy-sb-sublist';
        for(const a of links)sub.append(a);

        btn.addEventListener('click',e=>{
          e.stopPropagation();
          if(window.innerWidth>=961&&root.classList.contains('xy-sb-collapsed')){
            if(!flyout.hidden&&activeFlyGroupId===grp.id)hideFlyout();
            else showFlyout(grp,btn,links);
            return;
          }
          const nextOpen=!wrap.classList.contains('is-open');
          wrap.classList.toggle('is-open',nextOpen);
          btn.setAttribute('aria-expanded',nextOpen?'true':'false');
          savedGroups[grp.id]=nextOpen;
          saveGroups();
        });
        btn.addEventListener('mouseenter',()=>showFlyout(grp,btn,links));
        btn.addEventListener('mouseleave',scheduleHideFlyout);

        wrap.append(btn,sub);
        scrollArea.append(wrap);
      }

      for(const a of navLinks){
        if(usedLinks.has(a))continue;
        let p='';
        try{p=new URL(a.getAttribute('href'),location.origin).pathname.replace(/\/+$/,'')||'/';}catch(_){}
        if(p==='/battle-gym'||p==='/gacha'||p==='/pet'){
          const txtEl=a.querySelector('.xy-nav-text');
          if(txtEl)txtEl.textContent='Gacha';
          a.title='Gacha';
        }
        scrollArea.append(a);
      }

      prof.after(scrollArea);

      const edgeBtn=el('button');edgeBtn.type='button';edgeBtn.className='xy-sb-edge-btn';edgeBtn.id='xySbEdgeBtn';
      edgeBtn.innerHTML='<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><polyline points="15 18 9 12 15 6"/></svg>';
      document.body.append(edgeBtn);

      const SB_KEY='xyallia-sb-collapsed';
      const notifyEmbeddedFrames=(collapsed)=>{
        for(const f of document.querySelectorAll('iframe.xy-notepad-frame')){
          try{f.contentWindow&&f.contentWindow.postMessage({type:'xyallia-sidebar-state',collapsed},location.origin)}catch(_){}
        }
      };
      const setSidebarCollapsed=(collapsed)=>{
        const next=Boolean(collapsed);
        root.classList.toggle('xy-sb-collapsed',next);
        edgeBtn.title=next?'Mở rộng thanh bên':'Thu gọn thanh bên';
        edgeBtn.setAttribute('aria-label',edgeBtn.title);
        if(!next)hideFlyout();
        try{sessionStorage.setItem(SB_KEY,next?'1':'0')}catch(_){}
        notifyEmbeddedFrames(next);
        setTimeout(()=>{try{window.dispatchEvent(new Event('resize'))}catch(_){}},240);
      };
      window.__xyalliaSetSidebarCollapsed=setSidebarCollapsed;

      edgeBtn.addEventListener('click',e=>{
        e.stopPropagation();
        setSidebarCollapsed(!root.classList.contains('xy-sb-collapsed'));
      });

      document.addEventListener('pointerdown',e=>{
        if(window.innerWidth<961)return;
        const tgt=e.target;
        if(!tgt||!tgt.closest)return;
        if(!flyout.hidden&&!tgt.closest('.xy-sb-flyout,.xy-sb-group-btn'))hideFlyout();
        if(root.classList.contains('xy-sb-collapsed'))return;
        if(tgt.closest('.nav,.xy-sb-edge-btn,.xy-sb-flyout,dialog,.xy-mascot-wrap,.xy-ai-fab,.xy-ai-panel,.xy-notif-fab,.xy-notif-panel,.xy-study-player,.xy-choice-popover,.xy-color-popover,.time-popover,.xy-notify-popover'))return;
        setSidebarCollapsed(true);
      },true);

      // Embedded workspace iframes (e.g. Notepad) notify parent on click/write to auto-hide sidebar
      window.addEventListener('message',e=>{
        if(e.origin!==location.origin||!e.data||typeof e.data!=='object')return;
        if(e.data.type==='xyallia-collapse-sidebar'){
          if(window.innerWidth>=961&&!root.classList.contains('xy-sb-collapsed')){
            setSidebarCollapsed(true);
          }
        }else if(e.data.type==='xyallia-query-sidebar-state'){
          notifyEmbeddedFrames(root.classList.contains('xy-sb-collapsed'));
        }
      });

      // Forward Ctrl+/Ctrl-/Ctrl0 on shell when viewing /notepad so browser never zooms the whole web!
      window.addEventListener('keydown',e=>{
        if(!(e.ctrlKey||e.metaKey)||e.altKey)return;
        const frame=document.getElementById('xyAppFrame');
        const activePath=(()=>{try{return frame&&frame.contentWindow?frame.contentWindow.location.pathname:location.pathname}catch(_){return location.pathname}})();
        if(activePath!=='/notepad')return;
        const k=e.key,c=e.code;
        let action=null;
        if(k==='+'||k==='='||c==='Equal'||c==='NumpadAdd')action='in';
        else if(k==='-'||k==='_'||c==='Minus'||c==='NumpadSubtract')action='out';
        else if(k==='0'||c==='Digit0'||c==='Numpad0')action='reset';
        if(!action)return;
        e.preventDefault();
        try{
          const hostWin=frame&&frame.contentWindow?frame.contentWindow:window;
          hostWin.postMessage({type:'xyallia-notepad-zoom',action},location.origin);
        }catch(_){}
      },true);

      // Restore previous user collapsed state cleanly
      let initCollapsed=false;
      try{initCollapsed=sessionStorage.getItem(SB_KEY)==='1'}catch(_){}
      setSidebarCollapsed(initCollapsed);
    }
    const STEALTH_KEY='xyallia-notify-stealth-v2';
    const STEALTH_CSS=
      'html[data-xy-stealth="on"][data-xy-hide-mascot="1"] .xy-mascot-wrap,'+
      'html[data-xy-stealth="on"][data-xy-hide-mascot="1"] .xy-ai-fab,'+
      'html[data-xy-stealth="on"][data-xy-hide-mascot="1"] .xy-ai-panel,'+
      'html[data-xy-stealth="on"][data-xy-hide-mascot="1"] .xy-notif-fab,'+
      'html[data-xy-stealth="on"][data-xy-hide-mascot="1"] .xy-notif-panel{display:none!important}'+
      'html[data-xy-stealth="on"][data-xy-hide-player="1"] .xy-study-player{'+
        'opacity:0!important;pointer-events:none!important;'+
        'transition:opacity 0.2s ease,width 0.28s cubic-bezier(0.22,1,0.36,1),border-radius 0.28s cubic-bezier(0.22,1,0.36,1),box-shadow 0.24s ease!important'+
      '}'+
      'html[data-xy-stealth="on"][data-xy-hide-player="1"][data-xy-player-peek="1"] .xy-study-player,'+
      'html[data-xy-stealth="on"][data-xy-hide-player="1"] .xy-study-player:focus-within,'+
      'html[data-xy-stealth="on"][data-xy-hide-player="1"] .xy-study-player.is-dragging,'+
      'html[data-xy-stealth="on"][data-xy-hide-player="1"] .xy-study-player.is-resizing{'+
        'opacity:1!important;pointer-events:auto!important'+
      '}';
    function loadStealth(){
      const base={active:false,showMascot:false,showPlayer:true};
      try{
        const raw=read(STEALTH_KEY,'');
        if(!raw)return base;
        const p=JSON.parse(raw);
        if(p&&typeof p==='object'){
          if(typeof p.active==='boolean')base.active=p.active;
          if(typeof p.showMascot==='boolean')base.showMascot=p.showMascot;
          else if(typeof p.showAi==='boolean')base.showMascot=p.showAi;
          if(typeof p.showPlayer==='boolean')base.showPlayer=p.showPlayer;
        }
      }catch(_){}
      return base;
    }
    let stealth=loadStealth();
    let peekHideTimer=null;
    function setPlayerPeek(on){
      const docEl=document.documentElement;
      if(!docEl)return;
      if(peekHideTimer){clearTimeout(peekHideTimer);peekHideTimer=null;}
      docEl.dataset.xyPlayerPeek=on?'1':'0';
    }
    function applyStealth(){
      const docs=[document];
      if(inShell){
        try{if(window.parent&&window.parent.document)docs.push(window.parent.document);}catch(_){}
      }
      for(const d of docs){
        const docEl=d.documentElement;
        if(docEl){
          docEl.dataset.xyStealth=stealth.active?'on':'off';
          docEl.dataset.xyHideMascot=stealth.showMascot?'0':'1';
          docEl.dataset.xyHidePlayer=stealth.showPlayer?'0':'1';
          if(!stealth.active||stealth.showPlayer)docEl.dataset.xyPlayerPeek='0';
        }
        if(d.head){
          let st=d.getElementById('xyStealthRuntimeStyle');
          if(!st){
            st=d.createElement('style');
            st.id='xyStealthRuntimeStyle';
            d.head.appendChild(st);
          }
          if(st.textContent!==STEALTH_CSS)st.textContent=STEALTH_CSS;
        }
      }
    }
    function saveStealth(){
      write(STEALTH_KEY,JSON.stringify(stealth));
      applyStealth();
    }
    applyStealth();
    if(!inShell){
      window.__xyUpdatePlayerPeek=(vx,vy)=>{
        const docEl=document.documentElement;
        if(!docEl||docEl.dataset.xyStealth!=='on'||docEl.dataset.xyHidePlayer!=='1'){
          if(docEl&&docEl.dataset.xyPlayerPeek==='1')setPlayerPeek(false);
          return;
        }
        const pl=document.querySelector('.xy-study-player');
        if(!pl)return;
        const r=pl.getBoundingClientRect();
        if(r.width<=0||r.height<=0)return;
        const isPeeking=docEl.dataset.xyPlayerPeek==='1';
        const pad=isPeeking?14:6;
        const inside=vx>=r.left-pad&&vx<=r.right+pad&&vy>=r.top-pad&&vy<=r.bottom+pad;
        if(inside){
          setPlayerPeek(true);
          return;
        }
        if(pl.matches(':focus-within,.is-dragging,.is-resizing')){
          setPlayerPeek(true);
          return;
        }
        if(isPeeking&&!peekHideTimer){
          peekHideTimer=setTimeout(()=>{
            peekHideTimer=null;
            const curEl=document.documentElement;
            const curPl=document.querySelector('.xy-study-player');
            if(curPl&&curPl.matches(':focus-within,.is-dragging,.is-resizing'))return;
            if(curEl)curEl.dataset.xyPlayerPeek='0';
          },180);
        }
      };
      document.addEventListener('mouseleave',()=>{
        const docEl=document.documentElement;
        if(!docEl||docEl.dataset.xyPlayerPeek!=='1')return;
        if(!peekHideTimer){
          peekHideTimer=setTimeout(()=>{
            peekHideTimer=null;
            const curEl=document.documentElement;
            const curPl=document.querySelector('.xy-study-player');
            if(curPl&&curPl.matches(':focus-within,.is-dragging,.is-resizing'))return;
            if(curEl)curEl.dataset.xyPlayerPeek='0';
          },180);
        }
      });
    }
    document.addEventListener('mousemove',ev=>{
      const hostWin=(inShell&&window.parent)?window.parent:window;
      if(typeof hostWin.__xyUpdatePlayerPeek!=='function')return;
      let offX=0,offY=0;
      if(inShell){
        try{
          const fe=window.frameElement;
          if(fe&&fe.getBoundingClientRect){
            const fr=fe.getBoundingClientRect();
            offX=fr.left||0;
            offY=fr.top||0;
          }
        }catch(_){}
      }
      hostWin.__xyUpdatePlayerPeek(ev.clientX+offX,ev.clientY+offY);
    },{passive:true});

    const notifyRow=el('div');notifyRow.className='xy-notify-row';
    const notifyBtn=el('button'),notifyGear=el('button'),notifyPop=el('div');
    notifyBtn.type='button';notifyBtn.className='xy-notify-main';
    const notifyDot=el('span');notifyDot.className='xy-notify-dot';notifyDot.setAttribute('aria-hidden','true');
    const notifyText=el('span','Notify');notifyText.className='xy-notify-label';
    notifyBtn.append(notifyDot,notifyText);
    const TOOL_ICONS={
      sun:'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="4"/><path d="M12 2.5v2.2M12 19.3v2.2M4.9 4.9l1.6 1.6M17.5 17.5l1.6 1.6M2.5 12h2.2M19.3 12h2.2M4.9 19.1l1.6-1.6M17.5 6.5l1.6-1.6"/></svg>',
      moon:'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><path d="M20.5 14.5A8.5 8.5 0 1 1 9.5 3.5a6.8 6.8 0 0 0 11 11z"/></svg>',
      gear:'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="3"/><path d="M19.4 15a1.65 1.65 0 0 0 .33 1.82l.06.06a2 2 0 1 1-2.83 2.83l-.06-.06a1.65 1.65 0 0 0-1.82-.33 1.65 1.65 0 0 0-1 1.51V21a2 2 0 0 1-4 0v-.09A1.65 1.65 0 0 0 9 19.4a1.65 1.65 0 0 0-1.82.33l-.06.06a2 2 0 1 1-2.83-2.83l.06-.06a1.65 1.65 0 0 0 .33-1.82 1.65 1.65 0 0 0-1.51-1H3a2 2 0 0 1 0-4h.09A1.65 1.65 0 0 0 4.6 9a1.65 1.65 0 0 0-.33-1.82l-.06-.06a2 2 0 1 1 2.83-2.83l.06.06a1.65 1.65 0 0 0 1.82.33H9a1.65 1.65 0 0 0 1-1.51V3a2 2 0 0 1 4 0v.09a1.65 1.65 0 0 0 1 1.51 1.65 1.65 0 0 0 1.82-.33l.06-.06a2 2 0 1 1 2.83 2.83l-.06.06a1.65 1.65 0 0 0-.33 1.82V9c.26.6.85 1 1.51 1H21a2 2 0 0 1 0 4h-.09a1.65 1.65 0 0 0-1.51 1z"/></svg>',
      help:'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="9"/><path d="M9.5 9.4a2.5 2.5 0 0 1 4.8.8c0 1.6-2.3 2-2.3 3.4"/><circle cx="12" cy="17.2" r="0.8" fill="currentColor" stroke="none"/></svg>',
      logout:'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><path d="M9 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h4"/><polyline points="16 17 21 12 16 7"/><line x1="21" y1="12" x2="9" y2="12"/></svg>'
    };
    const setIconBtn=(btn,svgHtml,labelText)=>{
      btn.innerHTML='';
      const ico=document.createElement('span');
      ico.className='xy-nav-ico';
      ico.setAttribute('aria-hidden','true');
      ico.innerHTML=svgHtml;
      const lblSpan=document.createElement('span');
      lblSpan.className='xy-tool-label';
      lblSpan.textContent=labelText;
      btn.title=labelText;
      btn.append(ico,lblSpan);
    };
    notifyGear.type='button';notifyGear.className='xy-notify-gear';notifyGear.innerHTML=TOOL_ICONS.gear;
    notifyGear.setAttribute('aria-haspopup','true');notifyGear.setAttribute('aria-expanded','false');
    notifyGear.title=t('Tùy chỉnh ẩn / hiện tiện ích');
    notifyRow.append(notifyBtn,notifyGear);
    notifyPop.className='xy-notify-popover';notifyPop.hidden=true;

    const toggle=el('button'),trigger=el('button'),helpBtn=el('button'),modal=el('dialog');
    toggle.id='themeToggle';trigger.id='appearanceToggle';helpBtn.id='tourHelpBtn';modal.id='appearanceDialog';
    for(const b of [toggle,trigger,helpBtn]){b.type='button';b.className='theme-toggle-btn'}
    trigger.classList.add('appearance-trigger');trigger.setAttribute('aria-haspopup','dialog');
    modal.className='appearance-dialog';modal.setAttribute('aria-labelledby','appearanceTitle');
    const tools=el('div');tools.className='appearance-nav-tools';tools.append(notifyRow,toggle,trigger,helpBtn);nav.append(tools);document.body.append(modal,notifyPop);
    let logout;
    if(document.querySelector('meta[name="xyallia-session"]')){
      logout=el('button');logout.type='button';logout.id='sessionLogout';logout.className='theme-toggle-btn';tools.append(logout);
      nav.classList.add('with-session');
      logout.onclick=async()=>{logout.disabled=true;try{const r=await fetch('/api/session/logout',{method:'POST'});if(!r.ok)throw Error();location.replace('/dashboard')}catch(_){logout.disabled=false;logout.textContent=t('Thử thoát lại')}};
    }
    function syncNotifyUi(){
      notifyRow.classList.toggle('is-active',stealth.active);
      notifyText.textContent=stealth.active?t('Notify (Ẩn)'):'Notify';
      notifyBtn.setAttribute('aria-pressed',String(stealth.active));
      notifyBtn.title=t('Bật/tắt ẩn các tiện ích nổi để tập trung');
    }
    function renderNotifyPop(){
      notifyPop.innerHTML='';
      notifyPop.append(el('div',t('Hiển thị khi bật Notify')));
      notifyPop.lastChild.className='xy-notify-pop-title';
      const items=[
        {key:'showPlayer',label:t('Thanh nhạc'),onSub:t('Đang giữ hiện'),offSub:t('Ẩn, rê chuột vào chỗ cũ để hiện')},
        {key:'showMascot',label:t('Linh vật'),onSub:t('Đang giữ hiện'),offSub:t('Sẽ ẩn khi bật Notify')}
      ];
      for(const it of items){
        const row=el('label');row.className='xy-notify-item';
        const isShown=Boolean(stealth[it.key]);
        const subEl=el('small',isShown?it.onSub:it.offSub);
        const info=el('span');info.append(document.createTextNode(it.label),subEl);
        const sw=el('span');sw.className='xy-switch';
        const chk=el('input');chk.type='checkbox';chk.checked=isShown;
        chk.onchange=()=>{
          stealth[it.key]=chk.checked;
          stealth.active=true;
          saveStealth();
          syncNotifyUi();
          subEl.textContent=chk.checked?it.onSub:it.offSub;
        };
        const track=el('span');track.className='xy-switch-track';
        sw.append(chk,track);row.append(info,sw);notifyPop.append(row);
      }
    }
    function positionNotifyPop(){
      const r=notifyRow.getBoundingClientRect();
      const popW=242,popH=notifyPop.offsetHeight||164;
      let left=r.right+10;
      let top=r.bottom-popH;
      if(left+popW>window.innerWidth-12){
        left=Math.max(12,Math.min(r.left,window.innerWidth-popW-12));
        top=r.top-popH-8;
      }
      if(top<12)top=Math.min(window.innerHeight-popH-12,r.bottom+8);
      notifyPop.style.left=Math.round(left)+'px';
      notifyPop.style.top=Math.round(Math.max(12,top))+'px';
    }
    function closeNotifyPop(){
      if(notifyPop.hidden)return;
      notifyPop.hidden=true;
      notifyGear.setAttribute('aria-expanded','false');
    }
    notifyBtn.onclick=()=>{
      stealth.active=!stealth.active;
      saveStealth();
      syncNotifyUi();
    };
    notifyGear.onclick=(e)=>{
      e.stopPropagation();
      const willOpen=notifyPop.hidden;
      if(willOpen){
        renderNotifyPop();
        notifyPop.hidden=false;
        notifyGear.setAttribute('aria-expanded','true');
        positionNotifyPop();
      }else{
        closeNotifyPop();
      }
    };
    document.addEventListener('pointerdown',(e)=>{
      if(!notifyPop.hidden&&!notifyPop.contains(e.target)&&!notifyRow.contains(e.target))closeNotifyPop();
    });
    window.addEventListener('keydown',(e)=>{if(e.key==='Escape')closeNotifyPop()});
    window.addEventListener('storage',(e)=>{
      if(e&&e.key===STEALTH_KEY){stealth=loadStealth();applyStealth();syncNotifyUi();if(!notifyPop.hidden)renderNotifyPop();}
    });
    function labels(){
      const dark=root.dataset.theme==='dark';
      const themeLbl=t(dark?'Sáng':'Tối');
      setIconBtn(toggle,dark?TOOL_ICONS.sun:TOOL_ICONS.moon,themeLbl);
      toggle.setAttribute('aria-label',themeLbl);
      setIconBtn(trigger,TOOL_ICONS.gear,t('Cài đặt'));
      setIconBtn(helpBtn,TOOL_ICONS.help,t('Hướng dẫn'));
      helpBtn.setAttribute('aria-label',t('Hướng dẫn'));
      if(logout)setIconBtn(logout,TOOL_ICONS.logout,t('Thoát web'));
      syncNotifyUi();if(!notifyPop.hidden)renderNotifyPop();
    }
    function changed(){window.dispatchEvent(new CustomEvent('themechanged',{detail:{theme:root.dataset.theme}}))}
    toggle.onclick=()=>{
      const sKey=activeStyleKey(),next=root.dataset.theme==='dark'?'light':'dark';
      write('xyallia-theme-'+sKey,next);
      if(sKey==='classic')write('theme',next);
      apply();labels();changed();
    };
    system?.addEventListener('change',()=>{if(!read('theme','')){apply();labels();changed()}});
    function render(){
      const heading=el('h2',t('Cài đặt'));heading.id='appearanceTitle';
      const close=el('button',t('Đóng'));close.type='button';close.onclick=()=>modal.close();
      const sKey=activeStyleKey(),sDef=styleDefs[sKey];
      const styleSection=el('div');styleSection.className='appearance-style-section';
      const styleGrid=el('div');styleGrid.className='appearance-styles';
      for(const [k,def] of Object.entries(styleDefs)){
        const btn=el('button');btn.type='button';btn.className='appearance-style-card';
        btn.setAttribute('aria-pressed',String(sKey===k));
        const preview=el('span');preview.className='appearance-style-preview is-'+k;
        preview.innerHTML='<i></i><i></i><i></i>';
        const meta=el('span');meta.className='appearance-style-meta';
        meta.append(el('strong',t(def.name)),el('small',t(def.desc)));
        btn.append(preview,meta);
        btn.onclick=()=>{
          if(activeStyleKey()===k)return;
          write('xyallia-style',k);
          apply();
          labels();
          changed();
          render();
        };
        styleGrid.append(btn);
      }
      styleSection.append(el('h3',t('Phong cách giao diện')),styleGrid);
      const controls=el('div');controls.className='appearance-fields';
      function field(label,choices,current,change){
        const row=el('label',t(label)),input=el('select');
        input.dataset.choice='';
        for(const [key,name] of Object.entries(choices))input.append(Object.assign(el('option',name),{value:key}));
        input.value=current;input.onchange=()=>change(input.value);row.append(input);controls.append(row);
      }
      field('Ngôn ngữ',langs,language,value=>{language=value;write('xyallia-language',value);localize();labels();render();window.dispatchEvent(new Event('xyallia-languagechanged'))});
      field('Font chữ',sDef.fonts,root.dataset.font,value=>{write('xyallia-font-'+sKey,value);if(sKey==='classic')write('xyallia-font',value);apply();changed()});
      const grid=el('div');grid.className='appearance-palettes';
      for(const [key,[name]] of Object.entries(sDef.palettes)){
        const b=el('button');b.type='button';b.setAttribute('aria-pressed',String(root.dataset.palette===key));
        const strip=el('span');strip.className='appearance-swatches';
        for(const color of ramp(key,sKey)){const band=el('i');band.style.background=color;strip.append(band)}
        b.append(el('strong',t(name)),strip);b.onclick=()=>{write('xyallia-palette-'+sKey,key);if(sKey==='classic')write('xyallia-palette',key);apply();changed();for(const item of grid.children)item.setAttribute('aria-pressed',String(item===b))};grid.append(b);
      }
      const aiBox=el('div');aiBox.className='xy-ai-settings-box';
      const aiApi=window.xyalliaAI||{
        PROVIDERS:{
          gemini:{label:'Google Gemini',host:'generativelanguage.googleapis.com',defaultModel:'gemini-3-flash-preview'},
          claude:{label:'Anthropic Claude',host:'api.anthropic.com',defaultModel:'claude-3-5-sonnet-latest'},
          openai:{label:'OpenAI',host:'api.openai.com',defaultModel:'gpt-4o-mini'},
          groq:{label:'Groq',host:'api.groq.com',defaultModel:'llama-3.3-70b-versatile'},
          openrouter:{label:'OpenRouter',host:'openrouter.ai',defaultModel:'meta-llama/llama-3.3-70b-instruct:free'},
          xai:{label:'xAI Grok',host:'api.x.ai',defaultModel:'grok-2-latest'},
          deepseek:{label:'DeepSeek',host:'api.deepseek.com',defaultModel:'deepseek-chat'},
          custom:{label:'Custom API',host:'Base URL tùy chỉnh',defaultModel:'gpt-4o-mini'}
        },
        readConfig:()=>{try{const r=JSON.parse(localStorage.getItem('xyallia-ai-config-v1')||'{}');return{provider:r.provider||'',apiKey:r.apiKey||'',model:r.model||'',baseUrl:r.baseUrl||''}}catch(_){return{provider:'',apiKey:'',model:'',baseUrl:''}}},
        saveConfig:(c)=>{try{localStorage.setItem('xyallia-ai-config-v1',JSON.stringify(c))}catch(_){}window.dispatchEvent(new CustomEvent('xyallia-aiconfigchanged',{detail:c}));try{if(window.parent&&window.parent!==window)window.parent.dispatchEvent(new CustomEvent('xyallia-aiconfigchanged',{detail:c}))}catch(_){}return c},
        detectProviderFromKey:(k,u,p)=>{if(String(u||'').trim())return'custom';if(p)return p;const s=String(k||'').trim();if(!s)return'';if(s.startsWith('AIza')||s.startsWith('AQ.'))return'gemini';if(s.startsWith('sk-ant-'))return'claude';if(s.startsWith('gsk_'))return'groq';if(s.startsWith('sk-or-'))return'openrouter';if(s.startsWith('xai-'))return'xai';return'openai'}
      };
      const aiCfg=aiApi.readConfig();
      const aiTitle=el('h3','Trợ lý AI cá nhân (API Key riêng)');
      const aiNote=el('p','Khi nhập API Key riêng, toàn bộ tính năng AI trên web (Chat AI, Thực đơn, Ghi nhận dinh dưỡng, Quét lịch) sẽ gọi trực tiếp bằng key của bạn thay cho bot mặc định.');
      aiNote.className='xy-ai-settings-note';
      const aiCaveat=el('p','Lưu ý minh bạch: (1) Key chỉ lưu trên trình duyệt của bạn, chỉ gửi tới đúng 1 nhà cung cấp duy nhất hiển thị ở trên, server không lưu hay chia sẻ. (2) Tính năng quét ảnh cần key hỗ trợ ảnh (Gemini, OpenAI, Claude). (3) Gói API miễn phí có thể báo quá tải (HTTP 429/503) trực tiếp từ hãng.');
      aiCaveat.className='xy-ai-settings-note';

      const keyLabel=el('label','API Key');
      const keyRow=el('div');keyRow.className='xy-ai-key-row';
      const keyInput=el('input');keyInput.id='xyAiKeyInput';keyInput.type='password';keyInput.autocomplete='off';keyInput.spellcheck=false;
      keyInput.value=aiCfg.apiKey||'';
      keyInput.placeholder='Dán API Key (AQ..., AIza..., sk-ant-..., sk-..., gsk_...)';
      const revealBtn=el('button','Hiện');revealBtn.type='button';
      revealBtn.onclick=()=>{const hidden=keyInput.type==='password';keyInput.type=hidden?'text':'password';revealBtn.textContent=hidden?'Ẩn':'Hiện'};
      keyRow.append(keyInput,revealBtn);keyLabel.append(keyRow);

      const detectedEl=el('div');detectedEl.className='xy-ai-detected';

      const adv=document.createElement('details');adv.className='xy-ai-advanced';
      if(aiCfg.provider||aiCfg.model||aiCfg.baseUrl)adv.open=true;
      const advSum=el('summary','Tùy chọn nâng cao (Chọn hãng / Model / Base URL)');
      const advGrid=el('div');advGrid.className='xy-ai-advanced-grid';

      const provLabel=el('label','Nhà cung cấp (để Tự động nếu nhận đúng)');
      const provSelect=el('select');provSelect.dataset.choice='';
      provSelect.append(Object.assign(el('option','Tự động nhận diện'),{value:''}));
      for(const [k,sp] of Object.entries(aiApi.PROVIDERS)){
        if(k==='custom')continue;
        provSelect.append(Object.assign(el('option',sp.label),{value:k}));
      }
      provSelect.value=aiCfg.provider||'';
      provLabel.append(provSelect);

      const modelLabel=el('label','Model (để trống = mặc định)');
      const modelInput=el('input');modelInput.type='text';modelInput.autocomplete='off';modelInput.spellcheck=false;
      modelInput.value=aiCfg.model||'';
      modelInput.placeholder='Tự động theo API Key';
      modelLabel.append(modelInput);

      const urlLabel=el('label','Base URL (cho proxy / Ollama / hãng khác)');
      const urlInput=el('input');urlInput.type='text';urlInput.autocomplete='off';urlInput.spellcheck=false;
      urlInput.value=aiCfg.baseUrl||'';
      urlInput.placeholder='https://api.example.com/v1';
      urlLabel.append(urlInput);

      advGrid.append(provLabel,modelLabel,urlLabel);
      adv.append(advSum,advGrid);

      const aiStatus=el('div',aiCfg.apiKey?'Đã lưu API Key cá nhân trên trình duyệt này.':'Chưa có API Key.');
      aiStatus.className='xy-ai-settings-status'+(aiCfg.apiKey?' is-ok':'');

      function syncDetected(){
        const rawUrl=urlInput.value.trim();
        const det=aiApi.detectProviderFromKey(keyInput.value.trim(),rawUrl,provSelect.value);
        if(!det){detectedEl.textContent='';modelInput.placeholder='Tự động theo API Key';return}
        const sp=aiApi.PROVIDERS[det]||aiApi.PROVIDERS.openai;
        modelInput.placeholder='Mặc định: '+sp.defaultModel;
        let hostText=sp.host||'';
        if(det==='custom'&&rawUrl){
          try{hostText=new URL(rawUrl).host}catch(_){hostText=rawUrl}
        }
        detectedEl.innerHTML='Sẽ gửi trực tiếp tới: <strong>'+sp.label+'</strong> ('+hostText+')';
      }
      keyInput.addEventListener('input',syncDetected);
      urlInput.addEventListener('input',syncDetected);
      provSelect.addEventListener('change',syncDetected);
      syncDetected();

      const aiActions=el('div');aiActions.className='xy-ai-settings-actions';
      const saveKeyBtn=el('button','Lưu API Key');saveKeyBtn.type='button';saveKeyBtn.className='is-primary';
      const testKeyBtn=el('button','Kiểm tra kết nối');testKeyBtn.type='button';
      const clearKeyBtn=el('button','Xóa key');clearKeyBtn.type='button';

      saveKeyBtn.onclick=()=>{
        const saved=aiApi.saveConfig({provider:provSelect.value,apiKey:keyInput.value.trim(),model:modelInput.value.trim(),baseUrl:urlInput.value.trim()});
        aiStatus.className='xy-ai-settings-status'+(saved.apiKey?' is-ok':'');
        aiStatus.textContent=saved.apiKey?'Đã lưu API Key cá nhân. Bấm nút góc phải để chat với AI của bạn.':'Đã xóa API Key.';
      };
      clearKeyBtn.onclick=()=>{
        keyInput.value='';modelInput.value='';urlInput.value='';provSelect.value='';
        aiApi.saveConfig({provider:'',apiKey:'',model:'',baseUrl:''});
        syncDetected();
        aiStatus.className='xy-ai-settings-status';
        aiStatus.textContent='Đã xóa API Key khỏi trình duyệt.';
      };
      testKeyBtn.onclick=async()=>{
        const k=keyInput.value.trim();
        if(!k){aiStatus.className='xy-ai-settings-status is-err';aiStatus.textContent='Hãy nhập API Key trước khi kiểm tra.';return}
        aiApi.saveConfig({provider:provSelect.value,apiKey:k,model:modelInput.value.trim(),baseUrl:urlInput.value.trim()});
        testKeyBtn.disabled=true;aiStatus.className='xy-ai-settings-status';aiStatus.textContent='Đang kiểm tra kết nối...';
        try{
          const r=await fetch('/api/ai/test',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({provider:provSelect.value,apiKey:k,model:modelInput.value.trim(),baseUrl:urlInput.value.trim()})});
          const d=await r.json().catch(()=>({}));
          if(r.ok&&d.ok){
            aiStatus.className='xy-ai-settings-status is-ok';
            aiStatus.textContent='Kết nối thành công ('+d.provider+' · '+d.model+').';
          }else{
            aiStatus.className='xy-ai-settings-status is-err';
            aiStatus.textContent=d.error||'API Key chưa hoạt động.';
          }
        }catch(_){
          aiStatus.className='xy-ai-settings-status is-err';
          aiStatus.textContent='Lỗi kết nối tới server.';
        }finally{testKeyBtn.disabled=false}
      };

      aiActions.append(saveKeyBtn,testKeyBtn,clearKeyBtn);
      aiBox.append(aiTitle,aiNote,keyLabel,detectedEl,adv,aiActions,aiStatus,aiCaveat);

      modal.replaceChildren(heading,styleSection,controls,el('h3',t('Bảng màu')),grid,aiBox,close);
      enhanceChoices(modal);
    }
    const curPath=(location.pathname||'').replace(/\/+$/,'')||'/';
    const TOUR_OV_KEY='xyallia-tour-overview-v1';
    const TOUR_PG_KEY='xyallia-tour-page-v1';
    const OVERVIEW_STEPS=[
      {
        kicker:'HƯỚNG DẪN TỔNG QUAN',
        title:'ĐIỀU HƯỚNG 3 NHÓM GỌN',
        desc:'Toàn bộ trang được gom vào 3 nhóm Dashboard, Log và Study cùng mục Gacha riêng. Bấm nút mũi tên ở cạnh phải sidebar để thu gọn thành thanh icon.',
        target:'.nav',
        cards:[
          {title:'Dashboard',badge:'Nhóm 1',desc:'Dashboard, Streak, Calendar và bảng kỷ luật.'},
          {title:'Log',badge:'Nhóm 2',desc:'Ghi nhận ăn/uống/tập và Thực đơn AI.'},
          {title:'Study',badge:'Nhóm 3',desc:'Phòng học Study, Note, Notepad & Translate.'}
        ]
      },
      {
        kicker:'HƯỚNG DẪN TỔNG QUAN',
        title:'DISCORD VOICE & STREAK',
        desc:'Vào phòng Creator Channel trên Discord để bot tự đếm giờ Study/Gym từng người (nghỉ 10 phút không bị tính trùng). Hoàn thành trước 23:00 (UTC+7) để giữ chuỗi Streak.',
        target:'#streak,#goals',
        cards:[
          {title:'Mission Voice',badge:'Tự động',desc:'Đếm riêng Study và Gym ngay trong phòng thoại.'},
          {title:'Chốt trước 23:00',badge:'UTC+7',desc:'Đạt đủ mục tiêu mỗi ngày để tăng Streak.'},
          {title:'Bảng xếp hạng',badge:'Server',desc:'Theo dõi All-time và chuỗi ngày toàn server.'}
        ]
      },
      {
        kicker:'HƯỚNG DẪN TỔNG QUAN',
        title:'STUDY WITH ME & NHẠC NỀN',
        desc:'Học với nền video/ảnh/YouTube tùy chọn (nhấn F để toàn màn hình), bật Pomodoro và bảng Note nổi. Mini Player chạy xuyên trang với Spotify, YouTube, SoundCloud và 24 âm thanh môi trường.',
        cards:[
          {title:'Pomodoro & Note',badge:'Study',desc:'Vừa đếm phiên tập trung vừa ghi chú nhanh.'},
          {title:'Nhạc đa nguồn',badge:'App Shell',desc:'Chuyển trang nhạc vẫn phát mượt không ngắt.'},
          {title:'24 Âm thanh nền',badge:'Tùy chọn',desc:'Trộn tiếng mưa, lò sưởi, thư viện theo ý thích.'}
        ]
      },
      {
        kicker:'HƯỚNG DẪN TỔNG QUAN',
        title:'GHI NHẬN & THỰC ĐƠN AI',
        desc:'Ghi nước uống, gửi ảnh/video buổi tập để AI kiểm chứng, hoặc nhập hồ sơ thể trạng để AI soạn thực đơn 2–6 bữa kèm công thức nấu chi tiết trong nút >.',
        cards:[
          {title:'Quét ảnh ăn & tập',badge:'AI Check',desc:'Nhận diện calo món ăn và video tập gym.'},
          {title:'BMR / TDEE',badge:'Cá nhân hóa',desc:'Tính chuẩn mục tiêu giữ dáng, tăng cơ, giảm cân.'},
          {title:'Cách nấu nhanh',badge:'Nút >',desc:'Xem nguyên liệu thay thế tuân thủ dị ứng.'}
        ]
      },
      {
        kicker:'HƯỚNG DẪN TỔNG QUAN',
        title:'NOTE SPRINT & NOTEPAD',
        desc:'Trang Note hỗ trợ 6 chế độ xem (Kanban, Sprint, Lịch, Timeline, Phân tích) cùng Thùng rác khôi phục. Notepad cho phép vẽ/viết tay tự do, chèn PDF và xuất ảnh PNG/.xynote.',
        cards:[
          {title:'Note · 6 chế độ',badge:'Planner',desc:'Theo dõi task, sprint, deadline và tiến độ.'},
          {title:'Notepad vẽ tay',badge:'Canvas',desc:'Ghi chú tay, đọc PDF và Ctrl +/- để zoom.'},
          {title:'Khôi phục an toàn',badge:'Trash',desc:'Task xóa vẫn nằm trong thùng rác để lấy lại.'}
        ]
      },
      {
        kicker:'HƯỚNG DẪN TỔNG QUAN',
        title:'TRANSLATE & NHẮC LỊCH DM',
        desc:'Dịch văn bản, file (PDF/ảnh/truyện tranh/EPUB/DOCX) hoặc học video song ngữ. Vào Calendar → Đồng bộ lịch từ ảnh TKB/iCal để Bot tự nhắn Discord DM nhắc trước 1 giờ.',
        cards:[
          {title:'Translate 3 chế độ',badge:'Ngoại ngữ',desc:'Text, Tài liệu OCR và Video Shadowing/Quiz.'},
          {title:'Quét ảnh lịch thi',badge:'Calendar',desc:'Tự nhận khung giờ Việt từ ảnh thời khóa biểu.'},
          {title:'Nhắc trước 1 giờ',badge:'Discord DM',desc:'Bot nhắn riêng nhắc bạn trước giờ bắt đầu.'}
        ]
      },
      {
        kicker:'HƯỚNG DẪN TỔNG QUAN',
        title:'NOTIFY & TRỢ LÝ AI RIÊNG',
        desc:'Bật nút Notify dưới thanh bên để ẩn nhanh tiện ích nổi khi tập trung (nhạc vẫn phát). Bấm Cài đặt để đổi giao diện hoặc nhập API Key riêng và bấm ? bất cứ lúc nào để xem lại.',
        target:'.xy-notify-row',
        cards:[
          {title:'Notify Stealth',badge:'Tập trung',desc:'Ẩn nút nổi nhanh chỉ bằng 1 chạm.'},
          {title:'Trợ lý AI BYOK',badge:'Bảo mật',desc:'Key lưu trên trình duyệt của riêng bạn.'},
          {title:'Nút ? góc dưới',badge:'Hướng dẫn',desc:'Mở lại hướng dẫn cho đúng trang đang xem.'}
        ]
      }
    ];
    const PAGE_TOURS={
      '/dashboard':[
        {kicker:'TRANG DASHBOARD',title:'MỤC TIÊU HẰNG NGÀY',desc:'Đánh dấu hoàn thành Study, Gym, Meal, Drink và Sleep ngay tại đây. Số liệu tự đồng bộ với phiên Voice trên Discord.',target:'#goals'},
        {kicker:'TRANG DASHBOARD',title:'MA TRẬN KỶ LUẬT',desc:'Lọc 7D / 30D / 90D để kiểm tra số ngày đạt chuẩn và các ngày bỏ lỡ từ khi tham gia.',target:'#matrix,#missedGrid'},
        {kicker:'TRANG DASHBOARD',title:'BIỂU ĐỒ TỔNG QUAN',desc:'Xem đường xu hướng Study/Gym và biểu đồ Radar cân bằng thói quen.',target:'#overview,#radar'}
      ],
      '/streak':[
        {kicker:'TRANG STREAK',title:'CHUỖI NGÀY & ĐÓNG BĂNG',desc:'Theo dõi chuỗi liên tiếp hiện tại, kỷ lục cao nhất và số thẻ đóng băng bảo vệ chuỗi.',target:'#current,#best'},
        {kicker:'TRANG STREAK',title:'BẢN ĐỒ NHIỆT NĂM',desc:'Di chuột vào từng ô ngày để xem chi tiết giờ học và tập theo lịch UTC+7.',target:'#heat'},
        {kicker:'TRANG STREAK',title:'BẢNG XẾP HẠNG',desc:'Xem trạng thái hoàn thành hôm nay và top thành tích của mọi người trong server.',target:'#leaders'}
      ],
      '/calendar':[
        {kicker:'TRANG CALENDAR',title:'ĐỒNG BỘ LỊCH & ẢNH TKB',desc:'Bấm để nhập lịch thi/thời khóa biểu từ ảnh chụp, link Google Calendar/iCal hoặc tệp .ics. Bot sẽ gửi DM nhắc trước 1 giờ.',target:'#syncCalendar'},
        {kicker:'TRANG CALENDAR',title:'TẠO & LỌC SỰ KIỆN',desc:'Thêm lịch mới nhanh hoặc lọc xem giữa toàn server và lịch cá nhân của bạn.',target:'#addEvent,#filterAll'},
        {kicker:'TRANG CALENDAR',title:'LỊCH THÁNG TƯƠNG TÁC',desc:'Bấm vào từng ô ngày trên lịch để mở chi tiết, chỉnh sửa giờ hoặc xóa sự kiện.',target:'#month'}
      ],
      '/record':[
        {kicker:'TRANG GHI NHẬN',title:'PHÂN TÍCH BỮA ĂN AI',desc:'Chọn ảnh bữa ăn hoặc mô tả món vừa ăn để AI ước lượng calo và dinh dưỡng.',target:'#foodForm'},
        {kicker:'TRANG GHI NHẬN',title:'GHI NHẬN NƯỚC UỐNG',desc:'Nhập lượng nước theo ml hoặc lít để cập nhật tiến độ uống nước trong ngày.',target:'#waterForm'},
        {kicker:'TRANG GHI NHẬN',title:'XÁC THỰC BUỔI TẬP GYM',desc:'Gửi ảnh hoặc video buổi tập (xét 60 giây đầu) trước 23:00 để AI xác nhận hoàn thành.',target:'#gym'}
      ],
      '/meal':[
        {kicker:'TRANG THỰC ĐƠN',title:'HỒ SƠ THỂ TRẠNG',desc:'Cập nhật chiều cao, cân nặng, mức vận động và danh sách dị ứng để tính đúng BMR/TDEE.',target:'#profileSummary,#editProfile'},
        {kicker:'TRANG THỰC ĐƠN',title:'SOẠN THỰC ĐƠN AI',desc:'Chọn số bữa (2–6 bữa) và mục tiêu để AI tạo thực đơn kèm công thức nấu ăn trong nút >.',target:'#btnTodayPlan,#mealPlanForm'}
      ],
      '/study':[
        {kicker:'PHÒNG HỌC STUDY',title:'THANH CÔNG CỤ HỌC TẬP',desc:'Mở nhanh đồng hồ Pomodoro, bảng Note thu nhỏ ngay trên nền học hoặc thêm nhạc/video nền.',target:'#studyLeftDock'},
        {kicker:'PHÒNG HỌC STUDY',title:'CÀI ĐẶT CẢNH & TOÀN MÀN HÌNH',desc:'Điều chỉnh chất lượng nền, chế độ tiết kiệm GPU hoặc nhấn F để bật toàn màn hình.',target:'#studySettingsBtn,#studyFullscreenBtn'},
        {kicker:'PHÒNG HỌC STUDY',title:'NGƯỜI ĐANG HỌC CÙNG',desc:'Bấm nút mũi tên < ở cạnh phải màn hình để mở danh sách bạn học đang online và các phiên học gần đây.',target:'#studyCommToggleBtn'}
      ],
      '/note':[
        {kicker:'TRANG NOTE',title:'6 CHẾ ĐỘ XEM SPRINT',desc:'Chuyển nhanh giữa Kanban, Bảng Sprint, Lịch hạn, Timeline, Phân tích và Tất cả việc.',target:'#boardModeControls'},
        {kicker:'TRANG NOTE',title:'THÊM TASK & TÌM KIẾM',desc:'Tạo thẻ công việc mới kèm ảnh bìa, độ ưu tiên, tag và tìm nhanh bằng thanh lọc.',target:'#addTask,#taskSearch'},
        {kicker:'TRANG NOTE',title:'CÀI ĐẶT & THÙNG RÁC',desc:'Quản lý danh sách Sprint hoặc khôi phục các công việc đã xóa trong thùng rác.',target:'#noteSettings'}
      ],
      '/notepad':[
        {kicker:'TRANG NOTEPAD',title:'BẢNG VIẾT TAY & PDF',desc:'Dùng bảng vẽ để ghi chú tự do, chèn PDF và lưu tệp .xynote hoặc PNG. Nhấn Ctrl + (+/-) để thu phóng vùng vẽ.',target:'#xyNotepadFrame'}
      ],
      '/translate':[
        {kicker:'TRANG TRANSLATE',title:'3 CHẾ ĐỘ DỊCH & HỌC',desc:'Chuyển giữa Dịch văn bản, Dịch tài liệu (PDF/OCR/EPUB/DOCX) và Học qua Video song ngữ.',target:'#trModeTabs'},
        {kicker:'TRANG TRANSLATE',title:'NHẬP LIỆU & SONG NGỮ',desc:'Nhập nội dung cần dịch và bật đối chiếu song ngữ theo từng câu/đoạn.',target:'#trSourceInput,#chkBilingualMode'},
        {kicker:'TRANG TRANSLATE',title:'CÀI ĐẶT BỘ DỊCH',desc:'Cấu hình ngôn ngữ đích, văn phong dịch và các tùy chọn học từ vựng.',target:'#btnOpenTrSettings'}
      ],
      '/battle-gym':[
        {kicker:'TRANG GACHA',title:'MÁY GACHA ĐỒ ĂN & GYM',desc:'Chọn nhóm món ăn quốc gia hoặc nhóm cơ muốn tập rồi bấm quay để nhận thẻ ngẫu nhiên.',target:'#gachaRoot'}
      ]
    };
    let activeTourCleanup=null;
    function markTourDone(mode){
      if(mode==='overview'){
        write(TOUR_OV_KEY,'1');
      }else{
        try{
          const pg=JSON.parse(read(TOUR_PG_KEY,'{}')||'{}')||{};
          pg[curPath]=1;
          write(TOUR_PG_KEY,JSON.stringify(pg));
        }catch(_){}
      }
    }
    function startInteractiveTour(mode){
      if(typeof activeTourCleanup==='function')activeTourCleanup();
      const steps=(mode==='overview')?OVERVIEW_STEPS:(PAGE_TOURS[curPath]||OVERVIEW_STEPS);
      if(!steps||!steps.length)return;
      let idx=0;

      const backdrop=el('div');backdrop.className='xy-tour-backdrop';
      const ring=el('div');ring.className='xy-tour-ring';ring.style.opacity='0';
      const svg=document.createElementNS('http://www.w3.org/2000/svg','svg');
      svg.setAttribute('class','xy-tour-svg');
      const cardsWrap=el('div');cardsWrap.className='xy-tour-cards';
      const card=el('div');card.className='xy-tour-card';
      card.setAttribute('role','dialog');card.setAttribute('aria-modal','true');

      const kickerEl=el('div');kickerEl.className='xy-tour-kicker';
      const titleEl=el('h3');titleEl.className='xy-tour-title';
      const descEl=el('p');descEl.className='xy-tour-desc';
      const actionsEl=el('div');actionsEl.className='xy-tour-actions';
      const backBtn=el('button',t('Quay lại'));backBtn.type='button';backBtn.className='xy-tour-btn is-back';
      const nextBtn=el('button',t('Tiếp theo'));nextBtn.type='button';nextBtn.className='xy-tour-btn is-next';
      actionsEl.append(backBtn,nextBtn);

      const footerEl=el('div');footerEl.className='xy-tour-footer';
      const metaRow=el('div');metaRow.className='xy-tour-meta-row';
      const counterEl=el('span');
      const skipBtn=el('button',t('Bỏ qua hướng dẫn'));skipBtn.type='button';skipBtn.className='xy-tour-skip';
      metaRow.append(counterEl,skipBtn);
      const progEl=el('div');progEl.className='xy-tour-progress';
      footerEl.append(metaRow,progEl);

      card.append(kickerEl,titleEl,descEl,actionsEl,footerEl);
      document.body.append(backdrop,ring,svg,cardsWrap,card);

      const closeTour=(saveFlag)=>{
        if(saveFlag)markTourDone(mode);
        window.removeEventListener('resize',layoutStep);
        window.removeEventListener('scroll',layoutStep,true);
        window.removeEventListener('keydown',onTourKey);
        backdrop.remove();ring.remove();svg.remove();cardsWrap.remove();card.remove();
        activeTourCleanup=null;
      };
      activeTourCleanup=()=>closeTour(false);

      const findVisibleTarget=(sel)=>{
        if(!sel)return null;
        for(const s of String(sel).split(',')){
          const node=document.querySelector(s.trim());
          if(node){
            const r=node.getBoundingClientRect();
            if(r.width>6&&r.height>6)return node;
          }
        }
        return null;
      };

      const appendArrow=(x1,y1,x2,y2,bend)=>{
        const mx=(x1+x2)/2,my=(y1+y2)/2;
        const dx=x2-x1,dy=y2-y1;
        const len=Math.hypot(dx,dy)||1;
        const nx=-dy/len,ny=dx/len;
        const cx=mx+nx*(bend||26),cy=my+ny*(bend||26);
        const path=document.createElementNS('http://www.w3.org/2000/svg','path');
        path.setAttribute('class','xy-tour-arrow-path');
        path.setAttribute('d',`M ${x1.toFixed(1)} ${y1.toFixed(1)} Q ${cx.toFixed(1)} ${cy.toFixed(1)} ${x2.toFixed(1)} ${y2.toFixed(1)}`);
        svg.appendChild(path);

        const tx=x2-cx,ty=y2-cy;
        const ang=Math.atan2(ty,tx);
        const headLen=9;
        const a1=ang-Math.PI/6,a2=ang+Math.PI/6;
        const hx1=x2-headLen*Math.cos(a1),hy1=y2-headLen*Math.sin(a1);
        const hx2=x2-headLen*Math.cos(a2),hy2=y2-headLen*Math.sin(a2);
        const head=document.createElementNS('http://www.w3.org/2000/svg','path');
        head.setAttribute('class','xy-tour-arrow-path');
        head.setAttribute('d',`M ${hx1.toFixed(1)} ${hy1.toFixed(1)} L ${x2.toFixed(1)} ${y2.toFixed(1)} L ${hx2.toFixed(1)} ${hy2.toFixed(1)}`);
        svg.appendChild(head);
      };

      function layoutStep(){
        const step=steps[idx];
        const target=findVisibleTarget(step.target);
        const hasCards=Array.isArray(step.cards)&&step.cards.length>0;
        const W=window.innerWidth,H=window.innerHeight;
        svg.replaceChildren();

        let sr=null;
        if(target){
          const tr=target.getBoundingClientRect();
          const pad=8;
          const sx=Math.max(4,tr.left-pad);
          const sy=Math.max(4,tr.top-pad);
          const sw=Math.min(W-sx-4,tr.width+pad*2);
          const sh=Math.min(H-sy-4,tr.height+pad*2);
          sr={left:sx,top:sy,right:sx+sw,bottom:sy+sh,width:sw,height:sh};
          ring.style.left=Math.round(sx)+'px';
          ring.style.top=Math.round(sy)+'px';
          ring.style.width=Math.round(sw)+'px';
          ring.style.height=Math.round(sh)+'px';
          ring.style.opacity='1';
          backdrop.style.clipPath=`polygon(evenodd, 0px 0px, ${W}px 0px, ${W}px ${H}px, 0px ${H}px, 0px 0px, ${sx}px ${sy}px, ${sx}px ${sy+sh}px, ${sx+sw}px ${sy+sh}px, ${sx+sw}px ${sy}px, ${sx}px ${sy}px)`;
        }else{
          ring.style.opacity='0';
          backdrop.style.clipPath='none';
        }

        const clamp=(v,lo,hi)=>Math.max(lo,Math.min(hi,v));
        if(W>720){
          card.style.bottom='auto';
          card.style.transform='none';
          const cw=card.offsetWidth||400,ch=card.offsetHeight||220;
          const areaLeft=(sr&&sr.left<24&&sr.right<W*0.36)?sr.right:0;
          const centerX=Math.round(areaLeft+(W-areaLeft)/2);
          let cx=Math.round(centerX-cw/2);
          let cy=Math.round((H-ch)/2);

          if(hasCards){
            cardsWrap.style.left=centerX+'px';
            cardsWrap.style.top='0px';
            cardsWrap.style.transform='translateX(-50%)';
            const cardsH=cardsWrap.offsetHeight||112;
            const gap=46;
            const totalH=cardsH+gap+ch;
            const topStart=Math.max(18,Math.round((H-totalH)/2));
            cardsWrap.style.top=topStart+'px';
            cy=topStart+cardsH+gap;
          }else if(sr){
            const overlapX=cx<sr.right+14&&cx+cw>sr.left-14;
            const overlapY=cy<sr.bottom+14&&cy+ch>sr.top-14;
            if(overlapX&&overlapY){
              if(sr.bottom+ch+26<=H-14)cy=Math.round(sr.bottom+26);
              else if(sr.top-ch-26>=14)cy=Math.round(sr.top-ch-26);
              else if(sr.right+cw+26<=W-14)cx=Math.round(sr.right+26);
              else if(sr.left-cw-26>=14)cx=Math.round(sr.left-cw-26);
            }
          }
          cx=clamp(cx,14,W-cw-14);
          cy=clamp(cy,14,H-ch-14);
          card.style.left=cx+'px';
          card.style.top=cy+'px';
        }else{
          card.style.left='50%';
          card.style.top='auto';
          card.style.bottom='14px';
          card.style.transform='translateX(-50%)';
        }

        const cr=card.getBoundingClientRect();
        if(hasCards&&W>720){
          const previews=Array.from(cardsWrap.children);
          const n=previews.length;
          previews.forEach((pv,pIdx)=>{
            const pr=pv.getBoundingClientRect();
            if(!pr.width)return;
            const startX=cr.left+cr.width*((pIdx+1)/(n+1));
            const startY=cr.top-7;
            const endX=pr.left+pr.width/2;
            const endY=pr.bottom+8;
            const bend=n===3&&pIdx===1?6:(pIdx<n/2?-12:12);
            appendArrow(startX,startY,endX,endY,bend);
          });
        }else if(sr){
          const gapAbove=cr.top-sr.bottom;
          const gapBelow=sr.top-cr.bottom;
          const gapLeft=cr.left-sr.right;
          const gapRight=sr.left-cr.right;
          const best=Math.max(gapAbove,gapBelow,gapLeft,gapRight);
          if(best>12){
            const targCx=sr.left+sr.width/2,targCy=sr.top+sr.height/2;
            let sx1,sy1,ex2,ey2;
            if(best===gapAbove){
              sx1=clamp(targCx,cr.left+32,cr.right-32);
              sy1=cr.top-8;
              ex2=clamp(sx1,sr.left+24,sr.right-24);
              ey2=sr.bottom+10;
            }else if(best===gapBelow){
              sx1=clamp(targCx,cr.left+32,cr.right-32);
              sy1=cr.bottom+8;
              ex2=clamp(sx1,sr.left+24,sr.right-24);
              ey2=sr.top-10;
            }else if(best===gapLeft){
              sx1=cr.left-8;
              sy1=clamp(targCy,cr.top+30,cr.bottom-30);
              ex2=sr.right+10;
              ey2=clamp(sy1,sr.top+20,sr.bottom-20);
            }else{
              sx1=cr.right+8;
              sy1=clamp(targCy,cr.top+30,cr.bottom-30);
              ex2=sr.left-10;
              ey2=clamp(sy1,sr.top+20,sr.bottom-20);
            }
            const dist=Math.hypot(ex2-sx1,ey2-sy1);
            appendArrow(sx1,sy1,ex2,ey2,Math.min(18,Math.max(8,dist*0.16)));
          }
        }
      }

      function renderStep(){
        const step=steps[idx];
        kickerEl.textContent=step.kicker;
        titleEl.textContent=step.title;
        descEl.textContent=step.desc;
        backBtn.hidden=idx===0;
        nextBtn.textContent=(idx===steps.length-1)?t('Hoàn tất'):t('Tiếp theo');
        counterEl.textContent=`STEP ${idx+1}/${steps.length}`;

        progEl.replaceChildren();
        for(let i=0;i<steps.length;i++){
          const seg=el('span');
          seg.className='xy-tour-seg'+(i<idx?' is-done':(i===idx?' is-active':''));
          progEl.append(seg);
        }

        cardsWrap.replaceChildren();
        const cards=Array.isArray(step.cards)?step.cards:[];
        cardsWrap.hidden=cards.length===0;
        const tilts=['-2.2deg','0.4deg','2.2deg'];
        cards.forEach((c,ci)=>{
          const box=el('div');box.className='xy-tour-preview';
          box.style.setProperty('--tilt',c.tilt||tilts[ci%tilts.length]);
          const hd=el('div');hd.className='xy-tour-preview-head';
          const tt=el('span',c.title);tt.className='xy-tour-preview-title';
          const bg=el('span',c.badge||'');bg.className='xy-tour-preview-badge';
          hd.append(tt,bg);
          const ds=el('p',c.desc);ds.className='xy-tour-preview-desc';
          box.append(hd,ds);
          cardsWrap.append(box);
        });

        const tgt=findVisibleTarget(step.target);
        if(tgt&&typeof tgt.scrollIntoView==='function'){
          try{tgt.scrollIntoView({block:'center',inline:'nearest',behavior:'instant'});}catch(_){}
        }
        requestAnimationFrame(layoutStep);
      }

      backBtn.onclick=()=>{if(idx>0){idx--;renderStep();}};
      nextBtn.onclick=()=>{if(idx<steps.length-1){idx++;renderStep();}else{closeTour(true);}};
      skipBtn.onclick=()=>closeTour(true);
      backdrop.onclick=()=>closeTour(true);
      const onTourKey=(e)=>{
        if(e.key==='Escape')closeTour(true);
        else if(e.key==='ArrowRight')nextBtn.click();
        else if(e.key==='ArrowLeft'&&idx>0)backBtn.click();
      };
      window.addEventListener('resize',layoutStep);
      window.addEventListener('scroll',layoutStep,true);
      window.addEventListener('keydown',onTourKey);
      renderStep();
    }
    window.__xyalliaStartTour=startInteractiveTour;

    labels();
    trigger.onclick=()=>{render();modal.showModal()};
    helpBtn.onclick=()=>{startInteractiveTour(curPath==='/dashboard'?'overview':'page');};
    mountUserBadge(tools);

    if(!document.documentElement.classList.contains('xy-embed')&&!document.documentElement.classList.contains('study-cinema-fullscreen')){
      setTimeout(()=>{
        if(document.querySelector('dialog[open]'))return;
        if(curPath==='/dashboard'){
          if(!read(TOUR_OV_KEY,''))startInteractiveTour('overview');
        }else if(PAGE_TOURS[curPath]){
          try{
            const pg=JSON.parse(read(TOUR_PG_KEY,'{}')||'{}')||{};
            if(!pg[curPath])startInteractiveTour('page');
          }catch(_){}
        }
      },520);
    }
  }
  const scrollTimers=new WeakMap();
  function markScrolling(target){
    const node=(!target||target===document||target===window||target===document.body)?root:target;
    if(!node||!node.classList)return;
    node.classList.add('xy-scrolling');
    const prev=scrollTimers.get(node);
    if(prev)clearTimeout(prev);
    scrollTimers.set(node,setTimeout(()=>{node.classList.remove('xy-scrolling');scrollTimers.delete(node)},900));
  }
  document.addEventListener('scroll',e=>markScrolling(e.target),{capture:true,passive:true});
  window.addEventListener('wheel',e=>{
    markScrolling(root);
    let cur=e.target;
    const hPane=cur&&cur.closest?cur.closest('.note-board,.note-table-wrap,.note-month-wrap,.note-timeline-wrap'):null;
    if(hPane&&hPane.scrollWidth>hPane.clientWidth+2&&Math.abs(e.deltaY)>Math.abs(e.deltaX)){
      const atTop=hPane.scrollTop<=0,atBot=hPane.scrollTop+hPane.clientHeight>=hPane.scrollHeight-1;
      if(hPane.scrollHeight<=hPane.clientHeight+2||(e.deltaY<0&&atTop)||(e.deltaY>0&&atBot)){
        hPane.scrollLeft+=e.deltaY;
        e.preventDefault();
      }
    }
    while(cur&&cur!==document.body&&cur!==root){
      if(cur.scrollHeight>cur.clientHeight+1||cur.scrollWidth>cur.clientWidth+1){markScrolling(cur);break}
      cur=cur.parentElement;
    }
  },{passive:false});
  window.addEventListener('mousemove',e=>{
    if(innerWidth-e.clientX<=22||innerHeight-e.clientY<=22)markScrolling(root);
    let cur=e.target;
    while(cur&&cur!==document.body&&cur!==root){
      const canY=cur.scrollHeight>cur.clientHeight+1;
      const canX=cur.scrollWidth>cur.clientWidth+1;
      if(canY||canX){
        const r=cur.getBoundingClientRect();
        const nearRight=canY&&r.right-e.clientX<=18&&r.right-e.clientX>=-4;
        const nearBottom=canX&&r.bottom-e.clientY<=18&&r.bottom-e.clientY>=-4;
        if(nearRight||nearBottom){markScrolling(cur);break}
      }
      cur=cur.parentElement;
    }
  },{passive:true});
  // Global Click-Outside-To-Close (without saving) for ALL <dialog> modals across the web
  let backdropDownDialog=null;
  function isOutsideDialog(e,dlg){
    const r=dlg.getBoundingClientRect();
    return e.clientX<r.left||e.clientX>r.right||e.clientY<r.top||e.clientY>r.bottom;
  }
  document.addEventListener('pointerdown',e=>{
    const dlg=e.target;
    backdropDownDialog=(dlg&&dlg.tagName==='DIALOG'&&dlg.open&&isOutsideDialog(e,dlg))?dlg:null;
  },true);
  document.addEventListener('click',e=>{
    const dlg=backdropDownDialog;
    backdropDownDialog=null;
    if(!dlg||e.target!==dlg||!dlg.open||!isOutsideDialog(e,dlg))return;
    // Do not close the dialog if a top-layer popover (color picker / choice dropdown / time picker) was open
    if(document.querySelector('.xy-color-popover:popover-open,.xy-choice-popover:popover-open,.time-popover:popover-open'))return;
    const cancelEvent=new Event('cancel',{cancelable:true});
    if(!dlg.dispatchEvent(cancelEvent))return;
    const closeBtn=dlg.querySelector('[data-close],.close,.pomo-dialog-close,#studyUploadClose,#studyYoutubeCancel,#closeSettings,#closeImport,#closeFoodSheet,#closeFoodEditor');
    if(closeBtn&&typeof closeBtn.click==='function'){closeBtn.click();return}
    dlg.close();
  },true);

  window.xyalliaNotify=function(detail){
    try{
      if(window.self!==window.top&&window.parent){
        window.parent.postMessage({type:'xyallia-notify',detail:detail||null},location.origin);
        return;
      }
    }catch(_){}
    window.dispatchEvent(new CustomEvent('xyallia:notify',{detail:detail||null}));
  };
  function _triggerNotifRefresh(){
    try{
      if(window.self!==window.top&&window.parent){
        window.parent.postMessage({type:'xyallia-refresh-notifications'},location.origin);
        return;
      }
    }catch(_){}
    window.dispatchEvent(new Event('xyallia:refresh-notifications'));
  }

  if(!window.__xyalliaByokFetchPatched&&typeof window.fetch==='function'){
    window.__xyalliaByokFetchPatched=true;
    const origFetch=window.fetch.bind(window);
    const NOTIF_PATHS=new Set(['/api/complete','/api/note','/api/gym/evidence']);
    window.fetch=function(input,init){
      let shouldRefreshNotif=false;
      let nextCallInit=init;
      try{
        const rawUrl=typeof input==='string'?input:(input&&typeof input.url==='string'?input.url:'');
        const resolved=new URL(rawUrl,location.href);
        if(resolved.origin===location.origin&&resolved.pathname.startsWith('/api/')){
          const method=String((init&&init.method)||(input&&input.method)||'GET').toUpperCase();
          if(method==='POST'&&NOTIF_PATHS.has(resolved.pathname)){
            shouldRefreshNotif=true;
          }
          const cfg=JSON.parse(localStorage.getItem('xyallia-ai-config-v1')||'{}');
          const key=typeof cfg.apiKey==='string'?cfg.apiKey.trim():'';
          if(key){
            const nextInit=Object.assign({},init||{});
            const hdrs=new Headers(nextInit.headers||(input&&input.headers)||undefined);
            if(!hdrs.has('X-User-AI-Key'))hdrs.set('X-User-AI-Key',key);
            if(cfg.provider&&!hdrs.has('X-User-AI-Provider'))hdrs.set('X-User-AI-Provider',String(cfg.provider).trim());
            if(cfg.model&&!hdrs.has('X-User-AI-Model'))hdrs.set('X-User-AI-Model',String(cfg.model).trim());
            if(cfg.baseUrl&&!hdrs.has('X-User-AI-Base-Url'))hdrs.set('X-User-AI-Base-Url',String(cfg.baseUrl).trim());
            nextInit.headers=hdrs;
            nextCallInit=nextInit;
          }
        }
      }catch(_){}
      const req=origFetch(input,nextCallInit);
      if(shouldRefreshNotif&&req&&typeof req.then==='function'){
        req.then(res=>{if(res&&res.ok)_triggerNotifRefresh()}).catch(()=>{});
      }
      return req;
    };
  }
  if(document.readyState==='loading')document.addEventListener('DOMContentLoaded',setup);else setup();
})();
