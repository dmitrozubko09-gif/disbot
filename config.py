import json, os
from dotenv import load_dotenv

load_dotenv()

_data_dir = os.environ.get("RAILWAY_VOLUME_MOUNT_PATH", ".")
CONFIG_FILE  = os.path.join(_data_dir, "bot_config.json")
APPS_FILE    = os.path.join(_data_dir, "applications.json")

# Дефолтна конфігурація — зберігається у bot_config.json
DEFAULT_CONFIG = {
    # Список типів заявок. Кожен тип:
    # {
    #   "id": str,          унікальний ідентифікатор
    #   "name": str,        назва (відображається скрізь)
    #   "emoji": str,       емодзі
    #   "channel_id": int,  канал куди надходять заявки
    #   "log_channel_id": int | None,   канал логів подій
    #   "ping_role_id": int | None,     роль яку пінгують при новій заявці
    #   "temp_role_id": int | None,     тимчасова роль під час розгляду
    #   "accept_roles": [int],          ролі які видаються при прийнятті
    #   "remove_roles": [int],          ролі які знімаються при прийнятті
    #   "processing_roles": [int],      ролі що можуть приймати/відхиляти (крім адмінів)
    #   "banned_user_ids": [int],       заблоковані юзери
    #   "limit": int | None,            макс. активних заявок одночасно
    #   "delete_thread": bool,          видаляти канал після рішення
    #   "questions": [str],             список питань (макс 5)
    # }
    "applications": [],
    "admin_roles": [],          # Ролі з доступом до /settings
}


def load_config() -> dict:
    if os.path.exists(CONFIG_FILE):
        with open(CONFIG_FILE, "r", encoding="utf-8") as f:
            saved = json.load(f)
        return {**DEFAULT_CONFIG, **saved}
    return DEFAULT_CONFIG.copy()


def save_config(cfg: dict):
    os.makedirs(os.path.dirname(CONFIG_FILE) or ".", exist_ok=True)
    with open(CONFIG_FILE, "w", encoding="utf-8") as f:
        json.dump(cfg, f, ensure_ascii=False, indent=2)


def load_apps() -> dict:
    if os.path.exists(APPS_FILE):
        with open(APPS_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    return {}


def save_apps(apps: dict):
    os.makedirs(os.path.dirname(APPS_FILE) or ".", exist_ok=True)
    with open(APPS_FILE, "w", encoding="utf-8") as f:
        json.dump(apps, f, ensure_ascii=False, indent=2)


def get_token() -> str:
    token = os.environ.get("DISCORD_TOKEN")
    if not token:
        raise RuntimeError(
            "❌ DISCORD_TOKEN не знайдено!\n"
            "  Локально: створіть .env з DISCORD_TOKEN=ваш_токен\n"
            "  Railway: додайте змінну у Variables tab"
        )
    return token


config = load_config()
