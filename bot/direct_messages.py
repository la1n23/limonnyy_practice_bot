"""Sample finite-state machine"""
from datetime import datetime, timedelta
import logging

from telegram import InlineKeyboardButton, InlineKeyboardMarkup, ParseMode, Update
from telegram.ext import CallbackContext, ConversationHandler
from telegram.error import BadRequest

from bot_functions import send_job
from constants import POST_MINUTE, POST_WEEKDAY, POST_HOUR, JOB_DAYS_DURATION, DEFAULT_REMINDER_MESSAGE
from database import db_query
from refresh_posts import refresh_posts
from responses import Responses

#These constants provided to zensu_bot conv_handler
(
    PARSE_START,
    PARSE_WHERE_TO_POST,
    PARSE_TYPE,
    EDIT_TEMPLATE,
    SAVE_TEMPLATE,
    EDIT_RESPONSE_TYPE,
    PARSE_RESPONSE_TYPE,
    WRITE_RESPONSES,
    PARSE_JOB_TYPE,
    ADD_STICKERS,
    EDIT_REMINDER,
    SAVE_REMINDER,
    SAVE_REMINDER_MESSAGE
) = range(13)

# Response types the bot actually shows and what each one is for.
RESPONSE_TYPES = {
    1: "первая строка поздравления с выполненным днём",
    2: "вторая строка поздравления с выполненным днём",
}

logger = logging.getLogger(__name__)


def get_reply_keyboard(query: str) -> list:
    """Generate reply keyboard from query

    Args:
        query (str): Sql query in form (id, text)

    Returns:
        list: List of buttons
    """
    data = db_query(query)

    reply_keyboard = list()
    for item in data:
        reply_keyboard.append([InlineKeyboardButton(item[1], callback_data=item[0])])

    return reply_keyboard


def start(update: Update, context: CallbackContext) -> int:
    logger.info(
        f"@{update.effective_user.username}, {update.effective_user.first_name} started bot"
    )

    admins = db_query(f"select id from users where is_admin = True")
    admins = {x[0] for x in admins}

    if update.effective_user.id in admins:
        reply_keyboard = [
            [InlineKeyboardButton("Добавить пятидневку в новый чат", callback_data="add_job")],
            [InlineKeyboardButton("Добавить стикеры", callback_data="add_stickers")],
            [InlineKeyboardButton("Добавить тип пятидневки", callback_data="add_job_type")],
            [InlineKeyboardButton("Изменить шаблон закрепа", callback_data="edit_template")],
            [InlineKeyboardButton("Настроить реплики бота", callback_data="responses")],
            [InlineKeyboardButton("Настроить напоминание", callback_data="edit_reminder")],
            [InlineKeyboardButton("Обновить посты", callback_data="rebuild")],
            [InlineKeyboardButton("Пойти нахуй", callback_data="end")]
        ]
    else:
        reply_keyboard = [
            [InlineKeyboardButton("Я не дзендзи. Пойти нахуй", callback_data="end")]
        ]

    reply_markup = InlineKeyboardMarkup(reply_keyboard)

    update.message.reply_text("Что сделать?", reply_markup=reply_markup)

    return PARSE_START


def parse_start(update: Update, context: CallbackContext) -> int:
    logger.info(f"@{update.effective_user.username}, {update.effective_user.first_name} parse_start")
    query = update.callback_query
    if query.data == "add_job":

        keyboard = get_reply_keyboard(f"select id, title from chats")
        reply_markup = InlineKeyboardMarkup(keyboard)

        text="Куда запостить?"
        if len(keyboard) == 0:
            text = "Нет активных чатов. Добавь бота в чат и сделай его админом"

        context.bot.edit_message_text(
            text=text,
            reply_markup=reply_markup,
            chat_id=query.message.chat_id,
            message_id=query.message.message_id,
        )
        return PARSE_WHERE_TO_POST
    if query.data == "add_stickers":
        context.bot.edit_message_text(
            text="Отправь любой стикер из нужного пака (стикеры должны идти по порядку 1, 5, 15, 30, 60, 120, 240)",
            chat_id=query.message.chat_id,
            message_id=query.message.message_id
        )
        return ADD_STICKERS
    if query.data in ("edit_template", "responses"):
        keyboard = get_reply_keyboard(f"select id, type from jobs_types")
        reply_markup = InlineKeyboardMarkup(keyboard)
        context.bot.edit_message_text(
            text="Выбери тип пятидневки",
            reply_markup=reply_markup,
            chat_id=query.message.chat_id,
            message_id=query.message.message_id,
        )
        return EDIT_TEMPLATE if query.data == "edit_template" else EDIT_RESPONSE_TYPE
    if query.data == "rebuild":
        refresh_posts(context)

        context.bot.edit_message_text(
            text = f"Готово!",
            chat_id=query.message.chat_id, 
            message_id=query.message.message_id)

        return ConversationHandler.END
    if query.data == "add_job_type":
        text = 'Уже добавленные типы пятидневок:\n'
        text += '\n'.join([x[0] for x in db_query('select type from jobs_types order by id')])
        text += '\n\nЕсли ни одна из них не подходит, то напиши сюда название новой пятидневки'

        context.bot.edit_message_text(
            text=text,
            chat_id=query.message.chat_id,
            message_id=query.message.message_id,
        )
        return PARSE_JOB_TYPE

    if query.data == "edit_reminder":
        photo_id, message = db_query("select photo_id, message from reminder_settings")[0]
        current_message = message or DEFAULT_REMINDER_MESSAGE
        if photo_id:
            context.bot.send_photo(
                chat_id=query.message.chat_id,
                photo=photo_id,
                caption="Текущая картинка напоминания",
            )
        else:
            context.bot.send_message(
                chat_id=query.message.chat_id,
                text="Сейчас напоминание без картинки (только текст).",
            )
        context.bot.send_message(
            chat_id=query.message.chat_id,
            text=f"Текущий текст напоминания:\n\n{current_message}",
        )

        keyboard = [
            [InlineKeyboardButton("Поставить картинку", callback_data="reminder_set")],
            [InlineKeyboardButton("Убрать картинку", callback_data="reminder_remove")],
            [InlineKeyboardButton("Изменить текст", callback_data="reminder_edit_text")],
        ]
        context.bot.edit_message_text(
            text="Настройка напоминания:",
            chat_id=query.message.chat_id,
            message_id=query.message.message_id,
            reply_markup=InlineKeyboardMarkup(keyboard),
        )
        return EDIT_REMINDER

    if query.data == "end":
        context.bot.delete_message(
            chat_id=query.message.chat_id, message_id=query.message.message_id
        )
        return ConversationHandler.END


def parse_where_to_post(update: Update, context: CallbackContext) -> int:
    query = update.callback_query
    context.user_data["chosen_group"] = query.data

    logger.info(
        f"@{update.effective_user.username}, {update.effective_user.first_name} chosen to post at {query.data}"
    )

    keyboard = get_reply_keyboard(f"select id, type from jobs_types")
    keyboard.append([InlineKeyboardButton('Удалить пятидневку и покинуть этот всратый чат', callback_data=-1)])
    reply_markup = InlineKeyboardMarkup(keyboard)

    context.bot.edit_message_text(
        text="Выбери тип пятидневки",
        reply_markup=reply_markup,
        chat_id=query.message.chat_id,
        message_id=query.message.message_id,
    )
    return PARSE_TYPE


def parse_type(update: Update, context: CallbackContext) -> int:
    query = update.callback_query

    logger.info(
        f"@{update.effective_user.username}, {update.effective_user.first_name} chosen type {query.data}"
    )
    chat_id = int(context.user_data["chosen_group"])
    job_type = int(query.data)
    # Removing job
    if job_type == -1:
        db_query(f'delete from chats where id = {chat_id}', False)
        # Chat does not exist now
        try:
            context.bot.leave_chat(chat_id)
        except BadRequest:
            pass
    # Creating new job
    else:
        # Post job if there is no active jobs in chats
        if len(db_query(f"select id from jobs where chat_id = {chat_id} and date_part('day', now() - jobs.created)<{JOB_DAYS_DURATION}")) == 0:
            today = datetime.today()
            d_to_monday = timedelta(days=today.weekday())
            d_to_curday = timedelta(days = (POST_WEEKDAY - 7) if today.weekday()<POST_WEEKDAY else POST_WEEKDAY)
            d_hour_based = timedelta(days=7 if today.hour<POST_HOUR and today.weekday() == POST_WEEKDAY else 0)
            last_send_date = today - d_to_monday + d_to_curday - d_hour_based
            last_send_date = last_send_date.replace(hour=POST_HOUR, minute=POST_MINUTE)

            db_query(f'update chats set jobs_type = {job_type} where id = {chat_id}', False)
            order_number = db_query(f'select coalesce(max(order_number),0) + 1 from jobs where type = {job_type}')[0][0]

            send_job(context, last_send_date, chat_id, job_type, order_number)
        else:
            db_query(f'update chats set jobs_type = {job_type} where id = {chat_id}', False)
            context.bot.send_message(update.effective_chat.id, "В этом чате уже идет пятидневка, следующая добавится в начале недели")

    context.bot.edit_message_text(
        text="Готово!",
        chat_id=query.message.chat_id,
        message_id=query.message.message_id,
    )

    return ConversationHandler.END


def cancel(update: Update, context: CallbackContext) -> int:
    return ConversationHandler.END


def add_stickers(update: Update, context: CallbackContext) -> int:
    logger.info(
        f"@{update.effective_user.username}, {update.effective_user.first_name} add_stickers"
    )    
    set_name = update.message.sticker.set_name
    
    text = f"Пока не работает, всё вручную. set_name: {set_name}, file_unique_id: {update.message.sticker.file_unique_id}"
    context.bot.send_message(update.effective_chat.id, text)
    return ConversationHandler.END

    sticker_set = context.bot.get_sticker_set(set_name)
    all_stickers = [sticker.file_id for sticker in sticker_set.stickers]
    all_stickers = list(map(lambda x: x + (set_name,), zip(all_stickers, [1, 5, 15, 30, 60, 120, 240])))
    try:
        for sticker in all_stickers:
            db_query(f"insert into stickers (text_id, power, set_name) values ({sticker[0]}, '{sticker[1]}', {sticker[2]})", False)
    except:
        context.bot.send_message(update.effective_chat.id, 'Похоже этот пак уже добавлен')

    return ConversationHandler.END

def edit_template(update: Update, context: CallbackContext) -> int:
    query = update.callback_query
    context.user_data["chosen_type"] = query.data
    
    logger.info(
        f"@{update.effective_user.username}, {update.effective_user.first_name} edit_template, job_type={query.data}"
    )

    photo_id, caption = 'None', 'No template'
    try:
        photo_id, caption = db_query(
            f'select photo_id, caption from post_templates where job_type = {query.data}',
            True,
        )[0]
    except:
        pass
    if photo_id == "None":
        context.bot.send_message(update.effective_chat.id, caption)
    else:
        context.bot.send_photo(update.effective_chat.id, photo_id, caption=caption)
    context.bot.send_message(update.effective_chat.id, "Отправь новый шаблон: картинку (с подписью или без) или только текст — тогда обновится только подпись, а картинка останется.")
    return SAVE_TEMPLATE


def save_template(update: Update, context: CallbackContext) -> int:
    logger.info(f"@{update.effective_user.username}, {update.effective_user.first_name} save_template job_type={context.user_data['chosen_type']}")
    photo_id, caption = db_query(
        f'select photo_id, caption from post_templates where job_type = {context.user_data["chosen_type"]}',
        True,
    )[0]
    # TODO: Check for videos/multiple photos.
    if len(update["message"]["photo"]):
        photo_id = update["message"]["photo"][-1]["file_id"]
        if update["message"]["caption"]:
            caption = update["message"]["caption"]
        context.bot.send_photo(update.effective_chat.id, photo_id, caption=caption)
    else:
        caption = update["message"]["text"]
        context.bot.send_message(update.effective_chat.id, caption)
    db_query(
        f"update post_templates set photo_id = '{photo_id}', caption = '{caption}' where job_type = {context.user_data['chosen_type']};",
        False,
    )
    logger.info(f"@{update.effective_user.username} saved template for job_type = {context.user_data['chosen_type']}")
    return ConversationHandler.END


def edit_response_type(update: Update, context: CallbackContext) -> int:
    query = update.callback_query
    job_type = int(query.data)
    context.user_data["chosen_job_type"] = job_type

    job_type_name = db_query(f"select type from jobs_types where id = {job_type}")[0][0]

    lines = [
        f"<b>Реплики бота</b> — тип «{job_type_name}»",
        "",
        "Отправляются участнику, когда он <b>полностью выполнил день</b> (набрал нужное время).",
        f"• <b>Тип 1</b> — {RESPONSE_TYPES[1]}",
        f"• <b>Тип 2</b> — {RESPONSE_TYPES[2]}",
        "Из всех строк (типы 1 и 2) бот выбирает одну случайную. Типы 3–5 бот сейчас не использует.",
        "",
        "В файле одна строка — один вариант фразы, бот выбирает случайный.",
        "",
        "<b>Текущие реплики:</b>",
    ]
    for response_type in (1, 2):
        current = (Responses.get_entity(job_type, response_type) or "").strip()
        preview = current or "— пусто —"
        lines.append(f"<b>Тип {response_type}</b> ({RESPONSE_TYPES[response_type]}):\n{preview[:300]}")

    keyboard = [
        [InlineKeyboardButton("Изменить тип 1", callback_data="1")],
        [InlineKeyboardButton("Изменить тип 2", callback_data="2")],
        [InlineKeyboardButton("Удалить тип 1", callback_data="-1")],
        [InlineKeyboardButton("Удалить тип 2", callback_data="-2")],
    ]

    context.bot.edit_message_text(
        text="\n".join(lines),
        chat_id=query.message.chat_id,
        message_id=query.message.message_id,
        parse_mode=ParseMode.HTML,
        reply_markup=InlineKeyboardMarkup(keyboard),
    )
    return PARSE_RESPONSE_TYPE


def parse_response_type(update: Update, context: CallbackContext) -> int:
    query = update.callback_query
    response_type = int(query.data)

    job_type = int(context.user_data['chosen_job_type'])
    context.user_data["chosen_response_type"] = response_type

    if response_type > 0:
        current = (Responses.get_entity(job_type, response_type) or "").strip()
        preview = current or "— пусто —"
        context.bot.edit_message_text(
            text=(
                f"<b>Тип {response_type}</b> — {RESPONSE_TYPES[response_type]}\n\n"
                f"Текущее содержимое:\n{preview[:1000]}\n\n"
                "Отправь реплики <b>обычным сообщением</b>: одна фраза в каждой строке. "
                "Бот будет выбирать случайную фразу. Можно использовать HTML-теги Telegram."
            ),
            chat_id=query.message.chat_id,
            message_id=query.message.message_id,
            parse_mode=ParseMode.HTML,
        )
        return WRITE_RESPONSES

    response_type = -response_type
    db_query(f"delete from responses where job_type = {job_type} and response_type = {response_type}", False)
    Responses.update(job_type, response_type, '')
    logger.info(f"@{update.effective_user.username} deleted responses for job_type = {job_type} and response_type = {response_type}")

    context.bot.edit_message_text(
        text=f"Реплики типа {response_type} удалены.",
        chat_id=query.message.chat_id,
        message_id=query.message.message_id,
    )
    return ConversationHandler.END


def write_response(update: Update, context: CallbackContext) -> int:
    job_type = int(context.user_data['chosen_job_type'])
    response_type = int(context.user_data['chosen_response_type'])

    text = update.message.text.replace("'", "''")

    db_query(f"""insert into responses (job_type, response_type, phrase) values 
                ({job_type}, {response_type}, '{text}')
                on conflict (job_type, response_type) do update 
                set phrase = excluded.phrase;""", False)

    Responses.update(job_type, response_type, text)

    context.bot.send_message(chat_id=update.effective_chat.id, text=f"Готово! Реплики типа {response_type} обновлены.")
    logger.info(f"@{update.effective_user.username} written responses for job_type = {job_type} and response_type = {response_type}")
    return ConversationHandler.END


def edit_reminder_menu(update: Update, context: CallbackContext) -> int:
    query = update.callback_query
    if query.data == "reminder_remove":
        db_query("update reminder_settings set photo_id = NULL", False)
        context.bot.edit_message_text(
            text="Картинка на напоминании убрана.",
            chat_id=query.message.chat_id,
            message_id=query.message.message_id,
        )
        return ConversationHandler.END

    if query.data == "reminder_edit_text":
        context.bot.edit_message_text(
            text=(
                "Отправь новый текст напоминания обычным сообщением.\n"
                "{names} — список имён, {delta} — количество часов."
            ),
            chat_id=query.message.chat_id,
            message_id=query.message.message_id,
        )
        return SAVE_REMINDER_MESSAGE

    context.bot.edit_message_text(
        text="Отправь картинку, которую нужно поставить на напоминание.",
        chat_id=query.message.chat_id,
        message_id=query.message.message_id,
    )
    return SAVE_REMINDER


def save_reminder(update: Update, context: CallbackContext) -> int:
    photo_id = update["message"]["photo"][-1]["file_id"]
    db_query(f"update reminder_settings set photo_id = '{photo_id}'", False)
    context.bot.send_message(chat_id=update.effective_chat.id, text="Картинка на напоминании сохранена!")
    return ConversationHandler.END


def save_reminder_message(update: Update, context: CallbackContext) -> int:
    text = update.message.text.replace("'", "''")
    db_query(f"update reminder_settings set message = '{text}'", False)
    context.bot.send_message(chat_id=update.effective_chat.id, text="Текст напоминания сохранён!")
    return ConversationHandler.END

def parse_job_type(update: Update, context: CallbackContext) -> int:
    text = update.message.text.replace("'", "''")
    new_id = db_query(f"insert into jobs_types (type) values ('{text}') returning id", True)[0][0]
    db_query(f"insert into post_templates (job_type, photo_id, caption) values ({new_id}, 'None', 'Шаблон пятидневки')", False)
    context.bot.send_message(chat_id=update.effective_chat.id, text="Готово!")
    return ConversationHandler.END
