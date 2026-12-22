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
    expect(page.locator("#email")).to_be_hidden()
    page.fill("#code", code)
    page.locator("#verifyForm button[type=submit]").click()
    page.wait_for_url("**/workspace.html")
    response = context.request.get(ORIGIN + "/api/v1/account")
    assert response.ok and response.json()["profile"]["email"] == email
    assert all("loreact_session" not in c["name"] for c in context.cookies(DEMO))
    expect(sample.locator("#fill")).to_be_visible()
    setup(page, width)
    upload(page, width)
    assert not errors, errors
    context.close()
    print("PASS registered onboarding, document mapping and demo isolation", width)


def upload(page, width):
    def documents():
        if width < 760:
            page.click('#menu')
        page.click('nav [data-id=Documents]')

    documents()
    page.click('[data-do=source-new]')
    page.set_input_files('#pop input[type=file]', {
        "name": "parts.csv", "mimeType": "text/csv",
        "buffer": b"SKU,Name,Pitch\n0007,Hex bolt,\n",
    })
    page.click('#pop button[type=submit]')
    page.locator('[data-do=source-map]').click(timeout=30000)
    expect(page.locator('#sourceEvidence')).to_contain_text("0007")
    expect(page.locator('#sourceEvidence')).to_contain_text("Missing")
    page.select_option('#pop select[name=unit]', 'mm')
    page.select_option('#pop select[name=currency]', 'IDR')
    page.check('#pop [name=confirmed]')
    assert page.locator('#pop').evaluate('(el) => el.scrollWidth <= el.clientWidth')
    page.click('#pop button[type=submit]')
    expect(page.locator('#sourceList')).to_contain_text('Version 1')
    page.reload()
    expect(page.locator('#view [data-do=tour]')).to_be_visible()
    documents()
    expect(page.locator('#sourceList')).to_contain_text('Version 1')
    assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')


def setup(page, width):
    page.fill('#view input[name=name]', 'Ayu')
    page.click('#view [data-do=profile]')
    page.fill('#view input[name=jobTitle]', 'Buyer')
    page.click('#view [data-do=profile]')
    page.click('#view [data-do=create]')
    submit = page.locator('#pop button[type=submit]')
    page.fill('#pop input[name=name]', 'Example Mill')
    submit.click()
    page.fill('#pop input[name=industry]', 'Manufacturing')
    submit.click()
    page.select_option('#pop select[name=value]', '11–50')
    submit.click()
    expect(page.locator('#pop textarea[name=value]')).to_be_visible()
    page.reload()
    page.fill('#pop textarea[name=value]', 'Check supplier catalogs')
    submit.click()
    page.fill('#pop input[name=value]', 'Spreadsheet')
    submit.click()
    expect(page.locator('#pop [data-do=skipTour]')).to_be_visible()
    if width < 600:
        page.click('#pop [data-do=skipTour]')
    else:
        submit.click()
        for step in range(1, 7):
            expect(page.locator('#pop')).to_contain_text(f'Step {step} of 6')
            submit.click()
    expect(page.locator('#pop')).not_to_be_visible()
    expect(page.locator('#view [data-do=tour]')).to_be_visible()
    page.reload()
    expect(page.locator('#view [data-do=tour]')).to_be_visible()
    expect(page.locator('#pop')).not_to_be_visible()
    assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')


if __name__ == "__main__":
    wait(ORIGIN + "/health/ready")
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=os.getenv("CHROME"))
        for size in [1280, 390]:
            check(browser, size)
        browser.close()
