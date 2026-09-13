"""Music Player (YouTube/SoundCloud/Spotify) and Voice TTS Alert System.
Styled with Jockie Music minimalist English embed layout.
"""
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


def jockie_embed(description: str, color: discord.Colour | None = None) -> discord.Embed:
    """Minimalist Jockie Music style embed (no accent left border by default)."""
    return discord.Embed(description=description, color=color)


def jockie_error(description: str) -> discord.Embed:
    """Jockie Music style error/notice embed with red accent left border (#ED4245)."""
    return discord.Embed(description=description, color=discord.Colour(0xED4245))


def get_source_icon(bot: commands.Bot, query_or_url: str) -> str:
    """Return platform emoji icon only if available on the bot (never return broken text)."""
    low = query_or_url.lower()
    if "spotify.com" in low:
        for emoji in getattr(bot, "emojis", []):
            if "spotify" in emoji.name.lower():
                return f"{emoji} "
    return ""


def clean_markdown_title(title: str) -> str:
    """Clean brackets from title to prevent breaking Discord markdown links [Title](url)."""
    return title.replace("[", "(").replace("]", ")").strip()


class SongItem:
    def __init__(self, query: str, requester: discord.Member, title: str = "", webpage_url: str = ""):
        self.query = query
        self.requester = requester
        self.title = title
        self.webpage_url = webpage_url
        self.source: YTDLSource | None = None


class VoicePlayerManager:
    """Manages playback queues, voice connections, volume, and TTS interruptions per guild."""

    def __init__(self, bot: commands.Bot):
        self.bot = bot
        self.queues: dict[int, list[SongItem]] = {}
        self.current_song: dict[int, SongItem] = {}
        self.loop_mode: dict[int, str] = {}  # "off", "track", "queue"
        self.volumes: dict[int, float] = {}   # volume multiplier 0.0 to 1.0 (default 0.5)
        self.idle_tasks: dict[int, asyncio.Task] = {}
        self.is_playing_tts: dict[int, bool] = {}
        self.is_paused_for_tts: dict[int, bool] = {}
        self.is_ducked: dict[int, float] = {}
        self.text_channels: dict[int, discord.abc.Messageable] = {}

    def duck_volume(self, guild_id: int, duck_ratio: float = 0.15) -> bool:
        """Lower music volume to duck_ratio (e.g. 15%) while TTS is speaking without pausing."""
        guild = self.bot.get_guild(guild_id)
        if not guild:
            return False
        vc: discord.VoiceClient | None = guild.voice_client
        if vc and vc.is_connected() and vc.is_playing():
            if vc.source and isinstance(vc.source, discord.PCMVolumeTransformer):
                if guild_id not in self.is_ducked:
                    current_vol = self.volumes.get(guild_id, 0.5)
                    self.is_ducked[guild_id] = current_vol
                base_vol = self.is_ducked[guild_id]
                vc.source.volume = base_vol * duck_ratio
                print(f"[Music] Ducked volume for guild {guild_id}: {base_vol} -> {vc.source.volume}")
                return True
        return False

    def restore_volume(self, guild_id: int):
        """Restore music volume back to normal after TTS finishes."""
        guild = self.bot.get_guild(guild_id)
        if not guild:
            self.is_ducked.pop(guild_id, None)
            return
        vc: discord.VoiceClient | None = guild.voice_client
        if guild_id in self.is_ducked:
            base_vol = self.is_ducked.pop(guild_id)
            if vc and vc.is_connected() and vc.source and isinstance(vc.source, discord.PCMVolumeTransformer):
                vc.source.volume = base_vol
                print(f"[Music] Restored volume for guild {guild_id} back to {base_vol}")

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
                    ch = self.text_channels.get(guild.id)
                    if ch:
                        try:
                            embed = jockie_error("No tracks have been playing for the past 5 minutes, leaving 👋")
                            await ch.send(embed=embed)
                        except Exception:
                            pass
                    print(f"[Music] Auto-disconnected from {guild.name} voice after 5 minutes idle.")
            except asyncio.CancelledError:
                pass
            finally:
                self.idle_tasks.pop(guild.id, None)

        self.idle_tasks[guild.id] = self.bot.loop.create_task(_idle_disconnect())

    async def play_next(self, guild: discord.Guild, ctx: commands.Context | None = None):
        vc = guild.voice_client
        if not vc or not vc.is_connected():
            return

        if self.is_playing_tts.get(guild.id, False):
            return

        mode = self.loop_mode.get(guild.id, "off")
        curr = self.current_song.get(guild.id)
        is_loop_repeat = False

        if mode == "track" and curr:
            # Repeat current song without spamming announcement
            is_loop_repeat = True
            next_song = SongItem(
                query=curr.query,
                requester=curr.requester,
                title=curr.title,
                webpage_url=curr.webpage_url,
            )
        else:
            if mode == "queue" and curr:
                # Put finished song to the end of the queue
                self.get_queue(guild.id).append(
                    SongItem(
                        query=curr.query,
                        requester=curr.requester,
                        title=curr.title,
                        webpage_url=curr.webpage_url,
                    )
                )

            q = self.get_queue(guild.id)
            if not q:
                self.current_song.pop(guild.id, None)
                # Send "There are no more tracks" red embed
                ch = self.text_channels.get(guild.id)
                if ch:
                    try:
                        await ch.send(embed=jockie_error("There are no more tracks"))
                    except Exception:
                        pass
                # Start 5-minute idle countdown before disconnecting
                self.start_idle_timer(guild)
                return

            next_song = q.pop(0)

        # Cancel any idle countdown as a new song is starting
        self.cancel_idle_timer(guild.id)
        self.current_song[guild.id] = next_song

        try:
            vol = self.volumes.get(guild.id, 0.5)
            next_song.source = await YTDLSource.from_query(next_song.query, loop=self.bot.loop, volume=vol)

            def after_play(error):
                if error:
                    print(f"[Music] Play error: {error}")
                fut = asyncio.run_coroutine_threadsafe(self.play_next(guild), self.bot.loop)
                try:
                    fut.result()
                except Exception:
                    pass

            vc.play(next_song.source, after=after_play)

            # Build announcement embed matching Jockie Music
            is_spotify = "spotify.com" in (next_song.webpage_url or next_song.query).lower()
            raw_title = next_song.title or next_song.source.title
            title = clean_markdown_title(raw_title)

            if is_spotify:
                icon = get_source_icon(self.bot, next_song.webpage_url or next_song.query)
                url = next_song.webpage_url or next_song.source.webpage_url or "https://open.spotify.com"
                embed = jockie_embed(f"{icon}Started playing [{title}]({url})")
            else:
                embed = jockie_embed(f"Started playing {title}")

            # If repeating current track via loop mode, do NOT spam "Started playing" announcement
            if not is_loop_repeat:
                if ctx:
                    await ctx.send(embed=embed)
                else:
                    ch = self.text_channels.get(guild.id)
                    if not ch:
                        from utils.channel_resolver import resolve_channel
                        ch = await resolve_channel(guild, "music", bot=self.bot)
                    if ch:
                        try:
                            await ch.send(embed=embed)
                        except Exception:
                            pass
        except Exception as e:
            print(f"[Music] Error loading track: {e}")
            if ctx:
                await ctx.send(embed=jockie_error(f"Failed to play track: `{e}`"))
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
        If music is currently playing, duck volume (do not pause), speak, and restore volume.
        """
        guild = voice_channel.guild
        vc: discord.VoiceClient | None = guild.voice_client

        if not vc:
            try:
                vc = await voice_channel.connect(reconnect=True, timeout=10)
            except Exception as e:
                print(f"[TTS] Voice connection error: {e}")
                return
        elif vc.channel.id != voice_channel.id:
            try:
                await vc.move_to(voice_channel)
            except Exception as e:
                print(f"[TTS] Voice move error: {e}")
                return

        was_playing_music = vc.is_playing()
        if was_playing_music:
            self.duck_volume(guild.id, 0.15)

        self.is_playing_tts[guild.id] = True

        try:
            mp3_path = await synthesize_vietnamese_tts(message, voice=voice)
            source = create_local_audio_source(mp3_path, volume=0.9)

            tts_done_event = asyncio.Event()

            def after_tts(err):
                if err:
                    print(f"[TTS] Playback error: {err}")
                self.bot.loop.call_soon_threadsafe(tts_done_event.set)
                try:
                    if os.path.exists(mp3_path):
                        os.remove(mp3_path)
                except Exception:
                    pass

            vc.play(source, after=after_tts)
            await tts_done_event.wait()
        except Exception as e:
            print(f"[TTS] TTS Error: {e}")
        finally:
            self.is_playing_tts[guild.id] = False

            if was_playing_music and vc and vc.is_connected() and not auto_disconnect:
                self.restore_volume(guild.id)

            if auto_disconnect and vc and vc.is_connected():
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

    @commands.hybrid_command(name="play", aliases=["p"], description="Play or queue a track from YouTube, Spotify, or SoundCloud")
    async def play(self, ctx, *, query: str):
        """Play or queue a track from YouTube, Spotify, or SoundCloud."""
        if not ctx.author.voice or not ctx.author.voice.channel:
            return await ctx.reply(
                embed=jockie_error("You must be connected to a voice channel to use this command"),
                ephemeral=True,
            )

        user_vc = ctx.author.voice.channel
        guild = ctx.guild
        self.manager.text_channels[guild.id] = ctx.channel

        await ctx.defer()

        # Connect to voice channel if bot is not already connected
        vc: discord.VoiceClient | None = guild.voice_client
        if not vc:
            try:
                vc = await user_vc.connect(reconnect=True, timeout=10)
            except Exception as e:
                return await ctx.send(embed=jockie_error(f"Could not connect to voice channel: `{e}`"), ephemeral=True)
        elif vc.channel.id != user_vc.id:
            try:
                await vc.move_to(user_vc)
            except Exception:
                pass

        try:
            pl_title, tracks = await extract_tracks_from_query(query, loop=self.bot.loop)
            if not tracks:
                return await ctx.send(embed=jockie_error("No tracks were found"), ephemeral=True)

            q = self.manager.get_queue(guild.id)
            is_busy = vc.is_playing() or vc.is_paused() or self.manager.is_playing_tts.get(guild.id, False)

            if len(tracks) > 1:
                # Playlist queued
                for t in tracks:
                    q.append(
                        SongItem(
                            query=t.query_or_url,
                            requester=ctx.author,
                            title=t.title,
                            webpage_url=t.webpage_url,
                        )
                    )

                clean_pl = clean_markdown_title(pl_title)
                total_sec = sum(t.duration for t in tracks if t.duration)
                if total_sec > 0:
                    hours = total_sec // 3600
                    mins = (total_sec % 3600) // 60
                    secs = total_sec % 60
                    pl_length = f"{hours:02d}:{mins:02d}:{secs:02d}"
                else:
                    pl_length = "Unknown"

                embed = discord.Embed(title="Added Playlist")
                embed.add_field(name="Playlist", value=clean_pl[:1020], inline=False)
                embed.add_field(name="Playlist Length", value=pl_length, inline=True)
                embed.add_field(name="Tracks", value=str(len(tracks)), inline=True)
                await ctx.send(embed=embed)

                if not is_busy:
                    await self.manager.play_next(guild)
            else:
                # Single track
                single_track = tracks[0]
                song = SongItem(
                    query=single_track.query_or_url,
                    requester=ctx.author,
                    title=single_track.title,
                    webpage_url=single_track.webpage_url,
                )

                if is_busy:
                    q.append(song)
                    raw_title = single_track.title or query
                    title = clean_markdown_title(raw_title)
                    is_spotify = "spotify.com" in (single_track.webpage_url or single_track.query_or_url).lower()
                    if is_spotify:
                        icon = get_source_icon(self.bot, single_track.webpage_url or single_track.query_or_url)
                        url = single_track.webpage_url or "https://open.spotify.com"
                        embed = jockie_embed(f"{icon}Added [{title}]({url}) to the queue")
                    else:
                        embed = jockie_embed(f"Added {title} to the queue")
                    await ctx.send(embed=embed)
                else:
                    q.append(song)
                    await self.manager.play_next(guild, ctx=ctx)
        except Exception as e:
            await ctx.send(embed=jockie_error(f"Could not load track: `{e}`"), ephemeral=True)

    @commands.hybrid_command(name="pause", description="Pause the current playing track")
    async def pause(self, ctx):
        """Pause the current playing track."""
        self.manager.text_channels[ctx.guild.id] = ctx.channel
        vc: discord.VoiceClient | None = ctx.guild.voice_client
        if not vc or not vc.is_connected():
            return await ctx.send(embed=jockie_error("The player is not connected to a voice channel"), ephemeral=True)

        if vc.is_paused():
            return await ctx.send(embed=jockie_error("The player is already paused"), ephemeral=True)

        if vc.is_playing():
            vc.pause()
            await ctx.send(embed=jockie_embed("Paused the player"))
        else:
            await ctx.send(embed=jockie_error("Nothing is currently playing"), ephemeral=True)

    @commands.hybrid_command(name="resume", description="Resume the paused track")
    async def resume(self, ctx):
        """Resume the paused track."""
        self.manager.text_channels[ctx.guild.id] = ctx.channel
        vc: discord.VoiceClient | None = ctx.guild.voice_client
        if not vc or not vc.is_connected():
            return await ctx.send(embed=jockie_error("The player is not connected to a voice channel"), ephemeral=True)

        if vc.is_paused():
            vc.resume()
            await ctx.send(embed=jockie_embed("Resumed the player"))
        elif vc.is_playing():
            await ctx.send(embed=jockie_error("The player is not paused"), ephemeral=True)
        else:
            q = self.manager.get_queue(ctx.guild.id)
            if q:
                await self.manager.play_next(ctx.guild, ctx=ctx)
            else:
                await ctx.send(embed=jockie_error("The queue is empty"), ephemeral=True)

    @commands.hybrid_command(name="skip", aliases=["s"], description="Skip the current playing track")
    async def skip(self, ctx):
        """Skip the current playing track."""
        self.manager.text_channels[ctx.guild.id] = ctx.channel
        vc: discord.VoiceClient | None = ctx.guild.voice_client
        if not vc or not (vc.is_playing() or vc.is_paused()):
            return await ctx.send(embed=jockie_error("Nothing is currently playing"), ephemeral=True)

        curr = self.manager.current_song.get(ctx.guild.id)
        if curr:
            raw_title = curr.title or (curr.source.title if curr.source else "the track")
            title = clean_markdown_title(raw_title)
            url = curr.webpage_url or (curr.source.webpage_url if curr.source else "")
            msg = f"Skipped [{title}]({url})" if url else f"Skipped **{title}**"
        else:
            msg = "Skipped the current track"

        vc.stop()
        await ctx.send(embed=jockie_embed(msg))

    @commands.hybrid_command(name="stop", description="Stop playback, clear the queue, and leave the voice channel")
    async def stop(self, ctx):
        """Stop playback, clear the queue, and leave the voice channel."""
        self.manager.text_channels[ctx.guild.id] = ctx.channel
        vc: discord.VoiceClient | None = ctx.guild.voice_client
        if vc and vc.is_connected():
            self.manager.queues.pop(ctx.guild.id, None)
            self.manager.current_song.pop(ctx.guild.id, None)
            self.manager.loop_mode.pop(ctx.guild.id, None)
            self.manager.cancel_idle_timer(ctx.guild.id)
            vc.stop()
            await vc.disconnect(force=True)
            await ctx.send(embed=jockie_embed("Stopped the player and cleared the queue"))
        else:
            await ctx.send(embed=jockie_error("The player is not connected to a voice channel"), ephemeral=True)

    @commands.hybrid_command(name="queue", aliases=["q"], description="Display the current playback queue")
    async def queue(self, ctx):
        """Display the current playback queue."""
        self.manager.text_channels[ctx.guild.id] = ctx.channel
        q = self.manager.get_queue(ctx.guild.id)
        curr = self.manager.current_song.get(ctx.guild.id)
        mode = self.manager.loop_mode.get(ctx.guild.id, "off")

        if not curr and not q:
            return await ctx.send(embed=jockie_error("The queue is empty"), ephemeral=True)

        lines = []
        if curr:
            icon = get_source_icon(self.bot, curr.webpage_url or curr.query)
            raw_title = curr.title or (curr.source.title if curr.source else "Unknown track")
            title = clean_markdown_title(raw_title)
            url = curr.webpage_url or (curr.source.webpage_url if curr.source else "")
            title_md = f"[{title}]({url})" if url else f"**{title}**"
            dur = str(timedelta(seconds=curr.source.duration)) if curr.source and curr.source.duration else ""
            dur_str = f" `{dur}` |" if dur else "|"
            lines.append(f"__Now Playing:__\n{icon}{title_md} {dur_str} Requested by {curr.requester.mention}\n")

        if q:
            lines.append("__Up Next:__")
            for idx, item in enumerate(q[:10], start=1):
                icon = get_source_icon(self.bot, item.webpage_url or item.query)
                raw_name = item.title or item.query
                name = clean_markdown_title(raw_name)
                url = item.webpage_url or ""
                name_md = f"[{name}]({url})" if url else f"**{name}**"
                lines.append(f"`{idx}.` {icon}{name_md} | Requested by {item.requester.mention}")
            if len(q) > 10:
                lines.append(f"\n*... and {len(q) - 10} more tracks.*")

        total_tracks = len(q) + (1 if curr else 0)
        footer_parts = [f"{total_tracks} track{'s' if total_tracks != 1 else ''} in queue"]
        if mode != "off":
            footer_parts.append(f"Loop: {mode}")

        embed = jockie_embed("\n".join(lines))
        embed.set_footer(text=" • ".join(footer_parts))
        await ctx.send(embed=embed)

    @commands.hybrid_command(name="nowplaying", aliases=["np"], description="Display the currently playing track")
    async def nowplaying(self, ctx):
        """Display information about the currently playing track."""
        self.manager.text_channels[ctx.guild.id] = ctx.channel
        vc: discord.VoiceClient | None = ctx.guild.voice_client
        curr = self.manager.current_song.get(ctx.guild.id)
        if not vc or not curr or not (vc.is_playing() or vc.is_paused()):
            return await ctx.send(embed=jockie_error("Nothing is currently playing"), ephemeral=True)

        icon = get_source_icon(self.bot, curr.webpage_url or curr.query)
        raw_title = curr.title or (curr.source.title if curr.source else "Unknown track")
        title = clean_markdown_title(raw_title)
        url = curr.webpage_url or (curr.source.webpage_url if curr.source else "")
        title_md = f"[{title}]({url})" if url else f"**{title}**"
        dur = str(timedelta(seconds=curr.source.duration)) if curr.source and curr.source.duration else "Unknown"

        status = "⏸️ Paused" if vc.is_paused() else "▶️ Playing"
        desc = (
            f"{icon}**Now Playing:** {title_md}\n\n"
            f"Status: `{status}` • Duration: `{dur}`\n"
            f"Requested by: {curr.requester.mention}"
        )
        await ctx.send(embed=jockie_embed(desc))

    @commands.hybrid_command(name="loop", description="Toggle or set loop mode: off, track, queue")
    async def loop(self, ctx, mode: Literal["off", "track", "queue"] | None = None):
        """Toggle or set loop mode: off, track, queue."""
        self.manager.text_channels[ctx.guild.id] = ctx.channel
        current = self.manager.loop_mode.get(ctx.guild.id, "off")
        if mode is None:
            transitions = {"off": "track", "track": "queue", "queue": "off"}
            mode = transitions.get(current, "off")

        self.manager.loop_mode[ctx.guild.id] = mode
        if mode == "track":
            msg = "I will now repeat the current track"
        elif mode == "queue":
            msg = "Loop mode set to queue"
        else:
            msg = "Loop mode disabled"

        await ctx.send(embed=jockie_embed(msg))

    @commands.hybrid_command(name="volume", aliases=["vol"], description="Set the player volume (1-100)")
    async def volume(self, ctx, volume: int):
        """Set playback volume between 1 and 100 percent."""
        self.manager.text_channels[ctx.guild.id] = ctx.channel
        vc: discord.VoiceClient | None = ctx.guild.voice_client
        if not vc or not vc.is_connected():
            return await ctx.send(embed=jockie_error("The player is not connected to a voice channel"), ephemeral=True)

        if not (1 <= volume <= 100):
            return await ctx.send(embed=jockie_error("Volume must be between 1 and 100"), ephemeral=True)

        self.manager.volumes[ctx.guild.id] = volume / 100.0
        if vc.source and isinstance(vc.source, discord.PCMVolumeTransformer):
            vc.source.volume = volume / 100.0

        await ctx.send(embed=jockie_embed(f"Set the volume to {volume}%"))

    @commands.Cog.listener()
    async def on_voice_state_update(self, member: discord.Member, before: discord.VoiceState, after: discord.VoiceState):
        """Automatically disconnect and clean queue when all human listeners leave the voice channel."""
        if before.channel is None:
            return

        guild = before.channel.guild
        vc: discord.VoiceClient | None = guild.voice_client

        if vc and vc.is_connected() and vc.channel == before.channel:
            humans = [m for m in vc.channel.members if not m.bot]
            if len(humans) == 0:
                self.manager.queues.pop(guild.id, None)
                self.manager.current_song.pop(guild.id, None)
                self.manager.loop_mode.pop(guild.id, None)
                self.manager.cancel_idle_timer(guild.id)
                try:
                    vc.stop()
                    await vc.disconnect(force=True)
                except Exception as e:
                    print(f"[Music] Error disconnecting from empty channel: {e}")


async def setup(bot: commands.Bot):
    await bot.add_cog(MusicVoice(bot))
