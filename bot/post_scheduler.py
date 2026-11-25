import logging
from datetime import datetime, timedelta, time

from telegram import ParseMode

from bot_functions import send_job
from constants import POST_WEEKDAY, POST_HOUR, POST_MINUTE
from database import db_query

logger = logging.getLogger(__name__)


def post_callback(context):
    cur_date = datetime.now()
    logger.info(f"Current time before jobs creation: cur_date={cur_date}, datetime.now()={datetime.now()}")
    # One challenge per type, pinned in every enabled chat of that type.
    data = db_query(
        """select chats.jobs_type, array_agg(distinct chats.id), coalesce(max(t.order_number), 0) + 1
            from chats left join (select type, max(order_number) as order_number from jobs group by type) t on t.type = chats.jobs_type
            where jobs_type is not null and is_enabled = True
            group by chats.jobs_type"""
    )
    for job_type, chat_ids, order_number in data:
        try:
            send_job(context, cur_date, job_type, order_number, chat_ids)
        except Exception as e:
            logger.info(f"Could not create job type {job_type} in {chat_ids}: {e}")

    if context.job.name == 'post_err':
        context.job.schedule_removal()
        create_post_sc(context.job_queue, completed=True)
            

def create_post_sc(job, completed = False):
    time_now = datetime.now()

    if time_now.weekday() == POST_WEEKDAY and POST_HOUR <= time_now.hour <= POST_HOUR+1 and not completed:
        interval = timedelta(minutes = 5)
        job.run_repeating(
            callback = post_callback,
            interval = interval,
            last = time_now + timedelta(hours = 1),
            name = 'post_err',
            job_kwargs = {'misfire_grace_time': 180}
        )
    else:
        job.run_daily(
            callback = post_callback,
            time = time(POST_HOUR, POST_MINUTE),
            days = [POST_WEEKDAY],
            name = 'post_ok',
            job_kwargs = {'misfire_grace_time': 180}
        )
