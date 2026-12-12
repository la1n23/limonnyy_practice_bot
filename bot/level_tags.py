"""Telegram member tags mirror the user's highest practice level."""
import logging
import re

from access import second_floor_chat_id
from database import db_query

logger = logging.getLogger(__name__)


def tag_chat_ids():
    rows = db_query("""
        select id from chats where is_enabled and jobs_type != 0
        union
        select child from chats_connection
        join chats on chats.id = chats_connection.parent
        where chats.is_enabled and chats.jobs_type != 0
    """)
    chat_ids = {chat_id for (chat_id,) in rows}
    floor_id = second_floor_chat_id()
    if floor_id is not None:
        chat_ids.add(floor_id)
    return chat_ids


def level_tag(level):
    return f"медитирует [{level}]"


def set_level_tag(bot, chat_id, user_id, level):
    # PTB 13.15 has no wrapper for this newer Bot API method.
    try:
        updated = bool(bot.request.post(
            f"{bot.base_url}/setChatMemberTag",
            data={"chat_id": chat_id, "user_id": user_id, "tag": level_tag(level)},
            timeout=5,
        ))
        if not updated:
            logger.warning("Level tag not updated for user %s in chat %s", user_id, chat_id)
        return updated
    except Exception as error:
        # Non-members, administrators, and chats without the required right
        # must not prevent check-ins or updates in other chats.
        logger.warning("Level tag not updated for user %s in chat %s (%s)",
                       user_id, chat_id, type(error).__name__)
        return False


def is_level_tag(text):
    """Recognize legacy numeric badges, including duplicates like (1) (2)."""
    return bool(re.fullmatch(r"(?:медитирует\s*)?(?:(?:\[\d+\]|\(\d+\))\s*)+", text))
