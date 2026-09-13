"""Voice TTS Cog for Bot Xyallia - Handles /speak and voice announcements with automatic music ducking."""
from __future__ import annotations

import asyncio
import os
import discord
from discord.ext import commands

from utils.voice_audio import synthesize_vietnamese_tts, create_local_audio_source
from cogs import music_voice

xyallia_voice_tts: VoiceTTS | None = None


class VoiceTTS(commands.Cog):
    """Cog handling all text-to-speech features for Bot Xyallia."""

    def __init__(self, bot: commands.Bot):
        self.bot = bot
        global xyallia_voice_tts
        xyallia_voice_tts = self
        self._lock = asyncio.Lock()

    async def speak_message(
        self,
        voice_channel: discord.VoiceChannel,
        message: str,
        voice: str = "vi-VN-NamMinhNeural",
        auto_disconnect: bool = True,
    ) -> bool:
        """
        Synthesize Vietnamese TTS and play it in the target voice channel as Bot Xyallia.
        If Bot Kiki is currently playing music in this guild, duck music volume during speech,
        and smoothly restore it once Xyallia finishes speaking.
        """
        guild = voice_channel.guild
        async with self._lock:
            # 1. Duck Kiki's music volume if Kiki is playing music in this guild
            was_ducked = False
            if music_voice.voice_player_mgr:
                was_ducked = music_voice.voice_player_mgr.duck_volume(guild.id, duck_ratio=0.15)

            vc: discord.VoiceClient | None = guild.voice_client
            try:
                # 2. Connect or move Bot Xyallia to the voice channel
                if not vc or not vc.is_connected():
                    vc = await voice_channel.connect(reconnect=True, timeout=10)
                elif vc.channel.id != voice_channel.id:
                    await vc.move_to(voice_channel)

                # 3. Synthesize TTS
                mp3_path = await synthesize_vietnamese_tts(message, voice=voice)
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
                return True

            except Exception as e:
                print(f"[Xyallia TTS] Error during speak_message: {e}")
                return False

            finally:
                # 4. Restore Kiki's music volume immediately after TTS finishes
                if was_ducked and music_voice.voice_player_mgr:
                    music_voice.voice_player_mgr.restore_volume(guild.id)

                # 5. Auto disconnect Xyallia after speech if requested
                if auto_disconnect and vc and vc.is_connected():
                    await asyncio.sleep(2)
                    if not vc.is_playing():
                        try:
                            await vc.disconnect(force=True)
                        except Exception:
                            pass

    @commands.hybrid_command(name="speak", description="Phát giọng nói Text-to-Speech vào phòng thoại (Bot Xyallia)")
    async def speak(self, ctx: commands.Context, *, text: str):
        """Speak any text into the voice channel using natural Vietnamese TTS."""
        if not ctx.author.voice or not ctx.author.voice.channel:
            return await ctx.reply(
                "Bạn cần ở trong một kênh thoại để dùng lệnh này.",
                ephemeral=True,
            )

        await ctx.defer(ephemeral=True)
        try:
            success = await self.speak_message(
                voice_channel=ctx.author.voice.channel,
                message=text,
                auto_disconnect=True,
            )
            if success:
                await ctx.send("Đã thực hiện phát giọng nói thành công.", ephemeral=True)
            else:
                await ctx.send("Không thể phát giọng nói vào phòng thoại.", ephemeral=True)
        except Exception as e:
            await ctx.send(f"Lỗi phát giọng nói: `{e}`", ephemeral=True)


async def setup(bot: commands.Bot):
    await bot.add_cog(VoiceTTS(bot))
