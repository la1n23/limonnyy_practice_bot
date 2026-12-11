"""Persistent, per-chat votes for temporary Telegram restrictions."""
import logging
import re
from datetime import datetime, timedelta, timezone

from telegram import ChatPermissions
from telegram.error import TelegramError

from access import user_max_level
from database import db_query, get_setting

logger = logging.getLogger(__name__)
MUTE_HOURS_KEY = "mute_hours"
MUTE_CHAT_IDS = {-1004480899514, -1002083817755}
MAX_MUTE_HOURS = 8760


def mute_hours():
    value = get_setting(MUTE_HOURS_KEY)
    try:
        hours = int(value)
    except (TypeError, ValueError):
        return 5
    return hours if 1 <= hours <= MAX_MUTE_HOURS else 5


def mute(update, context):
    message = update.effective_message
    chat = update.effective_chat
    user = update.effective_user
    reply = message.reply_text
    if chat.type != "supergroup" or chat.id not in MUTE_CHAT_IDS:
        return reply("Команда доступна только в Дзенсю и на втором этаже.")
    if message.sender_chat or not user or user.is_bot or user_max_level(user.id) < 1:
        return reply("Голосовать за мут можно с первого уровня.")
    original = message.reply_to_message
    author = original.from_user if original and not original.sender_chat else None
    nickname = None
    if not context.args and author:
        candidates = [author.id]
    elif len(context.args) == 1 and re.fullmatch(r"@[A-Za-z0-9_]{1,32}", context.args[0]):
        nickname = context.args[0][1:].lower()
        if author and (author.username or "").lower() == nickname:
            candidates = [author.id]
        else:
            candidates = [row[0] for row in db_query(
                f"select id from users where lower(username) = '{nickname}'"
            )]
    else:
        return reply("Ответь командой /mute на сообщение участника или напиши /mute @nickname.")

    target = None
    for candidate in candidates:
        try:
            member = context.bot.get_chat_member(chat.id, candidate)
        except TelegramError:
            continue
        if nickname is None or (member.user.username or "").lower() == nickname:
            target = member
            break
    if target is None:
        return reply("Не нашёл участника. Ответь командой /mute на его сообщение.")
    if target.user.id == user.id or target.user.is_bot or target.status in ("creator", "administrator"):
        return reply("Нельзя голосовать за мут себя, бота или администратора.")

    condition = f"chat_id = {chat.id} and target_id = {target.user.id}"
    votes = db_query(f"select count(*) from mute_votes where {condition}")[0][0]
    if target.status == "restricted" and target.is_member:
        # A previous API timeout may have happened after Telegram applied the mute.
        if votes >= 5:
            db_query(f"delete from mute_votes where {condition}", False)
        return reply("Участник уже ограничен.")
    if target.status != "member":
        return reply("Этот пользователь не участник чата.")

    if votes < 5:
        inserted = db_query(
            f"insert into mute_votes (chat_id, target_id, voter_id) "
            f"values ({chat.id}, {target.user.id}, {user.id}) "
            "on conflict do nothing returning voter_id"
        )
        if not inserted:
            return reply(f"Ты уже голосовал. Осталось голосов: {5 - votes}.")
        votes += 1
        voter = f"@{user.username}" if user.username else user.full_name
        reply(f"{voter} проголосовал за мут, осталось {5 - votes} голосов")
    if votes < 5:
        return

    hours = mute_hours()
    try:
        ok = context.bot.restrict_chat_member(
            chat.id, target.user.id,
            permissions=ChatPermissions(can_send_messages=False, can_send_media_messages=False,
                                        can_send_polls=False, can_send_other_messages=False,
                                        can_add_web_page_previews=False),
            until_date=datetime.now(timezone.utc) + timedelta(hours=hours),
        )
        if not ok:
            raise TelegramError("Restriction not applied")
    except TelegramError as error:
        logger.warning("Mute failed in chat %s for user %s (%s)",
                       chat.id, target.user.id, type(error).__name__)
        return reply("Не удалось выдать мут. Голоса сохранены.")
    db_query(f"delete from mute_votes where {condition}", False)
    rest = "уходит на пятичасовой отдых" if hours == 5 else f"уходит на отдых на {hours} ч."
    name = f"@{target.user.username}" if target.user.username else target.user.full_name
    reply(f"{name} {rest}")
