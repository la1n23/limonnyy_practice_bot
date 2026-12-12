"""Manage only minimal administrator grants made by this bot in Dzensu."""
import logging

from telegram.error import TelegramError

from database import get_setting, set_setting
from level_tags import is_level_tag, level_tag, set_level_tag

logger = logging.getLogger(__name__)
DZENSU = -1002083817755


def api(bot, method, uid, **fields):
    # PTB 13 drops newer administrator rights when parsing ChatMember.
    return bot.request.post(f"{bot.base_url}/{method}", timeout=10,
                            data=dict(chat_id=DZENSU, user_id=uid, **fields))


def promote(bot, uid):
    rights = dict.fromkeys((
        "is_anonymous", "can_change_info", "can_delete_messages", "can_invite_users",
        "can_restrict_members", "can_pin_messages", "can_promote_members",
        "can_manage_video_chats", "can_manage_topics", "can_post_stories",
        "can_edit_stories", "can_delete_stories", "can_manage_tags",
        "can_send_welcome_messages",
    ), False)
    if not api(bot, "promoteChatMember", uid, can_manage_chat=True, **rights):
        raise TelegramError("Role change failed")


def grant_key(uid):
    return f"level_admin:{DZENSU}:{uid}"


def managed(member, uid):
    # can_be_edited alone also covers users promoted by subordinate admins.
    title = member.get("custom_title") or ""
    return (member["status"] == "administrator"
            and member.get("can_be_edited") and member.get("can_manage_chat")
            and not member.get("is_anonymous")
            and (not title or is_level_tag(title))
            and not any(value for key, value in member.items()
                        if key.startswith("can_") and key not in ("can_manage_chat", "can_be_edited"))
            and get_setting(grant_key(uid)) == "1")


def sync_level(bot, uid, level, blocked=None):
    if level < 1:
        return "ineligible"
    try:
        member = api(bot, "getChatMember", uid)
        if member["status"] == "member" and not member["user"]["is_bot"]:
            if member.get("tag") and not is_level_tag(member["tag"]):
                return "custom"
            try:
                if blocked:
                    raise TelegramError(blocked)
                promote(bot, uid)
            except TelegramError as exc:
                logger.warning("Promotion failed for %s (%s)", uid, blocked or type(exc).__name__)
                if member.get("tag") == level_tag(level) or set_level_tag(bot, DZENSU, uid, level):
                    return "fallback"
                return "failed"
            set_setting(grant_key(uid), "1")
        elif not managed(member, uid):
            return "protected" if member["status"] in ("administrator", "creator") else "ineligible"
        title = f"[{level}]"
        if member.get("custom_title") == title:
            return "current"
        if not api(bot, "setChatAdministratorCustomTitle", uid, custom_title=title):
            raise TelegramError("Title update failed")
        return "promoted" if member["status"] == "member" else "updated"
    except TelegramError as exc:
        logger.warning("Level sync failed for %s (%s)", uid, type(exc).__name__)
        return "failed"
