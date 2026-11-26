import logging
from typing import List

from telegram import ParseMode, Update
from telegram.ext import CallbackContext
from telegram.error import BadRequest

from access import get_max_levels, second_floor_chat_id
from bot_functions import bot_message_to_chat, fill_template, minutes_to_hours, get_user_levels
from constants import EM_TRUE, EM_FAIL, EM_FALSE, EM_WEEKEND, JOB_DAYS_DURATION, USERS, TRUNCATE_LENGTH, DROWN_AFTER, CHECKIN_REPLY_DELETE
from database import db_query, get_effective_job
from responses import Responses
from comments import record_prompt, comment_invite
from telegram import InputMediaPhoto

logger = logging.getLogger(__name__)

# Row layout expected by PostUpdater's on-demand branch: jobs.* (id, type, created, message_id,
# chat_id, order_number), current day, user_id (0), is_caption.
JOB_ROW_SQL = """select jobs.* , date_part('day', now()-created), 0, case when photo_id != 'None' then true else false end
                    from jobs left join post_templates on job_type = type"""


def rebuild_job(context: CallbackContext, job_id: int) -> None:
    """Re-renders every pinned post of the job."""
    rows = db_query(f"{JOB_ROW_SQL} where jobs.id = {int(job_id)}")
    if rows:
        PostUpdater(rows[0]).rebuild_message(context)


class PostUpdater:
    """Class which applies updates to posts on demand or after sticker replies"""
    def __init__(self, update):
        """If update is given as tuple from query then handling update as on_demand
           If update is given as Update then parsing wrapper Update class for entities
        """
        self.job_id = None
        #logger.info('PostUpdater init', update)
        if isinstance(update, tuple):
            self.on_demand = True
            (self.job_id, self.job_type, self.start_date, self.job_message_id,
            self.job_chat_id, self.order_number, 
            self.cur_day, self.user_id, self.is_caption) = update

        elif isinstance(update, Update):
            self.on_demand = False
            message = update["message"]
            reply = message["reply_to_message"]
            user = update.effective_user
            if reply is None:
                try:
                    self.job_chat_id, self.job_message_id = get_effective_job(message["chat"]["id"])
                except:
                    return
            else:
                # TODO: Can be removed if we always extract job from the database.
                try:
                    # Job posted to channel
                    self.job_chat_id = reply["forward_from_chat"]["id"]
                    self.job_message_id = reply["forward_from_message_id"]
                except TypeError:
                    # Job posted to chat
                    self.job_chat_id = message["chat"]["id"]
                    self.job_message_id = reply["message_id"]

            self.user_id = user["id"]
            self.username = user["username"]
            self.user_firstname = user["first_name"]

            self.chat_id_user_reply = message["chat"]["id"]
            self.message_id_user_reply = message["message_id"]

            # Getting active jobs if they exist
            try:
                (
                    self.job_id, self.start_date, self.cur_day, self.job_type, self.order_number,
                    self.sticker_id, self.sticker_power, self.yesterday_work,
                ) = db_query(
                    f"""select jobs.id, jobs.created, DATE_PART('day', now()-jobs.created), type, order_number , stickers.id, power, count(jobs_updates.created)
                            from jobs left join jobs_updates 
                            on jobs.id=jobs_updates.job_id and user_id={self.user_id} and date_part('day', jobs_updates.created - jobs.created) = least(4, DATE_PART('day', now()-jobs.created) - 1)
                            left join stickers on stickers.text_id = '{message['sticker']['file_unique_id']}'
                            where jobs.id in (select job_id from jobs_posts where chat_id = {self.job_chat_id} and message_id = {self.job_message_id})
                                and DATE_PART('day', now()-jobs.created) < {JOB_DAYS_DURATION}
                        group by jobs.id, jobs.created, DATE_PART('day', now()-jobs.created), type, order_number , stickers.id, power
                """
                )[0]
            except IndexError:
                # Job not exists
                self.job_id = self.sticker_id = None


    def rebuild_message(self, context: CallbackContext) -> None:
        """Generates message trough call of fill_template and get_posted_message and tries to edit already posted message. If message stays the same BadRequest exception is passed
        """
        photo_id, text = db_query(
            f"select photo_id, caption from post_templates where job_type = {self.job_type}"
        )[0]
        text = fill_template(text, self.order_number, self.start_date)
        posts = db_query(f"select chat_id, message_id from jobs_posts where job_id = {self.job_id}")
        floor_id = second_floor_chat_id()
        floor_levels = get_max_levels() if any(chat_id == floor_id for chat_id, _ in posts) else {}
        text, users, work_today = self.get_posted_message(text)
        for chat_id, message_id in posts:
            if chat_id == floor_id:
                floor_users = [
                    (user_id, name, floor_levels[user_id], phrase, total, drowned)
                    for user_id, name, level, phrase, total, drowned in users
                    if user_id in floor_levels
                ]
                post_text = self.format_leaderboard(text, floor_users)
            else:
                post_text = self.format_leaderboard(text, users)
            self.edit_post(context, chat_id, message_id, photo_id, post_text)


        try:
            if not self.on_demand:
                logger.info(
                    f"Edited job with id {self.job_id} after posted sticker id {self.sticker_id} by @{self.username} with firstname {self.user_firstname}"
                )

                response = Responses.get_random(self.job_type, (1, 2))
                if int(self.cur_day) >= 5:
                    text = f"За выходной добавлено {minutes_to_hours(work_today)}!"
                    if response:
                        text += f"\n\n{response}"
                elif work_today == self.sticker_power:
                    text = f"День {int(self.cur_day+1)}/5 выполнен!"
                    if response:
                        text += f"\n\n{response}"
                else:
                    text = f"За сегодня добавлено {minutes_to_hours(work_today)}!"

                text += f"\n\n{comment_invite(self.user_id)}"
                posted_message = bot_message_to_chat(
                    context, self.chat_id_user_reply, text, CHECKIN_REPLY_DELETE, self.message_id_user_reply, ParseMode.HTML
                )
                record_prompt(
                    self.chat_id_user_reply, posted_message.message_id,
                    self.user_id, self.job_id, int(self.cur_day),
                    self.sticker_id, self.message_id_user_reply,
                )
            else:
                logger.info(f"Edited job with id {self.job_id} after ON DEMAND update")

        except BadRequest as e:
            logger.info(f"Edited job with id {self.job_id} after ON DEMAND update FAILED: {e}")


    def edit_post(self, context: CallbackContext, chat_id: int, message_id: int, photo_id: str, text: str) -> None:
        """Edits one pinned post of the job. BadRequest 'message is not modified' is only logged."""
        try:
            context.bot.edit_message_media(
                chat_id=chat_id,
                message_id=message_id,
                media=InputMediaPhoto(
                    media=photo_id,
                    caption=text,
                    parse_mode=ParseMode.HTML),
            )
        except Exception as e1:
            logger.info(f"Edited job with id {self.job_id} in chat {chat_id} with media FAILED: {e1}")
            try:
                context.bot.edit_message_text(
                    text=text,
                    chat_id=chat_id,
                    message_id=message_id,
                    parse_mode=ParseMode.HTML,
                    disable_web_page_preview=True,
                )
            except Exception as e2:
                logger.info(f"Edited job with id {self.job_id} in chat {chat_id} with text FAILED: {e2}")

    def get_emoji(self, work: int) -> str:
        if work >= 240:
            return '🌟'
        elif work >= 120:
            return '⭐️'
        elif work >= 60:
            return '🌕'
        elif work >= 45:
            return '🌖'
        elif work >= 30:
            return '🌗'
        elif work >= 15:
            return '🌘'
        else:
            return '🌑'

    def render_drowned(self, name_phrase: str, total: int, crossed: bool) -> str:
        if crossed:
            return f"<s>{name_phrase}</s><code>({minutes_to_hours(total)})</code>"
        else:
            return f"{name_phrase}<code>({minutes_to_hours(total)})</code>"

    def truncate(self, string: str, length: int) -> str:
        if len(string) > length:
            return string[:length] + "..."
        else:
            return string

    def get_posted_message(self, text: str):
        # Collecting data about current job progress
        query = db_query(
            f"""select user_id, first_name, total, d0, d1, d2, d3, d4, d5, d6
                    from
                        (select user_id , sum(case when sday = 0 then power else 0 end) d0, sum(case when sday = 1 then power else 0 end) d1
                                            , sum(case when sday = 2 then power else 0 end) d2, sum(case when sday = 3 then power else 0 end) d3
                                            , sum(case when sday = 4 then power else 0 end) d4, sum(case when sday = 5 then power else 0 end) d5
                                            , sum(case when sday = 6 then power else 0 end) d6, sum(power) total
                        from
                            (select user_id, date_part('day', jobs_updates.created - jobs.created) as sday, coalesce(jobs_updates.duration_minutes, stickers.power) as power
                            from jobs_updates join jobs on jobs.id = jobs_updates.job_id
                            left join stickers on stickers.id = jobs_updates.sticker_id
                            where job_id = {self.job_id} and (stickers.id is not null or jobs_updates.duration_minutes is not null)) t
                        group by user_id) t 
                        join users on users.id=t.user_id 
                        order by total desc
                    ;"""
        )

        user_levels = get_user_levels(self.job_type)

        text = text.split(f"\n\n{USERS}:")[0]

        users = list()
        work_today = 0

        for user_id, user_firstname, total, *days in query:
            is_first_fail = True
            weekends = 0
            work_user_today = 0
            # chr(8206) is a mark to keep text format left to right
            name_phrase = (
                    f'{chr(8206)}<a href="tg://user?id={user_id}">{self.truncate(user_firstname, TRUNCATE_LENGTH)}</a>'
            )
            phrase = str()

            for i, work in enumerate(days):
                work = int(work)

                # Checking if today is the first activity of user
                if i == self.cur_day:
                    work_user_today = work # This is today work time for the user in the for loop.
                    if user_id == self.user_id:
                        work_today = work # This is today work time for the user who sent the sticker.

                # Weekends
                if i >= 5:
                    weekends += work
                # Workdays
                elif work == 0 and i < self.cur_day:
                    #phrase += EM_FAIL
                    phrase += '✖️'
                    is_first_fail = False
                elif work > 0:
                    #phrase += EM_TRUE
                    phrase += self.get_emoji(work)
                else:
                    #phrase += EM_FALSE
                    phrase += '🌑'

            phrase += f"\n🕰 <code>{minutes_to_hours(total)}</code>"
            if weekends == 0:
                # Today is a workday.
                if work_user_today > 0:
                    phrase += f"<code>[+{minutes_to_hours(work_user_today)}]</code>"
            else:
                # Today is a weekday.
                phrase += f" ✨<code>{minutes_to_hours(weekends)}</code>"

            users.append((user_id, name_phrase, user_levels.get(user_id, 0), phrase, total, not is_first_fail))

        # Double sort: users without a missed weekday on top, struck-out (drowned) users
        # below them; each part is ordered by total time, most first.
        users.sort(key=lambda user: (user[5], -user[4]))
        return text, users, work_today

    def format_leaderboard(self, text: str, users) -> str:
        added_text = ""

        for num, (_, name_phrase, level, phrase, total, drowned) in enumerate(users, start=1):
            level = f"💫<code>{level}</code>"
            if num <= DROWN_AFTER:
                if drowned:
                    added_text += f"{num}. <s>{name_phrase}</s>{level}\n{phrase}\n\n"
                else:
                    added_text += f"{num}. {name_phrase}{level}\n{phrase}\n\n"
            else:
                if num == DROWN_AFTER + 1:
                    added_text += '⚓️ Потонувшие:\n'
                else:
                    added_text += ', '
                added_text += self.render_drowned(name_phrase, total, drowned)

        return text + "\n\n" + added_text
