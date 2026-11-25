import logging
from datetime import datetime, time
from telegram import ParseMode

from database import db_query
from constants import JOB_DAYS_DURATION, POST_HOUR, POST_MINUTE, REMINDER_DELTA, REMINDER_DAYS, DEFAULT_REMINDER_MESSAGE
from bot_functions import bot_message_to_chat


logger = logging.getLogger(__name__)

def reminder_callback(context):
    # Missing users are found per challenge (one challenge can run in several chats);
    # each user is reminded in the chat where they posted their sticker.
    user_chat = "coalesce(ju.chat_id, cc.child, j.chat_id)"
    if datetime.now().weekday() == 0:
        # Users who checked in on day 0 of the previous challenge of the type
        # and have not checked in today in the current challenge of the same type.
        query = f"""select distinct on (u.type, u.user_id) u.chat_id, u.user_id, users.first_name
                    from (select j.type, ju.user_id, ju.created, {user_chat} as chat_id
                          from jobs_updates ju join jobs j on j.id = ju.job_id
                               join (select id, rank() over (partition by type order by id desc) as rank
                                     from jobs where type != 0) t on t.id = j.id and t.rank = 2
                               left join chats_connection cc on cc.parent = j.chat_id
                          where date_part('day', ju.created - j.created) = 0
                            and exists (select 1 from chats where chats.jobs_type = j.type and chats.is_enabled = true)
                         ) u join users on users.id = u.user_id
                    where not exists (
                        select 1 from jobs_updates ju2 join jobs j2 on j2.id = ju2.job_id
                        where j2.type = u.type and ju2.user_id = u.user_id
                          and date_part('day', now() - j2.created) < {JOB_DAYS_DURATION}
                          and date_part('day', ju2.created - j2.created) = date_part('day', now() - j2.created))
                    order by u.type, u.user_id, u.created desc
        """
    else:
        # Users who checked in yesterday but not today in the same challenge.
        query = f"""select distinct on (u.job_id, u.user_id) u.chat_id, u.user_id, users.first_name
                    from (select ju.job_id, ju.user_id, ju.created, {user_chat} as chat_id
                          from jobs_updates ju join jobs j on j.id = ju.job_id
                               left join chats_connection cc on cc.parent = j.chat_id
                          where j.type != 0
                            and date_part('day', now() - j.created) < {JOB_DAYS_DURATION}
                            and date_part('day', ju.created - j.created) = date_part('day', now() - j.created) - 1
                         ) u join users on users.id = u.user_id
                    where not exists (
                        select 1 from jobs_updates ju2 join jobs j2 on j2.id = ju2.job_id
                        where ju2.job_id = u.job_id and ju2.user_id = u.user_id
                          and date_part('day', ju2.created - j2.created) = date_part('day', now() - j2.created))
                    order by u.job_id, u.user_id, u.created desc
        """
    photo_id, message = db_query("select photo_id, message from reminder_settings")[0]

    # chat_id -> {user_id: name}; a user can be in several challenges but is pinged once per chat.
    by_chat = {}
    for chat_id, user_id, user_name in db_query(query):
        by_chat.setdefault(chat_id, {})[user_id] = user_name

    for chat_id, users in by_chat.items():
        names = "".join(
            f'{chr(8206)}<a href="tg://user?id={user_id}">{user_name}</a>, '
            for user_id, user_name in users.items()
        )
        try:
            _send_reminder(context, chat_id, names, photo_id, message)
        except Exception as e:
            logger.info(f"Failed to send reminder to chat {chat_id}: {e}")


def _send_reminder(context, chat_id, names, photo_id, message):
    names = names.rstrip(", ")
    text = (message or DEFAULT_REMINDER_MESSAGE).replace("{names}", names).replace("{delta}", str(REMINDER_DELTA))
    if photo_id:
        try:
            context.bot.send_photo(chat_id=chat_id, photo=photo_id, caption=text, parse_mode=ParseMode.HTML)
            return
        except Exception as e:
            logger.info(f"Failed to send reminder photo: {e}")
    bot_message_to_chat(context, chat_id, text, parse_mode=ParseMode.HTML)


def reminder(job):
    job.run_daily(callback = reminder_callback, time = time(POST_HOUR - REMINDER_DELTA, POST_MINUTE), days = REMINDER_DAYS, name = 'reminder_ok')
