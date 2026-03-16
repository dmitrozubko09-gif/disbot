"""
cogs/apply.py — Система заявок через Modal форму

Флоу:
  1. /apply або кнопка → Select Menu (вибір типу заявки)
  2. Modal з питаннями (до 5 за раз; якщо > 5 — кілька Modal по черзі)
  3. Готова заявка → embed у канал + кнопки Прийняти / Відхилити / Профіль
  4. Адмін натискає → Modal з причиною → рішення застосовується
"""

import discord
from discord.ext import commands
from discord import app_commands
from datetime import datetime

from config import config, save_config, load_apps, save_apps


# ══════════════════════════════════════════════════════════════════════════════
#  ДОПОМІЖНІ ФУНКЦІЇ
# ══════════════════════════════════════════════════════════════════════════════

def get_app_type(app_id: str) -> dict | None:
    return next((a for a in config["applications"] if a["id"] == app_id), None)


def can_process(member: discord.Member, app_type: dict) -> bool:
    if member.guild_permissions.administrator:
        return True
    allowed = set(config.get("admin_roles", []) + app_type.get("processing_roles", []))
    return any(r.id in allowed for r in member.roles)


async def send_log(guild: discord.Guild, app_type: dict, embed: discord.Embed):
    log_id = app_type.get("log_channel_id")
    if log_id:
        ch = guild.get_channel(log_id)
        if ch:
            await ch.send(embed=embed)


# ══════════════════════════════════════════════════════════════════════════════
#  MODAL — причина рішення адміна
# ══════════════════════════════════════════════════════════════════════════════

class ReasonModal(discord.ui.Modal):
    def __init__(self, app_id: str, action: str):
        title = "✅ Причина прийняття" if action == "accept" else "❌ Причина відхилення"
        super().__init__(title=title)
        self.app_id = app_id
        self.action = action

        self.reason = discord.ui.TextInput(
            label="Причина (необов'язково)",
            placeholder="Введіть причину або залиште порожнім",
            required=False,
            max_length=500,
            style=discord.TextStyle.paragraph,
        )
        self.add_item(self.reason)

    async def on_submit(self, interaction: discord.Interaction):
        await interaction.response.defer()
        reason = str(self.reason).strip() or "Без причини"
        apps = load_apps()
        app = apps.get(self.app_id)
        if not app:
            await interaction.followup.send("❌ Заявку не знайдено.", ephemeral=True)
            return
        app_type = get_app_type(app["type_id"])
        if not app_type:
            await interaction.followup.send("❌ Тип заявки не знайдено.", ephemeral=True)
            return

        author = interaction.guild.get_member(app["author_id"])
        if self.action == "accept":
            await handle_accept(interaction, app, app_type, author, reason, apps)
        else:
            await handle_reject(interaction, app, app_type, author, reason, apps)


# ══════════════════════════════════════════════════════════════════════════════
#  MODAL — анкета (до 5 питань за раз, кілька Modal якщо > 5)
# ══════════════════════════════════════════════════════════════════════════════

class ApplicationModal(discord.ui.Modal):
    def __init__(self, app_type: dict, guild: discord.Guild, questions_chunk: list[str],
                 chunk_index: int, total_chunks: int, prev_answers: list[str]):
        chunk_num = chunk_index + 1
        title = f"{app_type.get('emoji','🎫')} {app_type['name']}"
        if total_chunks > 1:
            title += f" ({chunk_num}/{total_chunks})"
        super().__init__(title=title[:45])  # Discord ліміт 45 символів

        self.app_type = app_type
        self.guild = guild
        self.chunk_index = chunk_index
        self.total_chunks = total_chunks
        self.prev_answers = prev_answers
        self.questions_chunk = questions_chunk
        self.fields: list[discord.ui.TextInput] = []

        for q in questions_chunk:
            field = discord.ui.TextInput(
                label=q[:45],          # Discord ліміт лейблу
                placeholder="Ваша відповідь...",
                style=discord.TextStyle.paragraph,
                max_length=1000,
                required=True,
            )
            self.add_item(field)
            self.fields.append(field)

    async def on_submit(self, interaction: discord.Interaction):
        new_answers = self.prev_answers + [str(f) for f in self.fields]
        all_questions = self.app_type.get("questions", [])
        next_idx = self.chunk_index + 1

        # Якщо є ще чанки — показуємо наступний Modal
        if next_idx < self.total_chunks:
            next_chunk = all_questions[next_idx * 5:(next_idx + 1) * 5]
            next_modal = ApplicationModal(
                self.app_type, self.guild,
                questions_chunk=next_chunk,
                chunk_index=next_idx,
                total_chunks=self.total_chunks,
                prev_answers=new_answers,
            )
            await interaction.response.send_modal(next_modal)
        else:
            # Всі відповіді зібрані — відправляємо заявку
            await interaction.response.defer(ephemeral=True)
            await submit_application(interaction.user, self.guild, self.app_type, new_answers)
            await interaction.followup.send(
                f"✅ Вашу заявку «**{self.app_type['name']}**» подано! Очікуйте рішення.",
                ephemeral=True,
            )


# ══════════════════════════════════════════════════════════════════════════════
#  КНОПКИ НА ЗАЯВЦІ
# ══════════════════════════════════════════════════════════════════════════════

class ApplicationView(discord.ui.View):
    def __init__(self, app_id: str):
        super().__init__(timeout=None)
        self.app_id = app_id

    @discord.ui.button(label="✅ Прийняти", style=discord.ButtonStyle.success, custom_id="app_accept")
    async def accept(self, interaction: discord.Interaction, button: discord.ui.Button):
        apps = load_apps()
        app = apps.get(self.app_id)
        if not app:
            await interaction.response.send_message("❌ Заявку не знайдено.", ephemeral=True)
            return
        app_type = get_app_type(app["type_id"])
        if not app_type or not can_process(interaction.user, app_type):
            await interaction.response.send_message("❌ Недостатньо прав.", ephemeral=True)
            return
        if app["status"] != "pending":
            await interaction.response.send_message("ℹ️ Заявка вже розглянута.", ephemeral=True)
            return
        await interaction.response.send_modal(ReasonModal(self.app_id, "accept"))

    @discord.ui.button(label="❌ Відхилити", style=discord.ButtonStyle.danger, custom_id="app_reject")
    async def reject(self, interaction: discord.Interaction, button: discord.ui.Button):
        apps = load_apps()
        app = apps.get(self.app_id)
        if not app:
            await interaction.response.send_message("❌ Заявку не знайдено.", ephemeral=True)
            return
        app_type = get_app_type(app["type_id"])
        if not app_type or not can_process(interaction.user, app_type):
            await interaction.response.send_message("❌ Недостатньо прав.", ephemeral=True)
            return
        if app["status"] != "pending":
            await interaction.response.send_message("ℹ️ Заявка вже розглянута.", ephemeral=True)
            return
        await interaction.response.send_modal(ReasonModal(self.app_id, "reject"))

    @discord.ui.button(label="👤 Профіль", style=discord.ButtonStyle.secondary, custom_id="app_profile")
    async def profile(self, interaction: discord.Interaction, button: discord.ui.Button):
        apps = load_apps()
        app = apps.get(self.app_id)
        if not app:
            await interaction.response.send_message("❌ Заявку не знайдено.", ephemeral=True)
            return
        member = interaction.guild.get_member(app["author_id"])
        if not member:
            await interaction.response.send_message("❌ Користувача не знайдено на сервері.", ephemeral=True)
            return
        embed = discord.Embed(title=f"👤 {member.display_name}", color=discord.Color.blurple())
        embed.set_thumbnail(url=member.display_avatar.url)
        embed.add_field(name="Тег",            value=str(member),                                         inline=True)
        embed.add_field(name="ID",             value=str(member.id),                                      inline=True)
        embed.add_field(name="На сервері з",   value=discord.utils.format_dt(member.joined_at, "D"),      inline=True)
        embed.add_field(name="Акаунт створено",value=discord.utils.format_dt(member.created_at, "D"),     inline=True)
        roles = [r.mention for r in member.roles if r.name != "@everyone"]
        embed.add_field(name=f"Ролі ({len(roles)})", value=" ".join(roles) or "Немає", inline=False)
        await interaction.response.send_message(embed=embed, ephemeral=True)


# ══════════════════════════════════════════════════════════════════════════════
#  HANDLE ACCEPT / REJECT
# ══════════════════════════════════════════════════════════════════════════════

async def handle_accept(interaction, app, app_type, author, reason, apps):
    guild = interaction.guild

    if author:
        try:
            for role_id in app_type.get("accept_roles", []):
                role = guild.get_role(role_id)
                if role:
                    await author.add_roles(role, reason="Заявку прийнято")
            for role_id in app_type.get("remove_roles", []):
                role = guild.get_role(role_id)
                if role and role in author.roles:
                    await author.remove_roles(role, reason="Заявку прийнято")
            temp = app_type.get("temp_role_id")
            if temp:
                role = guild.get_role(temp)
                if role and role in author.roles:
                    await author.remove_roles(role)
        except discord.Forbidden:
            pass
        try:
            dm_embed = discord.Embed(
                title=f"✅ Заявку «{app_type['name']}» прийнято!",
                description=f"**Причина:** {reason}",
                color=discord.Color.green(),
            )
            dm_embed.set_footer(text=guild.name)
            await author.send(embed=dm_embed)
        except discord.Forbidden:
            pass

    app["status"] = "accepted"
    app["reviewer_id"] = interaction.user.id
    app["reason"] = reason
    app["reviewed_at"] = datetime.utcnow().isoformat()
    apps[app["id"]] = app
    save_apps(apps)

    channel = guild.get_channel(app.get("message_channel_id"))
    if channel:
        try:
            msg = await channel.fetch_message(app["message_id"])
            emb = msg.embeds[0] if msg.embeds else discord.Embed()
            emb.color = discord.Color.green()
            emb.set_footer(text=f"✅ Прийнято: {interaction.user} | {reason}")
            await msg.edit(embed=emb, view=None)
        except Exception:
            pass

    log_embed = discord.Embed(title="✅ Заявку прийнято", color=discord.Color.green(), timestamp=datetime.utcnow())
    log_embed.add_field(name="Тип",       value=app_type["name"])
    log_embed.add_field(name="Заявник",   value=f"<@{app['author_id']}>")
    log_embed.add_field(name="Розглянув", value=interaction.user.mention)
    log_embed.add_field(name="Причина",   value=reason, inline=False)
    await send_log(guild, app_type, log_embed)
    await interaction.followup.send("✅ Заявку прийнято.", ephemeral=True)


async def handle_reject(interaction, app, app_type, author, reason, apps):
    guild = interaction.guild

    if author:
        try:
            temp = app_type.get("temp_role_id")
            if temp:
                role = guild.get_role(temp)
                if role and role in author.roles:
                    await author.remove_roles(role)
        except discord.Forbidden:
            pass
        try:
            dm_embed = discord.Embed(
                title=f"❌ Заявку «{app_type['name']}» відхилено",
                description=f"**Причина:** {reason}",
                color=discord.Color.red(),
            )
            dm_embed.set_footer(text=guild.name)
            await author.send(embed=dm_embed)
        except discord.Forbidden:
            pass

    app["status"] = "rejected"
    app["reviewer_id"] = interaction.user.id
    app["reason"] = reason
    app["reviewed_at"] = datetime.utcnow().isoformat()
    apps[app["id"]] = app
    save_apps(apps)

    channel = guild.get_channel(app.get("message_channel_id"))
    if channel:
        try:
            msg = await channel.fetch_message(app["message_id"])
            emb = msg.embeds[0] if msg.embeds else discord.Embed()
            emb.color = discord.Color.red()
            emb.set_footer(text=f"❌ Відхилено: {interaction.user} | {reason}")
            await msg.edit(embed=emb, view=None)
        except Exception:
            pass

    log_embed = discord.Embed(title="❌ Заявку відхилено", color=discord.Color.red(), timestamp=datetime.utcnow())
    log_embed.add_field(name="Тип",       value=app_type["name"])
    log_embed.add_field(name="Заявник",   value=f"<@{app['author_id']}>")
    log_embed.add_field(name="Розглянув", value=interaction.user.mention)
    log_embed.add_field(name="Причина",   value=reason, inline=False)
    await send_log(guild, app_type, log_embed)
    await interaction.followup.send("✅ Заявку відхилено.", ephemeral=True)


# ══════════════════════════════════════════════════════════════════════════════
#  ВІДПРАВКА ЗАЯВКИ У КАНАЛ
# ══════════════════════════════════════════════════════════════════════════════

async def submit_application(user: discord.User, guild: discord.Guild, app_type: dict, answers: list[str]):
    apps = load_apps()
    app_id = str(len(apps) + 1).zfill(5)
    member = guild.get_member(user.id)

    embed = discord.Embed(
        title=f"{app_type.get('emoji','🎫')} {app_type['name']} — #{app_id}",
        color=discord.Color.blurple(),
        timestamp=datetime.utcnow(),
    )
    embed.set_author(name=str(user), icon_url=user.display_avatar.url)
    embed.set_thumbnail(url=user.display_avatar.url)

    questions = app_type.get("questions", [])
    for q, a in zip(questions, answers):
        embed.add_field(name=f"❓ {q}", value=a or "_(без відповіді)_", inline=False)

    embed.add_field(name="Заявник", value=user.mention, inline=True)
    embed.add_field(name="ID",      value=str(user.id),  inline=True)
    if member:
        embed.add_field(name="На сервері з", value=discord.utils.format_dt(member.joined_at, "R"), inline=True)
    embed.set_footer(text="⏳ Очікує розгляду")

    channel = guild.get_channel(app_type.get("channel_id"))
    if not channel:
        return

    view = ApplicationView(app_id)
    ping_id = app_type.get("ping_role_id")
    sent_msg = await channel.send(content=f"<@&{ping_id}>" if ping_id else None, embed=embed, view=view)

    # Тимчасова роль
    if member and app_type.get("temp_role_id"):
        temp = guild.get_role(app_type["temp_role_id"])
        if temp:
            try:
                await member.add_roles(temp, reason="Подано заявку")
            except discord.Forbidden:
                pass

    app_data = {
        "id": app_id,
        "type_id": app_type["id"],
        "author_id": user.id,
        "guild_id": guild.id,
        "message_id": sent_msg.id,
        "message_channel_id": channel.id,
        "answers": answers,
        "status": "pending",
        "created_at": datetime.utcnow().isoformat(),
        "reviewer_id": None,
        "reason": None,
        "reviewed_at": None,
    }
    apps[app_id] = app_data
    save_apps(apps)

    log_embed = discord.Embed(title="📥 Нова заявка", color=discord.Color.blurple(), timestamp=datetime.utcnow())
    log_embed.add_field(name="Тип",     value=app_type["name"])
    log_embed.add_field(name="Заявник", value=user.mention)
    log_embed.add_field(name="ID",      value=f"#{app_id}")
    await send_log(guild, app_type, log_embed)


# ══════════════════════════════════════════════════════════════════════════════
#  SELECT MENU — вибір типу заявки → відкриває Modal
# ══════════════════════════════════════════════════════════════════════════════

class ApplySelectView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=60)
        apps = config.get("applications", [])
        if not apps:
            return
        options = [
            discord.SelectOption(label=a["name"], value=a["id"], emoji=a.get("emoji", "🎫"))
            for a in apps[:25]
        ]
        select = discord.ui.Select(placeholder="Оберіть тип заявки...", options=options)
        select.callback = self._on_select
        self.add_item(select)

    async def _on_select(self, interaction: discord.Interaction):
        app_id = interaction.data["values"][0]
        app_type = get_app_type(app_id)
        if not app_type:
            await interaction.response.send_message("❌ Тип заявки не знайдено.", ephemeral=True)
            return

        # Перевірки
        if interaction.user.id in app_type.get("banned_user_ids", []):
            await interaction.response.send_message("🚫 Ви не можете подавати цю заявку.", ephemeral=True)
            return

        limit = app_type.get("limit")
        if limit:
            active = [a for a in load_apps().values() if a["type_id"] == app_id and a["status"] == "pending"]
            if len(active) >= limit:
                await interaction.response.send_message(
                    f"⏳ Досягнуто ліміт активних заявок ({limit}). Спробуйте пізніше.", ephemeral=True
                )
                return

        questions = app_type.get("questions", [])
        if not questions:
            await interaction.response.send_message(
                "❌ Питання для цієї заявки ще не додано. Зверніться до адміністратора.", ephemeral=True
            )
            return

        if not app_type.get("channel_id"):
            await interaction.response.send_message(
                "❌ Канал для заявок не налаштовано. Зверніться до адміністратора.", ephemeral=True
            )
            return

        # Розбиваємо питання на чанки по 5 (Discord Modal ліміт)
        import math
        chunks = [questions[i:i+5] for i in range(0, len(questions), 5)]
        total_chunks = len(chunks)

        modal = ApplicationModal(
            app_type=app_type,
            guild=interaction.guild,
            questions_chunk=chunks[0],
            chunk_index=0,
            total_chunks=total_chunks,
            prev_answers=[],
        )
        await interaction.response.send_modal(modal)


# ══════════════════════════════════════════════════════════════════════════════
#  COG
# ══════════════════════════════════════════════════════════════════════════════

class ApplyCog(commands.Cog):
    def __init__(self, bot):
        self.bot = bot
        # Відновлюємо View після рестарту
        apps = load_apps()
        for app_id, app in apps.items():
            if app["status"] == "pending":
                bot.add_view(ApplicationView(app_id))

    @app_commands.command(name="apply", description="Подати заявку")
    async def apply(self, interaction: discord.Interaction):
        if not config.get("applications"):
            await interaction.response.send_message("❌ Немає активних типів заявок.", ephemeral=True)
            return
        view = ApplySelectView()
        embed = discord.Embed(
            title="🎫 Подача заявки",
            description="Оберіть тип заявки зі списку нижче.",
            color=discord.Color.blurple(),
        )
        await interaction.response.send_message(embed=embed, view=view, ephemeral=True)

    @app_commands.command(name="panel", description="Надіслати панель подачі заявок у цей канал")
    @app_commands.default_permissions(administrator=True)
    async def panel(self, interaction: discord.Interaction):
        if not config.get("applications"):
            await interaction.response.send_message("❌ Немає жодного типу заявок.", ephemeral=True)
            return

        embed = discord.Embed(
            title="📋 Подача заявок",
            description="Натисніть кнопку нижче, щоб подати заявку.",
            color=discord.Color.blurple(),
        )
        embed.set_footer(text=interaction.guild.name)

        view = discord.ui.View(timeout=None)
        btn = discord.ui.Button(label="🎫 Подати заявку", style=discord.ButtonStyle.primary, custom_id="panel_open_apply")

        async def btn_cb(i: discord.Interaction):
            if not config.get("applications"):
                await i.response.send_message("❌ Немає активних типів заявок.", ephemeral=True)
                return
            v = ApplySelectView()
            e = discord.Embed(title="🎫 Подача заявки", description="Оберіть тип заявки:", color=discord.Color.blurple())
            await i.response.send_message(embed=e, view=v, ephemeral=True)

        btn.callback = btn_cb
        view.add_item(btn)

        await interaction.channel.send(embed=embed, view=view)
        await interaction.response.send_message("✅ Панель надіслана!", ephemeral=True)


async def setup(bot):
    await bot.add_cog(ApplyCog(bot))
