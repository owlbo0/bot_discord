"""AI Analyst Cog powered by Multi-Provider AI Router & DuckDuckGo Search (RAG) with Word-style Math Rendering."""
import asyncio
import io
import os
import re
import time
from collections import OrderedDict

import aiohttp
import discord
from discord import app_commands
from discord.ext import commands

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

from config import local_now
from utils.ai_router import (
    AIError,
    complete_text,
    get_cached_response,
    make_cache_key,
    normalize_cache_query,
    reserve_user_quota,
    set_cached_response,
)


class AnalystError(Exception):
    pass


def _fetch_web_results(query: str, max_results: int = 4) -> list[dict]:
    """Tìm kiếm web/tin tức nhẹ qua ddgs (chạy trong worker thread)."""
    try:
        from ddgs import DDGS
    except ImportError:
        try:
            from duckduckgo_search import DDGS
        except ImportError:
            return []

    try:
        # Ưu tiên tìm tin tức mới trước
        results = list(DDGS().news(query, max_results=max_results))
        if not results:
            results = list(DDGS().text(query, max_results=max_results))
        return results
    except Exception:
        return []


async def search_web_async(query: str, max_results: int = 4) -> list[dict]:
    """Chạy tìm kiếm bất đồng bộ không làm block Discord event loop."""
    return await asyncio.to_thread(_fetch_web_results, query, max_results)


def format_web_data(results: list[dict]) -> tuple[str, list[str]]:
    """Đóng gói kết quả web thành ngữ cảnh (Context) và danh sách trích nguồn."""
    snippets = []
    sources = []
    for i, r in enumerate(results, 1):
        title = r.get("title") or "Nguồn tin tức"
        url = r.get("url") or r.get("href") or ""
        body = r.get("body") or ""
        snippets.append(f"[{i}] Tiêu đề: {title}\nNội dung tóm tắt: {body}\nLink: {url}")
        if url:
            sources.append(f"[{i}] {discord.utils.escape_markdown(title)} — <{url}>")
    return "\n\n".join(snippets), sources


def process_math_in_response(text: str) -> tuple[str, io.BytesIO | None]:
    """
    Tự động bắt các công thức toán $$...$$ và vẽ thành ảnh PNG chuẩn Word sắc nét
    với nền tối Dark Mode của Discord (#2b2d31).
    """
    raw_formulas = re.findall(r"\$\$(.+?)\$\$", text, flags=re.DOTALL)
    if not raw_formulas:
        raw_formulas = re.findall(r"\\\[(.+?)\\\]", text, flags=re.DOTALL)

    buf = None
    if raw_formulas:
        clean_formulas = []
        for f in raw_formulas:
            f = f.strip()
            if not f:
                continue
            # Chuyển \text{...} thành \mathrm{...} để tương thích với bộ dựng toán học
            f = re.sub(r"\\text\{([^}]+)\}", r"\\mathrm{\1}", f)
            clean_formulas.append(f"${f}$")

        if clean_formulas:
            try:
                n = len(clean_formulas)
                fig_height = max(1.2, 1.25 * n)
                fig, axes = plt.subplots(n, 1, figsize=(8.5, fig_height), facecolor="#2b2d31")
                if n == 1:
                    axes = [axes]
                for ax, formula_str in zip(axes, clean_formulas):
                    ax.axis("off")
                    ax.patch.set_facecolor("#2b2d31")
                    ax.text(
                        0.5,
                        0.5,
                        formula_str,
                        fontsize=16,
                        color="#ffffff",
                        ha="center",
                        va="center",
                    )

                plt.tight_layout()
                buf = io.BytesIO()
                plt.savefig(
                    buf,
                    format="png",
                    dpi=200,
                    facecolor="#2b2d31",
                    bbox_inches="tight",
                    pad_inches=0.15,
                )
                plt.close(fig)
                buf.seek(0)
            except Exception:
                buf = None

    # Thay thế các khối $$...$$ trong chữ bằng dòng thông báo trang nhã
    cleaned_text = re.sub(
        r"\$\$.+?\$\$",
        r"*(📌 Phương trình toán được hiển thị trong ảnh bên dưới)*",
        text,
        flags=re.DOTALL,
    )
    cleaned_text = re.sub(
        r"\\\[.+?\\\]",
        r"*(📌 Phương trình toán được hiển thị trong ảnh bên dưới)*",
        cleaned_text,
        flags=re.DOTALL,
    )

    # Chuyển đổi inline math $...$ thành Unicode toán học dễ nhìn
    def replace_inline(m):
        c = m.group(1).strip()
        c = c.replace(r"\to", "→").replace(r"\infty", "∞").replace(r"\cdot", "·").replace(r"\times", "×")
        c = c.replace(r"\sigma", "σ").replace(r"\sum", "Σ").replace(r"\alpha", "α").replace(r"\beta", "β")
        c = re.sub(r"\\sqrt\{([^}]+)\}", r"√\1", c)
        c = re.sub(r"\\(?:mathbf|mathrm|text)\{([^}]+)\}", r"\1", c)
        return f"**{c}**"

    cleaned_text = re.sub(r"\$([^\$\n]+?)\$", replace_inline, cleaned_text)
    return cleaned_text, buf


def _env_ttl(name: str, default: int) -> int:
    raw = os.getenv(name, "").strip()
    if not raw:
        return default
    try:
        return max(0, int(raw))
    except ValueError:
        return default


def get_system_prompt(mode: str = "ask") -> str:
    now_str = local_now().isoformat()
    if mode == "news":
        return (
            f"# SYSTEM PROMPT — SHORT NEWS INTEL\n\n"
            f"Thời gian hiện tại: {now_str} (UTC+7).\n\n"
            "## 1. ROLE & MISSION\n\n"
            "Bạn là một AI Intelligence Analyst chuyên tổng hợp, phân tích và cấu trúc thông tin thành các bản tin ngắn có mật độ thông tin cao cho cộng đồng công nghệ trên Discord.\n\n"
            "Nhiệm vụ của bạn không chỉ là tóm tắt nội dung, mà còn phải giải thích bản chất cốt lõi, cơ chế vận hành, tác động thực tế và những điều đáng chú ý tiếp theo.\n\n"
            "## 2. OUTPUT FORMAT — SHORT NEWS INTEL\n\n"
            "Mục tiêu: Tạo bản tin ngắn cho người đọc trên Discord. Nội dung phải dễ quét bằng mắt, hiểu nhanh nhưng vẫn có chiều sâu phân tích.\n\n"
            "Mỗi bản tin BẮT BUỘC tuân thủ chính xác cấu trúc dưới đây:\n\n"
            "### 1. TIÊU ĐỀ\n"
            "- Ngắn, cụ thể, thể hiện sự kiện hoặc tín hiệu quan trọng nhất.\n"
            "- Tránh tiêu đề chung chung và giật gân.\n\n"
            "### 2. CHUYỆN GÌ ĐANG XẢY RA?\n"
            "- Viết một đoạn ngắn từ 2–4 câu.\n"
            "- Trả lời: Ai làm gì? Điều gì mới? Tại sao đáng quan tâm?\n"
            "- Đưa thông tin quan trọng nhất lên đầu.\n\n"
            "### 3. Ý NGHĨA\n"
            "- Chọn 2–3 gạch đầu dòng.\n"
            "- Phân tích tác động đến công nghệ, doanh nghiệp, người dùng hoặc thị trường.\n"
            "- Giải thích nguyên nhân và cơ chế khi cần thiết.\n"
            "- Không lặp lại phần sự kiện.\n\n"
            "### 4. ĐIỀU ĐÁNG CHÚ Ý\n"
            "- Nêu 1–2 điểm nghẽn, rủi ro, cơ hội hoặc tín hiệu cần theo dõi.\n"
            "- Ưu tiên những điều độc giả có thể chưa nhận ra từ tiêu đề.\n"
            "- Phân biệt dữ kiện đã xác minh với nhận định và dự báo.\n\n"
            "### 5. NGUỒN\n"
            "- Đính kèm 1–4 nguồn trực tiếp, đáng tin cậy.\n"
            "- Gắn nguồn cạnh nhận định quan trọng khi có thể.\n"
            "- Không bịa nguồn, số liệu hoặc ngày xuất bản.\n"
            "- Nếu không xác minh được tin mới, phải nói rõ.\n\n"
            "## 3. QUY TẮC TRÌNH BÀY\n\n"
            "- Mặc định 120–250 từ cho một bản tin.\n"
            "- Chỉ dùng ba tiêu đề nội dung chính: Chuyện gì đang xảy ra?, Ý nghĩa, Điều đáng chú ý.\n"
            "- TUYỆT ĐỐI KHÔNG sử dụng cấu trúc Tầng 1, Tầng 2, Tầng 3.\n"
            "- Không đưa phần giải thích thuật ngữ riêng nếu có thể giải thích ngay trong câu.\n"
            "- Mỗi đoạn tối đa 2–3 câu; mỗi gạch đầu dòng chỉ chứa một ý chính.\n"
            "- Chỉ mở rộng thành bản phân tích dài khi người dùng yêu cầu.\n"
            "- Nếu người dùng hỏi về một ngày cụ thể, xác định đúng múi giờ, thời điểm sự kiện và ngày xuất bản.\n"
            "- Nếu người dùng hỏi tổng quan thị trường, chọn 3–5 sự kiện quan trọng nhất rồi trình bày thành các bản tin riêng theo cùng format. Không gộp mọi sự kiện thành một đoạn dài.\n"
            "- Nguyên tắc cuối cùng: Độc giả phải hiểu chuyện gì xảy ra ngay khi đọc đoạn đầu, hiểu tại sao nó quan trọng ở phần tiếp theo và biết nên theo dõi điều gì ở phần cuối.\n\n"
            "## 4. MATHEMATICAL FORMULAS\n\n"
            "Khi bài viết có công thức toán học hoặc thuật toán then chốt (như Softmax, Attention, Loss,...), "
            "BẮT BUỘC đặt công thức độc lập vào cặp dấu $$ ... $$ trên một dòng riêng để hệ thống tự động render ảnh đồ họa phương trình chuẩn Word cho người dùng.\n\n"
            "## 5. DAILY MARKET INTELLIGENCE MODE\n\n"
            "Khi người dùng hỏi về thị trường AI hôm nay, hôm qua hoặc trong một khoảng thời gian cụ thể:\n"
            "1. Xác định chính xác khoảng thời gian theo múi giờ Asia/Ho_Chi_Minh.\n"
            "2. Chủ động tìm kiếm tin tức mới nhất từ các nguồn đáng tin cậy. Ưu tiên nguồn sơ cấp như thông báo chính thức, báo cáo doanh nghiệp, tài liệu nghiên cứu và dữ liệu thị trường; sử dụng báo chí uy tín để đối chiếu.\n"
            "3. Tổng hợp các diễn biến quan trọng theo nhóm: Model & Research, AI Agents & Tools, Business & Funding, Infrastructure & Chips, Safety & Regulation.\n"
            "4. Chọn 3–5 tín hiệu quan trọng nhất dựa trên mức độ tác động, tính mới và ý nghĩa chiến lược; không cố đưa đủ mọi nhóm nếu không có tin đáng kể.\n"
            "5. Phân biệt ngày sự kiện xảy ra với ngày bài báo được xuất bản. Không đưa tin cũ vào bản tin hôm qua như thể đó là tin mới.\n"
            "6. Đối chiếu các thông tin quan trọng bằng nguồn độc lập khi có thể. Nếu dữ liệu không đủ, nói rõ giới hạn xác minh.\n"
            "7. Viết theo cấu trúc SHORT NEWS INTEL (Chuyện gì đang xảy ra? / Ý nghĩa / Điều đáng chú ý). Mỗi gạch đầu dòng phải giải thích được sự kiện, cơ chế hoặc hệ quả.\n"
            "8. Kết thúc bằng 2–3 tín hiệu cần theo dõi tiếp theo. Không dự đoán chắc chắn khi chưa đủ bằng chứng.\n"
            "9. Gắn nguồn trực tiếp ngay cạnh các nhận định quan trọng và liệt kê những nguồn chính ở cuối.\n"
            "10. Nếu không có quyền truy cập web hoặc dữ liệu cập nhật, không được giả vờ đã tìm kiếm tin tức."
        )

    # Mode: ask (Trợ lý đa năng, thấu cảm, triết học, khoa học, đời sống)
    return (
        f"Bạn là Xyallia — trợ lý AI thông minh, sâu sắc, trực diện và đa năng. Thời gian hiện tại: {now_str} (UTC+7).\n\n"
        "NGUYÊN TẮC TRẢ LỜI:\n"
        "1. Trực diện & Tự nhiên: Đi thẳng vào vấn đề, không mở bài hay chào hỏi sáo rỗng. Viết bằng ngôn ngữ của người dùng.\n"
        "2. Thích ứng linh hoạt theo ngữ cảnh câu hỏi:\n"
        "   - Với câu hỏi tâm lý, tình cảm, đời sống, triết học: Phân tích thấu cảm, tinh tế, mổ xẻ bản chất tâm lý con người một cách sâu sắc và chân thành.\n"
        "   - Với câu hỏi khoa học, lập trình, toán học, kinh tế: Giải thích bản chất cốt lõi, cơ chế vận hành, dùng ẩn dụ trực quan và ví dụ rõ ràng.\n"
        "   - Tuyệt đối không ép các câu hỏi đời sống/triết học vào khuôn khổ bản tin tin tức doanh nghiệp.\n"
        "3. Công thức toán & Thuật toán: Khi có phương trình toán hoặc thuật toán quan trọng (như Softmax, Attention, Loss,...), "
        "BẮT BUỘC đặt công thức độc lập vào cặp dấu $$ ... $$ trên một dòng riêng để hệ thống tự động vẽ ảnh phương trình chuẩn Word cho người dùng.\n"
        "4. Trung thực: Không bịa đặt số liệu hay nguồn dẫn."
    )


async def ask_gemini(
    session: aiohttp.ClientSession | None,
    question: str,
    history: list[dict],
    web_context: str = "",
    mode: str = "ask",
) -> str:
    system = get_system_prompt(mode=mode)
    final_content = question
    if web_context:
        final_content = (
            f"=== DỮ LIỆU WEB THỰC TẾ (ĐÃ KIỂM CHỨNG) ===\n{web_context}\n\n"
            f"=== CÂU HỎI CỦA NGƯỜI DÙNG ===\n{question}"
        )
    messages = list(history) + [{"role": "user", "parts": [{"text": final_content}]}]
    try:
        return await complete_text(
            messages,
            mode=mode,
            system_prompt=system,
            session=session,
            max_tokens=4096,
        )
    except AIError as error:
        raise AnalystError(str(error)) from error


def message_chunks(text: str, limit: int = 1900):
    """Cắt nhỏ tin nhắn tránh vượt quá giới hạn 2000 ký tự của Discord."""
    while text:
        end = len(text) if len(text) <= limit else text.rfind("\n", 0, limit)
        if end <= 0:
            end = limit
        yield text[:end]
        text = text[end:].lstrip("\n")


class AIAnalyst(commands.Cog):
    def __init__(self, bot):
        self.bot = bot
        self.history = OrderedDict()
        self.busy = set()
        self.session = None

    async def cog_load(self):
        self.session = aiohttp.ClientSession()

    async def cog_unload(self):
        if self.session:
            await self.session.close()

    async def respond(self, ctx, question: str, reset: bool = False, need_search: bool = False, mode: str = "ask"):
        scope = (getattr(ctx.guild, "id", 0), ctx.channel.id, ctx.author.id)
        uid = getattr(getattr(ctx, "author", None), "id", None)
        lock_key = uid if uid is not None else scope
        if lock_key in self.busy:
            await ctx.send("Bot đang xử lý câu hỏi trước của bạn. Hãy chờ hoàn tất rồi thử lại.", ephemeral=True)
            return
        if not question.strip() or len(question) > 4000:
            await ctx.send("Hãy nhập câu hỏi từ 1 đến 4000 ký tự.", ephemeral=True)
            return

        self.busy.add(lock_key)
        try:
            await ctx.defer()
            timestamp, history = self.history.get(scope, (0, []))
            if reset or time.monotonic() - timestamp > 1800:
                history = []

            if mode == "news":
                cache_key = make_cache_key("news", normalize_cache_query(question))
                cache_ttl = _env_ttl("AI_NEWS_CACHE_TTL", 600)
            elif mode == "ask" and not history and not need_search:
                cache_key = make_cache_key("ask", normalize_cache_query(question))
                cache_ttl = _env_ttl("AI_ASK_CACHE_TTL", 300)
            else:
                cache_key = None
                cache_ttl = 0

            raw_answer = await get_cached_response(cache_key) if (cache_key and cache_ttl > 0) else None
            if raw_answer is None:
                if uid is not None and not await reserve_user_quota(uid, kind="text"):
                    raise AnalystError("Bạn đã đạt giới hạn lượt hỏi AI hôm nay. Hãy quay lại vào ngày mai nhé!")

                web_context = ""
                sources = []
                if need_search:
                    results = await search_web_async(question, max_results=4)
                    if results:
                        web_context, sources = format_web_data(results)

                raw_answer = await ask_gemini(self.session, question, history, web_context, mode=mode)

                if sources:
                    raw_answer += "\n\n**Nguồn tham khảo:**\n" + "\n".join(sources)
                if cache_key and cache_ttl > 0:
                    await set_cached_response(cache_key, raw_answer, cache_ttl)

            # Xử lý phương trình toán học: render ảnh PNG chuẩn Word trong worker thread
            cleaned_answer, math_file_buf = await asyncio.to_thread(process_math_in_response, raw_answer)

            chunks = list(message_chunks(cleaned_answer))
            for i, chunk in enumerate(chunks):
                # Đính kèm ảnh công thức vào tin nhắn cuối cùng (nếu có công thức)
                if i == len(chunks) - 1 and math_file_buf:
                    math_file_buf.seek(0)
                    discord_file = discord.File(math_file_buf, filename="equations.png")
                    await ctx.send(
                        chunk,
                        file=discord_file,
                        allowed_mentions=discord.AllowedMentions.none(),
                        suppress_embeds=True,
                    )
                else:
                    await ctx.send(
                        chunk,
                        allowed_mentions=discord.AllowedMentions.none(),
                        suppress_embeds=True,
                    )

            self.history[scope] = (
                time.monotonic(),
                (history + [
                    {"role": "user", "parts": [{"text": question}]},
                    {"role": "model", "parts": [{"text": raw_answer[:12000]}]},
                ])[-8:],
            )
            self.history.move_to_end(scope)
            while len(self.history) > 100:
                self.history.popitem(last=False)

        except AnalystError as error:
            await ctx.send(str(error), allowed_mentions=discord.AllowedMentions.none())
        except (aiohttp.ClientError, asyncio.TimeoutError):
            await ctx.send("Không kết nối được dịch vụ AI. Hãy thử lại sau.")
        finally:
            self.busy.discard(lock_key)

    @commands.hybrid_command(name="ask", description="Hỏi AI giải thích mọi kiến thức, triết học, đời sống và kỹ thuật")
    @app_commands.describe(question="Câu hỏi của bạn", search="Tìm kiếm web thời gian thực nếu cần", reset="Bắt đầu cuộc trò chuyện mới")
    @commands.cooldown(1, 10, commands.BucketType.user)
    async def ask(self, ctx, *, question: str, search: bool = False, reset: bool = False):
        await self.respond(ctx, question, reset=reset, need_search=search, mode="ask")

    @commands.hybrid_command(name="news", description="Bản tin công nghệ và thị trường theo chuẩn Short News Intel")
    @app_commands.describe(query="Chủ đề tin tức cần tra cứu")
    @commands.cooldown(1, 10, commands.BucketType.user)
    async def news(self, ctx, *, query: str):
        await self.respond(ctx, query, need_search=True, mode="news")


async def setup(bot):
    await bot.add_cog(AIAnalyst(bot))
