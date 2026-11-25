import logging
import re
from datetime import datetime, timedelta

from telegram import ParseMode
from telegram.ext import CallbackContext

from constants import POST_HOUR, POST_MINUTE, POST_WEEKDAY, JOB_DAYS_DURATION
from database import db_query
from typing import Dict

logger = logging.getLogger(__name__)


def get_user_levels(job_type: int) -> Dict[str, int]:
    """
    Return the number of fully completed jobs for each user for the
    specified `job_type`.
    """
    query = db_query(f"""
        SELECT user_id,
               sum(CASE WHEN unique_days = 5 THEN 1 ELSE 0 END) AS count
        FROM
            (
                SELECT user_id,
                       job_id,
                       COUNT(DISTINCT(date_part('day', jobs_updates.created - jobs.created))) AS unique_days
                FROM jobs_updates
                LEFT JOIN jobs ON jobs_updates.job_id = jobs.id
                WHERE type = {job_type} AND date_part('day', jobs_updates.created - jobs.created) <= 4
                GROUP BY user_id, job_id
            ) t
        GROUP BY user_id;
    """)
    levels = {}
    for user_id, count in query:
        levels[user_id] = count
    return levels

def bot_message_to_chat(context: CallbackContext, chat_id: int, text: str, delete: int = 0, reply_to_message: int = None, parse_mode: str = None):
    posted_message = context.bot.send_message(
        chat_id=chat_id,
        text=text,
        reply_to_message_id=reply_to_message,
        parse_mode = parse_mode
    )
    if delete != 0:
        context.job_queue.run_once(
            delete_message,
            delete,
            context=[posted_message.message_id, chat_id],
        )
    return posted_message

def delete_message(context: CallbackContext) -> None:
    job = context.job.context
    try:
        context.bot.delete_message(chat_id=job[1], message_id=job[0])
    except Exception as e:
        # Already deleted (e.g. the comment handler removed the prompt) or no rights.
        logger.info(f"Could not delete message {job[0]} in chat {job[1]}: {e}")


def fill_template(text: str, n: int, start_date: datetime) -> str:
    logger.info(f"fill_template start_date={start_date}")
    UTC_PLUS = 3
    text = re.sub('([#№])N', f"\g<1>{n}", text, flags=re.I)
    for day in range(5):
        date = start_date + timedelta(days=day, hours=UTC_PLUS)
        open, close = ('','') if datetime.now() + timedelta(hours=UTC_PLUS) - date < timedelta(hours = 24) else ('<b><s>', '</s></b>')
        date = date.strftime("%d.%m.%Y")
        text = re.sub(f"{day+1} [-–—] NN.NN.NNNN", f"{open}{day+1} — {date}{close}", text, flags=re.I)
    return text


def minutes_to_hours(minutes: int, mode = 0) -> str:
    if mode == 0:
        return f"{minutes // 60}h {(minutes % 60):02d}m"
    if mode == 1:
        return f"{round(minutes / 60, 1):g}h"


def current_week_start() -> datetime:
    """Datetime of the latest scheduled posting (POST_WEEKDAY at POST_HOUR:POST_MINUTE).
    Used when a challenge is started mid-week so its days line up with the schedule."""
    today = datetime.today()
    d_to_monday = timedelta(days=today.weekday())
    d_to_curday = timedelta(days=(POST_WEEKDAY - 7) if today.weekday() < POST_WEEKDAY else POST_WEEKDAY)
    d_hour_based = timedelta(days=7 if today.hour < POST_HOUR and today.weekday() == POST_WEEKDAY else 0)
    last_send_date = today - d_to_monday + d_to_curday - d_hour_based
    return last_send_date.replace(hour=POST_HOUR, minute=POST_MINUTE)


def next_order_number(job_type: int) -> int:
    return db_query(f"select coalesce(max(order_number), 0) + 1 from jobs where type = {int(job_type)}")[0][0]


def get_active_job(job_type: int):
    """Id of the running five-day challenge of this type, or None."""
    rows = db_query(
        f"""select id from jobs where type = {int(job_type)}
                and date_part('day', now() - created) < {JOB_DAYS_DURATION}
            order by id desc limit 1"""
    )
    return rows[0][0] if rows else None


def get_template(job_type: int):
    return db_query(f"select photo_id, caption from post_templates where job_type = {int(job_type)}")[0]


def post_to_chat(context, job_id: int, chat_id: int, photo_id: str, caption: str):
    """Posts a leaderboard message of the challenge `job_id` into `chat_id`, registers it in
    jobs_posts and pins it instead of the previous one. Returns message_id or None on failure."""
    try:
        if photo_id == "None":
            posted_message = context.bot.send_message(chat_id, caption, parse_mode=ParseMode.HTML, disable_notification=True)
        else:
            posted_message = context.bot.send_photo(chat_id, photo_id, caption=caption, parse_mode=ParseMode.HTML, disable_notification=True)
    except Exception as e:
        logger.info(f"Could not post job {job_id} to chat_id {chat_id}: {e}")
        return None

    last_message_id = db_query(f"select coalesce(max(message_id), 0) from jobs_posts where chat_id = {chat_id}")[0][0]
    db_query(
        f"insert into jobs_posts (job_id, chat_id, message_id) values ({job_id}, {chat_id}, {posted_message.message_id})",
        False,
    )
    logger.info(f"Job {job_id} posted to chat_id {chat_id}, message_id {posted_message.message_id}")

    if last_message_id:
        try:
            context.bot.unpin_chat_message(chat_id=chat_id, message_id=last_message_id)
        except Exception as e:
            logger.info(f"Unpin didn't work in chat_id {chat_id}: {e}")

    try:
        context.bot.pin_chat_message(chat_id, posted_message.message_id, disable_notification=True)
    except Exception as e:
        logger.info(f"Pin didn't work in chat_id {chat_id}: {e}")

    return posted_message.message_id


def send_job(context, cur_date, job_type, order_number, chat_ids):
    """Creates ONE five-day challenge of `job_type` and pins its post in every chat of `chat_ids`.
    Returns the new job id, or None if it could not be posted anywhere."""
    if job_type == 0:
        return None

    photo_id, caption = get_template(job_type)
    caption = fill_template(caption, order_number, cur_date)

    job_id = db_query(
        f"""insert into jobs (type, order_number, created) values
                ({job_type}, {order_number}, '{cur_date.year}-{cur_date.month}-{cur_date.day} {POST_HOUR}:00')
            returning id"""
    )[0][0]
    logger.info(f"Job {job_id} type {job_type} created. cur_date={cur_date}, datetime.now()={datetime.now()}")

    first_post = None
    for chat_id in chat_ids:
        message_id = post_to_chat(context, job_id, chat_id, photo_id, caption)
        if message_id and first_post is None:
            first_post = (chat_id, message_id)

    if first_post is None:
        db_query(f"delete from jobs where id = {job_id}", False)
        logger.info(f"Job {job_id} type {job_type} was not posted anywhere, removed")
        return None

    # The first post stays in jobs for backward compatibility; all posts are in jobs_posts.
    db_query(f"update jobs set chat_id = {first_post[0]}, message_id = {first_post[1]} where id = {job_id}", False)
    return job_id
