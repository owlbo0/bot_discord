# Xyallia Study & Discord Growth Companion

![Python](https://img.shields.io/badge/python-3.11%2B-blue)
![discord.py](https://img.shields.io/badge/discord.py-2.4%2B-blue)
![License: MIT](https://img.shields.io/badge/license-MIT-green)

Nền tảng học tập & rèn luyện thói quen cộng đồng **Mã nguồn mở (MIT License)** gồm **Discord Bot + Web Studio (`main.py`, `cogs/`, `web/`)**: quản lý Streak, Calendar, Study With Me (Dynamic Island + Picture-in-Picture), PDF Reflow & Video Translate Studio, Note, Notepad và Gacha Đồ ăn / Bài tập.

---

## Dùng thử nhanh (Live Demo & Bot Cú)

- **Link Demo Web (không cần Discord):** https://botdiscord-production-b763d415.up.railway.app/demo
  *(Mỗi lượt mở `/demo` tạo sẵn 1 sandbox `Demo Guest` riêng biệt để trải nghiệm Dashboard, Streak, Calendar, Study, Note, Notepad, Translate và Gacha mà không đụng dữ liệu người khác).*
- **Link mời Bot Cú vào Server Discord để test:** https://discord.com/oauth2/authorize?client_id=1541906968955064400&permissions=8&integration_type=0&scope=bot+applications.commands
  - Sau khi mời bot: chủ server gõ `/setup` để tạo nhóm kênh học tập, thành viên gõ `/join` (nếu muốn tham gia bảng Streak) và `/db` để mở web cá nhân.

> **Lưu ý hiệu năng bản dùng thử:** Bot Cú và trang Web Demo hiện đang chạy trên gói **host miễn phí (Railway Free/Trial, tài nguyên giới hạn)** nên có thể bị chậm hoặc lag nếu nhiều người truy cập / quay media cùng một lúc. Để dùng mượt mà và ổn định cho cộng đồng đông người, bạn nên tự host trên VPS riêng theo hướng dẫn bên dưới.

---

## Điểm mạnh & Điểm yếu của dự án

### Điểm mạnh
- **Trọn bộ All-in-One cho cộng đồng học tập:** Kết hợp Discord Bot (phòng thoại tạm TempVoice, tính giờ Study/Gym, Streak, nhắc lịch) với Web Studio (Dashboard biểu đồ, Calendar, Study With Me Dynamic Island + PiP, Note, Notepad vẽ tay/PDF, Dịch tài liệu AI, Gacha thực đơn & bài tập) trong cùng một codebase Python gọn nhẹ.
- **Hỗ trợ đa Server (Multi-Guild):** Cấu hình `/setup`, kênh thông báo, `/calendar_link`, tắt nhắc `/end`, challenge, danh sách `/join` và bảng Rank/Leaderboard đều tách riêng theo từng `guild_id`; tiến độ cá nhân `/db` đồng bộ xuyên suốt theo `discord_id`.
- **Tối ưu chi phí AI (BYOK):** Hỗ trợ người dùng tự nhập API Key cá nhân (Gemini, Groq, OpenRouter, DeepSeek) ngay trên trình duyệt và tự động fallback giữa các provider.
- **Triển khai cực đơn giản:** Không cần cài PostgreSQL hay Redis — chỉ cần Python 3.11+, `ffmpeg` và một file SQLite (chế độ WAL) hoặc chạy thẳng qua `Dockerfile`.

### Điểm yếu / Hạn chế hiện tại
- **Đồng bộ chéo tài khoản khi cùng 1 người ở nhiều server:** Do tiến độ thói quen gắn theo `discord_id` để dùng chung một không gian `/db`, nếu cùng 1 thành viên tham gia nhiều server dùng chung 1 con bot công cộng thì giờ học và chuỗi Streak của họ vẫn tính chung theo tài khoản Discord đó (cấu hình kênh, lịch `/calendar_link`, `/end`, challenge và Rank vẫn tách riêng từng server).
- **Nhạc nền trên Study Web phụ thuộc `yt-dlp`:** Khi chạy trên IP máy chủ Cloud/VPS, YouTube đôi lúc yêu cầu xác minh bot hoặc thay đổi luồng tải (cần cập nhật `yt-dlp` hoặc nạp `cookies.txt`).
- **Tốc độ & hạn mức AI phụ thuộc API Key:** Các tính năng dịch thuật / chấm ảnh Gym phụ thuộc hạn mức free-tier hoặc key của người vận hành.
- **SQLite đơn node:** Chạy mượt cho server nhỏ–vừa (~100–300 thành viên), nhưng chưa phù hợp để scale ngang nhiều container song song.

---

## 1. Tạo Bot Discord & Link kéo Bot về Server riêng

Mỗi chủ cộng đồng tự tạo ứng dụng Bot riêng để nắm toàn quyền token và dữ liệu:

1. Truy cập [Discord Developer Portal](https://discord.com/developers/applications) → bấm **New Application** → đặt tên bot.
2. Vào mục **Bot**:
   - Bấm **Reset Token** → sao chép chuỗi token để dán vào `DISCORD_TOKEN` trong `.env`.
   - Cuộn xuống bật **Presence / Server Members Intent** và **Message Content Intent** (bắt buộc để đọc lệnh và theo dõi thành viên).
3. Vào mục **OAuth2 → URL Generator**:
   - Tick vào **Scopes:** `bot` và `applications.commands`.
   - Tick vào **Bot Permissions:** `Send Messages`, `Embed Links`, `Attach Files`, `Read Message History`, `Manage Channels` (cho TempVoice), `Connect`, `Speak`.
   - Copy **Generated URL** ở cuối trang → gửi/mở link đó để kéo Bot vào Server Discord của bạn.

---

## 2. Chạy Local Server (Trên máy tính cá nhân)

Yêu cầu: Python `>= 3.11`, `git`, `ffmpeg` (và `cloudflared` nếu muốn mở link Quick Tunnel cho bạn bè trong server).

```bash
# 1. Clone repo về máy
git clone <URL-repo-GitHub-của-bạn>
cd bot_discord

# 2. Cài thư viện Python
python -m pip install -r requirements.txt

# 3. Tạo file cấu hình từ mẫu (KHÔNG commit file .env lên GitHub!)
cp .env.example .env
```

Mở `.env` điền tối thiểu:
- `DISCORD_TOKEN=...`
- `GUILD_ID=0` (để `0` dùng đa server toàn cục, hoặc điền ID server riêng nếu chỉ muốn sync lệnh trong 1 server)
- `GEMINI_API_KEY=...` (hoặc Groq / OpenRouter / DeepSeek để bật tính năng dịch & AI trợ lý)
- Giữ `ENABLE_ENTERTAINMENT_COGS=0` để chạy gọn phần lõi học tập.

Chạy bot + web server:
```bash
python main.py
```
- Mở trình duyệt tại `http://127.0.0.1:8080` hoặc gõ lệnh `/db` trên Discord để lấy đường dẫn cá nhân có token.

---

## 2.5 Deploy miễn phí trên Railway (Giữ dữ liệu vĩnh viễn với Turso Cloud)

Khi chạy trên Railway gói Free/Trial (không có Persistent Volume trả phí), ổ đĩa của container sẽ bị xóa sạch mỗi lần push code hoặc restart. Để không bị reset mục tiêu, streak và lịch sử học tập:

1. Đăng ký tài khoản miễn phí tại **[Turso](https://turso.tech)** -> **Create Database** -> chọn region gần nhất (ví dụ Singapore/Tokyo).
2. Lấy **Database URL** (`libsql://...turso.io` hoặc `https://...turso.io`) và tạo **Database Auth Token** (Read & Write).
3. Vào **Railway -> Service -> Variables** và thêm đủ các biến sau:
   - `TURSO_DATABASE_URL`: dán URL từ Turso
   - `TURSO_AUTH_TOKEN`: dán token từ Turso
   - `DASHBOARD_SECRET`: một chuỗi ngẫu nhiên cố định ≥ 32 ký tự (tránh hết hạn token `/db` cũ sau khi redeploy)
4. Khi cả `TURSO_DATABASE_URL` và `TURSO_AUTH_TOKEN` được đặt, bot và Web Studio sẽ tự động đồng bộ toàn bộ bảng SQLite qua Turso Cloud thay vì lưu file cục bộ.

---

## 3. Deploy lên Cloud VPS (Khi thuê máy chủ web & dùng tên miền thật)

Khi chạy công khai trên VPS (Ubuntu 22.04/24.04) với domain thật (ví dụ `https://study.domain.com`), **KHÔNG dùng Quick Tunnel (`start_all.py`)** mà chạy trực tiếp worker + Reverse Proxy HTTPS:

### Bước A: Chuẩn bị môi trường VPS
```bash
sudo apt update && sudo apt install -y python3 python3-venv python3-pip ffmpeg caddy
git clone <URL-repo-GitHub-của-bạn> /opt/xyallia-bot
cd /opt/xyallia-bot
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
cp .env.example .env
```

Trong `/opt/xyallia-bot/.env`, cấu hình chuẩn Production:
```env
DISCORD_TOKEN=your_bot_token
GUILD_ID=0
DASHBOARD_HOST=127.0.0.1
DASHBOARD_PORT=8080
DASHBOARD_PUBLIC_URL=https://study.domain.com
DASHBOARD_SECRET=mot_chuoi_ngau_nhien_dai_it_nhat_32_ky_tu
ENABLE_ENTERTAINMENT_COGS=0
```

### Bước B: Chạy nền bằng `systemd` (`/etc/systemd/system/xyallia.service`)
```ini
[Unit]
Description=Xyallia Study Bot & Web Dashboard
After=network.target

[Service]
Type=simple
WorkingDirectory=/opt/xyallia-bot
ExecStart=/opt/xyallia-bot/.venv/bin/python main.py --bot-worker
Restart=always
RestartSec=5

[Install]
WantedBy=multi-user.target
```

Kích hoạt dịch vụ:
```bash
sudo systemctl daemon-reload
sudo systemctl enable --now xyallia
```

### Bước C: Cấp HTTPS miễn phí bằng Caddy (`/etc/caddy/Caddyfile`)
Trỏ DNS bản ghi `A` của `study.domain.com` về IP VPS, rồi cấu hình Caddy:
```caddy
study.domain.com {
    reverse_proxy 127.0.0.1:8080
}
```
Khởi động lại Caddy: `sudo systemctl reload caddy`. Web lúc này chạy HTTPS cố định tại `https://study.domain.com`, không còn bị trễ DNS hay đổi link mỗi lần restart như Quick Tunnel.

---

## 4. Cấu trúc chính & Giấy phép (MIT)

- `main.py`, `start_all.py`, `config.py` — Điểm khởi chạy Bot và cấu hình biến môi trường.
- `cogs/` — Các module Discord cốt lõi (`panel_hub`, `voice_creator`, `reminder_scheduler`, `streak`, `calendar_sync`, `ai_analyst`).
- `web/` — Web Dashboard, Study Room, Dynamic Island Player, Note/Notepad, Calendar, PDF Reflow & Video Translate Studio.
- `db/`, `utils/`, `tests/` — SQLite migrations, AI router, kiểm thử tự động (`python -m unittest`).

> **Bảo mật trước khi push GitHub:** Tuyệt đối kiểm tra `git status` để chắc chắn `.env`, `.dashboard_secret`, `*.db`, `*.sqlite`, `cookies.txt` và file `.log` đang được `.gitignore` chặn.

Phát hành theo **[MIT License](LICENSE)** — bạn được tự do sử dụng, chỉnh sửa, self-host hoặc phát triển tiếp với điều kiện giữ lại thông báo bản quyền trong file `LICENSE`.
