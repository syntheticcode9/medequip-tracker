"""Exercise a disposable demo deployment using real sessions and Chromium."""

import os
import secrets
from pathlib import Path

import django
from playwright.sync_api import sync_playwright

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
django.setup()


def run():
    from tracker.models import Device, User

    if os.getenv("DISPOSABLE_DEMO") != "yes":
        raise RuntimeError("Requires an isolated demo database")
    device = Device.objects.get(asset="EQ-1001")
    for name, width, height in [("demo.engineer", 1440, 1080), ("demo.ward", 390, 844)]:
        u = User.objects.get(username=name)
        if u.has_usable_password():
            raise RuntimeError("Unexpected active credentials")
        secret = secrets.token_urlsafe()
        u.set_password(secret)
        u.save()
        try:
            with sync_playwright() as playwright:
                browser = playwright.chromium.launch(
                    executable_path=os.getenv("CHROMIUM"), args=["--no-sandbox"]
                )
                page = browser.new_page(viewport={"width": width, "height": height})
                errors = []
                page.on("pageerror", lambda e, errors=errors: errors.append(str(e)))
                base = "http://127.0.0.1:8000"

                def visit(path, page=page, base=base):
                    response = page.goto(base + path)
                    assert response.ok, (path, response.status)

                def capture(title, page=page):
                    assert page.evaluate(
                        "document.documentElement.scrollWidth <= innerWidth"
                    ), title
                    page.screenshot(
                        path=str(Path("docs/screenshots") / (title + ".png")),
                        full_page=True,
                    )

                visit("/" if u.manager else f"/fault/{device.token}/")
                page.fill("#id_username", name)
                page.fill("#id_password", secret)
                page.click(".sheet button")
                if u.manager:
                    capture("dashboard")
                    visit("/devices/")
                    page.fill("[name=q]", "EQ-1001")
                    page.locator(".entry").nth(1).wait_for(
                        state="detached", timeout=5000
                    )
                    capture("register")
                    visit("/reports/?report=history")
                    page.pdf(path="/tmp/history.pdf")
                    visit(device.get_absolute_url() + "label/")
                    capture("label")
                    for url in [
                        "/devices/add/",
                        "/tickets/",
                        "/imports/",
                        "/due/",
                        "/reminders/",
                    ]:
                        visit(url)
                else:
                    page.select_option("#id_problem", "Display problem")
                    capture("fault")
                    page.click(".sheet button")
                    page.wait_for_selector(".notice", timeout=4000)
                    capture("receipt")
                    visit("/devices/")
                    capture("mobile")
                assert not errors, errors
                browser.close()
        finally:
            u.set_unusable_password()
            u.save()


if __name__ == "__main__":
    run()
