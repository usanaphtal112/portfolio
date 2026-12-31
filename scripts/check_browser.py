"""Run with python -m scripts.check_browser after installing Playwright and Chrome."""

from pathlib import Path
from threading import Thread
from unittest.mock import patch

from django.contrib.staticfiles.handlers import StaticFilesHandler
from django.core.servers.basehttp import ThreadedWSGIServer, WSGIRequestHandler
from django.test import override_settings
from playwright.sync_api import expect, sync_playwright

from portfolio_project.wsgi import application
from portfolio.assets import resume_available
from portfolio.catalog import PROJECTS, ROLES, selection


class Handler(WSGIRequestHandler):
    def log_message(self, *args):
        pass


def check_layout(page):
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), page.url
    clipped = page.locator(
        ".portfolio-work .project, .portfolio-work .diagram, .portfolio-work .metrics, .portfolio-work .filters a"
    ).evaluate_all(
        """nodes => nodes.filter(n => n.scrollWidth > n.clientWidth + 1)
        .map(n => n.className || n.textContent)"""
    )
    assert not clipped, (page.url, clipped)


def select_category(page, role):
    picker = page.locator("#project-filter")
    if picker.is_visible():
        picker.select_option(role)
    else:
        page.locator(f'[data-role="{role}"]').press("Enter")
    expect(picker).to_have_value(role)
    expect(page.locator(f'[data-role="{role}"]')).to_have_attribute(
        "aria-current", "true"
    )


def check_images(images):
    for img in images.all():
        img.scroll_into_view_if_needed()
        img.evaluate("img => img.decode()")
        assert img.evaluate("img => img.naturalWidth === +img.getAttribute('width')")
        assert img.evaluate("img => img.naturalHeight === +img.getAttribute('height')")


def check_projects(page, root, width):
    page.goto(root + "/?role=unknown", wait_until="domcontentloaded")
    expect(page.locator("#mainContent")).to_be_visible()
    expect(page.locator('[data-role="all"]')).to_have_attribute("aria-current", "true")
    expect(page.locator(".profile-image")).to_have_attribute(
        "src", "/static/images/myprofile.png"
    )
    expect(page.locator(".navbar-brand img")).to_have_attribute(
        "src", "/static/images/naphtal-logo.png"
    )
    expect(page.locator(".chat-button")).to_be_visible()
    expect(page.locator(".service-list a")).to_have_count(4)
    expect(page.locator(".hero-section h1")).to_contain_text("Data Analyst")
    page.locator(".hero-section .btn-outline-primary").click()
    page.wait_for_function(
        "Math.abs(document.getElementById('work').getBoundingClientRect().top-60)<2"
    )
    assert (
        page.locator("#work-title").bounding_box()["y"]
        >= page.locator(".navbar").bounding_box()["height"]
    )
    identity = ".hero-section, .service-spectrum, .navbar, footer"
    initial = page.locator(identity).all_text_contents()
    assert page.locator("#project-filter").is_visible() == (width < 768)
    for role in [*list(ROLES)[1:], "all"]:
        select_category(page, role)
        slugs = page.locator(".project:visible").evaluate_all(
            "rows => rows.map(row => row.id)"
        )
        assert slugs == selection(role, False), slugs
        assert page.locator(identity).all_text_contents() == initial
        check_layout(page)
        rows = page.locator(".project:visible")
        bounds = [row.bounding_box() for row in rows.all()]
        for previous, current in zip(bounds, bounds[1:]):
            assert current["x"] == previous["x"]
            assert abs(current["y"] - previous["y"] - previous["height"]) < 1
        assert rows.evaluate_all(
            """rows => rows.every(row => {
                const style = getComputedStyle(row);
                return style.boxShadow === 'none' && style.transform === 'none'
                    && style.borderRadius === '0px';
            })"""
        )
    select_category(page, "analytics")
    page.locator('[data-layout="list"]').press("Enter")
    page.reload()
    expect(page.locator(".list .project:visible")).to_have_count(2)
    expect(page.locator(".project:visible h3").first).to_have_text(
        "Fleet Performance Dashboard"
    )
    check_layout(page)
    page.locator(".list .case-link:visible").first.click()
    expect(page.get_by_role("dialog")).to_be_visible()
    page.keyboard.press("Escape")
    expect(page.get_by_role("dialog")).to_be_hidden()
    select_category(page, "ml")
    page.go_back()
    expect(page.locator(".list .project:visible")).to_have_count(2)
    page.go_forward()
    expect(page.locator(".list .project:visible")).to_have_count(3)
    page.locator('[data-layout="grid"]').click()
    first = page.locator(".case-link:visible").first
    first.press("Enter")
    dialog = page.get_by_role("dialog")
    expect(dialog).to_be_visible()
    expect(dialog.locator("button")).to_be_focused()
    assert dialog.bounding_box()["height"] == page.viewport_size["height"]
    assert page.url.endswith("/work/potato-leaf-classifier/")
    page.keyboard.press("Escape")
    expect(dialog).not_to_be_visible()
    expect(first).to_be_focused()
    page.go_forward()
    expect(dialog).to_be_visible()
    page.go_back()
    expect(dialog).not_to_be_visible()
    expect(first).to_be_focused()
    page.locator(".view-more-projects a").click()
    expect(page.locator(".project:visible")).to_have_count(len(PROJECTS))
    check_layout(page)
    expect(page.locator(".list .project:visible")).to_have_count(len(PROJECTS))
    expect(page.locator(".project-art:visible")).to_have_count(0)
    page.locator('[data-layout="grid"]').click()
    expect(page.locator(".project-art:visible")).to_have_count(4)
    check_images(page.locator(".project img:visible"))
    for entry in page.locator(".project:visible").all():
        entry.locator(".case-link").click()
        expect(dialog).to_be_visible()
        check_layout(page)
        check_images(dialog.locator("img"))
        expect(dialog.locator(".case-intro")).to_have_text(
            entry.locator(".summary").text_content()
        )
        expect(dialog.locator("h3")).to_have_count(5)
        dialog.locator("button").click()
        expect(dialog).not_to_be_visible()
        expect(entry.locator(".case-link")).to_be_focused()


def check_navigation(page, root, width):
    page.goto(root + "/")
    if width < 992:
        page.locator(".navbar-toggler").click()
        expect(page.locator("#navbarNav")).to_be_visible()
    page.locator(".navbar").get_by_text("Work", exact=True).click()
    expect(page.locator("#work")).to_be_visible()
    page.goto(root + "/work/meeting-tasks/")
    check_layout(page)
    expect(page.get_by_role("link", name="View source code")).to_be_visible()
    page.keyboard.press("Escape")
    page.wait_for_url("**/work/#meeting-tasks")
    page.locator("#meeting-tasks .case-link").click()
    page.locator("dialog").get_by_text("Ask about this project").click()
    expect(page.locator("#id_project")).to_have_value("Meeting Tasks & Minutes")
    page.goto(root + "/aboutme/")
    expect(page.locator(".tech-grid")).to_contain_text("Snowflake")
    check_layout(page)
    page.goto(root + "/contact/me/")
    check_layout(page)
    expect(page.locator('a[href*="instagram"], a[href*="facebook"]')).to_have_count(0)
    page.locator(".contact-form form button").click()
    expect(page.locator(".contact-form input[name=name]")).to_be_focused()


def check_services_and_messaging(page, root):
    page.goto(root + "/")
    for index, role in enumerate(("analytics", "data-engineering", "ml", "backend")):
        page.locator(".service-list a").nth(index).click()
        expect(page.locator(f'[data-role="{role}"]')).to_have_attribute(
            "aria-current", "true"
        )
        expect(page.locator(".project:visible")).to_have_count(
            len(selection(role, True))
        )
        check_layout(page)
        page.go_back()
    page.locator(".footer-links a[href='/contact/me/']").click()
    form = page.locator(".contact-form")
    form.locator("[name=name]").fill("Test Visitor")
    form.locator("[name=email]").fill("visitor@example.org")
    form.locator("[name=message]").fill("Testing the contact form")
    form.locator("button").click()
    expect(page.locator(".alert-success")).to_be_visible()
    assert (
        page.locator(".alert-success").bounding_box()["y"]
        >= page.locator(".navbar").bounding_box()["height"]
    )
    page.locator(".chat-button").click()
    expect(page.locator("#chatInput")).to_be_focused()
    page.locator("#chatInput").fill("Test <b>message</b>" + " extra text" * 40)
    expect(page.locator("#sendButton")).to_be_in_viewport()
    page.locator("#sendButton").click()
    expect(page.locator("#chatMessages")).to_contain_text("Test <b>message</b>")
    expect(page.locator("#chatMessages")).to_contain_text("usanaphtal112@gmail.com")
    page.keyboard.press("Escape")
    expect(page.locator("#chat2")).to_be_hidden()
    page.locator(".chat-button").click()
    expect(page.locator("#chatMessages")).to_contain_text("Test <b>message</b>")
    page.get_by_role("button", name="Close chat").click()


def check_resume(page, root):
    from django.conf import settings

    available = resume_available()
    url = root + "/static/" + settings.PUBLIC_RESUME
    for role in ROLES:
        page.goto(root + "/?role=" + role)
        links = page.locator('a[href$=".pdf"]')
        expect(links).to_have_count(2 if available else 0)
        if available:
            with page.expect_popup() as popup:
                page.locator('a[href$=".pdf"][target]').click()
            popup.value.wait_for_url(url)
            popup.value.close()
            with page.expect_download() as download:
                page.locator("a[download]").click()
            assert (
                download.value.suggested_filename == Path(settings.PUBLIC_RESUME).name
            )
            assert download.value.path().read_bytes() == page.request.get(url).body()
    for path in ("/resume/", "/static/documents/resume.pdf"):
        result = page.request.get(root + path)
        if available:
            assert result.ok and result.body() == page.request.get(url).body()
        else:
            assert result.status == 404


def run(root):
    errors = []
    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel="chrome")
        page = browser.new_page(reduced_motion="reduce")
        page.set_default_timeout(10000)
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.on(
            "response",
            lambda r: errors.append(r.url)
            if r.status >= 400 and r.url.startswith(root + "/static/")
            else None,
        )
        for width in (360, 390, 768, 1280, 1440):
            page.set_viewport_size({"width": width, "height": 850})
            check_projects(page, root, width)
            check_navigation(page, root, width)
            if width in (390, 1280):
                check_services_and_messaging(page, root)
        check_resume(page, root)
        browser.close()
    assert not errors, errors


if __name__ == "__main__":
    with (
        override_settings(
            DEBUG=False, EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend"
        ),
        patch("portfolio.views.send_telegram_message", return_value={"ok": True}),
        ThreadedWSGIServer(("127.0.0.1", 0), Handler) as server,
    ):
        server.set_app(StaticFilesHandler(application))
        Thread(target=server.serve_forever, daemon=True).start()
        try:
            run(f"http://127.0.0.1:{server.server_port}")
        finally:
            server.shutdown()
