"""Run via docker compose exec -T -e PYTHONPATH=/app/bot bot python - [--apply]."""
import argparse
from collections import Counter
import os
import time

from telegram import Bot
from access import get_max_levels
from level_admins import DZENSU, api, sync_level

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--apply", action="store_true")
args = parser.parse_args()
bot = Bot(os.environ["TELEGRAM_TOKEN"])
rights = api(bot, "getChatMember", bot.id)
admins = bot.request.post(f"{bot.base_url}/getChatAdministrators",
                          data=dict(chat_id=DZENSU, return_bots=True), timeout=10)
free = max(0, 50 - len(admins))
levels = get_max_levels()
print("admins", len(admins), "free", free, "promote", rights.get("can_promote_members"),
      "restrict", rights.get("can_restrict_members"), "levels", len(levels), flush=True)
counts = Counter()
for uid, level in sorted(levels.items()):
    member = api(bot, "getChatMember", uid)
    counts[member["status"]] += 1
    if args.apply:
        blocked = None
        if not rights.get("can_promote_members"):
            blocked = "missing promotion right"
        elif not free:
            blocked = "admin limit"
        result = sync_level(bot, uid, level, blocked)
        counts[result] += 1
        if result == "promoted":
            free -= 1
        time.sleep(0.4)
print(dict(counts))
raise SystemExit(int(bool(counts["failed"])))
