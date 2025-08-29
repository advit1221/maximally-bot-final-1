import logging
from bot.core.logger import setup_logging
from bot.core.bot import MaximallyBot
from config import Config


def main() -> None:
    # Initialize logging with configured level
    setup_logging(level=Config.LOG_LEVEL)

    # Start the bot
    bot = MaximallyBot()
    bot.run(Config.DISCORD_TOKEN)


if __name__ == "__main__":
    main()
