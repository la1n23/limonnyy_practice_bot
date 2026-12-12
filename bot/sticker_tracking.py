from html import escape
from datetime import datetime
from bot_functions import bot_message_to_chat
from database import db_query
from post_updater import PostUpdater
from access import check_level_reward, user_max_level
from level_admins import DZENSU, sync_level
from level_tags import set_level_tag, tag_chat_ids
from telegram import ParseMode

import logging
logger = logging.getLogger(__name__)

def stickers(update, context):
    logger.info(f"Sticker update")
    upd = PostUpdater(update)
    # Writing update to table if job_id and sticker_id is correct
    if upd.job_id and upd.sticker_id:
        if update.effective_user["username"] == "Channel_Bot":
            bot_message_to_chat(
                context,
                update["message"]["chat"]["id"],
                "Стикер от паблика НЕ засчитан. Пожалуйста, используй личный аккаунт.",
                0,
                update.message.message_id,
                ParseMode.HTML
            )
            return

        if upd.sticker_id in [56, 57, 58, 59, 60]:
            bot_message_to_chat(
                context,
                update["message"]["chat"]["id"],
                "Пятидневка больше не принимает в себя эти жуткие огромные пальцы. Слишком уж это, простите, грязное зрелище. Возможно, когда-нибудь дизайнер откопает исходники и сделает пальцы поменьше, но а пока воспользуйтесь уже <a href = 'https://t.me/addstickers/spfa4702229b7bf890be31e5f5e42a502b_by_stckrRobot'>уменьшенными стикерами</a>.",
                0,
                update.message.message_id,
                ParseMode.HTML
            )
            return

        logger.info(f"user_id {upd.user_id} job_id {upd.job_id} sticker_id {upd.sticker_id} update_users")
        # Creating new users if they do not exist or updating old users
        update_users(upd)
        # A normal five-day challenge can only be completed on day five.
        track_level = bool(upd.job_type) and int(upd.cur_day) == 4
        previous_level = user_max_level(upd.user_id) if track_level else 0
        # Inserting new job_update
        db_query(
            f"insert into jobs_updates (user_id, job_id, sticker_id, message_id, chat_id) values ({upd.user_id}, {upd.job_id}, {upd.sticker_id}, {upd.message_id_user_reply}, {upd.chat_id_user_reply})",
            False,
        )

        upd.rebuild_message(context)
        check_level_reward(context, upd)
        if track_level:
            level = user_max_level(upd.user_id)
            if level > previous_level:
                sync_level(context.bot, upd.user_id, level)
                for chat_id in (tag_chat_ids() | {upd.chat_id_user_reply}) - {DZENSU}:
                    set_level_tag(context.bot, chat_id, upd.user_id, level)


def update_users(data):
    user_firstname = escape(data.user_firstname)
    db_query(
        f"""insert into users (id, username, first_name) 
                values ({data.user_id}, '{data.username}', '{user_firstname}')
                on conflict (id) do update 
                set username = excluded.username, 
                    first_name = excluded.first_name;""",
        False,
    )
