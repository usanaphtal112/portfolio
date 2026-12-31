import os
from datetime import timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client, SimpleTestCase, override_settings
from django.urls import reverse
from django.utils import timezone
from django.utils.dateparse import parse_datetime

from .catalog import BY_SLUG
from .statuses import read_updates, write_updates


@override_settings(DEBUG=True)
class StatusTests(SimpleTestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name) / "statuses.json"
        self.enterContext(
            patch("portfolio.statuses.status_file", return_value=self.path)
        )
        self.enterContext(patch.dict(os.environ, VERCEL=""))
        self.enterContext(self.settings(BASE_DIR=self.path.parent))
        self.local = Client(HTTP_HOST="127.0.0.1")
        self.editor = reverse("status_editor")

    def unlock(self):
        response = self.local.get(self.editor)
        self.assertContains(response, "Unlock editor")
        key = (self.path.parent / ".status-editor-key").read_text("utf-8")
        self.assertNotContains(response, key)
        response = self.local.post(self.editor, {"action": "unlock", "owner_key": key})
        self.assertRedirects(response, self.editor)

    def test_locked_editor_rejects_all_writes_and_hides_saved_data(self):
        original = [{"id": "private", "title": "Saved locally"}]
        write_updates(original)
        self.assertNotContains(self.local.get(self.editor), "Saved locally")
        invalid = self.local.post(
            self.editor, {"action": "unlock", "owner_key": "guess"}
        )
        self.assertContains(invalid, "Editor locked", status_code=403)
        self.assertEqual(
            self.local.post(
                self.editor, {"title": "Hi", "lifetime": "keep"}
            ).status_code,
            403,
        )
        edit = self.editor + "?edit=private"
        self.assertEqual(
            self.local.post(edit, {"title": "Hi", "lifetime": "day"}).status_code, 403
        )
        self.assertEqual(self.local.post(edit, {"action": "delete"}).status_code, 403)
        self.unlock()
        self.assertContains(self.local.get(self.editor), "Saved locally")
        other = Client(HTTP_HOST="127.0.0.1")
        self.assertEqual(other.post(edit, {"action": "delete"}).status_code, 403)
        self.local.post(self.editor, {"action": "lock"})
        self.assertEqual(self.local.post(edit, {"action": "delete"}).status_code, 403)
        self.assertEqual(read_updates(), original)

    def test_key_rotation_ends_existing_session(self):
        self.unlock()
        (self.path.parent / ".status-editor-key").write_text(
            "replacement", encoding="utf-8"
        )
        self.assertContains(self.local.get(self.editor), "Unlock editor")
        self.assertEqual(
            self.local.post(
                self.editor, {"title": "Hi", "lifetime": "keep"}
            ).status_code,
            403,
        )
        self.assertFalse(self.path.exists())

    def test_editor_only_accepts_local_development_requests(self):
        self.assertContains(self.local.get("/"), self.editor)
        self.assertNotContains(self.local.get(self.editor), "errorlist")
        with self.settings(DEBUG=False):
            self.assertNotContains(self.local.get("/"), self.editor)
            self.assertEqual(self.local.get(self.editor).status_code, 404)
            self.assertEqual(
                self.local.post(
                    self.editor, {"title": "Hi", "lifetime": "keep"}
                ).status_code,
                404,
            )
        with patch.dict(os.environ, VERCEL="1"):
            self.assertEqual(self.local.get(self.editor).status_code, 404)
        for kwargs in (
            {"REMOTE_ADDR": "192.0.2.5"},
            {"HTTP_HOST": "example.vercel.app"},
            {"HTTP_X_FORWARDED_FOR": "127.0.0.1"},
            {"HTTP_FORWARDED": "for=192.0.2.5"},
            {"HTTP_X_FORWARDED_HOST": "example.vercel.app"},
        ):
            with self.subTest(kwargs=kwargs):
                self.assertEqual(
                    self.local.post(
                        self.editor, {"title": "Hi", "lifetime": "keep"}, **kwargs
                    ).status_code,
                    404,
                )
        protected = Client(HTTP_HOST="localhost", enforce_csrf_checks=True)
        self.assertEqual(
            protected.post(
                self.editor, {"title": "Hi", "lifetime": "keep"}
            ).status_code,
            403,
        )
        self.assertFalse(self.path.exists())

    def test_create_edit_and_delete(self):
        self.unlock()
        self.assertNotContains(self.local.get("/"), "status-launch")
        self.local.post(self.editor, {"project": "ev-logistics", "lifetime": "keep"})
        project = read_updates()[0]
        self.assertNotIn("expires", project)
        response = self.local.post(
            self.editor, {"text": "<new> 📷", "lifetime": "day"}, follow=True
        )
        self.assertContains(response, "Status saved locally.")
        personal = read_updates()[0]
        self.assertContains(self.client.get("/"), "&lt;new&gt; 📷")
        with self.settings(DEBUG=False):
            home = self.local.get("/")
            self.assertNotContains(home, self.editor)
            self.assertContains(home, 'class="status-launch"')
            self.assertNotContains(home, 'class="status-label"')
            current, fleet = home.context["updates"]
            self.assertEqual(current["url"], reverse("aboutme"))
            self.assertEqual(fleet["title"], BY_SLUG["ev-logistics"]["title"])
            self.assertEqual(fleet["text"], BY_SLUG["ev-logistics"]["summary"])
            self.assertEqual(fleet["url"], "/work/ev-logistics/")
            self.assertTrue(fleet["image"].endswith("fleet.svg"))
        edit = self.editor + "?edit=" + project["id"]
        self.local.post(
            edit, {"project": "ev-logistics", "title": "Updated", "lifetime": "keep"}
        )
        updated = self.local.get("/").context["updates"][0]
        self.assertEqual(updated["title"], "Updated")
        self.assertNotEqual(updated["seen_key"], fleet["seen_key"])
        self.local.post(edit, {"action": "delete"})
        self.assertEqual(read_updates(), [personal])
        self.assertEqual(self.local.get(edit).status_code, 404)
        self.assertNotContains(self.local.get("/work/"), "status-launch")

    def test_expiry_and_photo_permissions(self):
        self.unlock()
        image = (
            Path(__file__).resolve().parent.parent / "static/images/naphtal-logo.png"
        ).read_bytes()
        self.local.post(
            self.editor,
            {
                "title": "Photo",
                "lifetime": "day",
                "photo": SimpleUploadedFile("original.png", image),
            },
        )
        item = read_updates()[0]
        end = parse_datetime(item["expires"])
        self.assertEqual(end - parse_datetime(item["updated"]), timedelta(days=1))
        url = reverse("status_photo", args=[item["photo"]])
        self.assertNotIn("original", url)
        response = self.client.get(url)
        self.assertEqual(response["Content-Type"], "image/png")
        self.assertIn("no-store", response["Cache-Control"])
        self.assertEqual(b"".join(response.streaming_content), image)
        self.assertContains(self.client.get("/"), url)
        with patch.object(timezone, "now", return_value=end):
            self.assertNotContains(self.client.get("/"), "status-launch")
            self.assertEqual(self.client.get(url).status_code, 404)
            self.assertContains(self.local.get(self.editor), "Expired")
        self.local.post(self.editor + "?edit=" + item["id"], {"action": "delete"})
        self.assertEqual(self.client.get(url).status_code, 404)
        self.assertFalse((self.path.parent / "status_media" / item["photo"]).exists())
        self.assertEqual(
            self.client.get("/status/photo/statuses.json/").status_code, 404
        )

    def test_invalid_submissions_leave_saved_data_untouched(self):
        self.unlock()
        original = [{"id": "one", "title": "Hello"}]
        write_updates(original)
        for fields in (
            {},
            {"project": "unknown"},
            {"text": "x" * 301},
            {"title": "Unsafe", "photo": SimpleUploadedFile("fake.jpg", b"<html>")},
            {
                "title": "Large",
                "photo": SimpleUploadedFile("large.png", b"x" * (3 * 1024 * 1024 + 1)),
            },
        ):
            response = self.local.post(self.editor, {"lifetime": "keep", **fields})
            self.assertContains(response, "errorlist")
            self.assertEqual(read_updates(), original)
        self.assertFalse((self.path.parent / "status_media").exists())

    def test_missing_project_and_broken_file_preserve_profile(self):
        write_updates([{"id": "old", "project": "removed"}])
        self.assertNotContains(self.client.get("/"), "status-launch")
        self.path.write_text("{", encoding="utf-8")
        with self.assertLogs("portfolio.statuses", level="ERROR"):
            response = self.client.get("/")
        self.assertContains(response, "images/myprofile.png")
        self.assertNotContains(response, "status-launch")
