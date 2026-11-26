"""Serve the Telegram Mini App and its authenticated timer API."""
import hashlib
import hmac
import json
import logging
import os
import ssl
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread
from urllib.parse import parse_qsl
from uuid import UUID

from telegram import InlineKeyboardButton, InlineKeyboardMarkup, WebAppInfo

from practice_timer import TimerUnavailable, cancel_timer, start_timer, timer_db, timer_state

logger = logging.getLogger(__name__)
MAX_TIMER_MINUTES = 4 * 60
ASSETS = Path(__file__).resolve().parent.parent / "miniapp"
FILES = {
    "/": ("index.html", "text/html; charset=utf-8"),
    "/app.css": ("app.css", "text/css; charset=utf-8"),
    "/app.js": ("app.js", "text/javascript; charset=utf-8"),
    "/bell.mp3": ("bell.mp3", "audio/mpeg"),
}


def verified_user(init_data, token):
    if not isinstance(init_data, str):
        raise ValueError("Invalid Telegram data")
    fields = dict(parse_qsl(init_data, keep_blank_values=True, max_num_fields=32))
    supplied_hash = fields.pop("hash", "")
    check = "\n".join(f"{key}={fields[key]}" for key in sorted(fields))
    key = hmac.digest(b"WebAppData", token.encode(), "sha256")
    expected = hmac.new(key, check.encode(), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(expected, supplied_hash):
        raise ValueError("Invalid Telegram signature")
    age = time.time() - int(fields["auth_date"])
    if not -60 <= age <= 86400:
        raise ValueError("Expired Telegram data")
    return json.loads(fields["user"])


class TimerHandler(BaseHTTPRequestHandler):
    timeout = 10

    def write_response(self, status, content, content_type):
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(content)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(content)

    def json_response(self, status, payload):
        self.write_response(status, json.dumps(payload, ensure_ascii=False).encode(), "application/json")

    def do_GET(self):
        entry = FILES.get(self.path.partition("?")[0])
        if entry is None:
            return self.send_error(404)
        name, content_type = entry
        self.write_response(200, (ASSETS / name).read_bytes(), content_type)

    def do_POST(self):
        routes = {"/api/timer", "/api/start", "/api/cancel"}
        if self.path not in routes:
            return self.send_error(404)
        try:
            length = int(self.headers.get("Content-Length", 0))
            if not 0 < length <= 16384:
                raise ValueError("Invalid request size")
            data = json.loads(self.rfile.read(length))
            user = verified_user(data["initData"], os.environ["TELEGRAM_TOKEN"])
            user_id = int(user["id"])
        except (ValueError, TypeError, KeyError):
            return self.json_response(401, {"error": "Открой таймер заново через Telegram."})

        try:
            with timer_db() as cursor:
                if self.path == "/api/start":
                    minutes = data.get("minutes")
                    if type(minutes) is not int or not 1 <= minutes <= MAX_TIMER_MINUTES:
                        return self.json_response(400, {"error": "Выбери длительность от 1 минуты до 4 часов."})
                    state = start_timer(cursor, user, minutes)
                elif self.path == "/api/cancel":
                    try:
                        timer_id = str(UUID(data["id"]))
                    except (ValueError, TypeError, KeyError, AttributeError):
                        return self.json_response(400, {"error": "Не удалось найти таймер."})
                    state = cancel_timer(cursor, user_id, timer_id)
                else:
                    state = timer_state(cursor, user_id)
            return self.json_response(200, {"timer": state, "now": int(time.time() * 1000)})
        except TimerUnavailable as error:
            return self.json_response(409, {"error": str(error)})
        except Exception:
            logger.exception("Timer API failed")
            return self.json_response(503, {"error": "Таймер временно недоступен. Попробуй ещё раз."})

    def log_message(self, *_):
        pass


class TimerServer(ThreadingHTTPServer):
    def __init__(self, address):
        self.tls_cert = os.environ.get("TIMER_TLS_CERT")
        self.tls_key = os.environ.get("TIMER_TLS_KEY")
        self.tls_context = None
        self.tls_version = None
        self.reload_tls()
        super().__init__(address, TimerHandler)

    def reload_tls(self):
        if not self.tls_cert:
            return
        try:
            version = (os.stat(self.tls_cert).st_mtime_ns, os.stat(self.tls_key).st_mtime_ns)
            if version != self.tls_version:
                context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
                context.minimum_version = ssl.TLSVersion.TLSv1_2
                context.load_cert_chain(self.tls_cert, self.tls_key)
                self.tls_context = context
                self.tls_version = version
        except (OSError, TypeError):
            if self.tls_context is None:
                raise
            logger.warning("Could not reload timer TLS certificate", exc_info=True)

    def get_request(self):
        self.reload_tls()
        connection, address = super().get_request()
        if self.tls_context:
            connection = self.tls_context.wrap_socket(connection, server_side=True, do_handshake_on_connect=False)
        return connection, address


def start_timer_web():
    server = TimerServer(("0.0.0.0", 8080))
    Thread(target=server.serve_forever, name="timer-web", daemon=True).start()


def timer_enabled():
    return os.environ.get("TIMER_ENABLED", "true").lower() == "true"


def timer_url():
    return os.environ.get("TIMER_WEBAPP_URL") if timer_enabled() else None


def timer_command(update, context):
    message = update.effective_message
    url = timer_url()
    if not url:
        message.reply_text("Таймер пока недоступен.")
    elif update.effective_chat.type == "private":
        keyboard = InlineKeyboardMarkup([[InlineKeyboardButton("Открыть таймер", web_app=WebAppInfo(url))]])
        message.reply_text("Таймер медитации", reply_markup=keyboard)
    else:
        message.reply_text(f"Открой таймер в личке с ботом: https://t.me/{context.bot.username}?start=timer",
                           disable_web_page_preview=True)
