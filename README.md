# Xyallia Study & Discord Growth Companion

![Python](https://img.shields.io/badge/python-3.11%2B-blue)
![discord.py](https://img.shields.io/badge/discord.py-2.4%2B-blue)
![Extension](https://img.shields.io/badge/Chrome%20Extension-MV3-cyan)
![License: MIT](https://img.shields.io/badge/license-MIT-green)

Nền tảng học tập & rèn luyện thói quen cộng đồng **Mã nguồn mở (MIT License)** gồm 2 phần tách biệt nhưng đồng bộ mượt mà:
1. **Chrome / Edge Extension (`extension/`):** Chạy **độc lập 100%** không cần tài khoản Discord — dịch phụ đề & thuyết minh video (YouTube, Douyin, Bilibili...), bộ đếm Pomodoro, ghi chú nhanh, nhạc nền tập trung. Có tùy chọn gắn Token `/db` để đồng bộ giờ học & Streak về server Discord riêng (BYOS).
2. **Discord Bot + Web Studio (`main.py`, `cogs/`, `web/`):** Quản lý Streak, Calendar, Study With Me (Dynamic Island + Picture-in-Picture), PDF Reflow & Video Translate Studio, Note & Notepad.

---

## 1. Cài đặt Chrome Extension (Không cần Discord cũng dùng được)

1. Tải mã nguồn về máy (hoặc giải nén bản release).
2. Mở Chrome / Edge / Brave → gõ vào thanh địa chỉ: `chrome://extensions/`
3. Bật **Developer mode** (Chế độ dành cho nhà phát triển) ở góc trên bên phải.
4. Nhấn **Load unpacked** (Tải tiện ích đã giải nén) → chọn thư mục `extension/` trong dự án.
5. Ghim biểu tượng **Xyallia Study** lên thanh công cụ:
   - Tab **Dịch Video:** Bật phụ đề song ngữ + thuyết minh tiếng Việt (dùng API Key cá nhân lưu cục bộ tại `chrome.storage.local`).
   - Tab **Pomodoro / Note / Nhạc:** Chạy ngay trên máy, hoàn toàn không liên hệ server ngoài.
   - *(Tùy chọn)* Tab **Nhạc & Discord → Đồng bộ Discord:** Dán link `/study?token=...` từ lệnh `/db` trên Discord để cộng giờ học về server của bạn.

---

## 2. Tạo Bot Discord & Link kéo Bot về Server riêng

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

## 3. Chạy Local Server (Trên máy tính cá nhân)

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
- `GUILD_ID=...` (ID server Discord của bạn)
- `GEMINI_API_KEY=...` (hoặc Groq / OpenRouter / DeepSeek để bật tính năng dịch & AI trợ lý)
- Giữ `ENABLE_ENTERTAINMENT_COGS=0` và `ENABLE_VOICE_MUSIC_BOT=0` để chạy gọn phần lõi học tập.

Chạy bot + web server:
```bash
python main.py
```
- Mở trình duyệt tại `http://127.0.0.1:8080` hoặc gõ lệnh `/db` trên Discord để lấy đường dẫn cá nhân có token.

---

## 4. Deploy lên Cloud VPS (Khi thuê máy chủ web & dùng tên miền thật)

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
GUILD_ID=your_guild_id
DASHBOARD_HOST=127.0.0.1
DASHBOARD_PORT=8080
DASHBOARD_PUBLIC_URL=https://study.domain.com
DASHBOARD_SECRET=mot_chuoi_ngau_nhien_dai_it_nhat_32_ky_tu
ENABLE_ENTERTAINMENT_COGS=0
ENABLE_VOICE_MUSIC_BOT=0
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

## 5. Cấu trúc chính & Giấy phép (MIT)

- `extension/` — Chrome / Edge Extension (Manifest V3).
- `main.py`, `start_all.py`, `config.py` — Điểm khởi chạy Bot và cấu hình biến môi trường.
- `cogs/` — Các module Discord cốt lõi (`panel_hub`, `voice_creator`, `reminder_scheduler`, `streak`, `calendar_sync`, `ai_analyst`).
- `web/` — Web Dashboard, Study Room, Dynamic Island Player, Note/Notepad, Calendar, PDF Reflow & Video Translate Studio.
- `db/`, `utils/`, `tests/` — SQLite migrations, AI router, kiểm thử tự động (`python -m unittest`).

> **Bảo mật trước khi push GitHub:** Tuyệt đối kiểm tra `git status` để chắc chắn `.env`, `.dashboard_secret`, `*.db`, `*.sqlite`, `cookies.txt` và file `.log` đang được `.gitignore` chặn.

Phát hành theo **[MIT License](LICENSE)** — bạn được tự do sử dụng, chỉnh sửa, self-host hoặc phát triển tiếp với điều kiện giữ lại thông báo bản quyền trong file `LICENSE`.
