from unittest.mock import Mock, patch

import requests
from django.test import Client, SimpleTestCase, override_settings

from . import chat


@override_settings(
    TELEGRAM_BOT_TOKEN="test-bot",
    TELEGRAM_CHAT_ID="test-chat",
    BASE_URL="https://portfolio.example/",
)
class ChatTests(SimpleTestCase):
    def setUp(self):
        self.telegram = self.enterContext(
            patch(
                "portfolio.chat.requests.post",
                return_value=Mock(ok=True, json=lambda: {"ok": True}),
            )
        )
        self.owner = Client()
        self.addCleanup(self.cleanup_rooms)

    def cleanup_rooms(self):
        with chat._lock:
            chat._rooms.clear()
            if chat._timer:
                chat._timer.cancel()
                chat._timer = None

    def post(self, url, data, client=None):
        return (client or self.client).post(url, data, content_type="application/json")

    def start(self):
        response = self.post("/api/chat/", {"message": "A first question"})
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.room = data["chat_id"]
        self.notification = self.telegram.call_args.kwargs["data"]["text"]
        self.link = self.notification.splitlines()[-1].removeprefix(
            "https://portfolio.example"
        )
        self.reply = "/api" + self.link
        self.close = self.reply.replace("/reply/", "/close/")
        return data

    def test_one_link_both_directions_and_multiple_replies_between_polls(self):
        first = self.start()
        self.assertNotIn("A first question", self.notification)
        self.assertNotIn("reply_token", first)
        self.assertIn("no-store", self.owner.get(self.link)["Cache-Control"])
        self.assertTrue(self.client.cookies[chat.COOKIE]["httponly"])
        self.assertFalse(self.client.cookies[chat.COOKIE]["max-age"])
        self.post("/api/chat/", {"message": "Another question", "chat_id": self.room})
        self.assertEqual(
            self.owner.get(self.reply).json()["messages"][1]["text"], "Another question"
        )
        self.post(self.reply, {"message": "First reply"}, self.owner)
        self.post(self.reply, {"message": "Second reply"}, self.owner)
        path = "/api/chat/check-reply/?after=2"
        result = self.client.get(path).json()["messages"]
        self.assertEqual([m["text"] for m in result], ["First reply", "Second reply"])
        self.assertEqual(self.client.get(path).json()["messages"], result)
        self.post("/api/chat/", {"message": "Follow-up"})
        self.assertEqual(len(self.owner.get(self.reply).json()["messages"]), 5)
        self.telegram.assert_called_once()

    def test_roles_isolation_and_post_only_close(self):
        self.start()
        visitor_cookie = self.client.cookies[chat.COOKIE].value
        other = Client()
        self.assertEqual(other.get("/api/chat/check-reply/").json()["messages"], [])
        for invalid in (visitor_cookie, self.room, "invalid"):
            self.assertEqual(other.get(f"/chat/reply/{invalid}/").status_code, 410)
            self.assertEqual(
                self.post(
                    f"/api/chat/reply/{invalid}/", {"message": "fake"}, other
                ).status_code,
                410,
            )
        self.assertEqual(
            self.post(
                "/api/chat/", {"message": "inject", "chat_id": self.room}, other
            ).status_code,
            410,
        )
        self.assertEqual(self.owner.get(self.close).status_code, 405)
        self.assertEqual(
            self.post("/api/chat/close/", {"chat_id": self.room}, other).status_code,
            410,
        )
        self.assertEqual(len(self.owner.get(self.reply).json()["messages"]), 1)
        second = self.post("/api/chat/", {"message": "Other visitor"}, other).json()
        self.assertNotEqual(second["chat_id"], self.room)
        self.assertEqual(self.telegram.call_count, 2)

    def test_no_csrf_exemptions(self):
        self.start()
        untrusted = Client(enforce_csrf_checks=True)
        for url in ("/api/chat/", self.reply, self.close, "/api/chat/close/"):
            self.assertEqual(
                self.post(url, {"message": "test"}, untrusted).status_code, 403
            )
        self.telegram.assert_called_once()

    def test_idle_expiry_resets_on_messages_from_either_side_only(self):
        with patch("portfolio.chat.time", return_value=1000) as clock:
            expiry = self.start()["expires"]
            self.assertEqual(expiry, 1000 + chat.IDLE_SECONDS)
            clock.return_value = expiry - 5
            self.assertEqual(self.owner.get(self.reply).json()["expires"], expiry)
            sent = self.post(self.reply, {"message": "Still here"}, self.owner).json()
            self.assertEqual(sent["expires"], clock.return_value + chat.IDLE_SECONDS)
            clock.return_value = sent["expires"] - 2
            again = self.post("/api/chat/", {"message": "Yes"}).json()
            self.assertEqual(again["expires"], clock.return_value + chat.IDLE_SECONDS)
            clock.return_value = again["expires"]
            self.assertEqual(self.client.get("/api/chat/check-reply/").status_code, 410)
            self.assertEqual(self.owner.get(self.link).status_code, 410)
            self.assertEqual(
                self.post(self.reply, {"message": "Too late"}, self.owner).status_code,
                410,
            )
            self.assertNotIn(self.room, chat._rooms)
            self.assertEqual(
                self.post(
                    "/api/chat/", {"message": "Old", "chat_id": self.room}
                ).status_code,
                410,
            )
            self.telegram.assert_called_once()
            fresh = self.post("/api/chat/", {"message": "New", "restart": True}).json()
            self.assertNotEqual(fresh["chat_id"], self.room)
            self.assertEqual(self.telegram.call_count, 2)

    def test_expiry_timer_discards_idle_messages_without_a_poll(self):
        self.start()
        timer = chat._timer
        timer.cancel()
        with patch("portfolio.chat.time", return_value=chat._rooms[self.room].expires):
            timer.function()
        self.assertFalse(chat._rooms)
        self.assertIsNone(chat._timer)

    def test_either_person_can_end_the_session(self):
        for side in ("owner", "visitor"):
            with self.subTest(side=side):
                self.client = Client()
                self.start()
                if side == "owner":
                    result = self.post(self.close, {"chat_id": self.room}, self.owner)
                else:
                    result = self.post("/api/chat/close/", {"chat_id": self.room})
                self.assertTrue(result.json()["closed"])
                self.assertNotIn(self.room, chat._rooms)
                self.assertEqual(self.owner.get(self.reply).status_code, 410)
                self.assertEqual(self.owner.get(self.link).status_code, 410)
                self.assertEqual(
                    self.post(
                        "/api/chat/", {"message": "stale", "chat_id": self.room}
                    ).status_code,
                    410,
                )

    def test_failed_notification_does_not_report_success_or_retain_messages(self):
        self.telegram.side_effect = [Mock(ok=False), requests.Timeout()]
        for _ in range(2):
            response = self.post("/api/chat/", {"message": "Hello"})
            self.assertEqual(response.status_code, 503)
            self.assertFalse(chat._rooms)
            self.assertNotIn(chat.COOKIE, response.cookies)

    def test_duplicate_send_and_invalid_input(self):
        for data in (
            {},
            {"message": "  "},
            {"message": 7},
            {"message": "a" * 1001},
            ["text"],
        ):
            self.assertEqual(self.post("/api/chat/", data).status_code, 400)
        self.telegram.assert_not_called()
        self.start()
        for _ in range(2):
            self.post("/api/chat/", {"message": "Retry", "request_id": "123"})
        self.assertEqual(len(self.owner.get(self.reply).json()["messages"]), 2)
        self.telegram.assert_called_once()
