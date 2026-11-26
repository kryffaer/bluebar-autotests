import os

import pytest
from playwright.sync_api import expect, sync_playwright

from core.config import Config
from core.reporting import attach_diagnostics


def pytest_configure(config):
    requested = os.environ.get("LOG_LEVEL")
    if requested:
        config.option.log_cli_level = requested


@pytest.fixture(scope="session")
def config():
    return Config.load()


@pytest.fixture(scope="session")
def browser(config):
    with sync_playwright() as playwright:
        engines = {"chromium": playwright.chromium, "firefox": playwright.firefox, "webkit": playwright.webkit}
        instance = engines[config.browser].launch(headless=not config.headed, slow_mo=config.slow_mo_ms)
        yield instance
        instance.close()


@pytest.fixture
def page(browser, config):
    context = browser.new_context(locale="en-AU", service_workers="block")
    context.set_default_timeout(config.timeout)
    context.set_default_navigation_timeout(config.timeout)
    expect.set_options(timeout=config.timeout)
    try:
        yield context.new_page()
    finally:
        context.close()


@pytest.hookimpl(wrapper=True)
def pytest_runtest_makereport(item, call):
    report = yield
    if report.failed or report.skipped:
        attach_diagnostics(item.funcargs.get("page"), report.outcome, report.when)
    return report


