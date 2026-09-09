"""Music Player (YouTube/SoundCloud/Spotify) and Voice TTS Alert System."""
from __future__ import annotations

import asyncio
import os
from datetime import timedelta
from typing import Literal
import discord
from discord.ext import commands

from config import local_now, settings
from utils.voice_audio import (
    YTDLSource,
    TrackInfo,
    extract_tracks_from_query,
    synthesize_vietnamese_tts,
    create_local_audio_source,
)

# Global audio manager reference for access from other cogs
voice_player_mgr: VoicePlayerManager | None = None


class SongItem:
    def __init__(self, query: str, requester: discord.Member, title: str = ""):
        self.query = query
        self.requester = requester
        self.title = title
        self.source: YTDLSource | None = None


class VoicePlayerManager:
    """Manages playback queues, voice connections, and TTS interruptions per guild."""

    def __init__(self, bot: commands.Bot):
        self.bot = bot
        self.queues: dict[int, list[SongItem]] = {}
        self.current_song: dict[int, SongItem] = {}
        self.loop_mode: dict[int, str] = {}  # "off", "song", "queue"
        self.idle_tasks: dict[int, asyncio.Task] = {}
        self.is_playing_tts: dict[int, bool] = {}
        self.is_paused_for_tts: dict[int, bool] = {}

    def get_queue(self, guild_id: int) -> list[SongItem]:
        if guild_id not in self.queues:
            self.queues[guild_id] = []
        return self.queues[guild_id]

    def cancel_idle_timer(self, guild_id: int):
        task = self.idle_tasks.pop(guild_id, None)
        if task and not task.done():
            task.cancel()

    def start_idle_timer(self, guild: discord.Guild):
        self.cancel_idle_timer(guild.id)

        async def _idle_disconnect():
            try:
                # Wait 5 minutes (300 seconds)
                await asyncio.sleep(300)
                vc = guild.voice_client
                if vc and vc.is_connected() and not vc.is_playing() and not vc.is_paused():
                    self.queues.pop(guild.id, None)
                    self.current_song.pop(guild.id, None)
                    self.loop_mode.pop(guild.id, None)
                    await vc.disconnect(force=True)
                    print(f"[Music] Tự động rời phòng voice ở server {guild.name} sau 5 phút không phát nhạc.")
            except asyncio.CancelledError:
                pass
            finally:
                self.idle_tasks.pop(guild.id, None)

        self.idle_tasks[guild.id] = self.bot.loop.create_task(_idle_disconnect())

    async def play_next(self, guild: discord.Guild):
        vc = guild.voice_client
        if not vc or not vc.is_connected():
            return

        if self.is_playing_tts.get(guild.id, False):
            return

        mode = self.loop_mode.get(guild.id, "off")
        curr = self.current_song.get(guild.id)

        if mode == "song" and curr:
            # Repeat current song
            next_song = SongItem(query=curr.query, requester=curr.requester, title=curr.title)
        else:
            if mode == "queue" and curr:
                # Put finished song to the end of the queue
                self.get_queue(guild.id).append(SongItem(query=curr.query, requester=curr.requester, title=curr.title))

            q = self.get_queue(guild.id)
            if not q:
                self.current_song.pop(guild.id, None)
                # Start 5-minute idle countdown before disconnecting
                self.start_idle_timer(guild)
                return

            next_song = q.pop(0)

        # Cancel any idle countdown as a new song is starting
        self.cancel_idle_timer(guild.id)
        self.current_song[guild.id] = next_song

        try:
            # Always fetch fresh stream URL so expired YouTube tokens do not fail
            next_song.source = await YTDLSource.from_query(next_song.query, loop=self.bot.loop)

            def after_play(error):
                if error:
                    print(f"[Music] Play error: {error}")
                fut = asyncio.run_coroutine_threadsafe(self.play_next(guild), self.bot.loop)
                try:
                    fut.result()
                except Exception:
                    pass

            vc.play(next_song.source, after=after_play)
        except Exception as e:
            print(f"[Music] Không thể tải bài hát: {e}")
            await self.play_next(guild)

    async def announce_tts(
        self,
        voice_channel: discord.VoiceChannel,
        message: str,
        voice: str = "vi-VN-NamMinhNeural",
        auto_disconnect: bool = False,
    ):
        """
        Synthesize TTS and speak in the target voice channel.
        If music is currently playing, smoothly pause it, speak, and resume music.
        """
        guild = voice_channel.guild
        vc: discord.VoiceClient | None = guild.voice_client

        # Connect if not connected
        if not vc:
            try:
                vc = await voice_channel.connect(reconnect=True, timeout=10)
            except Exception as e:
                print(f"[TTS] Lỗi kết nối voice: {e}")
                return
        elif vc.channel.id != voice_channel.id:
            try:
                await vc.move_to(voice_channel)
            except Exception as e:
                print(f"[TTS] Lỗi di chuyển voice: {e}")
                return

        # Handle music pause if currently playing
        was_playing_music = vc.is_playing()
        if was_playing_music:
            vc.pause()
            self.is_paused_for_tts[guild.id] = True

        self.is_playing_tts[guild.id] = True

        try:
            # Generate Vietnamese TTS audio
            mp3_path = await synthesize_vietnamese_tts(message, voice=voice)
            source = create_local_audio_source(mp3_path, volume=0.9)

            tts_done_event = asyncio.Event()

            def after_tts(err):
                if err:
                    print(f"[TTS] Lỗi phát âm: {err}")
                self.bot.loop.call_soon_threadsafe(tts_done_event.set)
                # Cleanup temp mp3 file
                try:
                    if os.path.exists(mp3_path):
                        os.remove(mp3_path)
                except Exception:
                    pass

            vc.play(source, after=after_tts)
            await tts_done_event.wait()
        except Exception as e:
            print(f"[TTS] Lỗi phát giọng nói: {e}")
        finally:
            self.is_playing_tts[guild.id] = False

            # Resume music if it was playing before
            if was_playing_music and vc and vc.is_connected() and not auto_disconnect:
                if vc.is_paused() and self.is_paused_for_tts.get(guild.id, False):
                    vc.resume()
                self.is_paused_for_tts[guild.id] = False

            # Auto disconnect if requested (e.g. for reminder visit)
            if auto_disconnect and vc and vc.is_connected():
                # Wait 2 seconds before leaving
                await asyncio.sleep(2)
                try:
                    await vc.disconnect(force=True)
                except Exception:
                    pass


class MusicVoice(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot
        global voice_player_mgr
        self.manager = VoicePlayerManager(bot)
        voice_player_mgr = self.manager

    @commands.hybrid_command(name="play", description="Phát nhạc từ link YouTube, SoundCloud, Spotify hoặc từ khóa tìm kiếm")
    async def play(self, ctx, query: str):
        """Play or queue a song from YouTube, SoundCloud, or Spotify."""
        if not ctx.author.voice or not ctx.author.voice.channel:
            return await ctx.reply("❌ Bạn cần vào một phòng voice trước khi dùng lệnh phát nhạc.", ephemeral=True)

        user_vc = ctx.author.voice.channel
        guild = ctx.guild

        await ctx.defer()

        # Connect to voice channel if bot is not already connected
        vc: discord.VoiceClient | None = guild.voice_client
        if not vc:
            try:
                vc = await user_vc.connect(reconnect=True, timeout=10)
            except Exception as e:
                return await ctx.send(f"❌ Bot không thể kết nối vào phòng voice: `{e}`", ephemeral=True)
        elif vc.channel.id != user_vc.id:
            try:
                await vc.move_to(user_vc)
            except Exception:
                pass

        try:
            pl_title, tracks = await extract_tracks_from_query(query, loop=self.bot.loop)
            if not tracks:
                return await ctx.send("❌ Không tìm thấy bài hát nào từ link này.", ephemeral=True)

            q = self.manager.get_queue(guild.id)
            is_busy = vc.is_playing() or vc.is_paused() or self.manager.is_playing_tts.get(guild.id, False)

            if len(tracks) > 1:
                # Playlist detected!
                for t in tracks:
                    q.append(SongItem(query=t.query_or_url, requester=ctx.author, title=t.title))

                if not is_busy:
                    await self.manager.play_next(guild)

                embed = discord.Embed(
                    title="📑 Đã thêm danh sách phát vào hàng đợi",
                    description=(
                        f"**Playlist:** {pl_title}\n"
                        f"**Số lượng bài:** `{len(tracks)}` bài hát\n"
                        f"Yêu cầu bởi: {ctx.author.mention}"
                    ),
                    color=discord.Colour.gold(),
                )
                embed.set_footer(text="Gõ /queue để xem danh sách chờ hoặc /loop để lặp cả danh sách!")
                await ctx.send(embed=embed)
            else:
                # Single song
                single_track = tracks[0]
                song = SongItem(query=single_track.query_or_url, requester=ctx.author, title=single_track.title)

                if is_busy:
                    q.append(song)
                    dur = str(timedelta(seconds=single_track.duration)) if single_track.duration else "N/A"
                    embed = discord.Embed(
                        title="🎵 Đã thêm vào hàng đợi",
                        description=f"**[{single_track.title}]({single_track.webpage_url})**\nThời lượng: `{dur}` • Yêu cầu bởi: {ctx.author.mention}",
                        color=discord.Colour.purple(),
                    )
                    await ctx.send(embed=embed)
                else:
                    self.manager.current_song[guild.id] = song
                    song.source = await YTDLSource.from_query(song.query, loop=self.bot.loop)

                    def after_play(err):
                        if err:
                            print(f"[Music] Playback error: {err}")
                        fut = asyncio.run_coroutine_threadsafe(self.manager.play_next(guild), self.bot.loop)
                        try:
                            fut.result()
                        except Exception:
                            pass

                    vc.play(song.source, after=after_play)
                    dur = str(timedelta(seconds=song.source.duration)) if song.source.duration else "N/A"
                    embed = discord.Embed(
                        title="🎶 Đang phát nhạc",
                        description=f"**[{song.source.title}]({song.source.webpage_url})**\nThời lượng: `{dur}` • Yêu cầu bởi: {ctx.author.mention}",
                        color=discord.Colour.green(),
                    )
                    await ctx.send(embed=embed)
        except Exception as e:
            await ctx.send(f"❌ Không thể tải âm thanh từ link/từ khóa này: `{e}`", ephemeral=True)

    @commands.hybrid_command(name="pause", description="Tạm dừng phát nhạc")
    async def pause(self, ctx):
        vc: discord.VoiceClient | None = ctx.guild.voice_client
        if not vc or not vc.is_connected():
            return await ctx.send("❌ Bot hiện không ở trong phòng voice nào.", ephemeral=True)

        if vc.is_paused():
            return await ctx.send("⏸️ Nhạc đã được tạm dừng từ trước đó rồi.", ephemeral=True)

        if vc.is_playing():
            vc.pause()
            await ctx.send("⏸️ Đã tạm dừng phát nhạc. Gõ `/resume` để tiếp tục nghe!", ephemeral=True)
        else:
            await ctx.send("❌ Hiện không có bài hát nào đang phát để tạm dừng.", ephemeral=True)

    @commands.hybrid_command(name="resume", description="Tiếp tục phát nhạc")
    async def resume(self, ctx):
        vc: discord.VoiceClient | None = ctx.guild.voice_client
        if not vc or not vc.is_connected():
            return await ctx.send("❌ Bot hiện không ở trong phòng voice nào.", ephemeral=True)

        if vc.is_paused():
            vc.resume()
            await ctx.send("▶️ Đã tiếp tục phát nhạc.", ephemeral=True)
        elif vc.is_playing():
            await ctx.send("🎶 Nhạc vẫn đang phát bình thường, không bị tạm dừng.", ephemeral=True)
        else:
            # Check if there is something in queue to play
            q = self.manager.get_queue(ctx.guild.id)
            if q:
                await self.manager.play_next(ctx.guild)
                await ctx.send("▶️ Bắt đầu phát bài tiếp theo trong hàng đợi.", ephemeral=True)
            else:
                await ctx.send("❌ Hiện không có bài hát nào bị tạm dừng hoặc trong hàng đợi.", ephemeral=True)

    @commands.hybrid_command(name="skip", description="Bỏ qua bài hát hiện tại")
    async def skip(self, ctx):
        vc: discord.VoiceClient | None = ctx.guild.voice_client
        if vc and (vc.is_playing() or vc.is_paused()):
            vc.stop()
            await ctx.send("⏭️ Đã bỏ qua bài hát hiện tại.", ephemeral=True)
        else:
            await ctx.send("❌ Không có bài hát nào để bỏ qua.", ephemeral=True)

    @commands.hybrid_command(name="stop", description="Dừng phát nhạc, xóa hàng đợi và rời phòng voice")
    async def stop(self, ctx):
        vc: discord.VoiceClient | None = ctx.guild.voice_client
        if vc:
            self.manager.queues.pop(ctx.guild.id, None)
            self.manager.current_song.pop(ctx.guild.id, None)
            self.manager.loop_mode.pop(ctx.guild.id, None)
            self.manager.cancel_idle_timer(ctx.guild.id)
            vc.stop()
            await vc.disconnect(force=True)
            await ctx.send("⏹️ Đã dừng phát nhạc và rời khỏi phòng voice.", ephemeral=True)
        else:
            await ctx.send("❌ Bot hiện không ở trong phòng voice nào.", ephemeral=True)

    @commands.hybrid_command(name="queue", description="Xem danh sách bài hát đang chờ trong hàng đợi")
    async def queue(self, ctx):
        """Show the current music queue."""
        q = self.manager.get_queue(ctx.guild.id)
        curr = self.manager.current_song.get(ctx.guild.id)
        mode = self.manager.loop_mode.get(ctx.guild.id, "off")

        if not curr and not q:
            return await ctx.send("📭 Hàng đợi hiện đang trống. Hãy dùng `/play` để thêm bài hát!", ephemeral=True)

        lines = []
        if curr and curr.source:
            dur = str(timedelta(seconds=curr.source.duration)) if curr.source.duration else "N/A"
            lines.append(f"▶️ **Đang phát:** [{curr.source.title}]({curr.source.webpage_url}) (`{dur}`) • Bởi: {curr.requester.mention}\n")

        if q:
            lines.append(f"**Danh sách chờ ({len(q)} bài):**")
            for idx, item in enumerate(q[:10], start=1):
                name = item.title or (item.source.title if item.source else item.query)
                lines.append(f"`{idx}.` {name} • Bởi: {item.requester.mention}")
            if len(q) > 10:
                lines.append(f"*... và còn {len(q) - 10} bài hát khác.*")

        mode_text = "🔁 Lặp bài hiện tại" if mode == "song" else ("🔄 Lặp toàn bộ hàng đợi" if mode == "queue" else "Tắt lặp")
        embed = discord.Embed(
            title="🎶 Hàng Đợi Âm Nhạc",
            description="\n".join(lines),
            color=discord.Colour.blurple(),
        )
        embed.set_footer(text=f"Chế độ lặp: {mode_text} • Dùng /loop để đổi chế độ lặp")
        await ctx.send(embed=embed)

    @commands.hybrid_command(name="loop", description="Đổi chế độ lặp nhạc: tắt / lặp 1 bài / lặp cả hàng đợi")
    async def loop(self, ctx, mode: Literal["off", "song", "queue"] | None = None):
        """Toggle or set loop mode: off, song, queue."""
        current = self.manager.loop_mode.get(ctx.guild.id, "off")
        if mode is None:
            # Cycle through off -> song -> queue -> off
            transitions = {"off": "song", "song": "queue", "queue": "off"}
            mode = transitions.get(current, "off")

        self.manager.loop_mode[ctx.guild.id] = mode
        modes_vn = {
            "off": "❌ Đã **TẮT** chế độ lặp.",
            "song": "🔂 Đã bật chế độ **LẶP 1 BÀI HIỆN TẠI** (sẽ phát đi phát lại bài này).",
            "queue": "🔁 Đã bật chế độ **LẶP TOÀN BỘ HÀNG ĐỢI** (hết danh sách sẽ tự động phát lại từ đầu).",
        }
        await ctx.send(modes_vn.get(mode, f"Chế độ lặp: `{mode}`"))

    @commands.hybrid_command(name="speak", description="Yêu cầu bot nói một câu bất kỳ bằng giọng tiếng Việt tự nhiên")
    async def speak(self, ctx, text: str):
        """Speak any text into the voice channel using natural Vietnamese TTS."""
        if not ctx.author.voice or not ctx.author.voice.channel:
            return await ctx.send("❌ Bạn cần ở trong một phòng voice để bot có thể nói cho bạn nghe.", ephemeral=True)

        await ctx.defer(ephemeral=True)
        try:
            await self.manager.announce_tts(ctx.author.voice.channel, message=text)
            await ctx.send("🗣️ Đã phát giọng nói thành công!", ephemeral=True)
        except Exception as e:
            await ctx.send(f"❌ Lỗi khi phát giọng nói: `{e}`", ephemeral=True)


async def setup(bot: commands.Bot):
    await bot.add_cog(MusicVoice(bot))
