import discord
from discord.ext import commands
from config import get_token

intents = discord.Intents.default()
intents.message_content = True
intents.members = True
intents.dm_messages = True

bot = commands.Bot(command_prefix="!", intents=intents)


@bot.event
async def on_ready():
    print(f"✅ {bot.user} запущений!")
    await bot.load_extension("cogs.apply")
    await bot.load_extension("cogs.settings")
    await bot.tree.sync()
    print("✅ Slash-команди синхронізовані")


bot.run(get_token())
