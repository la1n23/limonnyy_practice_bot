"""Attaching chats to a five-day challenge type.

All chats with the same chats.jobs_type share one challenge: one jobs row per week,
one pinned post per chat (jobs_posts), all posts edited together.
"""
import logging

from bot_functions import (current_week_start, fill_template, get_active_job, get_template,
                           next_order_number, post_to_chat, send_job)
from constants import JOB_DAYS_DURATION
from database import db_query
from post_updater import rebuild_job

logger = logging.getLogger(__name__)


def get_chat_type(chat_id: int):
    rows = db_query(f"select jobs_type from chats where id = {int(chat_id)}")
    return rows[0][0] if rows else None


def detach_chat(context, chat_id: int) -> None:
    """Removes the chat from its challenge: no new posts there, the active post is unpinned
    and stops being updated (the message itself stays)."""
    chat_id = int(chat_id)
    db_query(f"update chats set jobs_type = null where id = {chat_id}", False)
    rows = db_query(
        f"""select jp.message_id from jobs_posts jp join jobs j on j.id = jp.job_id
            where jp.chat_id = {chat_id} and date_part('day', now() - j.created) < {JOB_DAYS_DURATION}"""
    )
    for (message_id,) in rows:
        try:
            context.bot.unpin_chat_message(chat_id=chat_id, message_id=message_id)
        except Exception as e:
            logger.info(f"Unpin didn't work in chat_id {chat_id}: {e}")
        db_query(f"delete from jobs_posts where chat_id = {chat_id} and message_id = {message_id}", False)
    logger.info(f"Chat {chat_id} detached from its challenge")


def attach_chat(context, chat_id: int, job_type: int) -> str:
    """Adds the chat to the challenge of `job_type` (moving it from another type if needed).
    If the challenge is running, its post is pinned in the chat right away with the current
    leaderboard; otherwise a new challenge is started. Returns a short status for the admin."""
    chat_id, job_type = int(chat_id), int(job_type)

    old_type = get_chat_type(chat_id)
    if old_type is not None and old_type != job_type:
        detach_chat(context, chat_id)
    db_query(f"update chats set jobs_type = {job_type} where id = {chat_id}", False)

    job_id = get_active_job(job_type)
    if job_id is None:
        created = send_job(context, current_week_start(), job_type, next_order_number(job_type), [chat_id])
        if created is None:
            return "Чат привязан, но запостить не вышло — бот админ в чате?"
        return "Чат добавлен, пятидневка запущена"

    if db_query(f"select 1 from jobs_posts where job_id = {job_id} and chat_id = {chat_id}"):
        return "Пятидневка уже идёт в этом чате"

    order_number, created = db_query(f"select order_number, created from jobs where id = {job_id}")[0]
    photo_id, caption = get_template(job_type)
    caption = fill_template(caption, order_number, created)
    if post_to_chat(context, job_id, chat_id, photo_id, caption) is None:
        return "Чат привязан, но запостить не вышло — бот админ в чате?"

    # Fill the new post with the current leaderboard (edits all posts of the job).
    rebuild_job(context, job_id)
    return "Чат добавлен, закреп синхронизирован"
