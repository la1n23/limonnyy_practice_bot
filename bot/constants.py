#Used in PostUpdater.get_posted_message
EM_TRUE = "✅"
EM_FALSE = "⚫️"
EM_FAIL = "❌"
EM_WEEKEND = "🔥"
USERS = "<b>Участники</b>"

# UTC time of posting
POST_WEEKDAY = 6
POST_HOUR = 21
POST_MINUTE = 1
JOB_DAYS_DURATION = 7


# Remind 3 hours before the end of the day from Mon to Fri.
REMINDER_DELTA = 3
REMINDER_DAYS = [0, 1, 2, 3, 4]

# Reminder message template. {names} is the list of users, {delta} is hours before midnight.
DEFAULT_REMINDER_MESSAGE = "{names}\n\n⏳ День закончится через {delta} часа. Не забудьте отметить время практики стикером!"

# Drown users after this place.
DROWN_AFTER = 100

# Truncate user names after this number of symbols.
TRUNCATE_LENGTH = 15

# Seconds before the bot deletes its reply to a sticker check-in.
CHECKIN_REPLY_DELETE = 60

# Invite to leave a practice comment after a sticker check-in.
# The meme part is struck out for users who turned memes off with /lemon_off.
COMMENT_INVITE = "Расскажи о прошедшей медитации ответом на свой стикер {meme}."
COMMENT_INVITE_MEME = "и я подарю тебе мем"
