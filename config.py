import os
from dataclasses import dataclass
from dotenv import load_dotenv

load_dotenv()


@dataclass
class Config:
    DISCORD_TOKEN: str = os.getenv("DISCORD_TOKEN", "")
    GUILD_ID: str | None = os.getenv("GUILD_ID")
    MAXIMALLY_LOGO_URL: str = os.getenv("MAXIMALLY_LOGO_URL", "")
    DATABASE_PATH: str = os.getenv("DATABASE_PATH", "data/profiles.db")


class ConfigAlt:
    DISCORD_TOKEN = os.getenv("DISCORD_TOKEN")
    GUILD_ID = int(os.getenv("GUILD_ID")) if os.getenv("GUILD_ID") else None
    LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO")
    MAXIMALLY_LOGO_URL = os.getenv("MAXIMALLY_LOGO_URL")
    DATABASE_PATH = "data/profiles.db"


__all__ = ["Config", "ConfigAlt"]
