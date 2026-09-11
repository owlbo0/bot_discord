"""Environment-backed configuration. Copy .env.example to .env."""
import os
from dataclasses import dataclass
from datetime import datetime
from zoneinfo import ZoneInfo
from dotenv import load_dotenv

load_dotenv()

@dataclass(frozen=True)
class Settings:
    token: str = os.getenv("DISCORD_TOKEN", "")
    music_token: str = os.getenv("MUSIC_DISCORD_TOKEN", "")
    guild_id: int = int(os.getenv("GUILD_ID", "0"))
    host_id: int = int(os.getenv("HOST_ID", "0"))
    maintainer_id: int = int(os.getenv("MAINTAINER_ID", "0"))
    channel_id: int = int(os.getenv("CHANNEL_ID", "0"))
    timezone: ZoneInfo = ZoneInfo("Asia/Ho_Chi_Minh")

settings = Settings()


def local_now() -> datetime:
    """Return the single authoritative clock used for habits and streaks."""
    return datetime.now(settings.timezone)
