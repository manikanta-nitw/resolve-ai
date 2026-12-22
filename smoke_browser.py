"""Run against a freshly started Compose console and the exported offline file."""
from pathlib import Path
from playwright.sync_api import sync_playwright, expect

with sync_playwright() as p:
    browser = p.chromium.launch(channel="chrome")
    for mode, url in [("offline",Path("Resolve-AI.html").resolve().as_uri()),
                      ("server","http://127.0.0.1:8000")]:
        page = browser.new_page(viewport={"width":1320,"height":1000})
        page.set_default_timeout(8000)
        page.goto(url)

        def click(op):
            page.locator(f'[data-op="{op}"]').first.click()

        def check(text):
            expect(page.locator("body")).to_contain_text(text)
            expect(page.locator("#error")).to_have_text("")

        click("investigate")
        check("72.4%")
        page.screenshot(path=f"{mode}-queue.png",full_page=True)
        click("advance")
        check("T+130s")
        click("investigate")
        click("confirm")
        click("approve")
        check("Journal verified")
        click("investigate")
        check("A journal entry already exists")
        click("new")
        click("create")
        check("#10489")
        click("Evaluation")
        check("0.20948")
        click("Audit log")
        click("Investigations")
        click("id10487")
        click("investigate")
        click("confirm")
        click("approve")
        check("Journal verified")
        click("advance")
        check("T+130s")
        click("advance")
        check("T+180s")
        click("investigate")
        check("Amounts or currencies disagree")
        page.screenshot(path=f"{mode}-conflict.png",full_page=True)
        page.set_viewport_size({"width":375,"height":840})
        click("id10483")
        click("investigate")
        check("Review credit")
        click("Approvals")
        page.screenshot(path=f"{mode}-phone.png",full_page=True)
        click("decline")
        check("Operator declined")
        for tab in ["Investigations","Evaluation","Audit log"]:
            click(tab)
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"),tab
        page.close()
    browser.close()
