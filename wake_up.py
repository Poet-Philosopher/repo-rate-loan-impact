"""Wake a sleeping Streamlit Community Cloud app using headless Chromium.

A plain HTTP request does NOT wake a hibernated app: the "Yes, get this app
back up!" button must be clicked in a real browser. This script:

1. opens the URL in STREAMLIT_APP_URL,
2. clicks the wake-up button if the sleep screen appears,
3. waits until the Streamlit app has fully rendered,
4. logs the result and exits non-zero on failure (so GitHub Actions turns red).

Usage:
    export STREAMLIT_APP_URL="https://your-app-name.streamlit.app"
    python wake_up.py
"""
from __future__ import annotations

import logging
import os
import sys
import time

from playwright.sync_api import Page, TimeoutError as PlaywrightTimeout, sync_playwright

LOG = logging.getLogger("wake_up")

URL_ENV_VAR = "STREAMLIT_APP_URL"
WAKE_BUTTON_TEXT = "Yes, get this app back up!"
APP_IFRAME_SELECTOR = 'iframe[title="streamlitApp"]'
APP_CONTAINER_SELECTOR = '[data-testid="stApp"]'
NAVIGATION_TIMEOUT_MS = 60_000
BUTTON_WAIT_MS = 15_000
APP_LOAD_TIMEOUT_S = 240          # a cold start can take a few minutes
POLL_INTERVAL_S = 3
ATTEMPTS = 3
RETRY_PAUSE_S = 20
VIEWPORT = {"width": 1280, "height": 900}


def click_wake_button_if_present(page: Page) -> bool:
    """Click the wake-up button when the app is asleep. Returns True if clicked."""
    button = page.get_by_role("button", name=WAKE_BUTTON_TEXT)
    try:
        button.first.wait_for(state="visible", timeout=BUTTON_WAIT_MS)
    except PlaywrightTimeout:
        LOG.info("No wake-up button shown: the app is already awake (or still loading).")
        return False
    LOG.info("App is asleep. Clicking '%s'.", WAKE_BUTTON_TEXT)
    button.first.click()
    return True


def app_is_rendered(page: Page) -> bool:
    """True once the Streamlit app container is visible (inside the iframe or on the page)."""
    try:
        if page.frame_locator(APP_IFRAME_SELECTOR).locator(APP_CONTAINER_SELECTOR).count() > 0:
            return True
        return page.locator(APP_CONTAINER_SELECTOR).count() > 0
    except Exception:  # page is navigating; try again on the next poll
        return False


def wait_for_app(page: Page) -> bool:
    """Poll until the app is rendered or the timeout expires."""
    deadline = time.monotonic() + APP_LOAD_TIMEOUT_S
    while time.monotonic() < deadline:
        if app_is_rendered(page) and not page.get_by_role("button", name=WAKE_BUTTON_TEXT).count():
            return True
        time.sleep(POLL_INTERVAL_S)
    return False


def wake(url: str) -> bool:
    """Run one wake-up attempt. Returns True on success."""
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(headless=True)
        try:
            page = browser.new_context(viewport=VIEWPORT).new_page()
            LOG.info("Opening %s", url)
            page.goto(url, wait_until="domcontentloaded", timeout=NAVIGATION_TIMEOUT_MS)
            click_wake_button_if_present(page)
            if wait_for_app(page):
                LOG.info("SUCCESS: app is awake and fully loaded (page title: %r).", page.title())
                return True
            LOG.error("App did not finish loading within %s seconds.", APP_LOAD_TIMEOUT_S)
            return False
        except PlaywrightTimeout as exc:
            LOG.error("Timed out: %s", exc)
            return False
        finally:
            browser.close()


def main() -> int:
    """Entry point. Returns a process exit code."""
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    url = os.environ.get(URL_ENV_VAR, "").strip()
    if not url:
        LOG.error("%s is not set. Add it as a GitHub repository secret (see README).", URL_ENV_VAR)
        return 2
    if not url.startswith(("http://", "https://")):
        LOG.error("%s must start with https:// (got %r).", URL_ENV_VAR, url)
        return 2
    for attempt in range(1, ATTEMPTS + 1):
        LOG.info("Attempt %d of %d", attempt, ATTEMPTS)
        try:
            if wake(url):
                return 0
        except Exception as exc:  # noqa: BLE001 - log everything, then retry
            LOG.error("Unexpected error: %s", exc)
        if attempt < ATTEMPTS:
            time.sleep(RETRY_PAUSE_S)
    LOG.error("FAILED: could not wake %s after %d attempts.", url, ATTEMPTS)
    return 1


if __name__ == "__main__":
    sys.exit(main())
