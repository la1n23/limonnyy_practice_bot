"""Run with PYTHONPATH=bot. Simulates Telegram and the existing settings store."""
from unittest.mock import Mock, patch

import level_admins as roles

uid = 42
member = dict(status="member", user=dict(is_bot=False))
bot = Mock()
settings = {}


def post(url, data, timeout):
    assert data["chat_id"] == roles.DZENSU
    if url.endswith("/getChatMember"):
        return member.copy()
    if url.endswith("/promoteChatMember"):
        assert data["can_manage_chat"]
        assert not any(v for k, v in data.items() if k.startswith("can_") and k != "can_manage_chat")
        member.update(status="administrator", can_be_edited=True, can_manage_chat=True)
    else:
        assert url.endswith("/setChatAdministratorCustomTitle")
        member.update(custom_title=data["custom_title"])
    return True


bot.request.post.side_effect = post
with patch.object(roles, "get_setting", settings.get), patch.object(roles, "set_setting", settings.__setitem__):
    assert roles.sync_level(bot, uid, 0) == "ineligible"
    with patch.object(roles, "set_level_tag") as fallback:
        assert roles.sync_level(bot, uid, 1, "full") == "fallback"
        fallback.assert_called_once()
    assert roles.sync_level(bot, uid, 1) == "promoted"
    assert member["custom_title"] == "[1]"
    member.update(custom_title="(1) (2)")
    assert roles.sync_level(bot, uid, 2) == "updated"
    assert member["custom_title"] == "[2]"
    assert roles.sync_level(bot, uid, 2) == "current"
    member.update(can_manage_topics=True)
    assert roles.sync_level(bot, uid, 3) == "protected"
    member.update(can_manage_topics=False)
    settings.clear()
    assert roles.sync_level(bot, uid, 3) == "protected"
    member.update(status="creator")
    assert roles.sync_level(bot, uid, 3) == "protected"
    assert member["custom_title"] == "[2]"
print("Level admin checks passed")
