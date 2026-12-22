"""Run against the local Compose profile or native launcher only."""

import os
import secrets

from playwright.sync_api import expect, sync_playwright
from smoke import DEMO, INBOX, ORIGIN, wait


def check_dialog_width(page):
    # Report dimensions and control names only. Never log user-supplied content.
    layout = page.locator("#pop").evaluate("""el => {
        const {left, right} = el.getBoundingClientRect();
        const outside = Array.from(el.querySelectorAll("input,select,textarea,label,button,legend,summary,p,h2,h3"))
            .filter(n => {
                const r = n.getBoundingClientRect();
                return r.width > 0 && (r.right > right || r.left < left);
            })
            .slice(0, 6)
            .map(n => [n.tagName, n.className, n.name, n.clientWidth]);
        return {scroll: el.scrollWidth, width: el.clientWidth, outside};
    }""")
    assert layout["scroll"] <= layout["width"] and not layout["outside"], layout


def check(browser, width, extra=None):
    context = browser.new_context(
        viewport={"width": width, "height": 820},
        is_mobile=width <= 768,
        device_scale_factor=2 if width <= 768 else 1,
        has_touch=width <= 768,
        accept_downloads=True,
    )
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
    page.bring_to_front()
    setup(page, width)
    if extra:
        extra(page)
    else:
        upload(page, width)
        verify_rule(page, width)
    assert not errors, errors
    context.close()
    if not extra:
        print("PASS registered onboarding, document mapping and demo isolation", width)


def upload(page, width):
    def documents():
        if width <= 760:
            page.click("#menu")
        page.click("nav [data-id=Documents]")

    documents()
    page.click("[data-do=source-new]")
    page.set_input_files(
        "#pop input[type=file]",
        {
            "name": "parts.csv",
            "mimeType": "text/csv",
            "buffer": b"SKU,Name,Pitch\n0007,Hex bolt,\n0008,Hex bolt,1.25\n",
        },
    )
    page.click("#pop button[type=submit]")
    page.locator("[data-do=source-map]").click(timeout=30000)
    expect(page.locator("#sourceEvidence")).to_contain_text("0007")
    expect(page.locator("#sourceEvidence")).to_contain_text("Missing")
    page.select_option("#pop select[name=unit]", "mm")
    page.select_option("#pop select[name=currency]", "IDR")
    page.check("#pop [name=confirmed]")
    check_dialog_width(page)
    page.click("#pop button[type=submit]")
    expect(page.locator("#sourceList")).to_contain_text("Version 1")
    page.reload()
    expect(page.locator("#view [data-do=tour]")).to_be_visible()
    documents()
    expect(page.locator("#sourceList")).to_contain_text("Version 1")
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")


def verify_rule(page, width):
    def go(screen):
        if width <= 760:
            page.click("#menu")
        page.click(f'nav [data-id="{screen}"]')

    def action(name):
        page.locator(f'[data-do="k-{name}"]').first.click(timeout=12000)

    submit = page.locator("#pop [type=submit]")
    go("Interviews")
    action("new")
    page.fill("#pop [name=title]", "Bolt checks")
    submit.click()
    page.check("#pop [name=consent]")
    submit.click()
    for i, answer in enumerate(
        [
            "Check diameter and length",
            "Use SKU and name. Match on pitch.",
            "Hold missing pitch. Measure in mm.",
            "A known pitch passes.",
        ]
    ):
        expect(page.locator(".f-stage")).to_contain_text(f"{i} answers saved")
        if i == 1:
            expect(page.locator(".f-stage")).to_contain_text("pitch")
            action("pause")
            expect(page.locator("#expertDesk")).to_contain_text("Paused")
            page.reload()
            expect(page.locator("#view [data-do=tour]")).to_be_visible()
            go("Interviews")
            action("join")
            page.check("#pop [name=consent]")
            submit.click()
        page.fill("#answerBox", answer)
        submit.click()
    action("finish")
    page.check("#pop [name=confirm]")
    submit.click()
    action("draft")
    page.select_option("[name=role-pitch]", "match")
    for field in ["sku", "name", "pitch"]:
        page.select_option(f"[name=cite-{field}]", "2")
    for i, expected in enumerate(["Pass", "Review", "Pass"]):
        page.fill(f"[name=sample-{i}-sku]", f"000{i}")
        page.fill(f"[name=sample-{i}-name]", "Hex bolt")
        if i != 1:
            page.fill(f"[name=sample-{i}-pitch]", "1.25" if i == 0 else "0.001")
        page.select_option(f"[name=expected-{i}]", expected)
    page.check("#pop [name=confirm]")
    check_dialog_width(page)
    submit.click()
    action("test")
    page.check("#pop [name=approve]")
    submit.click()
    expect(page.locator("#expertDesk")).to_contain_text("Active")
    action("run")
    page.select_option("#pop [name=ref]", index=1)
    submit.click()
    expect(page.locator("#pop")).to_contain_text("Missing pitch")
    expect(page.locator("#pop")).to_contain_text("Replay matched")
    page.click("#pop [data-do=close]")
    page.click("#budgetDesk [data-do=b-new]")
    page.select_option("#pop [name=document]", index=1)
    page.select_option("#pop [name=policy]", index=1)
    submit.click()
    expect(page.locator("#pop")).to_contain_text("Maximum Rp0")
    expect(page.locator("#pop")).to_contain_text("2 candidate rows")
    check_dialog_width(page)
    page.check("#pop [name=consent]")
    submit.click()
    expect(page.locator("#budgetDesk")).to_contain_text("Review counts", timeout=25000)
    page.click("#budgetDesk [data-do=b-open]")
    expect(page.locator("#pop")).to_contain_text("1 passed")
    expect(submit).to_have_count(0)
    page.click("#pop [data-do=r-job]")
    page.click("#reviewDesk [data-do=r-open]")
    expect(page.locator("#pop")).to_contain_text("Missing pitch")
    page.click("#pop [data-do=r-unresolved]")
    page.fill("#pop [name=evidence]", "No pitch on the supplier sheet.")
    page.check("#pop [name=confirmed]")
    check_dialog_width(page)
    submit.click()
    expect(page.locator("#pop")).not_to_be_visible()
    expect(page.locator("#reviewDesk")).to_contain_text("Closed")
    go("Notifications")
    expect(page.locator("#reviewDesk")).to_contain_text("Review closed")
    page.locator("#reviewDesk [data-do=r-read]").first.click()
    expect(page.locator("#reviewDesk [data-do=r-read]")).to_have_count(1)
    go("Jobs")
    page.click("#budgetDesk [data-do=b-open]")
    expect(page.locator("#pop")).to_contain_text("1 unresolved")
    print("PASS B06 human exception, review alerts and count reconciliation", width)
    page.click("#pop [data-do=z-open]")
    expect(submit).to_have_text("Accept free pilot")
    expect(page.locator("#pop")).to_contain_text("No sample is available")
    expect(page.locator("#pop [data-do=z-file]")).to_have_count(0)
    expect(page.locator("#pop #prompt")).to_be_focused()
    assert page.locator("#pop").evaluate("(el) => el.scrollTop <= 1")
    page.click("#pop details > summary")
    for w, h in [
        (320, 568),
        (375, 667),
        (412, 915),
        (844, 390),
        (760, 560),
        (761, 560),
        (768, 1024),
        (1024, 768),
        (1440, 900),
        (width, 820),
    ]:
        page.set_viewport_size({"width": w, "height": h})
        check_dialog_width(page)
        assert page.locator("#pop").evaluate(
            "(el) => el.getBoundingClientRect().bottom <= innerHeight+1"
        ), ("preview overflow", w)
        assert page.evaluate(
            "document.documentElement.scrollWidth <= innerWidth + 1"
        ), ("page overflow", w)
    expect(page.locator("#pop [name=confirmed]")).not_to_be_checked()
    page.check("#pop [name=confirmed]")
    if width <= 768:
        submit.tap()
    else:
        submit.click()
    expect(page.locator("#pop")).to_contain_text("Pilot access")
    expect(page.locator("#resultDesk")).to_contain_text("Free pilot")
    check_dialog_width(page)
    for fmt in ("csv", "xlsx", "json"):
        with page.expect_download(timeout=15000) as event:
            button = page.locator(f"#pop [data-do=z-file][data-id={fmt}]")
            if width <= 768:
                button.tap()
            else:
                button.click()
        file = event.value
        assert file.failure() is None and file.suggested_filename.endswith("." + fmt)
        assert file.path().stat().st_size > 50
    page.click("#pop [data-do=close]")
    go("Data exports")
    page.click("#resultDesk [data-do=z-open]")
    expect(page.locator("#pop")).to_contain_text("Pilot access")
    page.click("#pop [data-do=close]")
    print(
        "PASS B07 protected preview, explicit approval and CSV, XLSX, JSON downloads",
        width,
    )
    go("Jobs")
    expect(page.locator("#budgetDesk")).to_contain_text("Accepted")
    page.click("#budgetDesk [data-do=b-new]")
    expect(page.locator("#pop")).to_contain_text("Your last reviewed rule")
    assert page.input_value("#pop [name=policy]") and not page.input_value(
        "#pop [name=document]"
    )
    page.click("#pop [data-do=close]")
    print(
        "PASS zero-fee reservation, automated checks, human review and rule recall",
        width,
    )
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    print(
        "PASS expert interview, pause, rule tests, approval and pinned evaluation",
        width,
    )


def setup(page, width):
    page.fill("#view input[name=name]", "Ayu")
    page.click("#view [data-do=profile]")
    page.fill("#view input[name=jobTitle]", "Buyer")
    page.click("#view [data-do=profile]")
    page.click("#view [data-do=create]")
    submit = page.locator("#pop button[type=submit]")
    page.fill("#pop input[name=name]", "Example Mill")
    submit.click()
    page.fill("#pop input[name=industry]", "Manufacturing")
    submit.click()
    page.select_option("#pop select[name=value]", "11–50")
    submit.click()
    expect(page.locator("#pop textarea[name=value]")).to_be_visible()
    page.reload()
    page.fill("#pop textarea[name=value]", "Check supplier catalogs")
    submit.click()
    page.fill("#pop input[name=value]", "Spreadsheet")
    submit.click()
    expect(page.locator("#pop [data-do=skipTour]")).to_be_visible()
    if width < 600:
        page.click("#pop [data-do=skipTour]")
    else:
        submit.click()
        for step in range(1, 7):
            expect(page.locator("#pop")).to_contain_text(f"Step {step} of 6")
            submit.click()
    expect(page.locator("#pop")).not_to_be_visible()
    expect(page.locator("#view [data-do=tour]")).to_be_visible()
    page.reload()
    expect(page.locator("#view [data-do=tour]")).to_be_visible()
    expect(page.locator("#pop")).not_to_be_visible()
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")


if __name__ == "__main__":
    wait(ORIGIN + "/health/ready")
    with sync_playwright() as pw:
        matrix = [(pw.chromium, [1280, 390, 320])]
        if os.getenv("LOREACT_CROSS_BROWSER") == "1":
            matrix.extend([(pw.webkit, [375, 768]), (pw.firefox, [1024])])
        for engine, sizes in matrix:
            print("Checking", engine.name, flush=True)
            browser = engine.launch(
                executable_path=os.getenv("CHROME")
                if engine.name == "chromium"
                else None
            )
            for size in sizes:
                print("Viewport", size, flush=True)
                check(browser, size)
            browser.close()
