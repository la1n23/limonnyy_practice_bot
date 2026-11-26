"""Second floor: a reward chat for users who reached level 1.

Level 1 = at least one five-day challenge with check-ins on all 5 weekdays
(same rule as get_user_levels). /access gives a personal invite link that creates a
join request; the bot approves it only for the user the link was issued to, then revokes it.
"""
import logging

from telegram import ChatMember, ParseMode, Update
from telegram.ext import CallbackContext

from bot_functions import get_user_levels
from database import db_query, get_setting

logger = logging.getLogger(__name__)

SECOND_FLOOR_KEY = "second_floor_chat_id"
LEVEL_REQUIRED = "нужен первый уровень"

LEVEL1_CONGRATS = (
    "Поздравляю! Первый уровень взят. Для доступа на второй этаж напишите "
    "{bot_link} в личку /access и получите инвайт-ссылку."
)


def second_floor_chat_id():
    value = get_setting(SECOND_FLOOR_KEY)
    return int(value) if value else None


def get_max_levels(user_id=None):
    """Number of completed challenges in each user's best challenge type."""
    user_filter = "" if user_id is None else f"and ju.user_id = {int(user_id)}"
    rows = db_query(
        f"""select user_id, max(completed) from (
                select user_id, type, count(*) as completed from (
                    select ju.user_id, j.type, ju.job_id
                    from jobs_updates ju join jobs j on j.id = ju.job_id
                    where j.type != 0 {user_filter}
                      and date_part('day', ju.created - j.created) <= 4
                    group by ju.user_id, j.type, ju.job_id
                    having count(distinct date_part('day', ju.created - j.created)) = 5
                ) done
                group by user_id, type
            ) levels group by user_id"""
    )
    return dict(rows)


def user_max_level(user_id: int) -> int:
    return get_max_levels(user_id).get(user_id, 0)


def _is_member(context: CallbackContext, chat_id: int, user_id: int) -> bool:
    try:
        member = context.bot.get_chat_member(chat_id, user_id)
    except Exception:
        return False
    if member.status in (ChatMember.MEMBER, ChatMember.ADMINISTRATOR, ChatMember.CREATOR):
        return True
    return member.status == ChatMember.RESTRICTED and bool(member.is_member)


def access_text(context: CallbackContext, user_id: int, private: bool) -> str:
    if user_max_level(user_id) < 1:
        return LEVEL_REQUIRED
    if not private:
        return f"Напиши мне /access в личку: @{context.bot.username}"

    chat_id = second_floor_chat_id()
    if chat_id is None:
        return "Второй этаж пока не настроен."
    if _is_member(context, chat_id, user_id):
        return "Ты уже на втором этаже 🙂"

    try:
        # A join-request link: anyone can open it, but only its owner gets approved.
        link = context.bot.create_chat_invite_link(chat_id, name=f"access {int(user_id)}", creates_join_request=True)
    except Exception as e:
        logger.info(f"Could not create invite link to {chat_id} for user {user_id}: {e}")
        return "Не получилось создать ссылку. Напиши админу, пожалуйста."

    escaped_link = link.invite_link.replace("'", "''")
    # Keep superseded links recognizable even when Telegram cannot revoke them.
    old_links = db_query(
        f"""with superseded as (
                update access_links set active = false
                where user_id = {int(user_id)} and chat_id = {chat_id} and active
                returning invite_link
            ), issued as (
                insert into access_links (user_id, chat_id, invite_link)
                values ({int(user_id)}, {chat_id}, '{escaped_link}')
            )
            select invite_link from superseded"""
    )
    for (old_link,) in old_links:
        _revoke_link(context, chat_id, old_link, user_id)

    logger.info(f"Second floor invite link issued for user {user_id}")
    return ("Твоя личная ссылка на второй этаж:\n"
            f"{link.invite_link}\n\n"
            "Открой её и отправь заявку — я сразу одобрю. Ссылка работает только для тебя и один раз.")


def access(update: Update, context: CallbackContext) -> None:
    """/access command."""
    text = access_text(context, update.effective_user.id, update.effective_chat.type == "private")
    update.effective_message.reply_text(text, disable_web_page_preview=True)


def check_level_reward(context: CallbackContext, upd) -> None:
    """After a check-in: if it completed the user's first five-day challenge, congratulate once."""
    if not upd.job_type or int(upd.cur_day) > 4:
        return
    days = db_query(
        f"""select count(distinct date_part('day', ju.created - j.created))
            from jobs_updates ju join jobs j on j.id = ju.job_id
            where ju.job_id = {upd.job_id} and ju.user_id = {upd.user_id}
              and date_part('day', ju.created - j.created) <= 4"""
    )[0][0]
    if days != 5:
        return
    if get_user_levels(upd.job_type).get(upd.user_id, 0) != 1:
        return
    inserted = db_query(
        f"insert into user_rewards (user_id, level) values ({upd.user_id}, 1) "
        f"on conflict do nothing returning user_id"
    )
    if not inserted:
        return

    bot_link = f'<a href="https://t.me/{context.bot.username}?start=access">боту</a>'
    try:
        context.bot.send_message(
            chat_id=upd.chat_id_user_reply,
            text=LEVEL1_CONGRATS.format(bot_link=bot_link),
            reply_to_message_id=upd.message_id_user_reply,
            parse_mode=ParseMode.HTML,
            disable_web_page_preview=True,
        )
    except Exception as e:
        logger.info(f"Could not send level 1 congratulation to {upd.user_id}: {e}")
    logger.info(f"User {upd.user_id} reached level 1, congratulated")


def _revoke_link(context: CallbackContext, chat_id: int, link: str, user_id: int) -> None:
    try:
        context.bot.revoke_chat_invite_link(chat_id, link)
    except Exception as e:
        logger.warning("Could not revoke invite link in chat %s for user %s: %s",
                       chat_id, user_id, type(e).__name__)


def handle_join_request(update: Update, context: CallbackContext) -> None:
    """Approve only the owner of an active /access link to the configured chat."""
    request = update.chat_join_request
    if request.invite_link is None:
        return

    chat_id = request.chat.id
    invite_link = request.invite_link.invite_link
    link = invite_link.replace("'", "''")
    condition = f"chat_id = {chat_id} and invite_link = '{link}'"
    rows = db_query(f"select user_id, active from access_links where {condition}")
    if not rows:
        return

    owner_id, active = rows[0]
    user_id = request.from_user.id
    if owner_id != user_id or not active or chat_id != second_floor_chat_id():
        try:
            request.decline()
        except Exception as e:
            logger.info("Could not decline join request of %s: %s", user_id, type(e).__name__)
        return

    # Consume before calling Telegram so a retry or restart cannot approve it again.
    consumed = db_query(
        f"update access_links set active = false where {condition} and active returning user_id"
    )
    if not consumed:
        return
    try:
        request.approve()
    except Exception as e:
        logger.warning("Could not approve join request of %s: %s", user_id, type(e).__name__)
        try:
            context.bot.send_message(user_id, "Не получилось одобрить заявку. Получи новую ссылку командой /access.")
        except Exception:
            pass
    finally:
        _revoke_link(context, chat_id, invite_link, user_id)
