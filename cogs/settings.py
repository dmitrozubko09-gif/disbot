"""
cogs/settings.py — Інтерактивне меню /settings

Структура меню (як на скріншотах):
  /settings
    └─ Select Menu: вибір типу заявки або "Create application"
         └─ Manage application (embed зі всіма параметрами)
              ├─ Channel/role settings  ← розкривний розділ
              │    ├─ Roles             (ролі при прийнятті)
              │    ├─ Ping role
              │    ├─ Temporary role
              │    ├─ Channel
              │    └─ Processing access
              ├─ Text/numeric settings
              │    ├─ Name
              │    ├─ Emoji
              │    ├─ Limit
              │    └─ Delete thread
              └─ Important settings
                   ├─ Questions        (додати/видалити питання)
                   ├─ Banned users
                   └─ Delete           (видалити тип заявки)
"""

import discord
from discord.ext import commands
from discord import app_commands
from config import config, save_config
import uuid


# ── Перевірка прав ─────────────────────────────────────────────────────────────
def is_admin(member: discord.Member) -> bool:
    if member.guild_permissions.administrator:
        return True
    return any(r.id in config.get("admin_roles", []) for r in member.roles)


# ── Форматування embed поточного стану заявки ─────────────────────────────────
def build_manage_embed(app_type: dict, guild: discord.Guild) -> discord.Embed:
    def fmt_role(rid):
        if not rid:
            return "No"
        r = guild.get_role(rid)
        return r.mention if r else f"`{rid}`"

    def fmt_ch(cid):
        if not cid:
            return "No"
        c = guild.get_channel(cid)
        return c.mention if c else f"`{cid}`"

    def fmt_roles(lst):
        if not lst:
            return "No"
        return " • ".join(fmt_role(r) for r in lst)

    embed = discord.Embed(
        title=f"Manage application  •  {app_type.get('emoji', '')} {app_type['name']}",
        color=discord.Color.blurple(),
    )

    body = (
        f"🎭 **Roles:** {fmt_roles(app_type.get('accept_roles', []))}\n"
        f"💻 **Ping role:** {fmt_role(app_type.get('ping_role_id'))}\n"
        f"♻️ **Temporary role:** {fmt_role(app_type.get('temp_role_id'))}\n"
        f"🖥️ **Channel:** {fmt_ch(app_type.get('channel_id'))}\n"
        f"📋 **Event log:** {fmt_ch(app_type.get('log_channel_id'))}\n"
        f"📄 **Processing access:** {fmt_roles(app_type.get('processing_roles', []))}\n\n"
        f"🎨 **Emoji:** {app_type.get('emoji') or 'No'}\n"
        f"🟥 **Limit:** {app_type.get('limit') or 'No'}\n"
        f"❌ **Delete thread:** {'Yes' if app_type.get('delete_thread') else 'No'}\n\n"
        f"🔞 **Banned users:** {len(app_type.get('banned_user_ids', []))}/25\n"
        f"💬 **Questions:** {len(app_type.get('questions', []))}/5"
    )
    embed.description = body
    return embed


# ══════════════════════════════════════════════════════════════════════════════
#  MODALS
# ══════════════════════════════════════════════════════════════════════════════

class CreateAppModal(discord.ui.Modal, title="Створити тип заявки"):
    name  = discord.ui.TextInput(label="Назва", placeholder="Заявка в сім'ю", max_length=50)
    emoji = discord.ui.TextInput(label="Емодзі", placeholder="🎫", max_length=4, required=False)

    async def on_submit(self, interaction: discord.Interaction):
        app_type = {
            "id": str(uuid.uuid4())[:8],
            "name": str(self.name),
            "emoji": str(self.emoji) or "🎫",
            "channel_id": None,
            "log_channel_id": None,
            "ping_role_id": None,
            "temp_role_id": None,
            "accept_roles": [],
            "remove_roles": [],
            "processing_roles": [],
            "banned_user_ids": [],
            "limit": None,
            "delete_thread": False,
            "questions": [],
        }
        config["applications"].append(app_type)
        save_config(config)
        embed = build_manage_embed(app_type, interaction.guild)
        view = ManageAppView(app_type["id"], interaction.guild)
        await interaction.response.edit_message(embed=embed, view=view)


class AddQuestionModal(discord.ui.Modal, title="Додати питання"):
    question = discord.ui.TextInput(
        label="Текст питання",
        placeholder="Вкажіть ваш вік...",
        max_length=200,
        style=discord.TextStyle.paragraph,
    )

    def __init__(self, app_id: str):
        super().__init__()
        self.app_id = app_id

    async def on_submit(self, interaction: discord.Interaction):
        app_type = next((a for a in config["applications"] if a["id"] == self.app_id), None)
        if not app_type:
            await interaction.response.send_message("❌ Тип не знайдено.", ephemeral=True)
            return
        qs = app_type.setdefault("questions", [])
        if len(qs) >= 5:
            await interaction.response.send_message("❌ Максимум 5 питань.", ephemeral=True)
            return
        qs.append(str(self.question))
        save_config(config)
        embed = build_manage_embed(app_type, interaction.guild)
        view = ManageAppView(self.app_id, interaction.guild)
        await interaction.response.edit_message(embed=embed, view=view)


class SetNameModal(discord.ui.Modal, title="Змінити назву"):
    name = discord.ui.TextInput(label="Нова назва", max_length=50)

    def __init__(self, app_id: str):
        super().__init__()
        self.app_id = app_id

    async def on_submit(self, interaction: discord.Interaction):
        app_type = next((a for a in config["applications"] if a["id"] == self.app_id), None)
        if not app_type:
            return
        app_type["name"] = str(self.name)
        save_config(config)
        embed = build_manage_embed(app_type, interaction.guild)
        view = ManageAppView(self.app_id, interaction.guild)
        await interaction.response.edit_message(embed=embed, view=view)


class SetEmojiModal(discord.ui.Modal, title="Змінити емодзі"):
    emoji = discord.ui.TextInput(label="Емодзі", max_length=4)

    def __init__(self, app_id: str):
        super().__init__()
        self.app_id = app_id

    async def on_submit(self, interaction: discord.Interaction):
        app_type = next((a for a in config["applications"] if a["id"] == self.app_id), None)
        if not app_type:
            return
        app_type["emoji"] = str(self.emoji)
        save_config(config)
        embed = build_manage_embed(app_type, interaction.guild)
        view = ManageAppView(self.app_id, interaction.guild)
        await interaction.response.edit_message(embed=embed, view=view)


class SetLimitModal(discord.ui.Modal, title="Встановити ліміт"):
    limit = discord.ui.TextInput(label="Макс. активних заявок (0 = без ліміту)", max_length=3)

    def __init__(self, app_id: str):
        super().__init__()
        self.app_id = app_id

    async def on_submit(self, interaction: discord.Interaction):
        app_type = next((a for a in config["applications"] if a["id"] == self.app_id), None)
        if not app_type:
            return
        val = str(self.limit).strip()
        app_type["limit"] = int(val) if val.isdigit() and int(val) > 0 else None
        save_config(config)
        embed = build_manage_embed(app_type, interaction.guild)
        view = ManageAppView(self.app_id, interaction.guild)
        await interaction.response.edit_message(embed=embed, view=view)


# ══════════════════════════════════════════════════════════════════════════════
#  ПІДМЕНЮ — Channel/Role Settings
# ══════════════════════════════════════════════════════════════════════════════

class ChannelRoleSettingsView(discord.ui.View):
    def __init__(self, app_id: str, guild: discord.Guild):
        super().__init__(timeout=120)
        self.app_id = app_id
        self.guild = guild

        options = [
            discord.SelectOption(label="Roles",            description="Ролі що видаються при прийнятті",       emoji="🎭", value="accept_roles"),
            discord.SelectOption(label="Ping role",         description="Роль яку пінгують при новій заявці",    emoji="💻", value="ping_role"),
            discord.SelectOption(label="Temporary role",    description="Тимчасова роль під час розгляду",       emoji="♻️", value="temp_role"),
            discord.SelectOption(label="Channel",           description="Канал куди надходять заявки",           emoji="🖥️", value="channel"),
            discord.SelectOption(label="Processing access", description="Хто може розглядати заявки",            emoji="📄", value="processing_roles"),
            discord.SelectOption(label="Log channel",       description="Канал для логів подій",                 emoji="📋", value="log_channel"),
        ]
        select = discord.ui.Select(placeholder="Оберіть параметр...", options=options)
        select.callback = self._on_select
        self.add_item(select)

    async def _on_select(self, interaction: discord.Interaction):
        choice = interaction.data["values"][0]
        app_type = next((a for a in config["applications"] if a["id"] == self.app_id), None)
        if not app_type:
            await interaction.response.send_message("❌", ephemeral=True)
            return

        # Показуємо відповідний Select для ролі або каналу
        if choice in ("accept_roles", "processing_roles"):
            view = RolePickerView(self.app_id, choice, self.guild, multi=True)
            await interaction.response.edit_message(
                embed=discord.Embed(description=f"Оберіть ролі для **{choice}**:", color=discord.Color.blurple()),
                view=view,
            )
        elif choice in ("ping_role", "temp_role"):
            view = RolePickerView(self.app_id, choice, self.guild, multi=False)
            await interaction.response.edit_message(
                embed=discord.Embed(description=f"Оберіть роль для **{choice}**:", color=discord.Color.blurple()),
                view=view,
            )
        elif choice in ("channel", "log_channel"):
            view = ChannelPickerView(self.app_id, choice, self.guild)
            await interaction.response.edit_message(
                embed=discord.Embed(description=f"Оберіть канал для **{choice}**:", color=discord.Color.blurple()),
                view=view,
            )

    @discord.ui.button(label="◀ Назад", style=discord.ButtonStyle.secondary, row=1)
    async def back(self, interaction: discord.Interaction, button: discord.ui.Button):
        app_type = next((a for a in config["applications"] if a["id"] == self.app_id), None)
        embed = build_manage_embed(app_type, self.guild)
        view = ManageAppView(self.app_id, self.guild)
        await interaction.response.edit_message(embed=embed, view=view)


class RolePickerView(discord.ui.View):
    def __init__(self, app_id: str, field: str, guild: discord.Guild, multi: bool):
        super().__init__(timeout=120)
        self.app_id = app_id
        self.field = field
        self.guild = guild
        self.multi = multi

        roles = [r for r in guild.roles if r.name != "@everyone"][:25]
        options = [discord.SelectOption(label=r.name, value=str(r.id)) for r in roles]
        if not options:
            return

        select = discord.ui.Select(
            placeholder="Оберіть роль...",
            options=options,
            max_values=len(options) if multi else 1,
        )
        select.callback = self._on_select
        self.add_item(select)

    async def _on_select(self, interaction: discord.Interaction):
        values = [int(v) for v in interaction.data["values"]]
        app_type = next((a for a in config["applications"] if a["id"] == self.app_id), None)
        if not app_type:
            return

        if self.field == "accept_roles":
            app_type["accept_roles"] = values
        elif self.field == "processing_roles":
            app_type["processing_roles"] = values
        elif self.field == "ping_role":
            app_type["ping_role_id"] = values[0]
        elif self.field == "temp_role":
            app_type["temp_role_id"] = values[0]

        save_config(config)
        embed = build_manage_embed(app_type, self.guild)
        view = ManageAppView(self.app_id, self.guild)
        await interaction.response.edit_message(embed=embed, view=view)

    @discord.ui.button(label="◀ Назад", style=discord.ButtonStyle.secondary, row=1)
    async def back(self, interaction: discord.Interaction, button: discord.ui.Button):
        view = ChannelRoleSettingsView(self.app_id, self.guild)
        await interaction.response.edit_message(
            embed=discord.Embed(description="Channel/role settings", color=discord.Color.blurple()),
            view=view,
        )

    @discord.ui.button(label="✖ Очистити", style=discord.ButtonStyle.danger, row=1)
    async def clear(self, interaction: discord.Interaction, button: discord.ui.Button):
        app_type = next((a for a in config["applications"] if a["id"] == self.app_id), None)
        if app_type:
            if self.field in ("accept_roles", "processing_roles"):
                app_type[self.field] = []
            elif self.field == "ping_role":
                app_type["ping_role_id"] = None
            elif self.field == "temp_role":
                app_type["temp_role_id"] = None
            save_config(config)
        embed = build_manage_embed(app_type, self.guild)
        view = ManageAppView(self.app_id, self.guild)
        await interaction.response.edit_message(embed=embed, view=view)


class ChannelPickerView(discord.ui.View):
    def __init__(self, app_id: str, field: str, guild: discord.Guild):
        super().__init__(timeout=120)
        self.app_id = app_id
        self.field = field
        self.guild = guild

        channels = [c for c in guild.text_channels][:25]
        options = [discord.SelectOption(label=f"#{c.name}", value=str(c.id)) for c in channels]
        if not options:
            return

        select = discord.ui.Select(placeholder="Оберіть канал...", options=options)
        select.callback = self._on_select
        self.add_item(select)

    async def _on_select(self, interaction: discord.Interaction):
        value = int(interaction.data["values"][0])
        app_type = next((a for a in config["applications"] if a["id"] == self.app_id), None)
        if not app_type:
            return

        if self.field == "channel":
            app_type["channel_id"] = value
        elif self.field == "log_channel":
            app_type["log_channel_id"] = value

        save_config(config)
        embed = build_manage_embed(app_type, self.guild)
        view = ManageAppView(self.app_id, self.guild)
        await interaction.response.edit_message(embed=embed, view=view)

    @discord.ui.button(label="◀ Назад", style=discord.ButtonStyle.secondary, row=1)
    async def back(self, interaction: discord.Interaction, button: discord.ui.Button):
        view = ChannelRoleSettingsView(self.app_id, self.guild)
        await interaction.response.edit_message(
            embed=discord.Embed(description="Channel/role settings", color=discord.Color.blurple()),
            view=view,
        )


# ══════════════════════════════════════════════════════════════════════════════
#  ПІДМЕНЮ — Important Settings (питання + бани)
# ══════════════════════════════════════════════════════════════════════════════

class ImportantSettingsView(discord.ui.View):
    def __init__(self, app_id: str, guild: discord.Guild):
        super().__init__(timeout=120)
        self.app_id = app_id
        self.guild = guild

        options = [
            discord.SelectOption(label="Questions",    description="Управляти питаннями анкети",     emoji="💬", value="questions"),
            discord.SelectOption(label="Banned users", description="Управляти забаненими юзерами",   emoji="🔞", value="banned"),
            discord.SelectOption(label="Delete",       description="Видалити цей тип заявки",        emoji="❌", value="delete"),
        ]
        select = discord.ui.Select(placeholder="Оберіть дію...", options=options)
        select.callback = self._on_select
        self.add_item(select)

    async def _on_select(self, interaction: discord.Interaction):
        choice = interaction.data["values"][0]
        app_type = next((a for a in config["applications"] if a["id"] == self.app_id), None)

        if choice == "questions":
            view = QuestionsView(self.app_id, self.guild)
            qs = app_type.get("questions", [])
            desc = "\n".join(f"**{i+1}.** {q}" for i, q in enumerate(qs)) or "Питань поки немає."
            embed = discord.Embed(title="💬 Питання анкети", description=desc, color=discord.Color.blurple())
            embed.set_footer(text=f"{len(qs)}/5 питань")
            await interaction.response.edit_message(embed=embed, view=view)

        elif choice == "banned":
            view = BannedUsersView(self.app_id, self.guild)
            banned = app_type.get("banned_user_ids", [])
            desc = "\n".join(f"<@{uid}>" for uid in banned) or "Немає заблокованих."
            embed = discord.Embed(title="🔞 Заблоковані юзери", description=desc, color=discord.Color.red())
            embed.set_footer(text=f"{len(banned)}/25")
            await interaction.response.edit_message(embed=embed, view=view)

        elif choice == "delete":
            config["applications"] = [a for a in config["applications"] if a["id"] != self.app_id]
            save_config(config)
            embed = discord.Embed(description="🗑️ Тип заявки видалено.", color=discord.Color.red())
            await interaction.response.edit_message(embed=embed, view=None)

    @discord.ui.button(label="◀ Назад", style=discord.ButtonStyle.secondary, row=1)
    async def back(self, interaction: discord.Interaction, button: discord.ui.Button):
        app_type = next((a for a in config["applications"] if a["id"] == self.app_id), None)
        embed = build_manage_embed(app_type, self.guild)
        view = ManageAppView(self.app_id, self.guild)
        await interaction.response.edit_message(embed=embed, view=view)


class QuestionsView(discord.ui.View):
    def __init__(self, app_id: str, guild: discord.Guild):
        super().__init__(timeout=120)
        self.app_id = app_id
        self.guild = guild

        app_type = next((a for a in config["applications"] if a["id"] == app_id), None)
        qs = app_type.get("questions", []) if app_type else []

        if qs:
            options = [discord.SelectOption(label=f"Видалити: {q[:50]}", value=str(i)) for i, q in enumerate(qs)]
            select = discord.ui.Select(placeholder="Оберіть питання для видалення...", options=options)
            select.callback = self._on_delete_select
            self.add_item(select)

    async def _on_delete_select(self, interaction: discord.Interaction):
        idx = int(interaction.data["values"][0])
        app_type = next((a for a in config["applications"] if a["id"] == self.app_id), None)
        if app_type:
            qs = app_type.get("questions", [])
            if 0 <= idx < len(qs):
                qs.pop(idx)
            save_config(config)
        await self._refresh(interaction, app_type)

    @discord.ui.button(label="➕ Додати питання", style=discord.ButtonStyle.success, row=1)
    async def add_q(self, interaction: discord.Interaction, button: discord.ui.Button):
        app_type = next((a for a in config["applications"] if a["id"] == self.app_id), None)
        if app_type and len(app_type.get("questions", [])) >= 5:
            await interaction.response.send_message("❌ Максимум 5 питань.", ephemeral=True)
            return
        await interaction.response.send_modal(AddQuestionModal(self.app_id))

    @discord.ui.button(label="◀ Назад", style=discord.ButtonStyle.secondary, row=1)
    async def back(self, interaction: discord.Interaction, button: discord.ui.Button):
        view = ImportantSettingsView(self.app_id, self.guild)
        await interaction.response.edit_message(
            embed=discord.Embed(description="Important settings", color=discord.Color.blurple()),
            view=view,
        )

    async def _refresh(self, interaction, app_type):
        qs = app_type.get("questions", []) if app_type else []
        desc = "\n".join(f"**{i+1}.** {q}" for i, q in enumerate(qs)) or "Питань поки немає."
        embed = discord.Embed(title="💬 Питання анкети", description=desc, color=discord.Color.blurple())
        embed.set_footer(text=f"{len(qs)}/5 питань")
        view = QuestionsView(self.app_id, self.guild)
        await interaction.response.edit_message(embed=embed, view=view)


class BannedUsersView(discord.ui.View):
    def __init__(self, app_id: str, guild: discord.Guild):
        super().__init__(timeout=120)
        self.app_id = app_id
        self.guild = guild

        app_type = next((a for a in config["applications"] if a["id"] == app_id), None)
        banned = app_type.get("banned_user_ids", []) if app_type else []

        if banned:
            options = [discord.SelectOption(label=f"Розблокувати: {uid}", value=str(uid)) for uid in banned[:25]]
            select = discord.ui.Select(placeholder="Оберіть юзера для розблокування...", options=options)
            select.callback = self._on_unban
            self.add_item(select)

    async def _on_unban(self, interaction: discord.Interaction):
        uid = int(interaction.data["values"][0])
        app_type = next((a for a in config["applications"] if a["id"] == self.app_id), None)
        if app_type and uid in app_type.get("banned_user_ids", []):
            app_type["banned_user_ids"].remove(uid)
            save_config(config)
        banned = app_type.get("banned_user_ids", []) if app_type else []
        desc = "\n".join(f"<@{u}>" for u in banned) or "Немає заблокованих."
        embed = discord.Embed(title="🔞 Заблоковані юзери", description=desc, color=discord.Color.red())
        embed.set_footer(text=f"{len(banned)}/25")
        view = BannedUsersView(self.app_id, self.guild)
        await interaction.response.edit_message(embed=embed, view=view)

    @discord.ui.button(label="➕ Заблокувати юзера", style=discord.ButtonStyle.danger, row=1)
    async def ban_user(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.send_message(
            "Введіть ID користувача для блокування командою `/ban-from-apply`",
            ephemeral=True,
        )

    @discord.ui.button(label="◀ Назад", style=discord.ButtonStyle.secondary, row=1)
    async def back(self, interaction: discord.Interaction, button: discord.ui.Button):
        view = ImportantSettingsView(self.app_id, self.guild)
        await interaction.response.edit_message(
            embed=discord.Embed(description="Important settings", color=discord.Color.blurple()),
            view=view,
        )


# ══════════════════════════════════════════════════════════════════════════════
#  ГОЛОВНЕ МЕНЮ — ManageAppView
# ══════════════════════════════════════════════════════════════════════════════

class ManageAppView(discord.ui.View):
    def __init__(self, app_id: str, guild: discord.Guild):
        super().__init__(timeout=180)
        self.app_id = app_id
        self.guild = guild

    @discord.ui.button(label="Channel/role settings ▼", style=discord.ButtonStyle.secondary, row=0)
    async def channel_role(self, interaction: discord.Interaction, button: discord.ui.Button):
        view = ChannelRoleSettingsView(self.app_id, self.guild)
        await interaction.response.edit_message(
            embed=discord.Embed(title="🖥️ Channel/role settings", color=discord.Color.blurple()),
            view=view,
        )

    @discord.ui.button(label="Text/numeric settings ▼", style=discord.ButtonStyle.secondary, row=1)
    async def text_numeric(self, interaction: discord.Interaction, button: discord.ui.Button):
        view = TextNumericView(self.app_id, self.guild)
        await interaction.response.edit_message(
            embed=discord.Embed(title="✏️ Text/numeric settings", color=discord.Color.blurple()),
            view=view,
        )

    @discord.ui.button(label="Important settings ▼", style=discord.ButtonStyle.secondary, row=2)
    async def important(self, interaction: discord.Interaction, button: discord.ui.Button):
        view = ImportantSettingsView(self.app_id, self.guild)
        await interaction.response.edit_message(
            embed=discord.Embed(title="⚠️ Important settings", color=discord.Color.blurple()),
            view=view,
        )

    @discord.ui.button(label="◀ Back", style=discord.ButtonStyle.secondary, row=3)
    async def back(self, interaction: discord.Interaction, button: discord.ui.Button):
        view = MainSettingsView(self.guild)
        embed = discord.Embed(title="⚙️ Панель управління заявками", description="Оберіть тип заявки:", color=discord.Color.blurple())
        await interaction.response.edit_message(embed=embed, view=view)


# ══════════════════════════════════════════════════════════════════════════════
#  ПІДМЕНЮ — Text/Numeric Settings
# ══════════════════════════════════════════════════════════════════════════════

class TextNumericView(discord.ui.View):
    def __init__(self, app_id: str, guild: discord.Guild):
        super().__init__(timeout=120)
        self.app_id = app_id
        self.guild = guild

        options = [
            discord.SelectOption(label="Name",          description="Назва заявки",                emoji="📝", value="name"),
            discord.SelectOption(label="Emoji",         description="Емодзі заявки",               emoji="🎨", value="emoji"),
            discord.SelectOption(label="Limit",         description="Максимум активних заявок",     emoji="🟥", value="limit"),
            discord.SelectOption(label="Delete thread", description="Видаляти канал після рішення", emoji="❌", value="delete_thread"),
        ]
        select = discord.ui.Select(placeholder="Оберіть параметр...", options=options)
        select.callback = self._on_select
        self.add_item(select)

    async def _on_select(self, interaction: discord.Interaction):
        choice = interaction.data["values"][0]
        if choice == "name":
            await interaction.response.send_modal(SetNameModal(self.app_id))
        elif choice == "emoji":
            await interaction.response.send_modal(SetEmojiModal(self.app_id))
        elif choice == "limit":
            await interaction.response.send_modal(SetLimitModal(self.app_id))
        elif choice == "delete_thread":
            app_type = next((a for a in config["applications"] if a["id"] == self.app_id), None)
            if app_type:
                app_type["delete_thread"] = not app_type.get("delete_thread", False)
                save_config(config)
            embed = build_manage_embed(app_type, self.guild)
            view = ManageAppView(self.app_id, self.guild)
            await interaction.response.edit_message(embed=embed, view=view)

    @discord.ui.button(label="◀ Назад", style=discord.ButtonStyle.secondary, row=1)
    async def back(self, interaction: discord.Interaction, button: discord.ui.Button):
        app_type = next((a for a in config["applications"] if a["id"] == self.app_id), None)
        embed = build_manage_embed(app_type, self.guild)
        view = ManageAppView(self.app_id, self.guild)
        await interaction.response.edit_message(embed=embed, view=view)


# ══════════════════════════════════════════════════════════════════════════════
#  ГОЛОВНА СТОРІНКА /settings — вибір типу заявки
# ══════════════════════════════════════════════════════════════════════════════

class MainSettingsView(discord.ui.View):
    def __init__(self, guild: discord.Guild):
        super().__init__(timeout=180)
        self.guild = guild

        apps = config.get("applications", [])
        options = [
            discord.SelectOption(
                label=a["name"],
                description=f"Go to {a['name']} settings",
                emoji=a.get("emoji", "🎫"),
                value=a["id"],
            )
            for a in apps[:24]
        ]
        options.append(discord.SelectOption(
            label="Create application",
            description="Select application",
            emoji="✅",
            value="__create__",
        ))

        select = discord.ui.Select(placeholder="Виберіть нужное", options=options)
        select.callback = self._on_select
        self.add_item(select)

    async def _on_select(self, interaction: discord.Interaction):
        value = interaction.data["values"][0]

        if value == "__create__":
            await interaction.response.send_modal(CreateAppModal())
            return

        app_type = next((a for a in config["applications"] if a["id"] == value), None)
        if not app_type:
            await interaction.response.send_message("❌ Тип не знайдено.", ephemeral=True)
            return

        embed = build_manage_embed(app_type, self.guild)
        view = ManageAppView(value, self.guild)
        await interaction.response.edit_message(embed=embed, view=view)


# ══════════════════════════════════════════════════════════════════════════════
#  COG
# ══════════════════════════════════════════════════════════════════════════════

class SettingsCog(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @app_commands.command(name="settings", description="Панель управління заявками")
    @app_commands.default_permissions(administrator=True)
    async def settings(self, interaction: discord.Interaction):
        if not is_admin(interaction.user):
            await interaction.response.send_message("❌ Недостатньо прав.", ephemeral=True)
            return

        view = MainSettingsView(interaction.guild)
        embed = discord.Embed(
            title="⚙️ Панель управління заявками",
            description="Оберіть тип заявки для налаштування або створіть новий.",
            color=discord.Color.blurple(),
        )
        await interaction.response.send_message(embed=embed, view=view, ephemeral=True)

    @app_commands.command(name="ban-from-apply", description="Заблокувати юзера від подачі заявки")
    @app_commands.describe(user="Користувач", app_name="Назва типу заявки")
    @app_commands.default_permissions(administrator=True)
    async def ban_from_apply(self, interaction: discord.Interaction, user: discord.Member, app_name: str):
        app_type = next((a for a in config["applications"] if a["name"].lower() == app_name.lower()), None)
        if not app_type:
            await interaction.response.send_message("❌ Тип заявки не знайдено.", ephemeral=True)
            return
        banned = app_type.setdefault("banned_user_ids", [])
        if user.id in banned:
            await interaction.response.send_message("ℹ️ Юзер вже заблокований.", ephemeral=True)
            return
        if len(banned) >= 25:
            await interaction.response.send_message("❌ Максимум 25 заблокованих.", ephemeral=True)
            return
        banned.append(user.id)
        save_config(config)
        await interaction.response.send_message(f"✅ {user.mention} заблокований від подачі «{app_type['name']}».", ephemeral=True)

    @app_commands.command(name="unban-from-apply", description="Розблокувати юзера від подачі заявки")
    @app_commands.describe(user="Користувач", app_name="Назва типу заявки")
    @app_commands.default_permissions(administrator=True)
    async def unban_from_apply(self, interaction: discord.Interaction, user: discord.Member, app_name: str):
        app_type = next((a for a in config["applications"] if a["name"].lower() == app_name.lower()), None)
        if not app_type:
            await interaction.response.send_message("❌ Тип заявки не знайдено.", ephemeral=True)
            return
        if user.id not in app_type.get("banned_user_ids", []):
            await interaction.response.send_message("ℹ️ Юзер не заблокований.", ephemeral=True)
            return
        app_type["banned_user_ids"].remove(user.id)
        save_config(config)
        await interaction.response.send_message(f"✅ {user.mention} розблокований.", ephemeral=True)


async def setup(bot):
    await bot.add_cog(SettingsCog(bot))
