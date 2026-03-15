import os
import logging
import discord
from discord import app_commands
from groq import Groq
from dotenv import load_dotenv

load_dotenv()

logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO,
)
logger = logging.getLogger(__name__)

DISCORD_TOKEN = os.getenv("DISCORD_TOKEN")
GROQ_API_KEY = os.getenv("GROQ_API_KEY")

groq_client = Groq(api_key=GROQ_API_KEY)

SYSTEM_PROMPT = """You are a helpful AI assistant. Answer clearly, concisely and friendly.
If you don't know the answer — say so, don't make things up."""

# Зберігаємо історію розмов: { user_id: [...] }
conversation_history: dict[int, list] = {}
MAX_HISTORY = 20


def get_history(user_id: int) -> list:
    return conversation_history.get(user_id, [])


def add_to_history(user_id: int, role: str, content: str):
    if user_id not in conversation_history:
        conversation_history[user_id] = []
    conversation_history[user_id].append({"role": role, "content": content})
    if len(conversation_history[user_id]) > MAX_HISTORY:
        conversation_history[user_id] = conversation_history[user_id][-MAX_HISTORY:]


def clear_history(user_id: int):
    conversation_history[user_id] = []


class MyBot(discord.Client):
    def __init__(self):
        intents = discord.Intents.default()
        intents.message_content = True
        super().__init__(intents=intents)
        self.tree = app_commands.CommandTree(self)

    async def setup_hook(self):
        await self.tree.sync()
        logger.info("Slash commands synced!")

    async def on_ready(self):
        logger.info(f"Бот запущено як {self.user}")


bot = MyBot()


@bot.tree.command(name="chat", description="Chat with AI assistant")
@app_commands.describe(message="Your message to the AI")
async def chat(interaction: discord.Interaction, message: str):
    await interaction.response.defer(thinking=True)

    user_id = interaction.user.id
    add_to_history(user_id, "user", message)

    messages = [{"role": "system", "content": SYSTEM_PROMPT}] + get_history(user_id)

    try:
        response = groq_client.chat.completions.create(
            model="llama-3.3-70b-versatile",
            messages=messages,
            max_tokens=1024,
            temperature=0.7,
        )
        reply = response.choices[0].message.content
        add_to_history(user_id, "assistant", reply)

        # Discord має ліміт 2000 символів
        if len(reply) > 1900:
            reply = reply[:1900] + "..."

        await interaction.followup.send(f"**You:** {message}\n\n**AI:** {reply}")

    except Exception as e:
        logger.error(f"Groq error: {e}")
        await interaction.followup.send("❌ Error contacting AI. Please try again.")


@bot.tree.command(name="clear", description="Clear your conversation history")
async def clear(interaction: discord.Interaction):
    clear_history(interaction.user.id)
    await interaction.response.send_message("🧹 Conversation history cleared!", ephemeral=True)


@bot.tree.command(name="help", description="Show available commands")
async def help_command(interaction: discord.Interaction):
    embed = discord.Embed(
        title="🤖 AI Assistant Bot",
        description="Powered by Groq (LLaMA 3.3 70B)",
        color=discord.Color.blue()
    )
    embed.add_field(name="/chat [message]", value="Chat with the AI assistant", inline=False)
    embed.add_field(name="/clear", value="Clear your conversation history", inline=False)
    embed.add_field(name="/help", value="Show this help message", inline=False)
    await interaction.response.send_message(embed=embed)


# Також відповідає на звичайні згадки (@бот)
@bot.event
async def on_message(message: discord.Message):
    if message.author == bot.user:
        return

    if bot.user in message.mentions:
        user_id = message.author.id
        text = message.content.replace(f"<@{bot.user.id}>", "").strip()

        if not text:
            await message.reply("Привіт! Використовуй `/chat [повідомлення]` щоб поспілкуватись зі мною.")
            return

        async with message.channel.typing():
            add_to_history(user_id, "user", text)
            messages = [{"role": "system", "content": SYSTEM_PROMPT}] + get_history(user_id)

            try:
                response = groq_client.chat.completions.create(
                    model="llama-3.3-70b-versatile",
                    messages=messages,
                    max_tokens=1024,
                    temperature=0.7,
                )
                reply = response.choices[0].message.content
                add_to_history(user_id, "assistant", reply)

                if len(reply) > 1900:
                    reply = reply[:1900] + "..."

                await message.reply(reply)

            except Exception as e:
                logger.error(f"Groq error: {e}")
                await message.reply("❌ Error contacting AI. Please try again.")


bot.run(DISCORD_TOKEN)
