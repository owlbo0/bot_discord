# 🚀 Discord Community Growth Bot

![Python Version](https://img.shields.io/badge/python-3.11%2B-blue)
![Discord.py](https://img.shields.io/badge/discord.py-2.4%2B-blue)
![License](https://img.shields.io/badge/license-MIT-green)

A powerful, asynchronous Discord bot designed to manage and track community growth challenges. Built with a modern Python stack, this bot features dynamic image rendering for visual schedules, interactive UI components, and automated background jobs.

## ✨ Core Features

### Tìm sách từ nguồn cộng đồng

`/book add: https://dtv-ebook.com.vn/` đăng ký tên miền làm nguồn tìm sách.
Thêm link một cuốn sách trên website cũng tự đăng ký tên miền đó; các link đã lưu trước đây vẫn dùng được.
`/book query: Kỳ án ánh trăng` tìm song song Open Library và chỉ mục web của các tên miền trong kho server.
Bot trả tối đa 5 link khớp tên, kiểm tra tên miền, và giữ link Open Library nếu có.
Nguồn của server khác không được đưa vào tìm kiếm; nguồn chung có guild_id `0` được dùng chung.

Để bật tìm sách **chưa lưu link** trên website cộng đồng, đặt `BRAVE_SEARCH_API_KEY` trong `.env`
và khởi động lại bot. Tạo key tại https://api-dashboard.search.brave.com/.
Bot dùng Brave Web Search API, không cần website cho phép bot tải trang trực tiếp.
Không có key thì bot vẫn tìm link đã lưu và Open Library, đồng thời báo chức năng tìm website chưa bật.
Lỗi hoặc giới hạn dịch vụ được báo là kết quả chưa đầy đủ, không đồng nghĩa sách không tồn tại.
Kết quả phụ thuộc trang đã được chỉ mục và tên sách khớp truy vấn; chưa tự ánh xạ tên dịch giữa các ngôn ngữ.
Bot không tự lưu các kết quả tìm được vào kho và không tự tải file sách.

- **📊 Dynamic Stats Cards:** Generates personalized, Statbot-style progress cards using `Pillow`. Includes daily/weekly completion rates, progress bars, and a 7-day trend line chart.
- **📅 Visual Busy Calendar:** Users can set their busy schedules through an interactive, generated calendar image paired with Discord Dropdown menus.
- **🎯 Categorized Missions:** Dynamic task management categorized into **Learn (📚)** and **Gym (💪)**.
- **⏰ Automated Reminders:** Background cron jobs ping users every 30 minutes if they haven't completed their daily tasks.
- **🏆 Leaderboard & Reporting:** Comprehensive challenge tracking with automated final reports and streak counting.

---

## 🏗️ System Architecture

The bot is designed as a modular, asynchronous microservice.

```mermaid
graph TD
    User((Discord User)) -->|Slash Commands & UI| Entry[main.py]
    
    subgraph Core Modules
        Entry -->|Loads| Cogs(Cogs: missions, streak, busy, calendar)
        Cogs -->|Generates UI| Render[Image Rendering<br/>utils/stats_card.py<br/>utils/calendar_image.py]
    end
    
    subgraph Data Layer
        Cogs -->|Async R/W| DB[(SQLite Database<br/>aiosqlite)]
    end
    
    subgraph Background Tasks
        Cron[APScheduler] -->|Query Incomplete| DB
        Cron -->|Auto Ping| User
    end
    
    Render -->|Returns PNG| User
```

### 🗄️ Database Design (SQLite)
To ensure data integrity and easy expansion, the database is normalized:
- `categories` & `category_tasks`: Stores challenge types (Learn/Gym) and specific tasks.
- `busy_slots`: Records specific unavailable hours for users.
- `daily_task_completion`: Tracks many-to-many relationships between users, tasks, and calendar dates.

---

## 🛠️ Tech Stack & Design Decisions

- **Framework:** `discord.py` (Fully asynchronous API wrapper).
- **Database:** `aiosqlite` (Chosen over standard sqlite3 to prevent blocking the asyncio event loop during I/O operations).
- **Image Processing:** `Pillow` (Used to render complex UI/UX elements like charts and calendars that Discord's native Embeds cannot support).
- **Task Scheduling:** `APScheduler` (Manages background cron jobs without interfering with the Discord gateway connection).

---

## 🚀 Installation & Setup

1. **Clone the repository:**
   ```bash
   git clone https://github.com/yourusername/discord-growth-bot.git
   cd discord-growth-bot
   ```

2. **Set up virtual environment & dependencies:**
   ```bash
   python -m venv venv
   source venv/bin/activate  # On Windows use `venv\Scripts\activate`
   pip install -r requirements.txt
   ```

3. **Environment Variables:**
   Copy the example config and add your Discord Bot Token:
   ```bash
   cp .env.example .env
   ```

4. **Run the bot:**
   The SQLite database will automatically initialize on the first run.
   ```bash
   python main.py
   ```
