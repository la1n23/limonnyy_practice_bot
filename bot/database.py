import os
from datetime import datetime, timedelta
from time import sleep

from constants import JOB_DAYS_DURATION

import psycopg2

DATABASE_URL = os.environ.get("DATABASE_URL")
CONNECTION = psycopg2.connect(DATABASE_URL)

def db_query(line, fetching=True):
    global CONNECTION
    while True:
        try:
            with CONNECTION:
                with CONNECTION.cursor() as cur:
                    cur.execute(line)
                    if fetching:
                        data = cur.fetchall()
                        return data
                    return None
        except Exception as e:
            print(f"DB connection issue: {e}")
            CONNECTION = psycopg2.connect(DATABASE_URL)
            sleep(1)

def clean_data(job):
    def cleaner(context):
        # Only service jobs (type 0) are purged. Real five-day challenges are kept
        # whatever their order_number: their check-ins feed /stat and /stats.
        db_query(
            f"""delete from plus_data where date_part('day', now() - created) >= {JOB_DAYS_DURATION};
                delete from jobs_posts where job_id in (select id from jobs where type = 0 and date_part('day', now() - created) >= {JOB_DAYS_DURATION});
                delete from jobs_updates where job_id in (select id from jobs where type = 0 and date_part('day', now() - created) >= {JOB_DAYS_DURATION});
                delete from jobs where type = 0 and date_part('day', now() - created) >= {JOB_DAYS_DURATION};""", False
        )

    job.run_repeating(
        callback=cleaner, interval=timedelta(days=JOB_DAYS_DURATION), first=datetime(2021, 1, 1)
    )

def get_effective_job(chat_id):
    """
    Input is the chat_id where the sticker is posted.
    Output is chat_id and message_id of the latest job post in this chat
    (or in its parent channel), or None.
    """
    data = db_query(f"""
        SELECT jp.chat_id, jp.message_id FROM jobs_posts jp JOIN jobs j ON j.id = jp.job_id
        WHERE date_part('day', now() - j.created) < {JOB_DAYS_DURATION}
          AND (jp.chat_id = {int(chat_id)}
               OR jp.chat_id IN (SELECT parent FROM chats_connection WHERE child = {int(chat_id)}))
        ORDER BY jp.job_id DESC, (jp.chat_id = {int(chat_id)}) DESC
        LIMIT 1;
        """)
    return data[0] if data else None


def get_setting(key: str):
    rows = db_query(f"select value from settings where key = '{key}'")
    return rows[0][0] if rows else None


def set_setting(key: str, value) -> None:
    if value is None:
        db_query(f"delete from settings where key = '{key}'", False)
        return
    value = str(value).replace("'", "''")
    db_query(
        f"""insert into settings (key, value) values ('{key}', '{value}')
            on conflict (key) do update set value = excluded.value""",
        False,
    )
