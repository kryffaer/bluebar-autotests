import logging
from contextlib import contextmanager

import allure
from playwright.sync_api import TimeoutError as PlaywrightTimeout


logger = logging.getLogger(__name__)


@contextmanager
def step(name):
    logger.info("%s", name)
    try:
        with allure.step(name):
            yield
    except Exception:
        logger.error("Failed step: %s", name)
        raise


def attach_diagnostics(page, outcome, phase):
    label = f"{outcome.capitalize()} screenshot ({phase})"
    try:
        if page is None:
            raise RuntimeError("Browser page was not created")
        if page.is_closed():
            raise RuntimeError("Browser page was already closed")
        mask = page.locator("input, textarea, select, iframe, .woocommerce-error, "
                            ".woocommerce-MyAccount-content, .account-item")
        options = {"mask": [mask], "animations": "disabled", "timeout": 5000}
        try:
            screenshot = page.screenshot(**options)
        except PlaywrightTimeout:
            page.evaluate("window.stop()")
            screenshot = page.screenshot(**options)
        allure.attach(screenshot, label, allure.attachment_type.PNG)
    except Exception as failure:
        reason = type(failure).__name__
        if page is None:
            reason = "Browser page was not created"
        elif page.is_closed():
            reason = "Browser page was already closed"
        logger.warning("%s unavailable: %s", label, reason)
        allure.attach(reason, f"{label} unavailable", allure.attachment_type.TEXT)

