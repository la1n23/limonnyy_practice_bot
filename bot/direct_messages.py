"""Sample finite-state machine"""
from html import escape
import logging

from telegram import InlineKeyboardButton, InlineKeyboardMarkup, ParseMode, Update
from telegram.ext import CallbackContext, ConversationHandler
from telegram.error import BadRequest

from constants import DEFAULT_REMINDER_MESSAGE
from database import db_query, set_setting
from access import SECOND_FLOOR_KEY, access_text, second_floor_chat_id
from mute import MAX_MUTE_HOURS, MUTE_HOURS_KEY, mute_hours
from job_chats import attach_chat, detach_chat, get_chat_type
from refresh_posts import refresh_posts
from responses import Responses
from timer_web import timer_command, timer_url

#These constants provided to zensu_bot conv_handler
(
    PARSE_START,
    EDIT_TEMPLATE,
    SAVE_TEMPLATE,
    EDIT_RESPONSE_TYPE,
    PARSE_RESPONSE_TYPE,
    WRITE_RESPONSES,
    PARSE_JOB_TYPE,
    ADD_STICKERS,
    EDIT_REMINDER,
    SAVE_REMINDER,
    SAVE_REMINDER_MESSAGE,
    CHATS_PICK_TYPE,
    CHATS_TOGGLE,
    CHATS_LEAVE,
    CHATS_FLOOR,
    SET_MUTE_HOURS,
) = range(16)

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

    if context.args and context.args[0] == "timer":
        timer_command(update, context)
        return ConversationHandler.END

    # Deep link t.me/<bot>?start=access from the level 1 congratulation.
    if context.args and context.args[0] == "access":
        text = access_text(context, update.effective_user.id, update.effective_chat.type == "private")
        update.message.reply_text(text, disable_web_page_preview=True)
        return ConversationHandler.END

    update.message.reply_text("Что сделать?", reply_markup=start_menu(update.effective_user.id))
    return PARSE_START


def is_admin(user_id: int) -> bool:
    return bool(db_query(f"select 1 from users where id = {int(user_id)} and is_admin = true"))


def start_menu(user_id: int):
    if is_admin(user_id):
        reply_keyboard = [
            [InlineKeyboardButton("Доступ на второй этаж (/access)", callback_data="access")],
            [InlineKeyboardButton("Настроить время мута", callback_data="mute_hours")],
            [InlineKeyboardButton("Настроить второй этаж", callback_data="floor")],
            [InlineKeyboardButton("Пятидневки и чаты", callback_data="chats_menu")],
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
            [InlineKeyboardButton("Доступ на второй этаж (/access)", callback_data="access")],
        ]

        return InlineKeyboardMarkup(reply_keyboard)

    timer_label = "Таймер медитации · Mini App" if timer_url() else "Таймер медитации · временно отключён"
    reply_keyboard.insert(0, [InlineKeyboardButton(timer_label, callback_data="timer")])
    return InlineKeyboardMarkup(reply_keyboard)


def parse_start(update: Update, context: CallbackContext) -> int:
    logger.info(f"@{update.effective_user.username}, {update.effective_user.first_name} parse_start")
    query = update.callback_query
    if query.data != "access" and not is_admin(update.effective_user.id):
        query.answer("Настройка доступна только администраторам.", show_alert=True)
        return ConversationHandler.END
    if query.data == "mute_hours":
        query.answer()
        query.edit_message_text(
            f"Текущее время мута — {mute_hours()} ч. Введи целое число от 1 до {MAX_MUTE_HOURS}."
        )
        return SET_MUTE_HOURS
    if query.data == "timer":
        query.answer()
        timer_command(update, context)
        return PARSE_START
    if query.data == "access":
        query.answer()
        text = access_text(context, update.effective_user.id, update.effective_chat.type == "private")
        query.edit_message_text(text, disable_web_page_preview=True)
        return ConversationHandler.END
    if query.data == "floor":
        if not is_admin(update.effective_user.id):
            query.answer("Настройка доступна только администраторам.", show_alert=True)
            return ConversationHandler.END
        query.answer()
        text, markup = floor_menu()
        query.edit_message_text(text, reply_markup=markup, parse_mode=ParseMode.HTML)
        return CHATS_FLOOR
    if query.data == "chats_menu":
        query.answer()
        text, markup = types_menu()
        query.edit_message_text(text, reply_markup=markup, parse_mode=ParseMode.HTML)
        return CHATS_PICK_TYPE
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


def _chats_count(n: int) -> str:
    if n % 10 == 1 and n % 100 != 11:
        word = "чат"
    elif n % 10 in (2, 3, 4) and n % 100 not in (12, 13, 14):
        word = "чата"
    else:
        word = "чатов"
    return f"{n} {word}"


def types_menu():
    rows = db_query(
        """select jobs_types.id, jobs_types.type, count(distinct chats.id)
            from jobs_types left join chats on chats.jobs_type = jobs_types.id
            where jobs_types.id != 0
            group by jobs_types.id, jobs_types.type
            order by jobs_types.id"""
    )
    keyboard = [
        [InlineKeyboardButton(f"{name} — {_chats_count(n)}", callback_data=f"t:{type_id}")]
        for type_id, name, n in rows
    ]
    keyboard.append([InlineKeyboardButton("🚪 Удалить чат и выйти из него", callback_data="leave")])
    keyboard.append([InlineKeyboardButton("Готово", callback_data="done")])
    text = (
        "<b>Пятидневки и чаты</b>\n\n"
        "Одна пятидневка может идти в нескольких чатах сразу: стикер можно кинуть в любом из них, "
        "таблица общая, закреп обновляется везде.\n\nВыбери пятидневку:"
    )
    return text, InlineKeyboardMarkup(keyboard)


def chats_menu(job_type: int):
    type_name = db_query(f"select type from jobs_types where id = {int(job_type)}")[0][0]
    rows = db_query(
        """select distinct on (chats.id) chats.id, chats.title, chats.jobs_type, jobs_types.type
            from chats left join jobs_types on jobs_types.id = chats.jobs_type
            order by chats.id"""
    )
    rows.sort(key=lambda r: (r[2] != job_type, (r[1] or "").lower()))

    keyboard = []
    for chat_id, title, chat_type, chat_type_name in rows:
        title = title or str(chat_id)
        if chat_type == job_type:
            label = f"✅ {title}"
        elif chat_type is None:
            label = f"➕ {title}"
        else:
            label = f"🔁 {title} (сейчас: {chat_type_name})"
        keyboard.append([InlineKeyboardButton(label, callback_data=f"c:{chat_id}")])
    keyboard.append([
        InlineKeyboardButton("⬅️ Назад", callback_data="back"),
        InlineKeyboardButton("Готово", callback_data="done"),
    ])

    text = (
        f"<b>Пятидневка «{escape(type_name)}»</b>\n\n"
        "✅ — идёт в чате (нажми, чтобы убрать)\n"
        "➕ — добавить в чат\n"
        "🔁 — перенести чат из другой пятидневки\n\n"
        "При добавлении в чат сразу закрепляется пост с текущей таблицей."
    )
    if not rows:
        text += "\n\nНет чатов. Добавь бота в чат и сделай его админом."
    return text, InlineKeyboardMarkup(keyboard)


def _finish(query) -> int:
    query.answer()
    query.edit_message_text("Готово!")
    return ConversationHandler.END


def chats_pick_type(update: Update, context: CallbackContext) -> int:
    query = update.callback_query
    if query.data == "done":
        return _finish(query)
    if query.data == "leave":
        query.answer()
        text, markup = leave_menu()
        query.edit_message_text(text, reply_markup=markup, parse_mode=ParseMode.HTML)
        return CHATS_LEAVE

    job_type = int(query.data[2:])
    context.user_data["chats_job_type"] = job_type
    logger.info(f"@{update.effective_user.username} opened chats of job_type {job_type}")

    query.answer()
    text, markup = chats_menu(job_type)
    query.edit_message_text(text, reply_markup=markup, parse_mode=ParseMode.HTML)
    return CHATS_TOGGLE


def chats_toggle(update: Update, context: CallbackContext) -> int:
    query = update.callback_query
    if query.data == "done":
        return _finish(query)
    if query.data == "back":
        query.answer()
        text, markup = types_menu()
        query.edit_message_text(text, reply_markup=markup, parse_mode=ParseMode.HTML)
        return CHATS_PICK_TYPE

    job_type = int(context.user_data["chats_job_type"])
    chat_id = int(query.data[2:])

    if get_chat_type(chat_id) == job_type:
        detach_chat(context, chat_id)
        status = "Чат убран из пятидневки"
    else:
        status = attach_chat(context, chat_id, job_type)
    logger.info(f"@{update.effective_user.username} toggled chat {chat_id} for job_type {job_type}: {status}")

    query.answer(status, show_alert=False)
    text, markup = chats_menu(job_type)
    try:
        query.edit_message_text(text, reply_markup=markup, parse_mode=ParseMode.HTML)
    except BadRequest as e:
        logger.info(f"Chats menu not redrawn: {e}")
    return CHATS_TOGGLE


def leave_menu():
    rows = db_query(
        """select distinct on (chats.id) chats.id, chats.title, jobs_types.type
            from chats left join jobs_types on jobs_types.id = chats.jobs_type
            order by chats.id"""
    )
    rows.sort(key=lambda r: (r[1] or "").lower())
    keyboard = [
        [InlineKeyboardButton(f"🚪 {title or chat_id}" + (f" ({type_name})" if type_name else ""),
                              callback_data=f"l:{chat_id}")]
        for chat_id, title, type_name in rows
    ]
    keyboard.append([
        InlineKeyboardButton("⬅️ Назад", callback_data="back"),
        InlineKeyboardButton("Готово", callback_data="done"),
    ])
    text = "<b>Удалить чат</b>\n\nБот уберёт пятидневку из выбранного чата и выйдет из него."
    if not rows:
        text += "\n\nЧатов нет."
    return text, InlineKeyboardMarkup(keyboard)


def chats_leave(update: Update, context: CallbackContext) -> int:
    query = update.callback_query
    if query.data == "done":
        return _finish(query)
    if query.data == "back":
        query.answer()
        text, markup = types_menu()
        query.edit_message_text(text, reply_markup=markup, parse_mode=ParseMode.HTML)
        return CHATS_PICK_TYPE

    chat_id = int(query.data[2:])
    detach_chat(context, chat_id)
    db_query(f"delete from chats where id = {chat_id}; delete from jobs_posts where chat_id = {chat_id};", False)
    try:
        context.bot.leave_chat(chat_id)
    except Exception as e:
        logger.info(f"Could not leave chat {chat_id}: {e}")
    logger.info(f"@{update.effective_user.username} removed chat {chat_id}")

    query.answer("Чат удалён, бот вышел")
    text, markup = leave_menu()
    try:
        query.edit_message_text(text, reply_markup=markup, parse_mode=ParseMode.HTML)
    except BadRequest as e:
        logger.info(f"Leave menu not redrawn: {e}")
    return CHATS_LEAVE


def floor_menu():
    current = second_floor_chat_id()
    rows = db_query(
        """select distinct on (chats.id) chats.id, chats.title from chats order by chats.id"""
    )
    rows.sort(key=lambda r: (r[1] or "").lower())
    keyboard = [
        [InlineKeyboardButton(("✅ " if chat_id == current else "") + (title or str(chat_id)),
                              callback_data=f"f:{chat_id}")]
        for chat_id, title in rows
    ]
    keyboard.append([InlineKeyboardButton("🚫 Без второго этажа", callback_data="f:0")])
    keyboard.append([
        InlineKeyboardButton("⬅️ Назад", callback_data="back"),
        InlineKeyboardButton("Готово", callback_data="done"),
    ])
    text = (
        "<b>Второй этаж</b>\n\n"
        "Чат, куда пускают с первого уровня. По /access бот выдаёт личную одноразовую "
        "ссылку-приглашение — для этого бот должен быть админом с правом приглашать по ссылке.\n\n"
        "Выбери чат:"
    )
    return text, InlineKeyboardMarkup(keyboard)


def chats_floor(update: Update, context: CallbackContext) -> int:
    query = update.callback_query
    user_id = update.effective_user.id
    if not is_admin(user_id):
        query.answer("Настройка доступна только администраторам.", show_alert=True)
        return ConversationHandler.END
    if query.data == "done":
        return _finish(query)
    if query.data == "back":
        query.answer()
        query.edit_message_text("Что сделать?", reply_markup=start_menu(user_id))
        return PARSE_START

    chat_id = int(query.data[2:])
    set_setting(SECOND_FLOOR_KEY, chat_id or None)
    logger.info(f"@{update.effective_user.username} set second floor to {chat_id}")

    query.answer("Второй этаж сохранён" if chat_id else "Второй этаж отключён")
    text, markup = floor_menu()
    try:
        query.edit_message_text(text, reply_markup=markup, parse_mode=ParseMode.HTML)
    except BadRequest as e:
        logger.info(f"Floor menu not redrawn: {e}")
    return CHATS_FLOOR


def save_mute_hours(update, context):
    message = update.effective_message
    if not is_admin(update.effective_user.id):
        message.reply_text("Настройка доступна только администраторам.")
        return ConversationHandler.END
    text = message.text.strip()
    if not text.isascii() or not text.isdecimal() or len(text) > 4 or not 1 <= int(text) <= MAX_MUTE_HOURS:
        message.reply_text(f"Введи целое число от 1 до {MAX_MUTE_HOURS}.")
        return SET_MUTE_HOURS
    hours = int(text)
    set_setting(MUTE_HOURS_KEY, hours)
    message.reply_text(f"Время мута — {hours} ч.", reply_markup=start_menu(update.effective_user.id))
    return PARSE_START
