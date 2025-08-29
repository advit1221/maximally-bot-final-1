import discord
from discord.ext import commands
from discord import app_commands
import logging

from config import Config
from .database import db
from bot.cogs.find import FindCog
from bot.cogs.profile import ProfileCog
from bot.cogs.feedback import FeedbackCog
from bot.cogs.team import TeamCog
from bot.cogs.volunteer import VolunteerCog
from bot.core.logger import setup_logging


class MaximallyBot(commands.Bot):
    def __init__(self):
        intents = discord.Intents.default()
        super().__init__(command_prefix=commands.when_mentioned_or("!"), intents=intents,
                         activity=discord.Activity(
                             type=discord.ActivityType.watching,
                             name="you all...!"
                         ))
        self.logger = setup_logging("maximally")
        self.config = Config

    async def setup_hook(self):
        try:
            await self.add_cog(ProfileCog(self))
            await self.add_cog(FindCog(self))
            await self.add_cog(FeedbackCog(self))
            await self.add_cog(TeamCog(self))
            await self.add_cog(VolunteerCog(self))
        except Exception as e:
            self.logger.error(f"Failed to load cogs: {e}")

        if self.config.GUILD_ID:
            try:
                guild = discord.Object(id=int(self.config.GUILD_ID))
                self.tree.copy_global_to(guild=guild)
                await self.tree.sync(guild=guild)
                self.logger.info("Synced commands to guild")
            except Exception as e:
                self.logger.error(f"Failed to sync commands to guild: {e}")
        else:
            try:
                await self.tree.sync()
                self.logger.info("Synced global commands")
            except Exception as e:
                self.logger.error(f"Failed to sync global commands: {e}")

    async def on_ready(self):
        self.logger.info(f"Logged in as {self.user} (ID: {self.user.id})")


__all__ = ["MaximallyBot"]
