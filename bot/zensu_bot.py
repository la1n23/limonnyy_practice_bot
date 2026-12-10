import logging
import os
import sys

from telegram import Update
from telegram.ext import (CallbackQueryHandler, ChatJoinRequestHandler, ChatMemberHandler,
                          CommandHandler, ConversationHandler, ExtBot, Filters,
                          MessageHandler, Updater, InlineQueryHandler)

from access import access, handle_join_request
from practice_timer import process_timers
from timer_web import start_timer_web, timer_command, timer_enabled
from chats_tracking import track_chats
from commands import stat, stats, help, mention_help, lemon_off, lemon_on, BotMentionFilter
from comments import handle_comment
from database import clean_data
from direct_messages import (EDIT_TEMPLATE, PARSE_START, SAVE_TEMPLATE,
                             PARSE_JOB_TYPE,
                             EDIT_RESPONSE_TYPE, PARSE_RESPONSE_TYPE, WRITE_RESPONSES,
                             ADD_STICKERS, EDIT_REMINDER, SAVE_REMINDER, SAVE_REMINDER_MESSAGE,
                             CHATS_PICK_TYPE, CHATS_TOGGLE, CHATS_LEAVE, CHATS_FLOOR,
                             chats_pick_type, chats_toggle, chats_leave, chats_floor,
                             cancel, edit_template, parse_start, add_stickers,
                             SET_MUTE_HOURS, save_mute_hours,
                             start, save_template, parse_job_type,
                             edit_response_type, parse_response_type, write_response,
                             edit_reminder_menu, save_reminder, save_reminder_message)
from mute import mute
from inline import inline_stat
from plus_tracking import plus
from post_scheduler import create_post_sc
from responses import Responses
from refresh_posts import refresh_posts, refresh_posts_job
from sticker_tracking import stickers
from telegram_compat import TelegramRequest
from telegraph_posting import TelegraphPost
from reminder import reminder
from greeting import greet_chat_members
from unpin_channel_messages import unpin_channel_messages


TELEGRAM_TOKEN = os.environ.get("TELEGRAM_TOKEN")


# Enable logging
logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s", level=logging.INFO
)

logger = logging.getLogger(__name__)


def main() -> None:
    """Run the bot."""

    bot = ExtBot(TELEGRAM_TOKEN, request=TelegramRequest(con_pool_size=8))
    updater = Updater(bot=bot)

    # Get the dispatcher to register handlers
    dispatcher = updater.dispatcher

    # Add conversation handler with the states GENDER, PHOTO, LOCATION and BIO
    conv_handler = ConversationHandler(
        allow_reentry=True,
        entry_points=[CommandHandler("start", start)],
        states={
            PARSE_START: [
                CallbackQueryHandler(parse_start, pattern="mute_hours|timer|access|floor|chats_menu|add_stickers|add_job_type|edit_template|responses|rebuild|end|edit_reminder")
            ],
            SET_MUTE_HOURS: [MessageHandler(Filters.text & ~Filters.command, save_mute_hours)],
            ADD_STICKERS: [MessageHandler(Filters.all, add_stickers)],
            EDIT_TEMPLATE: [CallbackQueryHandler(edit_template, pattern=r"\d*")],
            SAVE_TEMPLATE: [MessageHandler(Filters.all, save_template)],
            EDIT_RESPONSE_TYPE: [CallbackQueryHandler(edit_response_type, pattern=r"\d*")],
            PARSE_RESPONSE_TYPE: [CallbackQueryHandler(parse_response_type, pattern=r"\d*")],
            WRITE_RESPONSES: [MessageHandler(Filters.text, write_response)],
            PARSE_JOB_TYPE: [MessageHandler(Filters.text, parse_job_type)],
            EDIT_REMINDER: [CallbackQueryHandler(edit_reminder_menu, pattern="reminder_set|reminder_remove|reminder_edit_text")],
            SAVE_REMINDER: [MessageHandler(Filters.photo, save_reminder)],
            SAVE_REMINDER_MESSAGE: [MessageHandler(Filters.text, save_reminder_message)],
            CHATS_PICK_TYPE: [CallbackQueryHandler(chats_pick_type, pattern=r"^(t:-?\d+|leave|done)$")],
            CHATS_TOGGLE: [CallbackQueryHandler(chats_toggle, pattern=r"^(c:-?\d+|back|done)$")],
            CHATS_LEAVE: [CallbackQueryHandler(chats_leave, pattern=r"^(l:-?\d+|back|done)$")],
            CHATS_FLOOR: [CallbackQueryHandler(chats_floor, pattern=r"^(f:-?\d+|back|done)$")],
        },
        fallbacks=[CommandHandler("cancel", cancel)],
    )

    dispatcher.add_handler(CommandHandler("access", access))
    dispatcher.add_handler(CommandHandler("timer", timer_command))

    dispatcher.add_handler(CommandHandler("mute", mute))

    # Creates direct_messages handler
    dispatcher.add_handler(conv_handler)
    dispatcher.add_handler(
        ChatMemberHandler(track_chats, ChatMemberHandler.MY_CHAT_MEMBER)
    )

    # Creates sticker_tracking handler
    stickers_handler = MessageHandler(Filters.sticker, stickers)
    dispatcher.add_handler(stickers_handler)

    # Creates plus_tracking handler
    # plus_handler = MessageHandler(Filters.reply & Filters.regex(r"^\+$"), plus)
    # dispatcher.add_handler(plus_handler)

    # Creates commands handler
    stat_handler = CommandHandler("stat", stat)
    dispatcher.add_handler(stat_handler)

    stats_handler = CommandHandler("stats", stats)
    dispatcher.add_handler(stats_handler)

    dispatcher.add_handler(ChatJoinRequestHandler(handle_join_request))

    help_handler = CommandHandler("help", help)
    dispatcher.add_handler(help_handler)

    # Per-user meme setting for practice reports
    dispatcher.add_handler(CommandHandler("lemon_off", lemon_off))
    dispatcher.add_handler(CommandHandler("lemon_on", lemon_on))

    # Reply with the help message when the bot is mentioned via @username
    me = updater.bot.get_me()
    mention_handler = MessageHandler(BotMentionFilter(me.username, me.id), mention_help)
    dispatcher.add_handler(mention_handler)

    # Save a practice comment when a user replies to their own check-in sticker
    comment_handler = MessageHandler(Filters.text & Filters.reply, handle_comment)
    dispatcher.add_handler(comment_handler)

    # Handle members joining chats.
    dispatcher.add_handler(ChatMemberHandler(greet_chat_members, ChatMemberHandler.CHAT_MEMBER))

    #inline_stat_handler = InlineQueryHandler(inline_stat)
    #dispatcher.add_handler(inline_stat_handler)

    dispatcher.add_handler(
        MessageHandler(
            Filters.all,
            unpin_channel_messages
        )
    )

    # Collect bot responses
    Responses.collect()

    # Login to telegra.ph
    TelegraphPost.login()

    # Start the Bot
    updater.start_polling(allowed_updates=Update.ALL_TYPES)

    jobs = updater.job_queue
    if timer_enabled():
        start_timer_web()
        jobs.run_repeating(process_timers, interval=3, first=1, name="practice_timers")

    # Schedule a post every 5 days.
    create_post_sc(jobs)

    # Clean plus_data every 2 days
    clean_data(jobs)

    # Update posts every day except scheduled day of posting
    refresh_posts_job(jobs)

    # Rebuild all active leaderboards once at startup (e.g. after merging chats into one challenge).
    jobs.run_once(refresh_posts, 10)

    # Remind before the end of the day to post a sticker.
    reminder(jobs)

    # Run the bot until you press Ctrl-C or the process receives SIGINT,
    # SIGTERM or SIGABRT. This should be used most of the time, since
    # start_polling() is non-blocking and will stop the bot gracefully.
    updater.idle()


if __name__ == "__main__":
    main()
