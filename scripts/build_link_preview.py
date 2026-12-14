"""Render a link preview from the homepage using Chrome. No external assets."""

from pathlib import Path

from playwright.sync_api import sync_playwright

DOCS = Path(__file__).resolve().parents[1] / "docs"


def main():
    with sync_playwright() as api:
        browser = api.chromium.launch(channel="chrome", headless=True)
        page = browser.new_page(
            viewport={"width": 1200, "height": 630},
            offline=True,
            reduced_motion="reduce",
        )
        page.goto((DOCS / "index.html").as_uri())
        page.locator(".intro .tag").evaluate(
            "el => el.replaceWith(document.querySelector('.brand').cloneNode(true))"
        )
        page.add_style_tag(
            content="""
            .mast, .actions, .hint, .toggle, .skip { display: none }
            .hero .split { min-height: 630px; padding-block: 0; width: 91%; gap: 40px }
            .intro .brand { font-size: 30px; margin-bottom: 40px }
            .intro .brand svg { width: 44px; height: 44px }
            .intro h1 { font-size: 68px; margin-bottom: 30px }
            .intro p { font-size: 22px; line-height: 1.45 }
            """
        )
        assert page.locator("#verdict").inner_text() == "Blocked"
        page.screenshot(path=DOCS / "assets/contexttrace-preview.png")
        browser.close()


if __name__ == "__main__":
    main()
