import logging
import os
import random

from telegram import Update
from telegram.ext import CallbackContext

from database import db_query

logger = logging.getLogger(__name__)

IMAGES_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "images")


def record_prompt(chat_id, message_id, user_id, job_id, day, sticker_id, sticker_message_id):
    db_query(
        f"insert into comment_prompts (chat_id, message_id, user_id, job_id, day, sticker_id, sticker_message_id) "
        f"values ({chat_id}, {message_id}, {user_id}, {job_id}, {day}, {sticker_id}, {sticker_message_id})",
        False,
    )


def post_random_meme(context, chat_id, reply_to_message_id):
    try:
        files = [
            f for f in os.listdir(IMAGES_DIR)
            if f.lower().endswith((".jpg", ".jpeg", ".png", ".gif"))
        ]
    except OSError:
        logger.info("Images directory not found")
        return
    if not files:
        return
    path = os.path.join(IMAGES_DIR, random.choice(files))
    with open(path, "rb") as photo:
        context.bot.send_photo(
            chat_id=chat_id,
            photo=photo,
            caption="Вот тебе мем в награду за отчет!",
            reply_to_message_id=reply_to_message_id,
        )


def handle_comment(update: Update, context: CallbackContext) -> None:
    message = update.effective_message
    reply = message.reply_to_message
    if reply is None:
        return

    text = message.text
    if not text:
        return

    chat_id = message.chat_id
    # The user must reply to their own check-in sticker (not to the bot's prompt).
    rows = db_query(
        f"select message_id, user_id, job_id, day, sticker_id, sticker_message_id from comment_prompts "
        f"where chat_id = {chat_id} and sticker_message_id = {reply.message_id}"
    )
    if not rows:
        return

    prompt_message_id, user_id, job_id, day, sticker_id, sticker_message_id = rows[0]
    if update.effective_user.id != user_id:
        return

    day = int(day)
    text_escaped = text.replace("'", "''")
    db_query(
        f"insert into jobs_comments (user_id, job_id, day, sticker_id, chat_id, sticker_message_id, text) "
        f"values ({user_id}, {job_id}, {day}, {sticker_id}, {chat_id}, {sticker_message_id}, '{text_escaped}') "
        f"on conflict (chat_id, sticker_message_id) do nothing",
        False,
    )
    db_query(
        f"delete from comment_prompts where chat_id = {chat_id} and message_id = {prompt_message_id}",
        False,
    )

    try:
        context.bot.delete_message(chat_id=chat_id, message_id=prompt_message_id)
    except Exception as e:
        logger.info(f"Failed to delete prompt message: {e}")

    post_random_meme(context, chat_id, message.message_id)
    logger.info(f"Comment saved for user {user_id} job {job_id} day {day}")
