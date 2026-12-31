from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from django.conf import settings
from django.contrib.staticfiles import finders
from django.core import mail
from django.core.management import call_command
from django.test import Client, SimpleTestCase
from django.urls import reverse

from .assets import resume_available
from .catalog import BY_SLUG, PROJECTS
from .views import ACTIVE_REPLY_SESSIONS


class PortfolioTests(SimpleTestCase):
    def test_pages_and_identity(self):
        for url in ("/", "/work/", "/aboutme/", "/contact/me/", "/project/contact/"):
            with self.subTest(url=url):
                response = self.client.get(url)
                self.assertContains(response, "Naphtal USABYUWERA")
                self.assertContains(response, 'href="/contact/me/"')
                self.assertContains(response, "images/naphtal-logo.png")
                self.assertContains(response, 'class="social-sidebar"')
                self.assertContains(response, "js/chat.js")

                self.assertContains(response, 'href="mailto:usanaphtal112@gmail.com"')
                self.assertContains(response, 'data-email="usanaphtal112@gmail.com"')
        contact = self.client.get("/contact/me/")
        for site in ("instagram", "facebook"):
            self.assertNotContains(contact, site)
        self.assertContains(self.client.get("/aboutme/"), "<li>Snowflake</li>")

    def test_home_and_work_projects(self):
        home = self.client.get("/")
        for content in (
            "Hi, I'm Naphtal",
            "Data Analyst",
            "Analytics Engineer",
            "My services",
            "Python, SQL and Snowflake",
            "images/myprofile.png",
            "mailto:usanaphtal112@gmail.com",
        ):
            self.assertContains(home, content)
        projects = sorted(PROJECTS, key=lambda project: project["order"])
        featured = [p for p in projects if not p.get("archive_only")][:4]
        for url, expected in (("/", featured), ("/work/", projects)):
            for layout in ("grid", "list"):
                response = self.client.get(url, {"layout": layout})
                self.assertEqual(response.context["projects"], expected)
                self.assertEqual(response.context["is_list"], layout == "list")
                self.assertEqual(response.context["count"], len(expected))
                self.assertNotContains(response, "project-filter")
                self.assertNotContains(response, "data-role=")
                self.assertNotContains(response, "?role=")
                self.assertContains(response, 'id="ev-logistics"', count=1)

    def test_old_category_links_show_the_normal_collection(self):
        for url in ("/", "/work/"):
            expected = self.client.get(url).context["projects"]
            for old_role in ("analytics", "data-engineering", "ml", "backend", "ops"):
                response = self.client.get(url, {"role": old_role})
                self.assertEqual(response.context["projects"], expected)
                self.assertContains(response, "EV Logistics Analytics")

    def test_project_content_and_pages(self):
        self.assertEqual(len(PROJECTS), len(BY_SLUG))
        for project in PROJECTS:
            with self.subTest(slug=project["slug"]):
                self.assertTrue(project["category"])
                self.assertTrue(2 <= len(project["tools"]) <= 4)
                for key in (
                    "problem",
                    "contribution",
                    "decision",
                    "evidence",
                    "limitations",
                    "status",
                ):
                    self.assertTrue(project[key])
                for link in ("source", "docs", "demo"):
                    if project.get(link):
                        self.assertTrue(project[link].startswith("https://"))
                if project.get("artwork"):
                    self.assertTrue(finders.find(project["artwork"]))
                if project.get("image"):
                    self.assertTrue(finders.find(project["image"]))
                    self.assertTrue(project["alt"])
                    self.assertGreater(project["width"], 0)
                    self.assertGreater(project["height"], 0)
                else:
                    self.assertTrue(project["diagram"])
                url = reverse("project_detail", args=[project["slug"]])
                response = self.client.get(url)
                self.assertContains(response, "case-page")
                self.assertContains(response, "<h2>The problem</h2>", html=True)
                self.assertContains(response, "Limitations")
        self.assertEqual(self.client.get("/work/unknown/").status_code, 404)
        self.assertNotContains(self.client.get("/work/meeting-tasks/"), "View demo")


class PublicFileTests(SimpleTestCase):
    def test_missing_and_invalid_documents_stay_hidden(self):
        with TemporaryDirectory() as temp, self.settings(
            BASE_DIR=Path(temp), PUBLIC_RESUME="documents/fixture.bin"
        ):
            path = Path(temp) / "static" / settings.PUBLIC_RESUME
            path.parent.mkdir(parents=True)
            for value in (None, b"", b"<html>error</html>", b"%PDF-1.7\ntruncated"):
                if value is not None:
                    path.write_bytes(value)
                self.assertFalse(finders.find("documents/resume.pdf"))
                for url in ("/", "/work/", "/aboutme/", "/contact/me/"):
                    response = self.client.get(url)
                    self.assertNotContains(response, "View Resume")
                    self.assertNotContains(response, "Download Resume")
                    self.assertContains(response, 'href="/contact/me/"')
                for url in ("/resume/", "/static/documents/resume.pdf"):
                    self.assertEqual(self.client.get(url).status_code, 404)

    @patch("portfolio.assets.resume_available", return_value=True)
    def test_one_document_for_all_pages_and_legacy_routes(self, *_):
        url = "/static/documents/Naphtal-Usabyuwera-Resume.pdf"
        for page in ("/", "/work/", "/aboutme/", "/contact/me/", "/work/ev-logistics/"):
            with self.subTest(page=page):
                response = self.client.get(page)
                self.assertContains(response, "View Resume", count=1)
                self.assertContains(response, "Download Resume", count=1)
                self.assertContains(response, f'href="{url}" target="_blank"', count=1)
                self.assertContains(response, f'href="{url}" download', count=1)
                self.assertNotContains(response, "documents/resume.pdf")
        for legacy in ("/resume/", "/static/documents/resume.pdf"):
            self.assertRedirects(
                self.client.get(legacy), url, fetch_redirect_response=False
            )

    def test_collection_excludes_old_and_unpublished_assets(self):
        with TemporaryDirectory() as target, self.settings(STATIC_ROOT=target):
            call_command("collectstatic", interactive=False, verbosity=0)
            collected = {
                p.relative_to(target).as_posix()
                for p in Path(target).rglob("*")
                if p.is_file()
            }
            for path in (
                "images/naphtal-logo.png",
                "images/myprofile.png",
                "css/style.css",
                "css/home.css",
                "css/chat.css",
                "css/projects.css",
                "js/site.js",
                "js/projects.js",
                "js/chat.js",
            ):
                self.assertIn(path, collected)
            if resume_available():
                source = settings.BASE_DIR / "static" / settings.PUBLIC_RESUME
                self.assertEqual(
                    (Path(target) / settings.PUBLIC_RESUME).read_bytes(),
                    source.read_bytes(),
                )
                self.assertEqual(Path(finders.find(settings.PUBLIC_RESUME)), source)
            self.assertNotIn("documents/resume.pdf", collected)
            self.assertNotIn("images/nurses-catalyst.png", collected)
            self.assertFalse(
                {p for p in collected if p.endswith(".pdf")} - {settings.PUBLIC_RESUME}
            )


class ContactTests(SimpleTestCase):
    data = {
        "name": "Test Visitor",
        "email": "visitor@example.org",
        "message": "Testing the form",
    }

    def test_contact_and_project_routes(self):
        response = self.client.get("/project/contact/?project=green-kitchen-api")
        self.assertContains(response, 'value="Green Kitchen API"')
        for url, success in (
            ("/project/contact/", "/work/"),
            ("/contact/me/", "/contact/me/"),
        ):
            response = self.client.post(
                url,
                {**self.data, "project": "Green Kitchen API"}
                if "project" in url
                else self.data,
            )
            self.assertRedirects(response, success)
            message = mail.outbox[-1]
            self.assertEqual(message.to, ["usanaphtal112@gmail.com"])
            self.assertEqual(message.reply_to, [self.data["email"]])
            self.assertIn(self.data["message"], message.body)
        self.assertEqual(len(mail.outbox), 2)
        self.assertIn("Green Kitchen API", mail.outbox[0].body)

    @patch("portfolio.views.EmailMessage.send", side_effect=OSError)
    def test_message_retained_if_email_fails(self, send):
        for url in ("/contact/me/", "/project/contact/"):
            response = self.client.post(url, self.data)
            self.assertContains(response, "could not be sent")
            self.assertContains(response, self.data["message"])
        self.assertEqual(send.call_count, 2)

    def test_form_validation_and_csrf(self):
        for url in ("/contact/me/", "/project/contact/"):
            for changes in (
                {"email": "bad"},
                {"message": " "},
                {"message": "x" * 2001},
            ):
                response = self.client.post(url, {**self.data, **changes})
                self.assertTrue(response.context["form"].errors)
            self.assertEqual(
                Client(enforce_csrf_checks=True).post(url, self.data).status_code, 403
            )
        self.assertEqual(mail.outbox, [])


class ChatTests(SimpleTestCase):
    def post(self, url, data):
        return self.client.post(url, data, content_type="application/json")

    @patch("portfolio.views.send_telegram_message", return_value={"ok": False})
    def test_failed_delivery_does_not_report_success(self, notify):
        before = set(ACTIVE_REPLY_SESSIONS)
        result = self.post("/api/chat/", {"message": "Hello"})
        self.assertEqual(result.status_code, 503)
        self.assertEqual(before, set(ACTIVE_REPLY_SESSIONS))

    @patch("portfolio.views.send_telegram_message", return_value={"ok": True})
    def test_existing_chat_reply_and_close(self, notify):
        self.assertEqual(self.post("/api/chat/", {}).status_code, 400)
        result = self.post("/api/chat/", {"message": "Hello"}).json()
        self.assertIn(settings.CONTACT_EMAIL, result["bot_response"])
        token = result["reply_token"]
        self.addCleanup(ACTIVE_REPLY_SESSIONS.pop, token, None)
        notify.assert_called_once()
        self.assertEqual(self.client.get(f"/chat/reply/{token}/").status_code, 200)
        self.assertTrue(
            self.post(f"/api/chat/reply/{token}/", {"message": "Hi"}).json()["success"]
        )
        self.assertEqual(
            self.post("/api/chat/check-reply/", {"token": token}).json()["reply"], "Hi"
        )
        self.assertFalse(
            self.post("/api/chat/check-reply/", {"token": token}).json()["has_reply"]
        )
        self.post(f"/api/chat/close/{token}/", {})
        self.assertEqual(
            self.post(f"/api/chat/reply/{token}/", {"message": "Closed"}).status_code,
            400,
        )
