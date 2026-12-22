"""Capture a silent captioned product walkthrough using the offline simulation."""
from pathlib import Path
from playwright.sync_api import sync_playwright

with sync_playwright() as p:
    browser = p.chromium.launch(channel="chrome")
    size = {"width":1280,"height":900}
    page = browser.new_page(viewport=size,record_video_dir="videos",record_video_size=size)
    page.goto(Path("Resolve-AI.html").resolve().as_uri())
    page.evaluate("""() => {
      const note = document.createElement('aside')
      note.id = 'note'
      note.style.cssText = 'pointer-events:none;position:fixed;bottom:12px;left:4%;right:4%;padding:16px;background:#d3fff3;color:#14332e;font:bold 19px system-ui;text-align:center;border-radius:10px;z-index:9999'
      document.body.append(note)
    }""")

    def show(text, *ops):
        for op in ops:
            page.evaluate("() => document.body.append(document.querySelector('#note'))")
            target = page.locator(f'[data-op="{op}"]').first
            target.hover()
            page.wait_for_timeout(280)
            target.click()
        page.evaluate("message => { const n=document.querySelector('#note'); (document.querySelector('dialog[open]') || document.body).append(n); n.textContent = message }",text)
        page.wait_for_timeout(6300)

    show("Resolve AI   /   A simulated $500 deposit has settled. Where is the wallet credit?")
    show("At 60 seconds the receipt is still missing. The investigator recommends waiting.", "investigate")
    show("The 72.4% forecast helps prioritise cases. A prediction cannot move money.")
    show("At 130 seconds a matching message arrives. Advancing time clears the previous recommendation.", "advance")
    show("Rule P6 requires a human decision, even when the amount matches.", "investigate")
    show("The operator checks the deposit ID and amount.", "confirm")
    show("The offline preview represents a balanced debit and credit. The server verifies both in PostgreSQL.", "approve")
    show("A second investigation finds the existing credit. No second approval is offered.", "investigate")
    show("Now consider a harder case. The first confirmation looks correct.", "id10487","investigate")
    show("The operator approves the $360 credit.", "confirm","approve")
    show("By 180 seconds a second message differs by one cent.", "advance","advance")
    show("Conflicting evidence triggers review. The original credit remains visible.", "investigate")
    show("A conflicting amount before posting blocks the proposal entirely.", "id10484","investigate")
    show("After the deadline, missing evidence also needs review.", "id10485","advance","advance","investigate")
    show("The activity log preserves the sequence of decisions in this session.", "Audit log")
    show("A separate synthetic benchmark compares the predictor with constant and shuffled inputs.", "Evaluation")
    show("Try your own scenario. All transactions are fictional.", "Investigations","new")
    page.close()
    page.video.save_as("Resolve-AI.webm")
    browser.close()
