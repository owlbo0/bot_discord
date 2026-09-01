"""Unified Task Hub cog – Interactive /task control panel with Mission, Reset, and Done."""
from __future__ import annotations

from datetime import datetime

import discord
from discord.ext import commands

from config import settings
from db.database import connection

CATEGORY_CONFIG = {
    "meal": {"label": "Meal", "emoji": "🍲", "hint": "VD: 2 bữa, 3 bữa", "default": "2 bữa"},
    "drink": {"label": "Drink", "emoji": "💧", "hint": "VD: 2L, 2.5L, 1500ml", "default": "2L"},
    "gym": {"label": "Gym", "emoji": "💪", "hint": "VD: 30m, 1h, 45 phút", "default": "30m"},
    "study": {"label": "Study", "emoji": "📚", "hint": "VD: 4h, 2 tiếng, 50 trang", "default": "4h"},
    "sleep": {"label": "Sleep", "emoji": "😴", "hint": "VD: 8h, 7 tiếng, 23h-7h", "default": "8h"},
}


async def _ensure_user(db, author):
    await db.execute(
        "INSERT OR IGNORE INTO users(discord_id, username, joined_at) "
        "VALUES(?,?,CURRENT_TIMESTAMP)",
        (str(author.id), author.name),
    )


async def _get_user_targets(db, discord_id: str) -> dict[str, str]:
    rows = await db.execute_fetchall(
        "SELECT category_name, target_value FROM user_targets WHERE discord_id=?",
        (discord_id,),
    )
    return {r["category_name"]: r["target_value"] for r in rows}


# ── Modals ─────────────────────────────────────────────────────────────


def _format_target_input(cat_key: str, raw_val: str) -> str:
    raw_val = raw_val.strip()
    clean = raw_val.replace(",", ".").replace(" ", "")
    try:
        float(clean)
        if cat_key == "meal":
            return f"{raw_val} bữa"
        elif cat_key == "drink":
            return f"{raw_val} lít"
        elif cat_key in ("sleep", "study", "gym"):
            return f"{raw_val}h"
    except ValueError:
        pass
    return raw_val


class TargetInputModal(discord.ui.Modal):
    """Modal for entering free-form target for a category."""

    def __init__(self, cat_key: str, current_val: str | None, parent_view: MissionSetupView):
        cfg = CATEGORY_CONFIG[cat_key]
        super().__init__(title=f"Đặt mục tiêu: {cfg['emoji']} {cfg['label']}")
        self.cat_key = cat_key
        self.parent_view = parent_view

        self.target_input = discord.ui.TextInput(
            label=f"Mục tiêu {cfg['label']} hàng ngày",
            placeholder=cfg["hint"],
            default=current_val or "",
            required=True,
            max_length=50,
        )
        self.add_item(self.target_input)

    async def on_submit(self, interaction: discord.Interaction):
        raw_val = self.target_input.value.strip()
        val = _format_target_input(self.cat_key, raw_val)
        uid = str(interaction.user.id)
        async with connection() as db:
            await db.execute(
                "INSERT OR REPLACE INTO user_targets(discord_id, category_name, target_value, updated_at) "
                "VALUES(?,?,?,CURRENT_TIMESTAMP)",
                (uid, self.cat_key, val),
            )
            await db.commit()

        await self.parent_view.refresh(interaction)


# ── Mission Setup View ─────────────────────────────────────────────────


class MissionSetupView(discord.ui.View):
    """View to select categories and edit targets."""

    def __init__(self, hub_view: TaskHubView):
        super().__init__(timeout=600)
        self.hub_view = hub_view
        self._build_items()

    def _build_items(self):
        self.clear_items()
        cats = [("meal", "🍲 Meal"), ("drink", "💧 Drink"), ("gym", "💪 Gym"), ("study", "📚 Study"), ("sleep", "😴 Sleep")]
        for key, label in cats:
            btn = discord.ui.Button(label=label, style=discord.ButtonStyle.primary, row=0)
            btn.callback = self._make_cat_callback(key)
            self.add_item(btn)

        clear_btn = discord.ui.Button(label="🗑️ Xóa bớt mục", style=discord.ButtonStyle.danger, row=1)
        clear_btn.callback = self._on_clear_click
        self.add_item(clear_btn)

        back_btn = discord.ui.Button(label="◀ Quay lại Bảng chính", style=discord.ButtonStyle.secondary, row=1)
        back_btn.callback = self._on_back
        self.add_item(back_btn)

    def _make_cat_callback(self, cat_key: str):
        async def callback(interaction: discord.Interaction):
            if interaction.user.id != self.hub_view.user_id:
                return await interaction.response.send_message("Không phải bảng của bạn.", ephemeral=True)
            async with connection() as db:
                targets = await _get_user_targets(db, str(self.hub_view.user_id))
            current = targets.get(cat_key)
            modal = TargetInputModal(cat_key, current, self)
            await interaction.response.send_modal(modal)
        return callback

    async def _on_clear_click(self, interaction: discord.Interaction):
        if interaction.user.id != self.hub_view.user_id:
            return await interaction.response.send_message("Không phải bảng của bạn.", ephemeral=True)
        view = ClearTargetSelectView(self)
        await view.init_options()
        await interaction.response.edit_message(
            content="Chọn mục tiêu bạn muốn xóa / bỏ theo dõi:",
            embed=None,
            view=view,
        )

    async def _on_back(self, interaction: discord.Interaction):
        if interaction.user.id != self.hub_view.user_id:
            return await interaction.response.send_message("Không phải bảng của bạn.", ephemeral=True)
        await self.hub_view.refresh(interaction)

    async def build_embed(self) -> discord.Embed:
        async with connection() as db:
            targets = await _get_user_targets(db, str(self.hub_view.user_id))

        embed = discord.Embed(
            title="🎯 Cấu Hình Nhiệm Vụ Cá Nhân",
            description="Bấm vào các nút bên dưới để nhập hoặc cập nhật mục tiêu hàng ngày của bạn.\nBạn có thể chọn bất kỳ mục nào (2/5, 4/5 tùy ý):",
            color=discord.Colour.blurple(),
        )

        for key, cfg in CATEGORY_CONFIG.items():
            val = targets.get(key)
            status_str = f"**`{val}`**" if val else "*Chưa đặt (Chưa theo dõi)*"
            embed.add_field(
                name=f"{cfg['emoji']} {cfg['label']}",
                value=f"Mục tiêu: {status_str}",
                inline=True,
            )
        embed.set_footer(text="Nhấn nút tương ứng để mở khung nhập dữ liệu • Nhấn Quay lại khi hoàn tất")
        return embed

    async def refresh(self, interaction: discord.Interaction):
        self._build_items()
        embed = await self.build_embed()
        await interaction.response.edit_message(content=None, embed=embed, view=self, attachments=[])


class ClearTargetSelectView(discord.ui.View):
    """Dropdown to clear a configured target."""

    def __init__(self, parent_view: MissionSetupView):
        super().__init__(timeout=300)
        self.parent_view = parent_view

    async def init_options(self):
        async with connection() as db:
            targets = await _get_user_targets(db, str(self.parent_view.hub_view.user_id))

        options = []
        for key, val in targets.items():
            cfg = CATEGORY_CONFIG.get(key, {"label": key, "emoji": "📌"})
            options.append(discord.SelectOption(
                label=f"{cfg['label']} ({val})",
                value=key,
                emoji=cfg["emoji"],
            ))

        if not options:
            options.append(discord.SelectOption(label="Không có mục tiêu nào", value="none"))

        select = discord.ui.Select(placeholder="Chọn mục để xóa", options=options, row=0)
        select.callback = self._on_select
        self.add_item(select)

        back_btn = discord.ui.Button(label="◀ Hủy / Quay lại", style=discord.ButtonStyle.secondary, row=1)
        back_btn.callback = self._on_back
        self.add_item(back_btn)

    async def _on_select(self, interaction: discord.Interaction):
        if interaction.user.id != self.parent_view.hub_view.user_id:
            return await interaction.response.send_message("Không phải bảng của bạn.", ephemeral=True)
        key = interaction.data["values"][0]
        if key != "none":
            async with connection() as db:
                await db.execute(
                    "DELETE FROM user_targets WHERE discord_id=? AND category_name=?",
                    (str(self.parent_view.hub_view.user_id), key),
                )
                await db.commit()
        await self.parent_view.refresh(interaction)

    async def _on_back(self, interaction: discord.Interaction):
        if interaction.user.id != self.parent_view.hub_view.user_id:
            return await interaction.response.send_message("Không phải bảng của bạn.", ephemeral=True)
        await self.parent_view.refresh(interaction)


# ── Main Task Hub View ─────────────────────────────────────────────────


class TaskHubView(discord.ui.View):
    """Main dashboard with 3 buttons: Mission, Reset, Done."""

    def __init__(self, user: discord.User | discord.Member):
        super().__init__(timeout=600)
        self.user = user
        self.user_id = user.id

    async def build_embed(self) -> discord.Embed:
        uid = str(self.user_id)
        async with connection() as db:
            targets = await _get_user_targets(db, uid)

        embed = discord.Embed(
            title="⚙️ Bảng Cài Đặt Nhiệm Vụ (Task Setup)",
            description=f"Xin chào **{self.user.display_name}**! Hãy cài đặt mục tiêu hàng ngày của bạn:",
            color=discord.Colour.dark_teal(),
            timestamp=datetime.now(),
        )

        mission_lines = []
        for key, cfg in CATEGORY_CONFIG.items():
            if key in targets:
                mission_lines.append(f"• {cfg['emoji']} **{cfg['label']}:** `{targets[key]}`")
            else:
                mission_lines.append(f"• {cfg['emoji']} *{cfg['label']}:* Chưa đặt")

        embed.add_field(
            name="🎯 Mục Tiêu Hàng Ngày (Missions)",
            value="\n".join(mission_lines) if mission_lines else "*Chưa có mục tiêu nào*",
            inline=False,
        )

        embed.set_footer(text="Mission: Cài đặt • Reset: Xóa làm lại • Done: Hoàn tất")
        return embed

    @discord.ui.button(label="Mission", emoji="🎯", style=discord.ButtonStyle.primary, row=0)
    async def open_missions(self, interaction: discord.Interaction, button: discord.ui.Button):
        if interaction.user.id != self.user_id:
            return await interaction.response.send_message("Không phải bảng của bạn.", ephemeral=True)
        view = MissionSetupView(self)
        embed = await view.build_embed()
        await interaction.response.edit_message(content=None, embed=embed, view=view, attachments=[])

    @discord.ui.button(label="Reset", emoji="🔄", style=discord.ButtonStyle.danger, row=0)
    async def reset_hub(self, interaction: discord.Interaction, button: discord.ui.Button):
        if interaction.user.id != self.user_id:
            return await interaction.response.send_message("Không phải bảng của bạn.", ephemeral=True)
        
        uid = str(self.user_id)
        async with connection() as db:
            await db.execute("DELETE FROM user_targets WHERE discord_id=?", (uid,))
            await db.commit()

        await self.refresh(interaction)

    @discord.ui.button(label="Done", emoji="✅", style=discord.ButtonStyle.success, row=0)
    async def close_done(self, interaction: discord.Interaction, button: discord.ui.Button):
        if interaction.user.id != self.user_id:
            return await interaction.response.send_message("Không phải bảng của bạn.", ephemeral=True)
        await interaction.response.edit_message(
            content="✅ **Đã lưu và hoàn tất thiết lập nhiệm vụ!**",
            embed=None,
            view=None,
            attachments=[],
        )

    async def refresh(self, interaction: discord.Interaction):
        embed = await self.build_embed()
        await interaction.response.edit_message(content=None, embed=embed, view=self, attachments=[])


# ── Cog Definition ─────────────────────────────────────────────────────


class TaskHub(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @commands.hybrid_command(name="task", description="Mở Bảng điều khiển cài đặt nhiệm vụ cá nhân")
    async def task(self, ctx):
        await ctx.defer(ephemeral=True)
        async with connection() as db:
            await _ensure_user(db, ctx.author)
            await db.commit()

        view = TaskHubView(ctx.author)
        embed = await view.build_embed()
        await ctx.send(embed=embed, view=view, ephemeral=True)


async def setup(bot):
    await bot.add_cog(TaskHub(bot))
