# Discord Groq Bot

AI-бот для Discord на базі Groq (LLaMA 3.3 70B).

## Функції
- 💬 `/chat [message]` — чат з AI
- 🧠 Пам'ять розмови (контекст до 20 повідомлень на юзера)
- 🧹 `/clear` — очистити історію
- ❓ `/help` — список команд
- 📢 Відповідає на згадки (@бот)

## Налаштування Discord бота

1. Зайди на https://discord.com/developers/applications
2. New Application → дай назву
3. Bot → Add Bot → скопіюй Token
4. OAuth2 → URL Generator:
   - Scopes: `bot` + `applications.commands`
   - Bot Permissions: `Send Messages`, `Read Message History`, `Use Slash Commands`
5. Скопіюй URL і додай бота на свій сервер

## Локальний запуск

1. Створи `.env`:
   ```
   DISCORD_TOKEN=твій_discord_токен
   GROQ_API_KEY=твій_groq_ключ
   ```
2. Встанови залежності:
   ```bash
   pip install -r requirements.txt
   ```
3. Запусти:
   ```bash
   python bot.py
   ```

## Деплой на Railway

1. Завантаж на GitHub (без .env!)
2. Railway → New Project → Deploy from GitHub
3. Додай змінні середовища:
   - `DISCORD_TOKEN`
   - `GROQ_API_KEY`
