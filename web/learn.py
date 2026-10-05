"""Learn & Roadmap exploration module for Xyallia.
Combines detailed career tracks from roadmap.sh, open knowledge mindmaps from learn-anything.xyz,
and curated free resources/books from server library.
"""
from __future__ import annotations

import re
import unicodedata
from urllib.parse import quote

import discord
from discord import app_commands
from discord.ext import commands

from db.database import search_curated_resources


def _slugify(text: str) -> str:
    s = unicodedata.normalize("NFKD", text)
    s = "".join(c for c in s if not unicodedata.combining(c)).lower()
    s = re.sub(r"[^\w\s-]", "", s)
    return re.sub(r"[-\s]+", "-", s).strip("-")


PRESET_ROADMAPS = {
    "python": {
        "title": "Python Developer",
        "category": "Lập trình & Kỹ thuật",
        "description": "Lộ trình từ cơ bản đến xây dựng ứng dụng, tự động hóa và xử lý dữ liệu với Python.",
        "steps": [
            "1. Cú pháp nền tảng: Biến, Kiểu dữ liệu, Vòng lặp, Hàm (Functions)",
            "2. Nâng cao: Lập trình hướng đối tượng (OOP), List Comprehensions, Error Handling",
            "3. Môi trường & Gói: Quản lý môi trường ảo (venv, poetry) & cài đặt thư viện (pip)",
            "4. Ứng dụng thực tế: Bất đồng bộ (`asyncio`), Làm việc với REST APIs & CSDL (SQLite/PostgreSQL)"
        ],
        "roadmap_slug": "python",
        "learn_anything_slug": "python",
        "docs_url": "https://docs.python.org/3/tutorial/",
        "free_guides": "• [CS50P Harvard](https://cs50.harvard.edu/python/)\n• [Automate the Boring Stuff](https://automatetheboringstuff.com/)",
    },
    "frontend": {
        "title": "Frontend Web Developer",
        "category": "Lập trình Web",
        "description": "Lộ trình xây dựng giao diện web người dùng hiện đại, chuẩn SEO và tối ưu trải nghiệm.",
        "steps": [
            "1. HTML5 ngữ nghĩa, CSS3 hiện đại (Flexbox, Grid, Responsive Design)",
            "2. JavaScript ES6+ (DOM manipulation, Fetch API, Async/Await, Events)",
            "3. Công cụ & Quản lý mã nguồn: Git, GitHub, npm, pnpm & Vite",
            "4. Frontend Framework (React / Vue / Svelte) & Quản lý trạng thái (State)"
        ],
        "roadmap_slug": "frontend",
        "learn_anything_slug": "web-development",
        "docs_url": "https://developer.mozilla.org/vi/docs/Learn",
        "free_guides": "• [The Odin Project](https://www.theodinproject.com/)\n• [FreeCodeCamp Responsive Web](https://www.freecodecamp.org/)",
    },
    "backend": {
        "title": "Backend Web Developer",
        "category": "Lập trình Hệ thống",
        "description": "Lộ trình xây dựng máy chủ, thiết kế APIs, xử lý cơ sở dữ liệu và bảo mật kiến trúc.",
        "steps": [
            "1. Mạng & Giao thức: HTTP/HTTPS, RESTful APIs, WebSockets, DNS",
            "2. Ngôn ngữ Backend: Python, Node.js, Go, hoặc Java",
            "3. Cơ sở dữ liệu: Quan hệ (PostgreSQL/MySQL) & Caching/NoSQL (Redis, MongoDB)",
            "4. Xác thực & Bảo mật: JWT, OAuth2, Hashing, CI/CD Deployment"
        ],
        "roadmap_slug": "backend",
        "learn_anything_slug": "backend-development",
        "docs_url": "https://developer.mozilla.org/en-US/docs/Learn/Server-side",
        "free_guides": "• [Full Stack Open](https://fullstackopen.com/)\n• [roadmap.sh Backend](https://roadmap.sh/backend)",
    },
    "ai": {
        "title": "Trí tuệ Nhân tạo & Machine Learning",
        "category": "Data Science & AI",
        "description": "Lộ trình tiếp cận Trí tuệ Nhân tạo, xử lý dữ liệu và xây dựng mô hình học máy.",
        "steps": [
            "1. Toán nền tảng: Đại số tuyến tính, Vi tích phân, Xác suất thống kê",
            "2. Xử lý dữ liệu với Python: NumPy, Pandas, Matplotlib, Seaborn",
            "3. Học máy cổ điển (Supervised / Unsupervised) với Scikit-Learn",
            "4. Học sâu (Deep Learning), PyTorch & Mô hình ngôn ngữ lớn (LLMs)"
        ],
        "roadmap_slug": "ai-data-scientist",
        "learn_anything_slug": "machine-learning",
        "docs_url": "https://scikit-learn.org/stable/tutorial/index.html",
        "free_guides": "• [Fast.ai Practical Deep Learning](https://course.fast.ai/)\n• [CS50 AI with Python](https://cs50.harvard.edu/ai/)",
    },
    "devops": {
        "title": "DevOps & Cloud Engineer",
        "category": "Hạ tầng & Đám mây",
        "description": "Lộ trình vận hành hệ thống, tự động hóa đóng gói ứng dụng và điều phối đám mây.",
        "steps": [
            "1. Hệ điều hành Linux, Bash Shell Scripting & Mạng cơ bản",
            "2. Quản lý mã nguồn & Tự động hóa CI/CD (GitHub Actions, GitLab CI)",
            "3. Ảo hóa & Đóng gói container (Docker, Docker Compose)",
            "4. Điều phối container (Kubernetes) & Hạ tầng đám mây (AWS / GCP / Cloudflare)"
        ],
        "roadmap_slug": "devops",
        "learn_anything_slug": "devops",
        "docs_url": "https://docs.docker.com/get-started/",
        "free_guides": "• [Linux Journey](https://linuxjourney.com/)\n• [roadmap.sh DevOps](https://roadmap.sh/devops)",
    },
    "gym": {
        "title": "Rèn luyện Thể chất & Gym",
        "category": "Sức khỏe & Đời sống",
        "description": "Lộ trình xây dựng cơ bắp, tăng cường sức mạnh và duy trì thể lực khoa học.",
        "steps": [
            "1. Dinh dưỡng nền tảng: Tính TDEE, Calorie Deficit/Surplus, Nạp đủ Protein (1.6–2.2g/kg)",
            "2. Kỹ thuật động tác căn bản: Compound Lifts (Squat, Deadlift, Bench Press) / Calisthenics",
            "3. Phân chia lịch tập khoa học (Push-Pull-Legs hoặc Upper-Lower) & Quá tải tăng tiến",
            "4. Phục hồi: Giấc ngủ 7-8h mỗi đêm, giãn cơ và quản lý chấn thương"
        ],
        "roadmap_slug": "",
        "learn_anything_slug": "fitness",
        "docs_url": "https://thefitness.wiki/",
        "free_guides": "• [The Fitness Wiki](https://thefitness.wiki/)\n• [Hybrid Calisthenics](https://www.hybridcalisthenics.com/)",
    },
    "english": {
        "title": "Tự học Tiếng Anh Giao tiếp & Học thuật",
        "category": "Ngôn ngữ",
        "description": "Lộ trình phát triển 4 kỹ năng tiếng Anh tự nhiên không áp lực ngữ pháp khô khan.",
        "steps": [
            "1. Ngữ âm chuẩn: Bảng phiên âm quốc tế (IPA), Trọng âm & Nối âm",
            "2. Vốn từ cốt lõi: 3000 từ vựng Oxford theo ngữ cảnh (Spaced Repetition / Anki)",
            "3. Đầu vào dễ hiểu (Comprehensible Input): Nghe Podcast, xem video có phụ đề tiếng Anh",
            "4. Đầu ra tự nhiên: Luyện nói shadowing và viết nhật ký ngắn hàng ngày"
        ],
        "roadmap_slug": "",
        "learn_anything_slug": "languages",
        "docs_url": "https://dictionary.cambridge.org/",
        "free_guides": "• [BBC Learning English](https://www.bbc.co.uk/learningenglish)\n• [EngVid Free Video Lessons](https://www.engvid.com/)",
    },
}

# Alias map for easy search
KEYWORD_MAP = {
    "py": "python", "python3": "python",
    "web": "frontend", "fe": "frontend", "html": "frontend", "css": "frontend", "js": "frontend", "javascript": "frontend", "react": "frontend",
    "be": "backend", "node": "backend", "nodejs": "backend", "server": "backend",
    "ml": "ai", "datascience": "ai", "machine learning": "ai", "deeplearning": "ai",
    "cloud": "devops", "docker": "devops", "k8s": "devops", "kubernetes": "devops",
    "thehinh": "gym", "fitness": "gym", "calisthenics": "gym",
    "tienganh": "english", "anhvan": "english", "ielts": "english", "toeic": "english",
}


class Learn(commands.Cog):
    @commands.hybrid_command(
        name="learn",
        aliases=["roadmap", "lotrinh"],
        description="Tra cứu lộ trình học tập kết hợp Roadmap.sh, Learn Anything và tài nguyên miễn phí"
    )
    @app_commands.describe(
        topic="Chủ đề muốn học (Ví dụ: python, frontend, backend, ai, devops, gym, english...)"
    )
    @commands.cooldown(1, 5, commands.BucketType.user)
    async def learn(self, ctx: commands.Context, topic: str = "python"):
        await ctx.defer(ephemeral=False)
        guild_id = getattr(ctx.guild, "id", 0) if ctx.guild else 0
        clean_topic = topic.strip().lower()
        key = KEYWORD_MAP.get(clean_topic, clean_topic)

        # 1. Resolve Data (Preset or Dynamic)
        if key in PRESET_ROADMAPS:
            data = PRESET_ROADMAPS[key]
            title = data["title"]
            category = data["category"]
            desc = data["description"]
            steps = data["steps"]
            roadmap_url = f"https://roadmap.sh/{data['roadmap_slug']}" if data.get("roadmap_slug") else None
            learn_url = f"https://learn-anything.xyz/{data['learn_anything_slug']}"
            docs_url = data["docs_url"]
            free_guides = data["free_guides"]
        else:
            slug = _slugify(clean_topic) or "knowledge"
            title = topic.strip().title()
            category = "Khám phá Tri thức Tự do"
            desc = f"Lộ trình và mạng lưới tài nguyên tuyển chọn cho chủ đề **{title}**."
            steps = [
                f"1. Nhập môn & Khái niệm cốt lõi của {title}",
                f"2. Thực hành kiến thức nền tảng và bài tập nhỏ",
                f"3. Xây dựng dự án hoặc áp dụng vào đời sống hàng ngày",
                f"4. Đọc tài liệu chuyên sâu và kết nối cộng đồng"
            ]
            roadmap_url = f"https://roadmap.sh/{slug}"
            learn_url = f"https://learn-anything.xyz/{slug}"
            docs_url = f"https://www.google.com/search?q={quote(title + ' official documentation free')}"
            free_guides = f"• [Google Books / Tài liệu mở](https://www.google.com/search?q={quote(title + ' free tutorial guide')})"

        # 2. Check if server library has matching books
        server_books = await search_curated_resources(guild_id, kind="book", query=clean_topic, limit=2)

        # 3. Build Embed
        embed = discord.Embed(
            title=f"🧠 LỘ TRÌNH HỌC TẬP: {title.upper()}",
            description=f"*{desc}*\n**Chuyên mục:** `{category}` · Tuyển chọn bởi Roadmap.sh & Learn Anything",
            color=discord.Colour(0x57F287),
        )

        steps_text = "\n".join(f"• **{s}**" if s.startswith("1.") else f"• {s}" for s in steps)
        embed.add_field(name="📌 Các chặng rèn luyện cốt lõi", value=steps_text, inline=False)

        res_text = f"{free_guides}\n• [Tài liệu chính thức Docs]({docs_url})"
        if server_books:
            b_lines = [f"• Sách Server: [{b['title']}]({b['url']})" for b in server_books]
            res_text += "\n" + "\n".join(b_lines)
        embed.add_field(name="📚 Nguồn học miễn phí 100% (Không bẫy phí)", value=res_text, inline=False)

        embed.set_footer(
            text="💡 Kỷ luật mỗi ngày: Dùng /done study để ghi nhận tiến độ vào Streak và Dashboard!"
        )

        # 4. Interactive Links View
        view = discord.ui.View(timeout=None)
        if roadmap_url:
            view.add_item(discord.ui.Button(label="Chi tiết (Roadmap.sh)", url=roadmap_url, style=discord.ButtonStyle.link, emoji="🗺️"))
        view.add_item(discord.ui.Button(label="Bản đồ mở (Learn Anything)", url=learn_url, style=discord.ButtonStyle.link, emoji="🌐"))
        view.add_item(discord.ui.Button(label="Tài liệu gốc (Docs)", url=docs_url, style=discord.ButtonStyle.link, emoji="📖"))
        view.add_item(discord.ui.Button(label="Kho sách Server (/book)", url=f"https://www.google.com/search?q={quote(title + ' sách ebook hay')}", style=discord.ButtonStyle.link, emoji="📚"))

        await ctx.send(embed=embed, view=view)


async def setup(bot: commands.Bot):
    await bot.add_cog(Learn())
