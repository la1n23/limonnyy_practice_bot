"""Sync Telegram member tags from practice levels in PostgreSQL.

From the project root:
    docker compose exec -T -e PYTHONPATH=/app/bot bot python - --apply < scripts/backfill_level_tags.py

Omit --apply to preview changes. Custom tags are left alone.
"""
import argparse
from collections import Counter
import os
import re
import time


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--apply", action="store_true")
    parser.add_argument("--chat-id", type=int, action="append")
    args = parser.parse_args()

    from telegram import Bot
    from telegram.error import RetryAfter
    from access import get_max_levels
    from level_tags import level_tag, set_level_tag, tag_chat_ids

    bot = Bot(os.environ["TELEGRAM_TOKEN"])
    levels = get_max_levels()
    chats = sorted(set(args.chat_id) if args.chat_id else tag_chat_ids())
    print(f"users_with_levels={len(levels)} chats={len(chats)} apply={args.apply}", flush=True)
    failed = False
    for chat_id in chats:
        counts = Counter()
        for user_id, level in levels.items():
            try:
                for attempt in range(2):
                    try:
                        member = bot.request.post(
                            f"{bot.base_url}/getChatMember",
                            data={"chat_id": chat_id, "user_id": user_id},
                            timeout=5,
                        )
                        break
                    except RetryAfter as error:
                        if attempt:
                            raise
                        time.sleep(error.retry_after + 1)
            except Exception as error:
                counts[f"lookup_{type(error).__name__}"] += 1
                failed = True
                continue
            if member["status"] != "member" and not (
                member["status"] == "restricted" and member.get("is_member")
            ):
                counts["ineligible"] += 1
                continue
            tag = member.get("tag") or ""
            if tag == level_tag(level):
                counts["current"] += 1
            elif tag and not re.fullmatch(r"(?:медитирует )?\[[0-9]+\]", tag):
                counts["custom"] += 1
            elif not args.apply:
                counts["pending"] += 1
            else:
                time.sleep(0.1)
                if set_level_tag(bot, chat_id, user_id, level):
                    counts["updated"] += 1
                else:
                    counts["update_failed"] += 1
                    failed = True
        print(f"{chat_id}: {dict(counts)}", flush=True)
    return int(failed)


if __name__ == "__main__":
    raise SystemExit(main())
