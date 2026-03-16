# 📋 Apply Bot — Система заявок для Discord

Бот для подачі та розгляду заявок (анкет) з інтерактивним меню налаштування як у NAVA.

---

## 🚀 Деплой на Railway

```bash
git init && git add . && git commit -m "init"
git remote add origin https://github.com/ВАШ/apply-bot.git
git push -u origin main
```
Railway → New Project → Deploy from GitHub → Variables → `DISCORD_TOKEN=токен`

---

## ⚙️ Перше налаштування

```
/settings
```
→ "Create application" → вводите назву і емодзі  
→ Channel/role settings → Channel (канал куди надходять заявки)  
→ Important settings → Questions → додайте питання  
→ Надішліть панель: `/panel`

---

## 📋 Команди

| Команда | Опис |
|---------|------|
| `/apply` | Подати заявку (вибір типу → DM-інтерв'ю) |
| `/panel` | Надіслати кнопку подачі заявок у канал |
| `/settings` | Панель управління заявками (адмін) |
| `/ban-from-apply` | Заблокувати юзера від подачі |
| `/unban-from-apply` | Розблокувати юзера |

---

## 🔄 Флоу заявки

1. Юзер → `/apply` або кнопка на панелі
2. Вибирає тип зі списку
3. Бот пише питання в **DM** по одному (5 хв на відповідь)
4. Готова заявка з'являється у каналі зі кнопками **✅ Прийняти / ❌ Відхилити / 👤 Профіль**
5. Адмін натискає → вводить причину → рішення застосовується:
   - Видаються/знімаються ролі
   - Юзер отримує DM з рішенням
   - Embed у каналі оновлюється

---

## 🔐 Privileged Intents (Discord Developer Portal)

- ✅ SERVER MEMBERS INTENT  
- ✅ MESSAGE CONTENT INTENT  
- ✅ Права бота: Manage Roles, Send Messages, Embed Links, Read Message History
