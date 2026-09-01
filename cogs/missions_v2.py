"""Missions cog v2 – fixed Learn & Gym categories with host-managed sub-tasks."""
from discord.ext import commands
from db.database import connection
from config import settings


class Missions(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    # ── host-only helpers ──────────────────────────────────────────────

    @commands.hybrid_command(name="addlearn", description="Thêm nhiệm vụ Learn (chỉ host)")
    async def add_learn(self, ctx, *, task_name: str):
        if ctx.author.id != settings.host_id:
            return await ctx.reply("Bạn không có quyền dùng lệnh này.", ephemeral=True)
        async with connection() as db:
            row = await db.execute_fetchall(
                "SELECT id FROM categories WHERE name='learn'"
            )
            if not row:
                return await ctx.reply("Category 'learn' chưa được khởi tạo.", ephemeral=True)
            cat_id = row[0]["id"]
            cur = await db.execute(
                "INSERT INTO category_tasks(category_id, task_name, created_by) VALUES(?,?,?)",
                (cat_id, task_name, str(ctx.author.id)),
            )
            await db.commit()
            task_id = cur.lastrowid
        await ctx.reply(f"📚 Đã thêm nhiệm vụ Learn #{task_id}: **{task_name}**")

    @commands.hybrid_command(name="addgym", description="Thêm nhiệm vụ Gym (chỉ host)")
    async def add_gym(self, ctx, *, task_name: str):
        if ctx.author.id != settings.host_id:
            return await ctx.reply("Bạn không có quyền dùng lệnh này.", ephemeral=True)
        async with connection() as db:
            row = await db.execute_fetchall(
                "SELECT id FROM categories WHERE name='gym'"
            )
            if not row:
                return await ctx.reply("Category 'gym' chưa được khởi tạo.", ephemeral=True)
            cat_id = row[0]["id"]
            cur = await db.execute(
                "INSERT INTO category_tasks(category_id, task_name, created_by) VALUES(?,?,?)",
                (cat_id, task_name, str(ctx.author.id)),
            )
            await db.commit()
            task_id = cur.lastrowid
        await ctx.reply(f"💪 Đã thêm nhiệm vụ Gym #{task_id}: **{task_name}**")

    @commands.hybrid_command(name="removetask", description="Xóa nhiệm vụ theo ID (chỉ host)")
    async def remove_task(self, ctx, task_id: int):
        if ctx.author.id != settings.host_id:
            return await ctx.reply("Bạn không có quyền dùng lệnh này.", ephemeral=True)
        async with connection() as db:
            row = await db.execute_fetchall(
                "SELECT ct.id, ct.task_name, c.name AS cat_name "
                "FROM category_tasks ct JOIN categories c ON c.id=ct.category_id "
                "WHERE ct.id=?",
                (task_id,),
            )
            if not row:
                return await ctx.reply("Không tìm thấy nhiệm vụ với ID đó.", ephemeral=True)
            name = row[0]["task_name"]
            cat = row[0]["cat_name"]
            await db.execute("DELETE FROM category_tasks WHERE id=?", (task_id,))
            await db.commit()
        emoji = "📚" if cat == "learn" else "💪"
        await ctx.reply(f"{emoji} Đã xóa nhiệm vụ #{task_id}: **{name}**")

    # ── everyone ───────────────────────────────────────────────────────

    @commands.hybrid_command(name="tasks", description="Xem tất cả nhiệm vụ Learn & Gym")
    async def tasks(self, ctx):
        async with connection() as db:
            rows = await db.execute_fetchall(
                "SELECT ct.id, ct.task_name, c.name AS cat_name, c.emoji "
                "FROM category_tasks ct "
                "JOIN categories c ON c.id = ct.category_id "
                "ORDER BY c.name, ct.id"
            )
        if not rows:
            return await ctx.reply("Chưa có nhiệm vụ nào. Host hãy dùng `/addlearn` hoặc `/addgym`.")

        learn_lines = []
        gym_lines = []
        for r in rows:
            line = f"  `#{r['id']}` {r['task_name']}"
            if r["cat_name"] == "learn":
                learn_lines.append(line)
            else:
                gym_lines.append(line)

        parts = []
        if learn_lines:
            parts.append("📚 **Learn**\n" + "\n".join(learn_lines))
        if gym_lines:
            parts.append("💪 **Gym**\n" + "\n".join(gym_lines))

        await ctx.reply("**Danh sách nhiệm vụ**\n\n" + "\n\n".join(parts))


async def setup(bot):
    await bot.add_cog(Missions(bot))
