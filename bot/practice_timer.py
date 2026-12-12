"""Persistent practice timers and delivery of their Telegram posts."""
import logging
import os
from contextlib import contextmanager
from html import escape
from uuid import uuid4

import psycopg2
from telegram import ParseMode

from bot_functions import minutes_to_hours
from constants import JOB_DAYS_DURATION

logger = logging.getLogger(__name__)


@contextmanager
def timer_db():
    connection = psycopg2.connect(os.environ["DATABASE_URL"], connect_timeout=5)
    try:
        with connection, connection.cursor() as cursor:
            yield cursor
    finally:
        connection.close()


class TimerUnavailable(Exception):
    pass


def timer_state(cursor, user_id):
    cursor.execute(
        """SELECT id, minutes, ends_at, status FROM practice_timers
           WHERE user_id = %s ORDER BY ends_at - minutes * interval '1 minute' DESC, id DESC LIMIT 1""",
        (user_id,),
    )
    row = cursor.fetchone()
    if row:
        timer_id, minutes, ends_at, status = row
        return dict(id=str(timer_id), minutes=minutes, endsAt=int(ends_at.timestamp() * 1000), status=status)
    return None


def start_timer(cursor, user, minutes):
    user_id = int(user["id"])
    cursor.execute("SELECT pg_advisory_xact_lock(%s)", (user_id,))
    state = timer_state(cursor, user_id)
    if state and state["status"] == "running":
        return state
    cursor.execute(
        """SELECT j.id, array_agg(DISTINCT jp.chat_id)
           FROM jobs j JOIN jobs_posts jp ON jp.job_id = j.id
           WHERE j.type != 0 AND (now() AT TIME ZONE 'UTC') - j.created < %s * interval '1 day'
           GROUP BY j.id, j.created
           HAVING count(DISTINCT jp.chat_id) >= 2
              AND bool_or(jp.chat_id = (SELECT value::bigint FROM settings WHERE key = 'second_floor_chat_id'))
           ORDER BY j.created DESC, j.id DESC LIMIT 1""",
        (JOB_DAYS_DURATION,),
    )
    job = cursor.fetchone()
    if job is None:
        raise TimerUnavailable("Сейчас нет общей пятидневки в обоих чатах.")
    job_id, chat_ids = job
    timer_id = str(uuid4())
    cursor.execute(
        """INSERT INTO practice_timers (id, user_id, first_name, username, job_id, minutes, ends_at)
           VALUES (%s, %s, %s, %s, %s, %s, clock_timestamp() + %s * interval '1 minute')
           RETURNING ends_at""",
        (timer_id, user_id, user.get("first_name") or "Участник", user.get("username"), job_id, minutes, minutes),
    )
    ends_at, = cursor.fetchone()
    cursor.executemany(
        "INSERT INTO practice_timer_posts (timer_id, chat_id) VALUES (%s, %s)",
        [(timer_id, chat_id) for chat_id in chat_ids],
    )
    return dict(id=timer_id, minutes=minutes, endsAt=int(ends_at.timestamp() * 1000), status="running")


def cancel_timer(cursor, user_id, timer_id):
    cursor.execute(
        """UPDATE practice_timers SET status = 'cancelled'
           WHERE id = %s AND user_id = %s AND status = 'running' AND ends_at > clock_timestamp()""",
        (timer_id, user_id),
    )
    return timer_state(cursor, user_id)


def complete_due_timers():
    from access import user_max_level

    completed = {}
    with timer_db() as cursor:
        cursor.execute(
            """UPDATE practice_timers SET status = 'completed'
               WHERE status = 'running' AND ends_at <= clock_timestamp()
               RETURNING id, user_id, first_name, username, job_id, minutes,
                         ends_at AT TIME ZONE 'UTC' - minutes * interval '1 minute'"""
        )
        for timer_id, user_id, first_name, username, job_id, minutes, started_at in cursor.fetchall():
            if user_id not in completed:
                completed[user_id] = user_max_level(user_id)
            cursor.execute(
                """INSERT INTO users (id, first_name, username) VALUES (%s, %s, %s)
                   ON CONFLICT (id) DO UPDATE SET first_name = excluded.first_name, username = excluded.username""",
                (user_id, escape(first_name), username),
            )
            cursor.execute(
                """INSERT INTO jobs_updates (timer_id, user_id, job_id, duration_minutes, created)
                   VALUES (%s, %s, %s, %s, %s)
                   ON CONFLICT (timer_id) WHERE timer_id IS NOT NULL DO NOTHING""",
                (timer_id, user_id, job_id, minutes, started_at),
            )
    return completed


def publish_timer_posts(context):
    with timer_db() as cursor:
        cursor.execute(
            """SELECT t.id, p.chat_id, t.user_id, t.first_name, t.minutes, jp.message_id
               FROM practice_timer_posts p JOIN practice_timers t ON t.id = p.timer_id
               LEFT JOIN jobs_posts jp ON jp.job_id = t.job_id AND jp.chat_id = p.chat_id
               WHERE t.status = 'completed' AND p.message_id IS NULL ORDER BY t.ends_at LIMIT 30"""
        )
        pending = cursor.fetchall()
    for timer_id, chat_id, user_id, first_name, minutes, pinned_id in pending:
        try:
            with timer_db() as cursor:
                cursor.execute(
                    """SELECT 1 FROM practice_timer_posts
                       WHERE timer_id = %s AND chat_id = %s AND message_id IS NULL FOR UPDATE SKIP LOCKED""",
                    (timer_id, chat_id),
                )
                if not cursor.fetchone():
                    continue
                message = context.bot.send_message(
                    chat_id=chat_id,
                    text=(
                        f'🍋 <a href="tg://user?id={user_id}">{escape(first_name)}</a> завершил(а) медитацию.\n'
                        f'Добавлено <b>{minutes_to_hours(minutes)}</b> через таймер бота.\n\n'
                        "Расскажи о медитации в ответ на это сообщение — я сохраню отчёт."
                    ),
                    parse_mode=ParseMode.HTML,
                    reply_to_message_id=pinned_id,
                    allow_sending_without_reply=True,
                )
                cursor.execute(
                    "UPDATE practice_timer_posts SET message_id = %s WHERE timer_id = %s AND chat_id = %s",
                    (message.message_id, timer_id, chat_id),
                )
        except Exception:
            logger.exception("Could not publish timer %s in chat %s", timer_id, chat_id)


def process_timers(context):
    from post_updater import rebuild_job
    from access import user_max_level
    from level_admins import sync_level

    for uid, previous in complete_due_timers().items():
        level = user_max_level(uid)
        if level > previous:
            sync_level(context.bot, uid, level)
    publish_timer_posts(context)
    with timer_db() as cursor:
        cursor.execute("SELECT DISTINCT job_id FROM practice_timers WHERE status = 'completed' AND NOT refreshed")
        for (job_id,) in cursor.fetchall():
            cursor.execute(
                "UPDATE practice_timers SET refreshed = true WHERE job_id = %s AND status = 'completed' AND NOT refreshed",
                (job_id,),
            )
            rebuild_job(context, job_id)


def save_timer_report(chat_id, message_id, user_id, text):
    with timer_db() as cursor:
        cursor.execute(
            """UPDATE practice_timers t SET report = %s
               FROM practice_timer_posts p
               WHERE t.id = p.timer_id AND t.user_id = %s AND p.chat_id = %s AND p.message_id = %s
               RETURNING t.id""",
            (text, user_id, chat_id, message_id),
        )
        return cursor.fetchone() is not None
