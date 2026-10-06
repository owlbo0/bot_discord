"""Voice TTS Cog for Bot Xyallia - Handles /speak, /voice selection with automatic music ducking."""
from __future__ import annotations

import asyncio
import os
import discord
from discord.ext import commands

from utils.voice_audio import (
    FEMALE_VOICES,
    DEFAULT_FEMALE_VOICE,
    resolve_female_voice,
    synthesize_vietnamese_tts,
    create_local_audio_source,
)
from db.database import get_user_voice, set_user_voice
from cogs import music_voice

xyallia_voice_tts: VoiceTTS | None = None


class VoiceSelect(discord.ui.Select):
    def __init__(self, current_key: str):
        options = [
            discord.SelectOption(
                label=f"{info['flag']} {info['name']} - {info['voice_name']}",
                value=key,
                description=info["desc"][:100],
                default=(key == current_key),
            )
            for key, info in FEMALE_VOICES.items()
        ]
        super().__init__(
            placeholder="Chọn quốc gia / giọng nữ yêu thích...",
            min_values=1,
            max_values=1,
            options=options,
        )

    async def callback(self, interaction: discord.Interaction):
        selected_key = self.values[0]
        await set_user_voice(interaction.user.id, selected_key)
        info = FEMALE_VOICES[selected_key]

        embed = discord.Embed(
            title="Đã cập nhật giọng đọc thành công!",
            description=(
                f"Giọng đọc của bạn đã được chuyển sang:\n"
                f"**{info['flag']} {info['name']} — {info['voice_name']}**\n"
                f"*{info['desc']}*\n\n"
                f"*Bây giờ khi bạn dùng lệnh `/speak`, bot sẽ tự động đọc bằng giọng này!*"
            ),
            color=0x57F287,
        )
        embed.set_footer(text=f"Mã giọng: {info['id']} · Microsoft Edge Neural AI")
        view = VoiceView(current_key=selected_key)
        await interaction.response.edit_message(embed=embed, view=view)


class VoiceView(discord.ui.View):
    def __init__(self, current_key: str = "vn"):
        super().__init__(timeout=180)
        self.add_item(VoiceSelect(current_key=current_key))


class VoiceTTS(commands.Cog):
    """Cog handling all text-to-speech features for Bot Xyallia."""

    def __init__(self, bot: commands.Bot):
        self.bot = bot
        global xyallia_voice_tts
        xyallia_voice_tts = self
        self._lock = asyncio.Lock()
        self._disconnect_tasks: dict[int, asyncio.Task] = {}

    def _cancel_disconnect_task(self, guild_id: int):
        """Hủy bộ đếm ngược rời phòng nếu có câu nói mới."""
        task = self._disconnect_tasks.get(guild_id)
        if task and not task.done():
            task.cancel()
        self._disconnect_tasks.pop(guild_id, None)

    def _schedule_disconnect(self, guild: discord.Guild, delay: float = 60.0):
        """Lên lịch rời phòng thoại sau delay giây (60s) nếu không có ai dùng /speak nữa."""
        self._cancel_disconnect_task(guild.id)

        async def _disconnect_coro():
            try:
                await asyncio.sleep(delay)
                vc: discord.VoiceClient | None = guild.voice_client
                if vc and vc.is_connected() and not vc.is_playing():
                    await vc.disconnect(force=True)
            except asyncio.CancelledError:
                pass
            except Exception:
                pass
            finally:
                self._disconnect_tasks.pop(guild.id, None)

        self._disconnect_tasks[guild.id] = self.bot.loop.create_task(_disconnect_coro())

    def cog_unload(self):
        for task in self._disconnect_tasks.values():
            if not task.done():
                task.cancel()
        self._disconnect_tasks.clear()

    async def speak_message(
        self,
        voice_channel: discord.VoiceChannel,
        message: str,
        voice: str = DEFAULT_FEMALE_VOICE,
        auto_disconnect: bool = True,
    ) -> tuple[bool, str]:
        """
        Synthesize female TTS and play it in the target voice channel as Bot Xyallia.
        If Bot Kiki is currently playing music in this guild, duck music volume during speech,
        and smoothly restore it once Xyallia finishes speaking.
        """
        guild = voice_channel.guild
        real_voice = resolve_female_voice(voice)

        # 1. Hủy ngay bộ đếm ngược rời phòng nếu bot chuẩn bị nói câu mới
        self._cancel_disconnect_task(guild.id)

        success = False
        err_msg = ""
        async with self._lock:
            # 2. Duck Kiki's music volume if Kiki is playing music in this guild
            was_ducked = False
            if music_voice.voice_player_mgr:
                was_ducked = music_voice.voice_player_mgr.duck_volume(guild.id, duck_ratio=0.15)

            vc: discord.VoiceClient | None = guild.voice_client
            try:
                # 3. Kiểm tra quyền của Bot trong kênh thoại
                me = guild.me or guild.get_member(self.bot.user.id)
                if me:
                    perms = voice_channel.permissions_for(me)
                    if not perms.connect:
                        return False, "Bot chưa được cấp quyền Kết nối (Connect) vào kênh thoại này."
                    if not perms.speak:
                        return False, "Bot chưa được cấp quyền Nói (Speak) trong kênh thoại này."

                # 4. Dọn dẹp trạng thái kết nối cũ nếu bị kẹt (chống lỗi Already connected)
                if vc is not None:
                    if not vc.is_connected():
                        try:
                            await vc.disconnect(force=True)
                        except Exception:
                            pass
                        vc = None
                    elif vc.channel.id != voice_channel.id:
                        await vc.move_to(voice_channel)

                # 5. Kết nối an toàn với timeout 25s (nếu đã ở trong phòng thì bỏ qua bước này)
                if not vc or not vc.is_connected():
                    if guild.voice_client is not None and not guild.voice_client.is_connected():
                        try:
                            await guild.voice_client.disconnect(force=True)
                        except Exception:
                            pass
                    vc = await voice_channel.connect(reconnect=True, timeout=25.0)

                # 6. Synthesize TTS
                mp3_path = await synthesize_vietnamese_tts(message, voice=real_voice)
                source = create_local_audio_source(mp3_path, volume=1.0)

                done_event = asyncio.Event()

                def _after(err):
                    if err:
                        print(f"[Xyallia TTS] Playback error: {err}")
                    self.bot.loop.call_soon_threadsafe(done_event.set)
                    try:
                        if os.path.exists(mp3_path):
                            os.remove(mp3_path)
                    except Exception:
                        pass

                # If Xyallia is currently playing something, stop it first
                if vc.is_playing():
                    vc.stop()

                vc.play(source, after=_after)
                await done_event.wait()
                success = True
                err_msg = ""

            except Exception as e:
                print(f"[Xyallia TTS] Error during speak_message: {e}")
                if vc:
                    try:
                        await vc.disconnect(force=True)
                    except Exception:
                        pass
                success = False
                err_msg = str(e)

            finally:
                # 7. Restore Kiki's music volume immediately after TTS finishes
                if was_ducked and music_voice.voice_player_mgr:
                    try:
                        music_voice.voice_player_mgr.restore_volume(guild.id)
                    except Exception:
                        pass

        # 8. Sau khi nhả lock, nếu auto_disconnect bật và phát thành công, hẹn giờ 60 giây ở lại phòng
        if auto_disconnect and success:
            self._schedule_disconnect(guild, delay=60.0)

        return success, err_msg

    @commands.hybrid_command(name="voice", description="Cài đặt giọng đọc nữ theo quốc gia cho bot Xyallia")
    async def voice(self, ctx: commands.Context, country: str | None = None):
        """Cài đặt giọng đọc nữ theo quốc gia cho lệnh /speak."""
        try:
            await ctx.defer(ephemeral=True)
        except (discord.NotFound, discord.InteractionResponded):
            return

        if country:
            country_clean = country.lower().strip()
            if country_clean in FEMALE_VOICES:
                await set_user_voice(ctx.author.id, country_clean)
                info = FEMALE_VOICES[country_clean]
                embed = discord.Embed(
                    title="Đã cập nhật giọng đọc thành công!",
                    description=(
                        f"Giọng đọc của bạn đã được chuyển sang:\n"
                        f"**{info['flag']} {info['name']} — {info['voice_name']}**\n"
                        f"*{info['desc']}*"
                    ),
                    color=0x57F287,
                )
                embed.set_footer(text=f"Mã giọng: {info['id']} · Microsoft Edge Neural AI")
                return await ctx.send(embed=embed, ephemeral=True)
            else:
                valid_codes = ", ".join(f"`{k}` ({v['name']})" for k, v in FEMALE_VOICES.items())
                return await ctx.send(
                    f"Mã quốc gia không hợp lệ. Hãy chọn: {valid_codes} hoặc chỉ cần gõ `/voice` để mở menu chọn trực quan.",
                    ephemeral=True,
                )

        current_key = await get_user_voice(ctx.author.id)
        current_info = FEMALE_VOICES.get(current_key, FEMALE_VOICES["vn"])

        embed = discord.Embed(
            title="Cài đặt giọng đọc AI (Chỉ giọng Nữ)",
            description=(
                f"Giọng hiện tại của bạn: **{current_info['flag']} {current_info['name']} — {current_info['voice_name']}**\n"
                f"*{current_info['desc']}*\n\n"
                f"Hãy chọn quốc gia bên dưới để đổi giọng đọc cho lệnh `/speak`:"
            ),
            color=0x5865F2,
        )
        embed.set_footer(text="Mỗi thành viên có thể lưu một giọng đọc riêng biệt · Microsoft Edge TTS")
        view = VoiceView(current_key=current_key)
        await ctx.send(embed=embed, view=view, ephemeral=True)

    @commands.hybrid_command(name="speak", description="Phát giọng nói Text-to-Speech vào phòng thoại (Bot Xyallia)")
    async def speak(self, ctx: commands.Context, *, text: str):
        """Speak any text into the voice channel using natural Female TTS."""
        try:
            await ctx.defer(ephemeral=True)
        except (discord.NotFound, discord.InteractionResponded):
            return

        if not ctx.author.voice or not ctx.author.voice.channel:
            return await ctx.send(
                "Bạn cần ở trong một kênh thoại để dùng lệnh này.",
                ephemeral=True,
            )

        try:
            user_key = await get_user_voice(ctx.author.id)
            voice_info = FEMALE_VOICES.get(user_key, FEMALE_VOICES["vn"])
            voice_id = voice_info["id"]

            success, err_msg = await self.speak_message(
                voice_channel=ctx.author.voice.channel,
                message=text,
                voice=voice_id,
                auto_disconnect=True,
            )
            if success:
                await ctx.send(
                    f"Đã phát bằng giọng **{voice_info['flag']} {voice_info['name']} ({voice_info['voice_name']})**.",
                    ephemeral=True,
                )
            else:
                err_detail = f": `{err_msg}`" if err_msg else ""
                await ctx.send(f"Không thể phát giọng nói vào phòng thoại{err_detail}.", ephemeral=True)
        except Exception as e:
            await ctx.send(f"Lỗi phát giọng nói: `{e}`", ephemeral=True)


async def setup(bot: commands.Bot):
    await bot.add_cog(VoiceTTS(bot))
