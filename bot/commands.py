from mute import mute_hours
"""Commands which are publicly accessible through /command"""
import logging
from datetime import timedelta
from html import escape

from telegram import MessageEntity, ParseMode, Update
from telegram.ext import CallbackContext
from telegram.ext.filters import MessageFilter

from bot_functions import minutes_to_hours
from comments import memes_enabled, set_memes_enabled
from constants import TRUNCATE_LENGTH
from database import db_query
from telegraph_posting import TelegraphPost
from timer_web import timer_url

logger = logging.getLogger(__name__)

# Dates in /stat are shown in Moscow time; the database stores UTC.
MSK_OFFSET = timedelta(hours=3)

HELP_TEXT = ("Отмечайся каждый день <a href = 'https://t.me/addstickers/spfa4702229b7bf890be31e5f5e42a502b_by_stckrRobot'>стикером</a>. "
             "За день можно отмечаться несколько раз, время суммируется. "
             "Участие в пятидневке в выходные дни по желанию, однако время тоже засчитывается.\n\n"
             "После отметки ответь комментарием на свой стикер — команда /stat покажет все комментарии к каждой отметке.\n\n"
             "{meme_line} Не хочешь мемов — /lemon_off, вернуть их — /lemon_on.\n\n"
             "<b>Второй этаж</b>\n"
             "Чтобы получить первый уровень, отмечайся все пять будних дней одной пятидневки. "
             "С первого уровня доступен второй этаж. "
             "Напиши мне <code>/access</code> <a href=\"https://t.me/{bot_username}?start=access\">в личку</a>, "
             "и я пришлю персональную одноразовую ссылку. Открой её и отправь заявку на вступление.")

MEME_LINE = "За отчёт я дарю мем."


def mute_help():
    return (
        "<code>/mute</code> в ответ на сообщение или <code>/mute @nickname</code> — голос за мут в Дзенсю или на втором этаже. "
        f"Нужно пять голосов от участников с первым уровнем или выше. Мут — {mute_hours()} ч."
    )


def help_text(user_id, bot_username: str) -> str:
    """Help text for this user: the meme promise is struck out when memes are off."""
    meme_line = MEME_LINE if user_id is None or memes_enabled(user_id) else f"<s>{MEME_LINE}</s>"
    bot_username = escape(bot_username)
    timer_help = (
        f'<a href="https://t.me/{bot_username}?start=timer">Открой таймер</a> или напиши <code>/timer</code> в личку. '
        "Выбери от 1 минуты до 4 часов. По завершении время добавится в пятидневку."
        if timer_url()
        else "Mini App с таймером медитации временно отключён."
    )
    return HELP_TEXT.format(meme_line=meme_line, bot_username=bot_username) + f"\n\n<b>Таймер медитации</b>\n{timer_help}\n\n{mute_help()}"

COMMANDS_TEXT = (
    "<b>Доступные команды:</b>\n"
    "<code>/help</code> — эта справка\n"
    "<code>/stat</code> — моя статистика\n"
    "<code>/stats</code> — статистика всех участников\n"
    "<code>/lemon_off</code> — не присылать мне мемы за отчёт\n"
    "<code>/lemon_on</code> — снова присылать мемы\n"
    "<code>/timer</code> — таймер медитации\n"
    "<code>/access</code> — ссылка на второй этаж (с первого уровня, в личке боту)\n"
    "<code>/start</code> — меню"
)


class BotMentionFilter(MessageFilter):
    """Matches messages that mention the bot by @username or by a linked mention."""
    name = "filters.bot_mention"

    def __init__(self, bot_username: str, bot_id: int):
        self.bot_username = bot_username
        self.bot_id = bot_id

    def filter(self, message) -> bool:
        for entity in message.entities or []:
            if entity.type == MessageEntity.MENTION:
                if message.parse_entity(entity) == f"@{self.bot_username}":
                    return True
            elif entity.type == MessageEntity.TEXT_MENTION:
                if entity.user is not None and entity.user.id == self.bot_id:
                    return True
        return False


def help(update: Update, context: CallbackContext) -> int:
    user = update.effective_user
    context.bot.send_message(chat_id = update.effective_message.chat_id,
                            text = help_text(user.id if user else None, context.bot.username),
                            parse_mode = ParseMode.HTML,
                            disable_web_page_preview = True)


def mention_help(update: Update, context: CallbackContext) -> int:
    user = update.effective_user
    context.bot.send_message(chat_id = update.effective_message.chat_id,
                            text = f"{help_text(user.id if user else None, context.bot.username)}\n\n{COMMANDS_TEXT}",
                            parse_mode = ParseMode.HTML,
                            disable_web_page_preview = True)
    logger.info(f"Sent help after mention in chat id {update.effective_message.chat_id}")

def lemon_off(update: Update, context: CallbackContext) -> None:
    _set_memes(update, context, False)


def lemon_on(update: Update, context: CallbackContext) -> None:
    _set_memes(update, context, True)


def _set_memes(update: Update, context: CallbackContext, enabled: bool) -> None:
    user = update.effective_user
    if user is None:
        return
    set_memes_enabled(user, enabled)
    name = f'<a href="tg://user?id={user.id}">{escape(user.first_name or "")}</a>'
    text = (f"{name}, мемы за отчёт снова включены 🍋" if enabled
            else f"{name}, больше не буду присылать тебе мемы за отчёт. Вернуть — /lemon_on")
    update.effective_message.reply_text(text, parse_mode=ParseMode.HTML)
    logger.info(f"Memes {'enabled' if enabled else 'disabled'} for user {user.id}")


def stat(update: Update, context: CallbackContext) -> int:
    context.bot.send_message(chat_id = update.effective_message.chat_id, 
                            text = get_stat(update),
                            parse_mode = ParseMode.HTML,
                            disable_web_page_preview = True)
    logger.info(f"Generated statistics for @{update.effective_user.username} in chat id {update.effective_message.chat_id}")

def get_stat(update: Update) -> str:
    """Function which generates aligned stat and sends it to telegra.ph. 
    We are using telegra.ph here because telegram messages are not promising to hold the alignment.
    Alignment which we are getting in telegra.ph heavily holds on EMPTY_SYMBOL.

    Returns:
        str: text of message
    """
    EMPTY_SYMBOL = ' ‎'

    user_id = update.effective_user["id"]
    user_name = update.effective_user["first_name"]
    user_handle = update.effective_user["username"]

    query = db_query(f"""
        SELECT
           type,
           SUM(CASE WHEN
                   d0 > 0 AND
                   d1 > 0 AND
                   d2 > 0 AND
                   d3 > 0 AND
                   d4 > 0
               THEN 1 ELSE 0 END) AS ended,
           SUM(CASE WHEN
                   d0 > 0 OR
                   d1 > 0 OR
                   d2 > 0 OR
                   d3 > 0 OR
                   d4 > 0 OR
                   d5 > 0 OR
                   d6 > 0
               THEN 1 ELSE 0 END) AS started,
           COALESCE(SUM(summ), 0)::INTEGER
        FROM
            (
                SELECT
                    jobs_types."type",
                    MAX(jobs_types.id) AS types_id,
                    jobs.id,
                    SUM(CASE WHEN DATE_PART('day', jobs_updates.created - jobs.created) = 0 THEN COALESCE(jobs_updates.duration_minutes, stickers.power) ELSE 0 END) d0,
                    SUM(CASE WHEN DATE_PART('day', jobs_updates.created - jobs.created) = 1 THEN COALESCE(jobs_updates.duration_minutes, stickers.power) ELSE 0 END) d1,
                    SUM(CASE WHEN DATE_PART('day', jobs_updates.created - jobs.created) = 2 THEN COALESCE(jobs_updates.duration_minutes, stickers.power) ELSE 0 END) d2,
                    SUM(CASE WHEN DATE_PART('day', jobs_updates.created - jobs.created) = 3 THEN COALESCE(jobs_updates.duration_minutes, stickers.power) ELSE 0 END) d3,
                    SUM(CASE WHEN DATE_PART('day', jobs_updates.created - jobs.created) = 4 THEN COALESCE(jobs_updates.duration_minutes, stickers.power) ELSE 0 END) d4,
                    SUM(CASE WHEN DATE_PART('day', jobs_updates.created - jobs.created) = 5 THEN COALESCE(jobs_updates.duration_minutes, stickers.power) ELSE 0 END) d5,
                    SUM(CASE WHEN DATE_PART('day', jobs_updates.created - jobs.created) = 6 THEN COALESCE(jobs_updates.duration_minutes, stickers.power) ELSE 0 END) d6,
                    SUM(COALESCE(jobs_updates.duration_minutes, stickers.power, 15 * power(2,(sticker_id-1)%5))) AS summ
                FROM jobs_types
                    LEFT JOIN jobs ON jobs.type = jobs_types.id
                    LEFT JOIN jobs_updates on jobs.id = jobs_updates.job_id AND user_id = {user_id}
                    LEFT JOIN stickers ON stickers.id = jobs_updates.sticker_id
                WHERE jobs_types.id != 0
                GROUP BY jobs_types."type", jobs.id
            ) t
        GROUP BY type, types_id
        ORDER BY types_id
    """)
    
    checkins = db_query(f"""
        SELECT
            jobs.id,
            jobs_types."type",
            jobs.order_number,
            jobs.created,
            jobs_updates.created,
            DATE_PART('day', jobs_updates.created - jobs.created) AS day,
            COALESCE(jobs_updates.duration_minutes, stickers.power, 15 * power(2, (jobs_updates.sticker_id - 1) % 5))::INTEGER AS power,
            COALESCE(practice_timers.report, jobs_comments.text) AS comment_text
        FROM jobs_updates
        JOIN jobs ON jobs.id = jobs_updates.job_id
        JOIN jobs_types ON jobs_types.id = jobs.type
        LEFT JOIN stickers ON stickers.id = jobs_updates.sticker_id
        LEFT JOIN jobs_comments ON jobs_comments.chat_id = jobs_updates.chat_id
            AND jobs_comments.sticker_message_id = jobs_updates.message_id
        LEFT JOIN practice_timers ON practice_timers.id = jobs_updates.timer_id
        WHERE jobs_updates.user_id = {user_id}
            AND jobs.type != 0
        ORDER BY jobs.created DESC, jobs.id DESC, jobs_updates.created DESC
    """)

    name = escape(user_name or "")
    if user_handle:
        name = f'<a href="https://t.me/{user_handle}">{name}</a>'
    text = f'<b>Статистика пятидневок {name}</b><br>'
    text += f"<pre> ‎ ‎ ‎ ‎ ‎  ‎Тип ‎ ‎ ‎ ‎ ‎ ‎Закончено ‎‏‏‎ ‎Время<br>"
    for i, (type, ended, started, summ) in enumerate(query):
        if summ == 0:
            continue
        length1 = 13 - len(type)
        margin1 = length1*EMPTY_SYMBOL if length1 != 0 else ''
        if any(c in ['️', '✍'] for c in type):
            margin1 += EMPTY_SYMBOL
        length2 = 9 - len(f"{ended}/{started}")
        margin2 = length2 * EMPTY_SYMBOL
        text += f"""{type}{margin1}{2*EMPTY_SYMBOL}{ended}/{started}{margin2}{minutes_to_hours(summ)}<br>"""

    text += "</pre>"

    if checkins:
        # Group check-ins by five-day challenge; rows arrive newest challenge first,
        # newest check-in first within a challenge.
        groups = []
        for (job_id, type_name, order_number, job_created, checkin_created,
             day, power, comment_text) in checkins:
            if not groups or groups[-1]["job_id"] != job_id:
                groups.append({"job_id": job_id, "type": type_name, "number": order_number or 0,
                               "start": job_created + MSK_OFFSET, "total": 0, "lines": []})
            group = groups[-1]
            group["total"] += int(power)
            label = f"День {int(day) + 1}/5" if int(day) <= 4 else "Выходной"
            when = (checkin_created + MSK_OFFSET).strftime("%d.%m.%Y %H:%M")
            line = f"{when} · {label} · {int(power)} мин"
            if comment_text:
                line += f" — {escape(comment_text)}"
            group["lines"].append(line)

        text += "<br><i>Время указано по UTC+3 (Москва)</i>"
        for group in groups:
            end = group["start"] + timedelta(days=4)
            text += (f"<h4>{group['type']} · Пятидневка #{group['number']}</h4>"
                     f"<i>{group['start']:%d.%m.%Y} — {end:%d.%m.%Y}</i> · "
                     f"<b>всего {minutes_to_hours(group['total'])}</b><br>")
            text += "<br>".join(group["lines"]) + "<br>"

    link = TelegraphPost.post_to_telegraph(text)

    text = f'''Твоя статистика готова, <a href="tg://user?id={user_id}">{user_name}</a>\n\n{link}'''
    return text


def stats(update: Update, context: CallbackContext) -> int:
    context.bot.send_message(
        chat_id=update.effective_message.chat_id,
        text=get_stats(),
        parse_mode=ParseMode.HTML,
        disable_web_page_preview=True,
    )
    logger.info(f"Generated overall statistics in chat id {update.effective_message.chat_id}")


def get_stats() -> str:
    """Generate a leaderboard of every participant's lifetime statistics,
    grouped by job type, and post it to telegra.ph for alignment.

    Returns:
        str: text of message with the telegra.ph link
    """
    EMPTY_SYMBOL = ' ‎'
    NAME_W = 15
    TIME_W = 7
    PARTICIPATED_W = 8
    COMPLETED_W = 10
    WEEKEND_W = 8

    def pad(value, width):
        value = str(value)
        if len(value) >= width:
            return value
        return value + (width - len(value)) * EMPTY_SYMBOL

    query = db_query(f"""
        SELECT
            jobs_types."type",
            t.user_id,
            COALESCE(users.first_name, 'Без имени') AS first_name,
            SUM(t.total)::INTEGER AS total_time,
            COUNT(*)::INTEGER AS participated,
            SUM(CASE WHEN t.d0 > 0 AND t.d1 > 0 AND t.d2 > 0 AND t.d3 > 0 AND t.d4 > 0
                     THEN 1 ELSE 0 END)::INTEGER AS completed,
            SUM(t.weekend)::INTEGER AS weekend_checkins
        FROM (
            SELECT
                jobs.type AS type_id,
                jobs.id AS job_id,
                jobs_updates.user_id,
                SUM(CASE WHEN DATE_PART('day', jobs_updates.created - jobs.created) = 0
                         THEN COALESCE(jobs_updates.duration_minutes, stickers.power, 0) ELSE 0 END) AS d0,
                SUM(CASE WHEN DATE_PART('day', jobs_updates.created - jobs.created) = 1
                         THEN COALESCE(jobs_updates.duration_minutes, stickers.power, 0) ELSE 0 END) AS d1,
                SUM(CASE WHEN DATE_PART('day', jobs_updates.created - jobs.created) = 2
                         THEN COALESCE(jobs_updates.duration_minutes, stickers.power, 0) ELSE 0 END) AS d2,
                SUM(CASE WHEN DATE_PART('day', jobs_updates.created - jobs.created) = 3
                         THEN COALESCE(jobs_updates.duration_minutes, stickers.power, 0) ELSE 0 END) AS d3,
                SUM(CASE WHEN DATE_PART('day', jobs_updates.created - jobs.created) = 4
                         THEN COALESCE(jobs_updates.duration_minutes, stickers.power, 0) ELSE 0 END) AS d4,
                SUM(CASE WHEN DATE_PART('day', jobs_updates.created - jobs.created) >= 5
                         THEN 1 ELSE 0 END) AS weekend,
                SUM(COALESCE(jobs_updates.duration_minutes, stickers.power, 15 * power(2,(sticker_id-1)%5))) AS total
            FROM jobs_updates
                JOIN jobs ON jobs.id = jobs_updates.job_id
                LEFT JOIN stickers ON stickers.id = jobs_updates.sticker_id
            WHERE jobs.type != 0
            GROUP BY jobs.type, jobs.id, jobs_updates.user_id
        ) t
        JOIN jobs_types ON jobs_types.id = t.type_id
        LEFT JOIN users ON users.id = t.user_id
        GROUP BY jobs_types."type", jobs_types.id, t.user_id, users.first_name
        ORDER BY jobs_types.id, total_time DESC;
    """)

    if not query:
        return "Пока нет ни одной отметки."

    sections = {}
    for type_name, _user_id, first_name, total_time, participated, completed, weekend in query:
        if len(first_name) > TRUNCATE_LENGTH:
            first_name = first_name[:TRUNCATE_LENGTH]
        sections.setdefault(type_name, []).append(
            (first_name, total_time, participated, completed, weekend)
        )

    header = (
        pad("Участник", NAME_W)
        + pad("Время", TIME_W)
        + pad("Участий", PARTICIPATED_W)
        + pad("Завершено", COMPLETED_W)
        + pad("Выходные", WEEKEND_W)
    )

    text = '<b>Статистика участников</b>'
    for type_name, rows in sections.items():
        text += f"<br><br><b>{type_name}</b><br><pre>{header}<br>"
        for name, total_time, participated, completed, weekend in rows:
            text += (
                pad(name, NAME_W)
                + pad(minutes_to_hours(total_time, 1), TIME_W)
                + pad(participated, PARTICIPATED_W)
                + pad(completed, COMPLETED_W)
                + pad(weekend, WEEKEND_W)
                + "<br>"
            )
        text += "</pre>"

    link = TelegraphPost.post_to_telegraph(text)
    return f"Статистика участников готова\n\n{link}"
