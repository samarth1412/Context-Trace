"""Offline end-to-end checks in Chrome. Optional dependency: pip install playwright."""

import argparse
import json
from pathlib import Path

from playwright.sync_api import sync_playwright

DEFAULT = Path(__file__).resolve().parents[1] / "docs/demo/index.html"


def check(path, screenshot=None):
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel="chrome", headless=True)
        for width, height in [(1440, 990), (1024, 820), (390, 844), (320, 735)]:
            page = browser.new_page(viewport={"width": width, "height": height}, offline=True)
            page.set_default_timeout(3500)
            errors = []
            requests = []
            page.on("pageerror", lambda e: errors.append(str(e)))
            page.on("request", lambda req: requests.append(req.url))
            page.goto(path.resolve().as_uri())
            page.wait_for_selector("#plot .ribbon")
            assert page.title() == "Context truncation · ContextTrace"
            assert page.evaluate("document.body.scrollWidth") <= width
            if width == 1440 and screenshot:
                page.screenshot(path=str(screenshot), full_page=True)
            assert "75%" in page.inner_text("#stats")
            assert page.inner_text(".loss s") == "The item must be unused."
            page.click('[data-view="baseline"]')
            assert "Missing" not in page.inner_text("#plot")
            page.click('[data-view="candidate"]')
            page.click("#switchView")
            page.click('td[data-item="2"][data-stage="1"]')
            assert page.input_value("#item") == "2" and page.input_value("#stage") == "1"
            page.click("#switchView")
            page.locator('g[role="button"][data-item="1"]').press("Enter")
            assert page.input_value("#item") == "1"
            page.click("#fix")
            page.click("#restore")
            assert page.inner_text("#badge") == "Passed"
            page.click("#fix")
            assert page.inner_text("#badge") == "Blocked"
            if width <= 970:
                page.click("#menu")
            page.fill("#search", "gap")
            assert page.locator(".run").count() == 1
            page.click(".run")
            assert "intervening step" in page.inner_text(".verdict")
            page.keyboard.press("/")
            page.fill("#search", "")
            page.click('[data-filter="warn"]')
            page.click(".run")
            assert page.inner_text("#badge") == "Review"
            page.click("[data-review]")
            assert "Likely equivalent" in page.inner_text("#dialog")
            page.keyboard.press("Escape")
            with page.expect_download() as export:
                page.click("#export")
            saved = Path(export.value.path()).read_text()
            assert json.loads(saved)["status"] == "warn"
            assert "unused" not in saved and "eligibility" not in saved
            page.click("#feedback")
            assert page.is_disabled("#saveReview")
            page.select_option("#judgment", label="Request review")
            page.fill("#notes", "Local test")
            with page.expect_download() as download:
                page.click("#saveReview")
            review = json.loads(Path(download.value.path()).read_text())
            assert review["review"] == "Request review" and review["notes"] == "Local test"
            for button in ("#help", "#details"):
                page.click(button)
                page.click("#closeDialog")
            assert not errors, errors
            assert requests == [path.resolve().as_uri()], requests
            print(f"Passed at {width}px with no network requests.")
            page.close()
        browser.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("path", nargs="?", type=Path, default=DEFAULT)
    parser.add_argument("--screenshot", type=Path)
    args = parser.parse_args()
    check(args.path, args.screenshot)
