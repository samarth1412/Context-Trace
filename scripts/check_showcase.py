"""Exercise the extracted offline archives in Chrome. Requires Playwright and Chrome."""

import json
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from playwright.sync_api import expect, sync_playwright

ROOT = Path(__file__).resolve().parents[1]


def check_browser(browser, site, kit):
    for width in (1440, 1024, 781, 768, 390, 320):
        page = browser.new_page(
            viewport={"width": width, "height": 880},
            offline=True,
            reduced_motion="reduce",
        )
        page.set_default_timeout(4000)
        errors = []
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.on(
            "request",
            lambda request: (
                errors.append(request.url)
                if not request.url.startswith("file:")
                else None
            ),
        )
        # Test the copy handler without touching the system clipboard.
        page.add_init_script("""
          Object.defineProperty(navigator, "clipboard", {value: {
            writeText: async text => { window.copied = text; }
          }});
        """)
        page.goto((site / "index.html").as_uri())
        assert page.evaluate("document.body.scrollWidth") <= width
        assert "The item must be unused." in page.inner_text(".policy")
        assert page.inner_text("#retention") == "1 of 2"
        assert page.inner_text("#verdict") == "Blocked"
        page.locator("#after").press("Enter")
        assert (
            page.inner_text("#retention") == "2 of 2"
            and page.inner_text("#verdict") == "Passed"
        )
        page.click("#before")
        assert page.inner_text("#retention") == "1 of 2"
        if page.locator(".menu").is_visible():
            page.locator(".menu").press("Enter")
            expect(page.locator("#nav a").first).to_be_focused()
            page.keyboard.press("Escape")
            assert page.locator("#nav").is_hidden()
        for number, sheet, text in (
            (1, "declare", "The item must be unused."),
            (2, "locate", "3 of 4"),
            (3, "verify", "4 of 4"),
        ):
            page.locator(f"#step-{number}").press("Enter")
            assert page.locator(f"#{sheet}").is_visible()
            assert text in page.inner_text(f"#{sheet}")
            assert page.locator(".sheet:visible").count() == 1
        page.click("#copy")
        assert page.evaluate("window.copied").splitlines() == [
            "python -m pip install --upgrade contexttrace",
            "contexttrace quickstart",
        ]
        page.click("#ci")
        page.click("#copy")
        assert (
            page.evaluate("window.copied").splitlines()[-1] == "contexttrace init --ci"
        )
        page.click("#async")
        page.click("#copy")
        snippet = page.evaluate("window.copied")
        assert "await run.aselect" in snippet
        compile(snippet, "LangChain example", "exec")
        page.click("#cli")
        page.click("#copy")
        assert (
            page.evaluate("window.copied").splitlines()[-1] == "contexttrace quickstart"
        )
        for summary in page.locator("summary").all():
            summary.click()
            assert summary.evaluate("el => el.parentElement.open")
        assert page.evaluate("document.body.scrollWidth") <= width
        page.click("#pro")
        page.wait_for_selector("#pending")
        assert page.locator("input, form, #buy").count() == 0
        page.locator(".entry").nth(1).click()
        assert "Unknown" in page.inner_text("#detail")
        page.locator(".entry").last.click()
        assert "3 of 4" in page.inner_text("#detail")
        page.click("#preview")
        assert "Context truncation" in page.inner_text("#report")
        page.click("#return")
        assert page.evaluate("document.body.scrollWidth") <= width
        page.goto((site / "index.html").as_uri())
        page.click("#open")
        page.wait_for_selector("#plot .ribbon")
        page.click("#fix")
        page.click("#restore")
        assert page.inner_text("#badge") == "Passed"
        page.goto((kit / "START-HERE.html").as_uri())
        page.click("a")
        page.click("#feedback")
        page.select_option("#judgment", label="Block")
        page.select_option("#location", value="step-2")
        with page.expect_download() as download:
            page.click("#saveReview")
        review = json.loads(Path(download.value.path()).read_text())
        assert (
            review["demo"] is True
            and review["run"] == 1
            and review["stage"] == "step-2"
        )
        assert not errors, errors
        page.close()
        print(f"Passed both archives offline at {width}px.")


def main():
    with TemporaryDirectory() as folder, sync_playwright() as api:
        site, kit = Path(folder) / "site", Path(folder) / "kit"
        for name, location in (("showcase", site), ("review-kit", kit)):
            with ZipFile(ROOT / "out" / f"ContextTrace-{name}.zip") as archive:
                archive.extractall(location)
        browser = api.chromium.launch(channel="chrome", headless=True)
        check_browser(browser, site, kit)
        page = browser.new_page(offline=True)
        page.goto((site / "index.html").as_uri())
        page.click("#watch")
        page.wait_for_selector("#tour[open]")
        player = page.locator("#tour video")
        expect(player).to_have_js_property("duration", 30)
        expect(player).to_have_js_property("paused", False)
        page.keyboard.press("Escape")
        expect(player).to_have_js_property("paused", True)
        assert page.locator("#tour").is_hidden()
        print(
            "Walkthrough opens from the extracted landing page and runs for 30 seconds."
        )
        browser.close()


if __name__ == "__main__":
    main()
