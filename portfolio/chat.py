"""Short-lived portfolio chats. Only the first message opens a Telegram thread."""

import json
from dataclasses import dataclass, field
from threading import RLock, Timer
from time import time
from uuid import uuid4

import requests
from django.conf import settings
from django.core import signing
from django.http import JsonResponse
from django.shortcuts import render
from django.urls import reverse
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET, require_POST, require_http_methods

IDLE_HOURS = 2
IDLE_SECONDS = IDLE_HOURS * 3600
COOKIE = "portfolio_chat"
COOKIE_PATH = "/api/chat/"


@dataclass
class Conversation:
    id: str = field(default_factory=lambda: uuid4().hex)
    messages: list = field(default_factory=list)
    expires: float = 0

    def append(self, sender, text, request_id):
        if request_id and any(
            m["request_id"] == request_id and m["sender"] == sender
            for m in self.messages
        ):
            return
        now = time()
        self.messages.append(
            {
                "id": len(self.messages) + 1,
                "sender": sender,
                "text": text,
                "at": now,
                "request_id": request_id,
            }
        )
        self.expires = now + IDLE_SECONDS


# No database, transcript files or persistent browser history. Protect simultaneous
# sends from the two participants and expire idle rooms even without another visit.
_rooms = {}
_lock = RLock()
_timer = None


def _sweep():
    global _timer
    with _lock:
        _timer = None
        now = time()
        for key in list(_rooms):
            if _rooms[key].expires <= now:
                del _rooms[key]
        _schedule_cleanup()


def _schedule_cleanup():
    global _timer
    if _timer is None and _rooms:
        delay = min(room.expires for room in _rooms.values()) - time()
        _timer = Timer(max(delay, 0), _sweep)
        _timer.daemon = True
        _timer.start()


def _signer(role):
    return signing.Signer(salt="portfolio.chat." + role, sep=".")


def _lookup(request, token=None):
    """Use distinct credentials even when the owner also visits the portfolio."""
    raw = token if token else request.COOKIES.get(COOKIE)
    if not raw:
        return None
    try:
        key = _signer("owner" if token else "visitor").unsign(raw)
    except signing.BadSignature:
        return None
    room = _rooms.get(key)
    if room and room.expires <= time():
        del _rooms[key]
        return None
    return room


def send_telegram_message(room):
    token = _signer("owner").sign(room.id)
    url = settings.BASE_URL.rstrip("/") + reverse("reply_chat", args=[token])
    try:
        response = requests.post(
            f"https://api.telegram.org/bot{settings.TELEGRAM_BOT_TOKEN}/sendMessage",
            data={
                "chat_id": settings.TELEGRAM_CHAT_ID,
                "text": (
                    "New portfolio chat\n\n"
                    "Open this private link for all messages and replies. "
                    f"The chat ends after {IDLE_HOURS} hours without a message.\n{url}"
                ),
                "disable_web_page_preview": True,
            },
            timeout=8,
        )
        return response.ok and response.json().get("ok") is True
    except (requests.RequestException, ValueError, AttributeError):
        return False


def _error(message, status=400):
    return JsonResponse({"error": message}, status=status)


def _gone():
    return _error("This conversation has ended or is no longer available.", 410)


def _snapshot(request, room):
    try:
        after = max(0, int(request.GET.get("after", 0)))
    except ValueError:
        after = 0
    return JsonResponse(
        {
            "chat_id": room.id,
            "idle_hours": IDLE_HOURS,
            "messages": room.messages[after:],
            "expires": room.expires,
            "now": time(),
        }
    )


def _body(request):
    try:
        data = json.loads(request.body)
        return data if isinstance(data, dict) else {}
    except (ValueError, UnicodeDecodeError):
        return {}


def _send(request, token=None):
    data = _body(request)
    text = data.get("message")
    request_id = data.get("request_id", "")
    if not isinstance(text, str) or not text.strip():
        return _error("Write a message first.")
    if len(text) > 1000 or not isinstance(request_id, str) or len(request_id) > 64:
        return _error("Check your message and try again.")
    with _lock:
        room = _lookup(request, token)
        if data.get("chat_id") and (not room or room.id != data["chat_id"]):
            return _gone()
        if room:
            room.append("owner" if token else "visitor", text.strip(), request_id)
            return _snapshot(request, room)
        if token or (request.COOKIES.get(COOKIE) and not data.get("restart")):
            return _gone()

        room = Conversation()
        room.append("visitor", text.strip(), request_id)
        _rooms[room.id] = room
        _schedule_cleanup()

    # Do not block other chats on Telegram. An undelivered first message must
    # never leave a usable conversation or look like a successful send.
    if not send_telegram_message(room):
        with _lock:
            _rooms.pop(room.id, None)
        return _error("Couldn’t reach Naphtal. Please retry or use email.", 503)
    with _lock:
        if room.id not in _rooms:
            return _gone()
        response = _snapshot(request, room)
    response.set_cookie(
        COOKIE,
        _signer("visitor").sign(room.id),
        path=COOKIE_PATH,
        httponly=True,
        secure=request.is_secure()
        or (settings.BASE_URL.startswith("https://") and not settings.DEBUG),
        samesite="Lax",
    )
    return response


@never_cache
@require_POST
def handle_chat_message(request):
    return _send(request)


@never_cache
@require_GET
def check_reply_status(request):
    with _lock:
        room = _lookup(request)
        if room:
            return _snapshot(request, room)
        if request.COOKIES.get(COOKIE):
            return _gone()
        return JsonResponse({"chat_id": None, "messages": [], "idle_hours": IDLE_HOURS})


@never_cache
@require_GET
def reply_chat_view(request, token):
    with _lock:
        room = _lookup(request, token)
    if room:
        response = render(request, "chats/reply_chat.html", {"token": token})
    else:
        response = render(request, "chats/reply_expired.html", status=410)
    response["Referrer-Policy"] = "no-referrer"
    response["X-Robots-Tag"] = "noindex, nofollow"
    return response


@never_cache
@require_http_methods(["GET", "POST"])
def handle_reply_message(request, token):
    if request.method == "POST":
        return _send(request, token)
    with _lock:
        room = _lookup(request, token)
        return _snapshot(request, room) if room else _gone()


@never_cache
@require_POST
def close_reply_session(request, token=None):
    with _lock:
        room = _lookup(request, token)
        if not room or _body(request).get("chat_id") != room.id:
            return _gone()
        del _rooms[room.id]
    response = JsonResponse({"closed": True})
    if not token:
        response.delete_cookie(COOKIE, path=COOKIE_PATH)
    return response
