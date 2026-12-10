"""Adapt incoming Bot API updates before python-telegram-bot v13 parses them."""

from telegram.utils.request import Request


def _restore_channel_forward_fields(reply):
    origin = reply.get("forward_origin")
    if origin and origin.get("type") == "channel":
        reply.setdefault("forward_from_chat", origin["chat"])
        reply.setdefault("forward_from_message_id", origin["message_id"])


class TelegramRequest(Request):
    def post(self, url, *args, **kwargs):
        result = super().post(url, *args, **kwargs)
        if url.endswith("/getUpdates"):
            for update in result:
                # The discussion post is nested under the sticker's reply_to_message.
                message = update.get("message", {})
                reply = message.get("reply_to_message")
                if message.get("sticker") and reply:
                    _restore_channel_forward_fields(reply)
        return result
