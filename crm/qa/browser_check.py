"""Read-only browser smoke check. Set CRM_URL, CRM_BROWSER_CHANNEL and CRM_USERNAME.

Supply the account password on stdin. Requires Playwright and an installed browser.
"""
import os
import sys
from playwright.sync_api import sync_playwright

url = os.environ.get("CRM_URL", "http://127.0.0.1:8126").rstrip("/")
username = os.environ.get("CRM_USERNAME", "admin")
password = sys.stdin.readline().strip()
if not password:
    raise SystemExit("Supply a staff password on stdin.")
with sync_playwright() as playwright:
    browser = playwright.chromium.launch(channel=os.environ.get("CRM_BROWSER_CHANNEL", "msedge"), headless=True)
    page = browser.new_page(viewport={"width": 1440, "height": 960})
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.goto(url + "/login/")
    page.get_by_label("Username").fill(username)
    page.get_by_label("Password").fill(password)
    page.get_by_role("button", name="Sign in").click()
    page.get_by_role("heading", name="Sales overview").wait_for()
    for width in (1440, 768, 390):
        page.set_viewport_size({"width": width, "height": 900})
        for path in ("/", "/directory/leads/", "/pipeline/", "/follow-ups/", "/communications/", "/reports/", "/new/lead/"):
            response = page.goto(url + path)
            assert response.ok, (path, response.status)
            assert page.locator("h1").is_visible(), path
            overflow = page.evaluate("document.documentElement.scrollWidth - innerWidth")
            assert overflow <= 1, (path, width, overflow)
        if width == 390:
            page.get_by_role("button", name="Toggle navigation").click()
            page.get_by_role("link", name="Leads", exact=True).click()
            page.get_by_role("heading", name="Leads", exact=True).wait_for()
    assert not errors, errors
    browser.close()
print("Staff login, navigation and seven screens passed at 1440, 768 and 390 pixels.")
