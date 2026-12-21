"""Run against the local Compose profile or native launcher only."""

import os
import secrets

from playwright.sync_api import expect, sync_playwright

from smoke import DEMO, INBOX, ORIGIN, wait


def check(browser, width):
    context = browser.new_context(viewport={"width": width, "height": 820})
    page = context.new_page()
    sample = context.new_page()
    errors = []
    for tab in (page, sample):
        tab.on("pageerror", lambda error: errors.append(str(error)))
    sample.goto(DEMO + "login.html")
    expect(sample.locator("#fill")).to_be_visible()
    page.goto(ORIGIN + "/login.html")
    expect(page.locator("#fill")).to_have_count(0)
    page.locator('[data-mode="signup"]').click()
    email = "qa-" + secrets.token_hex(6) + "@example.com"
    page.fill("#email", email)
    page.fill("#password", secrets.token_urlsafe(22))
    page.check("#agree")
    page.locator("#access button.primary").click()
    page.wait_for_url("**/verify.html")
    inbox = context.new_page()
    inbox.goto(INBOX)
    row = inbox.locator("tr").filter(has_text=email)
    for _ in range(15):
        if row.count():
            break
        inbox.wait_for_timeout(250)
        inbox.reload()
    code = row.locator("td").last.inner_text()
    expect(page.locator("body")).not_to_contain_text(code)
    page.fill("#email", email)
    page.fill("#code", code)
    page.locator("#verifyForm button").click()
    page.wait_for_function(
        "location.pathname === '/dashboard.html' || location.pathname === '/workspace.html'"
    )
    response = context.request.get(ORIGIN + "/api/v1/account")
    assert response.ok and response.json()["profile"]["email"] == email
    assert all("loreact_session" not in c["name"] for c in context.cookies(DEMO))
    expect(sample.locator("#fill")).to_be_visible()
    assert not errors, errors
    context.close()
    print("PASS local two-tab signup", width)


if __name__ == "__main__":
    wait(ORIGIN + "/health/ready")
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=os.getenv("CHROME"))
        for size in [1280, 390]:
            check(browser, size)
        browser.close()
