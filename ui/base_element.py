from playwright.sync_api import Error, Locator, expect


class BaseElement:
    def __init__(self, locator: Locator):
        self.locator = locator

    def fill(self, value):
        try:
            self.locator.fill(value)
        except Error as failure:
            raise AssertionError(f"Unable to fill {self.locator} ({type(failure).__name__})") from None

    def click(self):
        self.locator.click()

    def text(self, expected):
        expect(self.locator).to_have_text(expected)

    def visible(self):
        expect(self.locator).to_be_visible()

